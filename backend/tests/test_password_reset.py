"""Password reset, the backend slice G-2A (architecture D-10, D-52; Issue #136),
on SQLite.

``POST /auth/password-reset/request`` answers every address identically and
commits a PASSWORD_RESET intent only for an ACTIVE, verified identity, under
its own per-identity cooldown and budget. The security-email worker generates
the token at send time into ``password_reset_token`` and links to
``/auth/reset#token=``; the newest issuance wins when its first token is
committed (I-NEW). ``POST /auth/password-reset/complete`` consumes one token,
stores the new password, revokes every session, clears this browser's cookie
and creates no session. A password change, a suspension and a deactivation
invalidate outstanding reset proofs.

Tokens here come from the real worker (``process_intent``) at explicit
times. Row-locking races run against real PostgreSQL in
test_postgres_password_reset.py.
"""
import logging
import uuid
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.config import get_settings
from app.core.deps import get_session
from app.core.passwords import verify_password
from app.core.time import utc_now_naive
from app.main import app
from app.models import (
    AccountStatus,
    AuthSession,
    EmailVerificationToken,
    IdentityRole,
    LoginThrottle,
    PasswordResetToken,
    SecurityEmailIntent,
    SessionRevocationReason,
    UserAccount,
)
from app.services import identity as identity_service
from app.services import security_email_worker as worker
from app.services.identity import (
    PasswordResetFailed,
    ResetRequestOutcome,
    apply_password_change,
    apply_password_reset,
    apply_password_reset_request,
    create_user,
    deactivate_identity,
    prepare_password_change,
    prepare_password_reset,
    restore_identity,
    suspend_identity,
)
from app.services.login_throttle import (
    email_verification_throttle_key,
    password_reset_request_throttle_key,
    password_reset_throttle_key,
    registration_throttle_key,
    verification_resend_throttle_key,
)
from app.services.security_email_worker import ProcessResult, process_intent
from tests.auth_helpers import APP_ORIGIN, ME, app_client, login, session_for, sign_in
from tests.identity_helpers import issue_verification_token
from tests.security_email_helpers import (
    ACCEPTED,
    RETRYABLE,
    RecordingProvider,
    digest,
    failing_first_commit,
    token_in,
)
from tests.test_auth import assert_cleared

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
REQUEST = "/api/v1/auth/password-reset/request"
COMPLETE = "/api/v1/auth/password-reset/complete"
EMAIL = "person@example.com"
PASSWORD = "correct-horse-battery"
NEW_PASSWORD = "lantern-orchard-gravel"
FAILED = {"detail": {"code": "password_reset_failed", "message": "Invalid or expired password reset link."}}
T0 = datetime(2026, 10, 13, 9, 0)
MINUTE = timedelta(minutes=1)
settings = get_settings()
LIFETIME = timedelta(seconds=settings.PASSWORD_RESET_TOKEN_LIFETIME_SECONDS)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database(monkeypatch):
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: high)  # no jitter: deterministic backoff
    defaults = type(settings).model_fields  # the configured defaults, whatever another module patched
    for name in ("PASSWORD_RESET_COOLDOWN_SECONDS", "PASSWORD_RESET_BUDGET", "PASSWORD_RESET_BUDGET_WINDOW_SECONDS",
                 "PASSWORD_RESET_SEND_DEADLINE_SECONDS", "PASSWORD_RESET_TOKEN_LIFETIME_SECONDS",
                 "PASSWORD_RESET_REQUEST_THROTTLE_MAX_ATTEMPTS_PER_IP", "PASSWORD_RESET_THROTTLE_MAX_ATTEMPTS_PER_IP"):
        monkeypatch.setattr(settings, name, defaults[name].default)
    yield
    app.dependency_overrides.clear()


# --- Helpers ---------------------------------------------------------------------------

def http(ip="198.51.100.30", **kwargs) -> TestClient:
    return app_client(client=(ip, 40000), **kwargs)


def make_user(email=EMAIL, *roles, status=AccountStatus.ACTIVE, verified=True) -> uuid.UUID:
    with Session(engine) as session:
        user = create_user(session, email=email, password=PASSWORD, full_name="Test Person", roles=roles,
                           email_verified=verified)
        if verified and status != AccountStatus.ACTIVE:
            user.status = status
        session.commit()
        return user.id


def set_status(user_id, status: AccountStatus) -> None:
    """Change the state directly, bypassing the lifecycle services and their
    hooks: for testing the checks that do not rely on those hooks."""
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        user.status = status
        session.add(user)
        session.commit()


def account(user_id) -> UserAccount:
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        session.expunge(user)
        return user


def request_reset(now=T0, email=EMAIL) -> ResetRequestOutcome:
    with Session(engine) as session:
        outcome = apply_password_reset_request(session, email, now=now)
        session.commit()
        return outcome


def intents(user_id=None) -> list[SecurityEmailIntent]:
    with Session(engine) as session:
        statement = select(SecurityEmailIntent).order_by(SecurityEmailIntent.created_at)
        if user_id is not None:
            statement = statement.where(SecurityEmailIntent.user_id == user_id)
        return list(session.exec(statement).all())


def latest_intent() -> SecurityEmailIntent:
    return intents()[-1]


def reset_tokens(user_id=None) -> list[PasswordResetToken]:
    with Session(engine) as session:
        statement = select(PasswordResetToken).order_by(PasswordResetToken.created_at)
        if user_id is not None:
            statement = statement.where(PasswordResetToken.user_id == user_id)
        return list(session.exec(statement).all())


def sessions_of(user_id) -> list[AuthSession]:
    with Session(engine) as session:
        return list(session.exec(select(AuthSession).where(AuthSession.user_id == user_id)).all())


def update_intent(intent_id, **fields) -> None:
    with Session(engine) as session:
        row = session.get(SecurityEmailIntent, intent_id)
        for name, value in fields.items():
            setattr(row, name, value)
        session.add(row)
        session.commit()


def send(now=T0, *results, provider=None) -> list[str]:
    """Run one worker attempt on the latest intent at ``now``; the tokens it emailed."""
    provider = provider or RecordingProvider(*results)
    intent = latest_intent()
    process_intent(engine, provider, intent.id, intent.user_id, now=now)
    return provider.tokens


def issued(now=T0, email=EMAIL) -> str:
    """A reset requested and its email sent at ``now``: one usable token."""
    assert request_reset(now, email) == ResetRequestOutcome.QUEUED
    [token] = send(now)
    return token


def complete(token, new_password=NEW_PASSWORD, now=None) -> None:
    """Both steps, exactly as the route applies them; raises PasswordResetFailed or PasswordRejected."""
    with Session(engine) as session:
        prepared = prepare_password_reset(session, token, new_password, now=now)
    with Session(engine) as session:
        apply_password_reset(session, prepared, now=now)
        session.commit()


def post_complete(client, token, new_password=NEW_PASSWORD, **kwargs):
    return client.post(COMPLETE, json={"token": token, "new_password": new_password}, **kwargs)


def usable(token, now=None) -> bool:
    now = now or utc_now_naive()
    with Session(engine) as session:
        row = session.exec(select(PasswordResetToken).where(PasswordResetToken.token_hash == digest(token))).first()
        return row is not None and row.consumed_at is None and row.expires_at > now


def password_is(user_id, password) -> bool:
    return verify_password(password, account(user_id).hashed_password)


def snapshot() -> dict:
    with Session(engine) as session:
        return {model.__name__: sorted((row.model_dump_json() for row in session.exec(select(model)).all()))
                for model in (UserAccount, SecurityEmailIntent, PasswordResetToken, AuthSession)}


# --- Request: one answer for every address ------------------------------------------------

def test_every_request_outcome_is_answered_identically_and_creates_no_session(monkeypatch):
    monkeypatch.setattr(settings, "PASSWORD_RESET_BUDGET", 1)
    now = utc_now_naive()
    make_user("pending@example.com", verified=False)
    make_user("suspended@example.com", status=AccountStatus.SUSPENDED)
    make_user("deactivated@example.com", status=AccountStatus.DEACTIVATED)
    make_user("queue@example.com")
    make_user("merge@example.com")
    budget_id = make_user("budget@example.com")
    request_reset(now, "merge@example.com")                                # unsent: merge
    request_reset(now - timedelta(minutes=5), "budget@example.com")         # sent: the budget of 1 is spent
    [budget_intent] = intents(budget_id)
    update_intent(budget_intent.id, state="SENT", finished_at=now - timedelta(minutes=4), next_attempt_at=None)
    client = http()
    answers = [client.post(REQUEST, json={"email": email}) for email in (
        "unknown@example.com", "pending@example.com", "suspended@example.com", "deactivated@example.com",
        "queue@example.com", "merge@example.com", "budget@example.com", "Queue@Example.COM")]
    for response in answers:
        assert (response.status_code, response.json()) == (202, {})
        assert "set-cookie" not in response.headers and response.headers["cache-control"] == "no-store"
    assert len({(response.content, tuple(sorted((k, v) for k, v in response.headers.items() if k != "date")))
                for response in answers}) == 1  # body and headers alike
    states = {}
    with Session(engine) as session:
        for user in session.exec(select(UserAccount)).all():
            states[user.email] = [row.state for row in session.exec(
                select(SecurityEmailIntent).where(SecurityEmailIntent.user_id == user.id)
                .order_by(SecurityEmailIntent.created_at)).all()]
    assert states == {"pending@example.com": [], "suspended@example.com": [], "deactivated@example.com": [],
                      "queue@example.com": ["PENDING"], "merge@example.com": ["PENDING"],
                      "budget@example.com": ["SENT"]}
    assert snapshot()["AuthSession"] == []
    assert reset_tokens() == []  # nothing is generated at request time (D-52.1)


@pytest.mark.parametrize("make", [
    lambda: None,
    lambda: make_user(verified=False),
    lambda: make_user(status=AccountStatus.SUSPENDED),
    lambda: make_user(status=AccountStatus.DEACTIVATED),
], ids=["unknown", "pending", "suspended", "deactivated"])
def test_only_an_active_verified_identity_is_ever_queued(make):
    make()
    before = snapshot()
    assert request_reset() == ResetRequestOutcome.NOT_ELIGIBLE
    assert snapshot() == before


def test_an_active_identity_gets_one_reset_intent_with_the_reset_send_deadline():
    user_id = make_user()
    assert request_reset(T0, "  Person@Example.com ") == ResetRequestOutcome.QUEUED
    [intent] = intents(user_id)
    assert (intent.purpose, intent.state, intent.attempt_count) == ("PASSWORD_RESET", "PENDING", 0)
    assert intent.send_deadline == T0 + timedelta(minutes=15)  # Q4: shorter than the shared 60 minutes
    assert intent.next_attempt_at == T0


def test_an_unsent_intent_absorbs_further_requests():
    user_id = make_user()
    request_reset(T0)
    before = snapshot()
    for offset in (0, 2, 10):
        assert request_reset(T0 + offset * MINUTE) == ResetRequestOutcome.MERGED
    assert snapshot() == before and len(intents(user_id)) == 1


def test_the_cooldown_and_the_budget_refuse_silently_and_change_nothing(monkeypatch):
    monkeypatch.setattr(settings, "PASSWORD_RESET_BUDGET", 2)
    make_user()
    issued(T0)
    before = snapshot()
    assert request_reset(T0 + timedelta(seconds=59)) == ResetRequestOutcome.REFUSED  # cooldown
    assert snapshot() == before
    issued(T0 + 2 * MINUTE)
    before = snapshot()
    assert request_reset(T0 + 10 * MINUTE) == ResetRequestOutcome.REFUSED  # budget of 2 per rolling hour
    assert snapshot() == before
    assert request_reset(T0 + 61 * MINUTE) == ResetRequestOutcome.QUEUED  # the first left the window


def test_an_exhausted_unsent_intent_is_finished_then_replaced():
    """Q4: past its 15-minute deadline an unsent intent can no longer send; a
    later request finishes it as P-12 would and queues a fresh one."""
    user_id = make_user()
    request_reset(T0)
    assert request_reset(T0 + 16 * MINUTE) == ResetRequestOutcome.QUEUED
    old, new = intents(user_id)
    assert (old.state, new.state) == ("CANCELLED", "PENDING")
    assert send(T0 + 16 * MINUTE)  # and it is sent


def test_the_worker_finishes_a_reset_intent_at_its_15_minute_deadline():
    make_user()
    request_reset(T0)
    provider = RecordingProvider()
    send(T0 + 15 * MINUTE, provider=provider)
    assert provider.sent == [] and latest_intent().state == "CANCELLED"


def test_reset_and_verification_budgets_are_separate(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1)
    monkeypatch.setattr(settings, "PASSWORD_RESET_BUDGET", 1)
    user_id = make_user()
    with Session(engine) as session:  # a verification intent from before activation, still in the window
        session.add(SecurityEmailIntent(user_id=user_id, purpose="EMAIL_VERIFICATION", state="SENT", created_at=T0,
                                        send_deadline=T0 + timedelta(hours=1), finished_at=T0))
        session.commit()
    assert request_reset(T0 + 2 * MINUTE) == ResetRequestOutcome.QUEUED


@pytest.mark.parametrize("body", [{}, {"email": "not-an-address"}, {"email": None},
                                  {"email": EMAIL, "password": PASSWORD}])
def test_a_malformed_request_is_a_validation_error_that_echoes_nothing(body):
    make_user()
    before = snapshot()
    response = http().post(REQUEST, json=body)
    assert response.status_code == 422
    assert all("input" not in error for error in response.json()["detail"])
    assert PASSWORD not in response.text and "not-an-address" not in response.text
    assert snapshot() == before


def test_the_endpoint_queues_the_email_the_worker_then_sends():
    make_user()
    assert http().post(REQUEST, json={"email": EMAIL}).status_code == 202
    provider = RecordingProvider()
    intent = latest_intent()
    assert process_intent(engine, provider, intent.id, intent.user_id) == ProcessResult.SENT
    assert [message.recipient for message in provider.sent] == [EMAIL]
    assert usable(token_in(provider.sent[0]))


# --- The worker ----------------------------------------------------------------------------

def test_a_reset_intent_becomes_one_token_digest_and_a_reset_link():
    user_id = make_user()
    request_reset(T0)
    provider = RecordingProvider()
    [token] = send(T0, provider=provider)
    [message] = provider.sent
    assert message.purpose.value == "PASSWORD_RESET" and message.subject == "Reset your WOLVSTREET password"
    assert message.action_url == f"{APP_ORIGIN}/auth/reset#token={token}"
    assert message.action_url in message.text_body and "60 minutes" in message.text_body
    assert "signs you out everywhere" in message.text_body and "does not sign you in" in message.text_body
    assert "your password stays the same" in message.text_body
    [row] = reset_tokens(user_id)
    assert row.token_hash == digest(token) and token not in row.token_hash
    assert (row.created_at, row.expires_at, row.consumed_at) == (T0, T0 + LIFETIME, None)
    assert row.intent_id == latest_intent().id and latest_intent().state == "SENT"
    with Session(engine) as session:  # never a verification token
        assert session.exec(select(EmailVerificationToken)).all() == []


@pytest.mark.parametrize("status", [AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED])
def test_an_identity_no_longer_active_at_send_time_gets_no_email(status):
    """The send-time check (D-52.2), independently of the lifecycle hooks."""
    user_id = make_user()
    request_reset(T0)
    set_status(user_id, status)
    provider = RecordingProvider()
    send(T0, provider=provider)
    assert provider.sent == [] and latest_intent().state == "CANCELLED" and reset_tokens() == []


def test_retries_are_one_issuance_and_every_token_of_it_stays_valid():
    """D-52.3: a retry never supersedes a token of its own issuance."""
    user_id = make_user()
    request_reset(T0)
    [first] = send(T0, RETRYABLE)
    retry_at = latest_intent().next_attempt_at
    [second] = send(retry_at)
    assert latest_intent().state == "SENT" and latest_intent().attempt_count == 2
    assert usable(first, retry_at) and usable(second, retry_at)
    assert {row.intent_id for row in reset_tokens(user_id)} == {latest_intent().id}
    complete(second, now=retry_at)  # either one works; using it ends the other
    assert not usable(first, retry_at)
    assert [row.token_hash for row in reset_tokens(user_id)] == [digest(second)]


def test_the_newest_issuance_wins_when_its_first_token_is_committed():
    """Q2 / I-NEW, both sides of the boundary."""
    user_id = make_user()
    older = issued(T0)
    assert request_reset(T0 + 2 * MINUTE) == ResetRequestOutcome.QUEUED
    assert usable(older, T0 + 2 * MINUTE)  # queueing the newer issuance invalidates nothing
    [newer] = send(T0 + 3 * MINUTE)  # its first token is committed: the older issuance ends
    assert not usable(older, T0 + 3 * MINUTE) and usable(newer, T0 + 3 * MINUTE)
    assert [row.token_hash for row in reset_tokens(user_id)] == [digest(newer)]
    with pytest.raises(PasswordResetFailed):
        complete(older, now=T0 + 3 * MINUTE)
    complete(newer, now=T0 + 3 * MINUTE)
    assert password_is(user_id, NEW_PASSWORD)


@pytest.mark.parametrize("after_commit", [False, True], ids=["commit_failed", "acknowledgement_lost"])
def test_older_tokens_survive_until_a_newer_token_is_actually_persisted(after_commit, monkeypatch):
    make_user()
    older = issued(T0)
    request_reset(T0 + 2 * MINUTE)
    monkeypatch.setattr(worker, "Session", failing_first_commit(after_commit))
    provider = RecordingProvider()
    intent = latest_intent()
    assert process_intent(engine, provider, intent.id, intent.user_id, now=T0 + 3 * MINUTE) == ProcessResult.DISCARDED
    assert provider.sent == []
    # A failed T1 invalidated nothing; a T1 that did commit (lost acknowledgement) did, with its own token.
    assert usable(older, T0 + 3 * MINUTE) is (not after_commit)
    assert len(reset_tokens()) == 1


def test_a_failed_send_of_the_newer_issuance_still_invalidates_the_older():
    """The trigger is the persisted token, not delivery: a link of the newer
    issuance may already be in a mailbox (UNKNOWN), so the older one ends."""
    make_user()
    older = issued(T0)
    request_reset(T0 + 2 * MINUTE)
    send(T0 + 2 * MINUTE, RETRYABLE)
    assert not usable(older, T0 + 2 * MINUTE)


def test_reset_tokens_get_no_d48_overlap_and_their_lifetime_is_from_generation():
    user_id = make_user()
    request_reset(T0)
    send(T0 + 5 * MINUTE)
    [row] = reset_tokens(user_id)
    assert row.expires_at == T0 + 5 * MINUTE + LIFETIME


# --- Completion ------------------------------------------------------------------------------

def test_a_reset_revokes_every_session_clears_the_cookie_and_signs_nobody_in():
    user_id = make_user(EMAIL, IdentityRole.MENTOR)
    browsers = [session_for(engine, user_id) for _ in range(3)]
    before = account(user_id)
    token = issued(utc_now_naive())
    response = post_complete(http(), token, headers=browsers[0])
    assert response.status_code == 204 and response.content == b""
    assert_cleared(response)
    assert response.headers["cache-control"] == "no-store"
    rows = sessions_of(user_id)
    assert len(rows) == 3  # no session was created
    assert {row.revoked_reason for row in rows} == {SessionRevocationReason.PASSWORD_RESET.value}
    assert all(http().get(ME, headers=headers).status_code == 401 for headers in browsers)
    after = account(user_id)
    assert (after.status, after.email_verified_at, after.roles, after.email, after.full_name) == \
        (before.status, before.email_verified_at, before.roles, before.email, before.full_name)
    assert login(http(), EMAIL, PASSWORD).status_code == 401
    assert login(http(), EMAIL, NEW_PASSWORD).status_code == 204


def test_a_token_works_once():
    user_id = make_user()
    token = issued(utc_now_naive())
    assert post_complete(http(), token).status_code == 204
    second = post_complete(http(), token, "another-new-passphrase")
    assert (second.status_code, second.json()) == (400, FAILED)
    assert password_is(user_id, NEW_PASSWORD)


def test_a_reset_ends_every_other_reset_proof_of_the_identity():
    user_id = make_user()
    now = utc_now_naive()
    request_reset(now)
    [first] = send(now, RETRYABLE)
    [second] = send(latest_intent().next_attempt_at)  # the same issuance
    request_reset(now + 2 * MINUTE)  # an unsent intent, queued after both tokens
    complete(first, now=now + 3 * MINUTE)
    assert not usable(second, now + 3 * MINUTE)
    assert [(row.token_hash, row.consumed_at) for row in reset_tokens(user_id)] == [(digest(first), now + 3 * MINUTE)]
    assert [row.state for row in intents(user_id)] == ["SENT", "CANCELLED"]


def unknown_token():
    return "A" * 43


@pytest.mark.parametrize("make_token", [
    lambda now: unknown_token(),
    lambda now: "",
    lambda now: "has spaces and !punctuation",
    lambda now: "A" * 129,
    lambda now: "A" * 1025,
    lambda now: "A" * 100_000,
    lambda now: "tokén",
    lambda now: issued(now - LIFETIME - MINUTE),                          # expired
    lambda now: (complete(tok := issued(now), "an-other-new-passphrase"), tok)[1],  # consumed
    lambda now: (issued(now - 10 * MINUTE), request_reset(now), send(now))[0],  # superseded
], ids=["unknown", "empty", "charset", "too-long", "oversized", "huge", "non-ascii", "expired", "consumed", "superseded"])
def test_every_unusable_token_fails_with_one_answer_before_any_hashing(make_token, monkeypatch):
    user_id = make_user()
    token = make_token(utc_now_naive())
    hashed = []
    monkeypatch.setattr(identity_service, "hash_new_password", lambda password: hashed.append(1))
    before = snapshot()
    response = post_complete(http(), token)
    assert (response.status_code, response.json()) == (400, FAILED)
    assert "set-cookie" not in response.headers
    assert hashed == [] and snapshot() == before
    assert not password_is(user_id, NEW_PASSWORD)


def test_a_verification_token_is_never_a_reset_token():
    """Q1: separate tables, so a wrong purpose is impossible by construction."""
    pending_id = make_user("pending@example.com", verified=False)
    with Session(engine) as session:
        session.add(SecurityEmailIntent(user_id=pending_id, purpose="EMAIL_VERIFICATION", state="PENDING",
                                        created_at=T0, send_deadline=T0 + timedelta(hours=1), next_attempt_at=T0))
        session.commit()
        verification = issue_verification_token(session, pending_id, now=utc_now_naive())
        session.commit()
    response = post_complete(http(), verification)
    assert (response.status_code, response.json()) == (400, FAILED)
    assert password_is(pending_id, PASSWORD)


@pytest.mark.parametrize("status", [AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED])
def test_a_token_of_an_identity_that_is_no_longer_active_fails_and_never_reactivates(status):
    user_id = make_user()
    token = issued(utc_now_naive())
    set_status(user_id, status)  # bypassing the hooks: the completion check alone
    response = post_complete(http(), token)
    assert (response.status_code, response.json()) == (400, FAILED)
    assert account(user_id).status == status and password_is(user_id, PASSWORD)


@pytest.mark.parametrize("new_password", ["eleven-char", "password12345", "Test Person 1234", "person@example.com1"],
                         ids=["short", "common", "name", "email"])
def test_a_rejected_new_password_is_422_and_leaves_the_token_usable(new_password):
    user_id = make_user()
    headers = session_for(engine, user_id)
    token = issued(utc_now_naive())
    before = snapshot()
    response = post_complete(http(), token, new_password)
    assert response.status_code == 422 and response.json()["detail"]["code"] == "password_rejected"
    assert "set-cookie" not in response.headers
    assert snapshot() == before and usable(token)
    assert http().get(ME, headers=headers).status_code == 200
    assert post_complete(http(), token).status_code == 204  # then a good one succeeds


@pytest.mark.parametrize("body", [
    {}, {"token": "A" * 43}, {"new_password": NEW_PASSWORD}, {"token": None, "new_password": NEW_PASSWORD},
    {"token": 12345, "new_password": NEW_PASSWORD}, {"token": ["A" * 43], "new_password": NEW_PASSWORD},
    {"token": "A" * 43, "new_password": ""}, {"token": "A" * 43, "new_password": "x" * 257},
    {"token": "A" * 43, "new_password": NEW_PASSWORD, "email": EMAIL},
], ids=["empty", "no-password", "no-token", "null-token", "number-token", "list-token", "blank-password", "long-password",
        "extra-field"])
def test_a_malformed_body_is_a_validation_error_that_echoes_nothing(body):
    make_user()
    response = http().post(COMPLETE, json=body)
    assert response.status_code == 422
    assert all("input" not in error for error in response.json()["detail"])
    assert NEW_PASSWORD not in response.text


def test_the_token_field_keeps_a_schema_bound_whose_violation_is_the_shared_400():
    """The schema caps the token at RESET_TOKEN_FIELD_MAX_LENGTH; exceeding it
    is a malformed token like any other (one 400, nothing echoed), and the
    service never runs. Exactly at the cap, the service refuses it the same
    way."""
    from app.core.api_errors import _CODED_VALIDATION_ERRORS
    from app.schemas.auth import RESET_TOKEN_FIELD_MAX_LENGTH

    # Registered for this route only; the requests below prove the path matches the mounted route.
    assert {path for path, *_ in _CODED_VALIDATION_ERRORS} == {COMPLETE}
    make_user()
    for token in ("A" * RESET_TOKEN_FIELD_MAX_LENGTH, "A" * (RESET_TOKEN_FIELD_MAX_LENGTH + 1),
                  "A" * 100_000, "!" * (RESET_TOKEN_FIELD_MAX_LENGTH + 1)):
        response = post_complete(http(), token)
        assert (response.status_code, response.json()) == (400, FAILED)
        assert token not in response.text


@pytest.mark.parametrize("extra", [{}, {"new_password": ""}, {"new_password": "x" * 257}, {"email": EMAIL}],
                         ids=["no-password", "blank-password", "long-password", "extra-field"])
def test_an_oversized_token_with_any_other_error_keeps_the_validation_list(extra):
    body = {"token": "A" * 1025, **extra}
    if extra == {"email": EMAIL}:
        body["new_password"] = NEW_PASSWORD
    response = http().post(COMPLETE, json=body)
    assert response.status_code == 422
    errors = response.json()["detail"]
    assert len(errors) == 2 and all("input" not in error and "ctx" not in error for error in errors)
    assert "A" * 1025 not in response.text and NEW_PASSWORD not in response.text


def test_the_claimed_error_is_only_the_reset_tokens():
    """Another route's token-too-long error stays a 422 list."""
    response = http().post("/api/v1/auth/verify-email", json={"token": "A" * 129, "password": PASSWORD})
    assert response.status_code == 422 and isinstance(response.json()["detail"], list)


def rename(user_id):
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        user.full_name = "Renamed Person"
        session.add(user)
        session.commit()


@pytest.mark.parametrize("change", ["rename", "suspend", "change_password", "complete"])
def test_the_identity_and_the_token_are_rechecked_under_the_lock(change):
    """Between prepare and apply: a profile change (the password was screened
    against the old name), a suspension, a password change or another reset
    (both of which end the token) each refuse the reset."""
    user_id = make_user()
    token = issued(utc_now_naive())
    with Session(engine) as session:
        prepared = prepare_password_reset(session, token, NEW_PASSWORD)
    if change == "complete":
        complete(token, "an-other-new-passphrase")
    else:
        globals()[change](user_id)
    with Session(engine) as session, pytest.raises(PasswordResetFailed):
        apply_password_reset(session, prepared)
    assert not password_is(user_id, NEW_PASSWORD)


# --- Invalidation hooks (D-52.2) ---------------------------------------------------------------

def change_password(user_id):
    session_for(engine, user_id)
    session_id = sessions_of(user_id)[-1].id
    with Session(engine) as session:
        prepared = prepare_password_change(session, user_id, PASSWORD, "an-other-new-passphrase")
    with Session(engine) as session:
        apply_password_change(session, prepared, current_session_id=session_id)
        session.commit()


def suspend(user_id):
    with Session(engine) as session:
        suspend_identity(session, user_id)
        session.commit()


def deactivate(user_id):
    with Session(engine) as session:
        deactivate_identity(session, user_id)
        session.commit()


@pytest.mark.parametrize("event", [change_password, suspend, deactivate],
                         ids=["password_change", "suspension", "deactivation"])
def test_each_invalidating_event_kills_reset_tokens_and_cancels_unsent_reset_intents(event):
    user_id = make_user()
    now = utc_now_naive()
    token = issued(now - 5 * MINUTE)
    request_reset(now)  # unsent
    event(user_id)
    assert not usable(token) and reset_tokens(user_id) == []
    assert [row.state for row in intents(user_id)] == ["SENT", "CANCELLED"]
    response = post_complete(http(), token)
    assert (response.status_code, response.json()) == (400, FAILED)


def test_a_link_the_worker_sent_after_losing_the_race_is_unusable():
    """The worker's T1 commits a token, then a suspension commits before the
    provider call: the link may be delivered, but it can never be used."""
    user_id = make_user()
    request_reset(utc_now_naive())
    provider = RecordingProvider(on_send=lambda message: suspend(user_id))
    intent = latest_intent()
    process_intent(engine, provider, intent.id, intent.user_id)
    [token] = provider.tokens
    restore(user_id)
    assert not usable(token)
    assert (post_complete(http(), token).status_code, account(user_id).status) == (400, AccountStatus.ACTIVE)


def restore(user_id):
    with Session(engine) as session:
        restore_identity(session, user_id)
        session.commit()


def test_after_a_restore_an_old_token_still_fails():
    user_id = make_user()
    token = issued(utc_now_naive())
    suspend(user_id)
    restore(user_id)
    assert (post_complete(http(), token).status_code, password_is(user_id, PASSWORD)) == (400, True)


# --- Throttles ----------------------------------------------------------------------------------

def test_requests_are_throttled_per_client_before_any_identity_work(monkeypatch):
    monkeypatch.setattr(settings, "PASSWORD_RESET_REQUEST_THROTTLE_MAX_ATTEMPTS_PER_IP", 2)
    work = []
    real = apply_password_reset_request
    monkeypatch.setattr("app.api.routes.auth.apply_password_reset_request",
                        lambda session, email: work.append(email) or real(session, email))
    client = http("198.51.100.77")
    assert client.post(REQUEST, json={"email": "a@example.com"}).status_code == 202
    assert client.post(REQUEST, json={"email": "b@example.com"}).status_code == 202
    throttled = [client.post(REQUEST, json={"email": email}) for email in ("c@example.com", "a@example.com")]
    for response in throttled:
        assert response.status_code == 429
        assert response.json()["detail"]["code"] == "password_reset_request_throttled"
        assert 0 < int(response.headers["Retry-After"]) <= settings.LOGIN_THROTTLE_WINDOW_SECONDS
    assert throttled[0].json() == throttled[1].json()  # never per address
    assert work == ["a@example.com", "b@example.com"]  # nothing past the counter
    with Session(engine) as session:
        assert [row.attempts for row in session.exec(select(LoginThrottle)).all()] == [4]
    assert http("198.51.100.78").post(REQUEST, json={"email": "c@example.com"}).status_code == 202


def test_the_request_counter_is_committed_even_if_the_request_then_fails(monkeypatch):
    def failing(session, email):
        raise RuntimeError("identity transaction failed")

    monkeypatch.setattr("app.api.routes.auth.apply_password_reset_request", failing)
    response = http(raise_server_exceptions=False).post(REQUEST, json={"email": EMAIL})
    assert response.status_code == 500
    with Session(engine) as session:
        assert [row.attempts for row in session.exec(select(LoginThrottle)).all()] == [1]


def test_completions_are_throttled_per_client_before_the_token_is_read(monkeypatch):
    monkeypatch.setattr(settings, "PASSWORD_RESET_THROTTLE_MAX_ATTEMPTS_PER_IP", 2)
    user_id = make_user()
    token = issued(utc_now_naive())
    reads = []
    real = prepare_password_reset
    monkeypatch.setattr("app.api.routes.auth.prepare_password_reset",
                        lambda session, token, password: reads.append(1) or real(session, token, password))
    client = http("198.51.100.90")
    assert post_complete(client, unknown_token()).status_code == 400
    assert post_complete(client, unknown_token()).status_code == 400
    response = post_complete(client, token)  # even a valid token, once over the limit
    assert response.status_code == 429 and response.json()["detail"]["code"] == "password_reset_throttled"
    assert 0 < int(response.headers["Retry-After"]) <= settings.LOGIN_THROTTLE_WINDOW_SECONDS
    assert len(reads) == 2 and usable(token) and password_is(user_id, PASSWORD)
    assert post_complete(http("198.51.100.91"), token).status_code == 204  # another client is unaffected


def test_the_reset_counters_are_their_own_namespaces():
    keys = {f(settings, client_ip="198.51.100.9") for f in (
        email_verification_throttle_key, registration_throttle_key, verification_resend_throttle_key,
        password_reset_request_throttle_key, password_reset_throttle_key)}
    assert len(keys) == 5 and all("198.51.100.9" not in key for key in keys)


# --- Boundary ---------------------------------------------------------------------------------

@pytest.mark.parametrize("path, body", [(REQUEST, {"email": EMAIL}),
                                        (COMPLETE, {"token": "A" * 43, "new_password": NEW_PASSWORD})],
                         ids=["request", "complete"])
def test_a_cross_site_request_or_another_host_is_refused_before_anything_runs(path, body):
    make_user()
    before = snapshot()
    foreign = TestClient(app, base_url=APP_ORIGIN, headers={"Origin": "https://evil.example",
                                                            "Sec-Fetch-Site": "cross-site"})
    www = TestClient(app, base_url="https://www.wolvstreet.test",
                     headers={"Origin": APP_ORIGIN, "Sec-Fetch-Site": "same-origin"})
    for client in (foreign, www):
        response = client.post(path, json=body)
        assert response.status_code == 403 and response.json()["detail"]["code"] == "request_origin_rejected"
    assert snapshot() == before
    with Session(engine) as session:
        assert session.exec(select(LoginThrottle)).all() == []  # refused before the counter


def test_no_log_line_carries_a_token_link_body_address_or_password(caplog):
    caplog.set_level(logging.DEBUG)
    user_id = make_user()
    session_for(engine, user_id)
    assert http().post(REQUEST, json={"email": EMAIL}).status_code == 202
    provider = RecordingProvider(RETRYABLE)
    intent = latest_intent()
    process_intent(engine, provider, intent.id, intent.user_id)
    process_intent(engine, provider, intent.id, intent.user_id, now=latest_intent().next_attempt_at)
    tokens = provider.tokens
    post_complete(http(), unknown_token())
    post_complete(http(), tokens[0], "eleven-char")
    assert post_complete(http(), tokens[1]).status_code == 204
    text = caplog.text
    assert caplog.records  # the flow does log
    for secret in [*tokens, unknown_token(), "/auth/reset", EMAIL, PASSWORD, NEW_PASSWORD, "eleven-char",
                   provider.sent[0].text_body.splitlines()[0]]:
        assert secret not in text
