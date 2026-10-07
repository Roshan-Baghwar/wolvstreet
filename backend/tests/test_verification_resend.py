"""Verification-email resend and D-48 bounded overlap on SQLite (Layer 1
D-48 to D-50, D-52, D-53; delivery protocol P-12, P-13; I-OVL in
app/services/security_email_worker.py).

Resend (``apply_verification_resend``, ``POST /auth/resend-verification``):
merge into an unsent intent that can still send, replace an exhausted one
(B'), or commit a new intent after a finished one -- always under the shared
verification-email abuse control, never touching the candidate credential,
the pending deadline or any token, and answered identically in every case.

Overlap: the worker's T1 that commits a verification issuance's first token
caps the identity's other issuances' tokens at ``now + overlap``; nothing
else shortens a token. Tokens here come from the real worker
(``process_intent``) at explicit times. Row-locking races run against real
PostgreSQL in test_postgres_verification_resend.py.
"""
from datetime import datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.config import Settings, get_settings
from app.core.deps import get_session
from app.main import app
from app.models import (
    AccountStatus,
    AuthSession,
    EmailVerificationToken,
    LegalConsent,
    LoginThrottle,
    SecurityEmailIntent,
    UserAccount,
)
from app.services import security_email_worker as worker
from app.services.identity import (
    EmailVerificationFailed,
    RegistrationOutcome,
    ResendOutcome,
    apply_email_verification,
    apply_registration,
    apply_verification_resend,
    create_user,
    pending_cleanup_deadline,
    prepare_email_verification,
    prepare_registration,
    suspend_identity,
    deactivate_identity,
)
from app.services.security_email_worker import ProcessResult, cap_earlier_issuances, prepare_attempt, process_intent
from tests.auth_helpers import app_client
from tests.security_email_helpers import (
    ACCEPTED,
    NEW_PASSWORD,
    PASSWORD,
    PERMANENT,
    PRIVACY,
    RETRYABLE,
    TERMS,
    UNKNOWN,
    RecordingProvider,
    token_in,
)

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
RESEND = "/api/v1/auth/resend-verification"
GENERIC = {"detail": "If a pending registration exists for this address, a verification email will be sent."}
EMAIL = "pending.person@example.com"
T0 = datetime(2026, 10, 7, 19, 0)
MINUTE = timedelta(minutes=1)
settings = get_settings()
LIFETIME = timedelta(seconds=settings.EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS)
OVERLAP = timedelta(seconds=settings.EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS)
DEADLINE = timedelta(seconds=settings.SECURITY_EMAIL_SEND_DEADLINE_SECONDS)
LEASE = timedelta(seconds=settings.SECURITY_EMAIL_LEASE_SECONDS)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database(monkeypatch):
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: high)  # no jitter: deterministic backoff
    # The configured D-49 / D-50 defaults, whatever another module patched.
    defaults = type(settings).model_fields
    for name in ("EMAIL_VERIFICATION_COOLDOWN_SECONDS", "EMAIL_VERIFICATION_BUDGET",
                 "EMAIL_VERIFICATION_BUDGET_WINDOW_SECONDS"):
        monkeypatch.setattr(settings, name, defaults[name].default)
    yield
    app.dependency_overrides.clear()


# --- Helpers ---------------------------------------------------------------------------

def register(email=EMAIL, password=PASSWORD, now=T0) -> RegistrationOutcome:
    prepared = prepare_registration(email=email, password=password, full_name="Pending Person",
                                    accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    with Session(engine) as session:
        outcome = apply_registration(session, prepared, now=now)
        session.commit()
        return outcome


def resend(now, email=EMAIL) -> ResendOutcome:
    with Session(engine) as session:
        outcome = apply_verification_resend(session, email, now=now)
        session.commit()
        return outcome


def account(email=EMAIL) -> UserAccount:
    with Session(engine) as session:
        user = session.exec(select(UserAccount).where(UserAccount.email == email)).one()
        session.expunge(user)
        return user


def intents() -> list[SecurityEmailIntent]:
    with Session(engine) as session:
        return list(session.exec(select(SecurityEmailIntent).order_by(SecurityEmailIntent.created_at)).all())


def pending() -> list[SecurityEmailIntent]:
    return [intent for intent in intents() if intent.state == "PENDING"]


def latest_intent() -> SecurityEmailIntent:
    return intents()[-1]


def tokens(intent_id=None) -> list[EmailVerificationToken]:
    with Session(engine) as session:
        statement = select(EmailVerificationToken).order_by(EmailVerificationToken.created_at)
        if intent_id is not None:
            statement = statement.where(EmailVerificationToken.intent_id == intent_id)
        return list(session.exec(statement).all())


def update_intent(intent_id, **fields) -> None:
    with Session(engine) as session:
        row = session.get(SecurityEmailIntent, intent_id)
        for name, value in fields.items():
            setattr(row, name, value)
        session.add(row)
        session.commit()


def intent_of(email) -> SecurityEmailIntent:
    user_id = account(email).id
    return [intent for intent in intents() if intent.user_id == user_id][-1]


def finish(intent_id, state="SENT", failure_class=None, at=None) -> None:
    """Record what the worker would have recorded."""
    row = next(intent for intent in intents() if intent.id == intent_id)
    update_intent(intent_id, state=state, failure_class=failure_class, next_attempt_at=None,
                  finished_at=at or row.created_at)


def send(now, *results) -> list[str]:
    """Run the worker on the identity's unsent intent at ``now``, once per
    result (each retry when it is due); returns the tokens it emailed."""
    provider = RecordingProvider(*results)
    for _ in range(max(1, len(results))):
        [unsent] = pending()
        due = max(now, unsent.next_attempt_at)
        process_intent(engine, provider, unsent.id, unsent.user_id, now=due)
        if not pending() or pending()[0].id != unsent.id:
            break
    return provider.tokens


def verify(token, now, password=PASSWORD) -> UserAccount:
    with Session(engine) as session:
        prepared = prepare_email_verification(session, token, password, now=now)
    with Session(engine) as session:
        user = apply_email_verification(session, prepared, now=now)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user


def usable(token, now, password=PASSWORD) -> bool:
    """Both proofs would be accepted now (checked without consuming)."""
    with Session(engine) as session:
        try:
            prepare_email_verification(session, token, password, now=now)
            return True
        except EmailVerificationFailed:
            return False


def snapshot() -> dict:
    with Session(engine) as session:
        return {model.__name__: sorted((row.model_dump_json() for row in session.exec(select(model)).all()))
                for model in (UserAccount, SecurityEmailIntent, EmailVerificationToken, LegalConsent, AuthSession)}


def a_sent_issuance(now=T0) -> tuple[SecurityEmailIntent, str]:
    """Registration at ``now`` and its email sent at once: issuance A."""
    register(now=now)
    [token] = send(now)
    return latest_intent(), token


# --- Resend: what it changes and what it never changes -----------------------------------

@pytest.mark.parametrize("state, failure_class", [("SENT", None), ("FAILED", "PERMANENT"),
                                                  ("FAILED", "RETRIES_EXHAUSTED"), ("CANCELLED", None)])
def test_after_a_finished_intent_a_resend_commits_a_new_issuance(state, failure_class):
    register()
    [old] = intents()
    finish(old.id, state, failure_class)
    before = old.model_dump()
    before.update(state=state, failure_class=failure_class, next_attempt_at=None, finished_at=old.created_at)

    assert resend(T0 + 2 * MINUTE) == ResendOutcome.QUEUED

    first, new = intents()
    assert first.model_dump() == before  # the historical row is untouched
    assert (new.state, new.attempt_count, new.created_at, new.next_attempt_at, new.send_deadline) == \
        ("PENDING", 0, T0 + 2 * MINUTE, T0 + 2 * MINUTE, T0 + 2 * MINUTE + DEADLINE)


def test_a_resend_never_changes_the_identity_its_consent_or_its_tokens():
    old, token = a_sent_issuance()
    user, consent = account(), snapshot()["LegalConsent"]
    before_tokens = [row.model_dump() for row in tokens()]

    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED

    after = account()
    assert (after.hashed_password, after.full_name, after.created_at, after.status, after.email_verified_at) == \
        (user.hashed_password, user.full_name, user.created_at, user.status, user.email_verified_at)
    assert pending_cleanup_deadline(after) == pending_cleanup_deadline(user) == T0 + timedelta(days=7)
    assert snapshot()["LegalConsent"] == consent
    assert [row.model_dump() for row in tokens()] == before_tokens  # a request alone shortens nothing (I-OVL)
    assert usable(token, T0 + 29 * MINUTE)
    assert snapshot()["AuthSession"] == []


@pytest.mark.parametrize("make", ["unknown", "active", "suspended", "deactivated", "no_consent"])
def test_no_pending_identity_with_consent_means_nothing_changes(make):
    if make == "no_consent":  # a pending identity that never completed a registration (D-20)
        with Session(engine) as session:
            create_user(session, email=EMAIL, password=PASSWORD, full_name="Legacy", email_verified=False)
            session.commit()
    elif make != "unknown":
        with Session(engine) as session:
            user = create_user(session, email=EMAIL, password=PASSWORD, full_name="Active")
            session.commit()
            if make == "suspended":
                suspend_identity(session, user.id)
            elif make == "deactivated":
                deactivate_identity(session, user.id)
            session.commit()
    before = snapshot()
    assert resend(T0) == ResendOutcome.NOT_ELIGIBLE
    assert snapshot() == before


# --- Merge: an unsent intent that can still send ------------------------------------------

def _waiting_for_first_attempt():
    register()
    return T0 + 30 * MINUTE  # due, before its deadline, never attempted


def _in_retry_backoff():
    register()
    send(T0, RETRYABLE)  # attempt 1 failed; retry scheduled
    [unsent] = pending()
    assert unsent.attempt_count == 1 and unsent.next_attempt_at > T0
    return T0 + timedelta(seconds=10)  # the retry is due at T0 + 30 s


def _live_lease():
    register()
    [unsent] = pending()
    with Session(engine) as session:
        assert prepare_attempt(session, unsent.id, unsent.user_id, now=T0 + MINUTE) is not None
        session.commit()  # claimed: the provider call would be in flight
    return T0 + 2 * MINUTE


def _live_lease_past_the_deadline():
    """An attempt claimed just before the deadline whose lease runs past it."""
    register()
    [unsent] = pending()
    with Session(engine) as session:
        assert prepare_attempt(session, unsent.id, unsent.user_id, now=T0 + DEADLINE - MINUTE) is not None
        session.commit()
    return T0 + DEADLINE + MINUTE  # deadline passed; lease still live


@pytest.mark.parametrize("arrange", [_waiting_for_first_attempt, _in_retry_backoff, _live_lease,
                                     _live_lease_past_the_deadline])
def test_an_unsent_intent_that_can_still_send_absorbs_the_resend(arrange):
    now = arrange()
    before = snapshot()
    for offset in range(3):  # however often it is asked
        assert resend(now + timedelta(seconds=offset)) == ResendOutcome.MERGED
    # Nothing at all: no new intent, no cancellation, the schedule / lease
    # (next_attempt_at) and the fence (attempt_count) untouched, no token change.
    assert snapshot() == before


def test_a_merge_never_moves_the_lease_and_the_claimed_attempt_still_completes():
    _live_lease()
    [claimed] = pending()
    assert resend(T0 + 2 * MINUTE) == ResendOutcome.MERGED
    with Session(engine) as session:  # the claimed worker's T2
        assert worker.record_outcome(session, claimed.id, 1, ACCEPTED, now=T0 + 3 * MINUTE).value == "sent"
        session.commit()
    [only] = intents()
    assert (only.state, only.attempt_count) == ("SENT", 1)


# --- B': an exhausted unsent intent is replaced ----------------------------------------------

@pytest.mark.parametrize("attempts, state, failure_class", [(0, "CANCELLED", None),
                                                            (2, "FAILED", "RETRIES_EXHAUSTED")])
def test_a_due_intent_past_its_deadline_is_finished_as_p12_would_then_replaced(attempts, state, failure_class):
    register()
    [old] = intents()
    update_intent(old.id, attempt_count=attempts, next_attempt_at=T0 + 50 * MINUTE)  # worker down since
    now = T0 + DEADLINE + 5 * MINUTE

    assert resend(now) == ResendOutcome.QUEUED

    first, new = intents()
    assert (first.id, first.state, first.failure_class, first.finished_at, first.next_attempt_at,
            first.attempt_count) == (old.id, state, failure_class, now, None, attempts)
    assert (new.state, new.created_at, new.attempt_count) == ("PENDING", now, 0)
    assert len(pending()) == 1


def test_a_due_intent_at_its_attempt_limit_is_finished_as_failed_then_replaced(monkeypatch):
    register()
    [old] = intents()
    limit = settings.SECURITY_EMAIL_MAX_ATTEMPTS
    update_intent(old.id, attempt_count=limit, next_attempt_at=T0 + 10 * MINUTE)  # last lease expired
    now = T0 + 20 * MINUTE  # before the deadline, after the cooldown

    assert resend(now) == ResendOutcome.QUEUED

    first, new = intents()
    assert (first.state, first.failure_class, first.attempt_count) == ("FAILED", "RETRIES_EXHAUSTED", limit)
    assert new.state == "PENDING"


@pytest.mark.parametrize("attempts", [0, 2])
def test_resend_and_the_worker_finish_an_exhausted_intent_identically(attempts, monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET_WINDOW_SECONDS", 3 * 3600)
    results = {}
    for finisher in ("resend", "worker"):
        SQLModel.metadata.drop_all(engine)
        SQLModel.metadata.create_all(engine)
        register()
        [old] = intents()
        update_intent(old.id, attempt_count=attempts, next_attempt_at=T0 + 50 * MINUTE)
        now = T0 + DEADLINE + 5 * MINUTE
        if finisher == "resend":
            assert resend(now) == ResendOutcome.QUEUED
        else:
            with Session(engine) as session:
                assert prepare_attempt(session, old.id, old.user_id, now=now) is None
                session.commit()
        finished = intents()[0]
        results[finisher] = (finished.state, finished.failure_class, finished.finished_at, finished.next_attempt_at)
    assert results["resend"] == results["worker"]


def test_a_refused_replacement_changes_nothing_and_the_worker_finishes_the_old_intent_later(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET_WINDOW_SECONDS", 3 * 3600)
    register()  # the one budgeted intent
    [old] = intents()
    update_intent(old.id, next_attempt_at=T0 + 50 * MINUTE)
    now = T0 + DEADLINE + 5 * MINUTE
    before = snapshot()

    assert resend(now) == ResendOutcome.REFUSED
    assert snapshot() == before  # the dead intent stays PENDING; no new one

    with Session(engine) as session:  # the worker's T1 applies the same rule later
        assert prepare_attempt(session, old.id, old.user_id, now=now + MINUTE) is None
        session.commit()
    assert [(row.state, row.failure_class) for row in intents()] == [("CANCELLED", None)]


def test_there_is_never_more_than_one_unsent_intent():
    register()
    moments = [T0 + MINUTE * n for n in (1, 2, 3)]
    for now in moments:
        resend(now)
        assert len(pending()) == 1
    [only] = intents()
    finish(only.id)
    for n in range(4, 40):
        resend(T0 + MINUTE * n)
        assert len(pending()) == 1
    update_intent(pending()[0].id, next_attempt_at=T0 + 41 * MINUTE)
    resend(T0 + DEADLINE * 2)
    assert len(pending()) == 1


# --- The shared abuse control (D-49, D-50, D-52.5) ------------------------------------------

def test_merges_consume_no_budget(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 2)
    register()  # unit 1
    for n in range(1, 6):
        assert resend(T0 + n * MINUTE) == ResendOutcome.MERGED
    finish(intents()[0].id)
    assert resend(T0 + 7 * MINUTE) == ResendOutcome.QUEUED  # unit 2: the merges were free
    finish(latest_intent().id)
    assert resend(T0 + 9 * MINUTE) == ResendOutcome.REFUSED
    assert len(intents()) == 2


def test_a_new_issuance_consumes_one_unit_and_finished_rows_are_never_refunded(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 3)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET_WINDOW_SECONDS", 3 * 3600)
    register()                                                     # 1
    finish(intents()[0].id, "FAILED", "PERMANENT")
    assert resend(T0 + 2 * MINUTE) == ResendOutcome.QUEUED          # 2
    finish(latest_intent().id, "CANCELLED")
    assert resend(T0 + 4 * MINUTE) == ResendOutcome.QUEUED          # 3
    update_intent(latest_intent().id, next_attempt_at=T0 + 5 * MINUTE)
    assert resend(T0 + 4 * MINUTE + DEADLINE) == ResendOutcome.REFUSED  # B' too: FAILED and CANCELLED still count
    assert [row.state for row in intents()] == ["FAILED", "CANCELLED", "PENDING"]


def test_worker_retries_consume_no_budget(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 2)
    register()
    send(T0, RETRYABLE, UNKNOWN, ACCEPTED)  # three attempts, three tokens, one intent
    [only] = intents()
    assert (only.state, only.attempt_count, len(tokens(only.id))) == ("SENT", 3, 3)
    assert resend(T0 + 30 * MINUTE) == ResendOutcome.QUEUED


def test_the_cooldown_is_shared_with_registration_and_restart():
    register()
    finish(intents()[0].id)
    assert resend(T0 + timedelta(seconds=59)) == ResendOutcome.REFUSED   # 60 s after registration's intent
    assert resend(T0 + timedelta(seconds=60)) == ResendOutcome.QUEUED
    finish(latest_intent().id)
    assert register(password=NEW_PASSWORD, now=T0 + timedelta(seconds=90)) == RegistrationOutcome.REFUSED
    assert register(password=NEW_PASSWORD, now=T0 + timedelta(seconds=120)) == RegistrationOutcome.RESTARTED
    assert resend(T0 + timedelta(seconds=150)) == ResendOutcome.MERGED  # the restart's intent is unsent


@pytest.mark.parametrize("seconds", [30, 600])  # refused by the cooldown, then by the budget
def test_a_refused_resend_changes_nothing(seconds, monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1)
    old, _ = a_sent_issuance()
    before = snapshot()
    assert resend(T0 + timedelta(seconds=seconds)) == ResendOutcome.REFUSED
    assert snapshot() == before


# --- D-48 overlap: materialisation (I-OVL) ------------------------------------------------

def test_the_d48_example():
    """A at 19:00 (expires 19:30); B materialises at 19:15 (expires 19:45):
    A is cut to 19:25, B keeps its full lifetime."""
    a, token_a = a_sent_issuance()
    assert resend(T0 + 14 * MINUTE) == ResendOutcome.QUEUED
    [token_b] = send(T0 + 15 * MINUTE)
    b = latest_intent()

    [row_a], [row_b] = tokens(a.id), tokens(b.id)
    assert row_a.expires_at == T0 + 25 * MINUTE
    assert (row_b.created_at, row_b.expires_at) == (T0 + 15 * MINUTE, T0 + 45 * MINUTE)
    assert usable(token_a, T0 + 24 * MINUTE) and not usable(token_a, T0 + 25 * MINUTE)
    assert usable(token_b, T0 + 44 * MINUTE)


def test_the_cap_never_extends_an_earlier_token():
    a, token_a = a_sent_issuance()
    assert resend(T0 + 24 * MINUTE) == ResendOutcome.QUEUED
    send(T0 + 25 * MINUTE)  # cap would be 19:35, later than A's own 19:30
    assert tokens(a.id)[0].expires_at == T0 + LIFETIME
    assert not usable(token_a, T0 + 30 * MINUTE)


def test_an_expired_earlier_token_stays_expired():
    a, token_a = a_sent_issuance()
    assert resend(T0 + 60 * MINUTE) == ResendOutcome.QUEUED
    send(T0 + 60 * MINUTE)
    assert tokens(a.id)[0].expires_at == T0 + LIFETIME
    assert not usable(token_a, T0 + 61 * MINUTE)


def test_committing_a_resend_intent_alone_shortens_nothing():
    a, token_a = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    assert tokens(a.id)[0].expires_at == T0 + LIFETIME  # requested, not materialised
    assert usable(token_a, T0 + 29 * MINUTE)


def test_an_issuance_that_never_materialises_shortens_nothing():
    a, token_a = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    b = latest_intent()
    with Session(engine) as session:  # the worker only gets to B after its deadline: no attempt, no token
        assert prepare_attempt(session, b.id, b.user_id, now=T0 + 5 * MINUTE + DEADLINE) is None
        session.commit()
    assert (latest_intent().state, tokens(b.id)) == ("CANCELLED", [])
    assert tokens(a.id)[0].expires_at == T0 + LIFETIME


def test_provider_acceptance_is_not_the_trigger():
    """B's first token is committed, its attempt fails permanently: B
    materialised all the same, so A is capped (D-52.4: delivery outcome never
    changes token validity); and a SENT later changes nothing further."""
    a, _ = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    send(T0 + 6 * MINUTE, PERMANENT)
    assert latest_intent().state == "FAILED"
    assert tokens(a.id)[0].expires_at == T0 + 16 * MINUTE


def test_retries_of_the_newer_issuance_never_move_the_cap():
    a, _ = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    send(T0 + 6 * MINUTE, RETRYABLE, UNKNOWN, ACCEPTED)  # B1 at 19:06, then B2, B3 later
    b = latest_intent()
    b_tokens = tokens(b.id)
    assert len(b_tokens) == 3 and {row.intent_id for row in b_tokens} == {b.id}  # one issuance
    assert b_tokens[-1].created_at > T0 + 6 * MINUTE
    assert tokens(a.id)[0].expires_at == T0 + 16 * MINUTE  # anchored at B's first token
    for row in b_tokens:
        assert row.expires_at == row.created_at + LIFETIME  # siblings never cap each other


def test_only_an_issuances_first_token_runs_the_cap(monkeypatch):
    """Retries never re-run the overlap clock (not even as an idempotent
    no-op): the cap runs once per issuance, in the T1 of its first token."""
    calls = []
    real = worker.cap_earlier_issuances
    monkeypatch.setattr(worker, "cap_earlier_issuances",
                        lambda session, user_id, intent_id, *, now: calls.append((intent_id, now))
                        or real(session, user_id, intent_id, now=now))
    a, _ = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    send(T0 + 6 * MINUTE, RETRYABLE, UNKNOWN, ACCEPTED)
    assert calls == [(a.id, T0), (latest_intent().id, T0 + 6 * MINUTE)]


def test_retries_of_the_same_issuance_never_cap_its_own_tokens():
    register()
    tokens_sent = send(T0, UNKNOWN, UNKNOWN, ACCEPTED)  # all three may have been delivered
    [only] = intents()
    rows = tokens(only.id)
    assert [row.expires_at - row.created_at for row in rows] == [LIFETIME] * 3
    assert all(usable(token, T0 + 5 * MINUTE) for token in tokens_sent)


def test_tokens_of_one_issuance_are_all_valid_and_any_one_activates():
    a, token_a = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    b1, b2 = send(T0 + 6 * MINUTE, UNKNOWN, ACCEPTED)
    now = T0 + 12 * MINUTE
    assert usable(token_a, now) and usable(b1, now) and usable(b2, now)
    verify(b1, now)
    assert not any(usable(token, now) for token in (token_a, b1, b2))


def test_the_cap_touches_only_the_identitys_other_issuances():
    a, token_a = a_sent_issuance()
    register(email="other@example.com")
    [other_token] = send(T0)
    other = account("other@example.com").id
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    send(T0 + 6 * MINUTE)
    assert tokens(a.id)[0].expires_at == T0 + 16 * MINUTE
    [other_row] = [row for row in tokens() if row.user_id == other]
    assert other_row.expires_at == T0 + LIFETIME  # another identity's issuance is not an earlier one
    assert usable(other_token, T0 + 29 * MINUTE)


def test_a_token_dated_after_the_cap_is_left_alone_rather_than_broken():
    """Clock skew beyond the overlap: never set an expiry before creation."""
    a, _ = a_sent_issuance()
    with Session(engine) as session:
        row = session.exec(select(EmailVerificationToken)).one()
        row.created_at, row.expires_at = T0 + 30 * MINUTE, T0 + 60 * MINUTE
        session.add(row)
        session.commit()
        assert cap_earlier_issuances(session, a.user_id, a.id, now=T0) == 0  # own issuance: never
        other = SecurityEmailIntent(user_id=a.user_id, purpose="EMAIL_VERIFICATION", state="CANCELLED",
                                    created_at=T0, send_deadline=T0 + DEADLINE, finished_at=T0)
        session.add(other)
        session.flush()
        assert cap_earlier_issuances(session, a.user_id, other.id, now=T0) == 0  # created_at >= cap
        session.rollback()


def test_the_overlap_is_configured_and_never_longer_than_the_token_lifetime(monkeypatch):
    assert type(settings).model_fields["EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS"].default == 600  # D-49
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS", 120)
    a, _ = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    send(T0 + 6 * MINUTE)
    assert tokens(a.id)[0].expires_at == T0 + 8 * MINUTE
    with pytest.raises(ValidationError, match="must not exceed the token lifetime"):
        Settings(EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS=300, EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS=301)


# --- Activation during the overlap -------------------------------------------------------

@pytest.mark.parametrize("winner", ["earlier", "newer"])
def test_either_issuance_activates_during_the_overlap_and_then_nothing_else_works(winner):
    a, token_a = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    [token_b] = send(T0 + 6 * MINUTE)
    used, other = (token_a, token_b) if winner == "earlier" else (token_b, token_a)
    now = T0 + 10 * MINUTE

    user = verify(used, now)

    assert (user.status, user.email_verified_at) == (AccountStatus.ACTIVE, now)
    assert [row.consumed_at for row in tokens()] == [now]  # every other proof is gone
    assert not usable(other, now) and not usable(used, now)
    with pytest.raises(EmailVerificationFailed):
        verify(other, now)
    assert snapshot()["AuthSession"] == []  # no session (D-18)
    assert resend(now + 5 * MINUTE) == ResendOutcome.NOT_ELIGIBLE


def test_activation_cancels_an_unsent_resend_intent():
    a, token_a = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED  # B not yet sent
    verify(token_a, T0 + 6 * MINUTE)
    assert [row.state for row in intents()] == ["SENT", "CANCELLED"]


def test_an_earlier_token_fails_after_its_capped_expiry_but_the_newer_one_works():
    a, token_a = a_sent_issuance()
    assert resend(T0 + 5 * MINUTE) == ResendOutcome.QUEUED
    [token_b] = send(T0 + 6 * MINUTE)
    with pytest.raises(EmailVerificationFailed):
        verify(token_a, T0 + 16 * MINUTE)
    assert account().status == AccountStatus.PENDING_VERIFICATION
    assert verify(token_b, T0 + 16 * MINUTE).status == AccountStatus.ACTIVE


# --- Restart after resend (D-53: invalidation, not overlap) -----------------------------------

def test_a_restart_after_a_resend_invalidates_both_issuances():
    a, token_a = a_sent_issuance()
    assert resend(T0 + 2 * MINUTE) == ResendOutcome.QUEUED
    [token_b] = send(T0 + 3 * MINUTE)
    created_at = account().created_at

    assert register(password=NEW_PASSWORD, now=T0 + 5 * MINUTE) == RegistrationOutcome.RESTARTED

    assert tokens() == []  # every unconsumed proof of A and B deleted
    c = latest_intent()
    assert [row.state for row in intents()] == ["SENT", "SENT", "PENDING"]
    [token_c] = send(T0 + 6 * MINUTE)  # C's materialisation has nothing left to cap
    now = T0 + 7 * MINUTE
    for old in (token_a, token_b):
        assert not usable(old, now, PASSWORD) and not usable(old, now, NEW_PASSWORD)
    assert not usable(token_c, now, PASSWORD)
    assert verify(token_c, now, NEW_PASSWORD).status == AccountStatus.ACTIVE
    assert tokens(c.id)[0].consumed_at == now
    assert account().created_at == created_at  # the pending deadline never moved


# --- The endpoint ---------------------------------------------------------------------------

def http(ip="198.51.100.20"):
    return app_client(client=(ip, 40000))


def test_every_outcome_is_answered_identically_and_creates_no_session(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1)
    from app.core.time import utc_now_naive
    now = utc_now_naive()
    register(email="merge@example.com", now=now)                       # unsent: merge
    register(email="queue@example.com", now=now - timedelta(hours=2))   # sent long ago: new intent
    finish(intent_of("queue@example.com").id)
    register(email="cooldown@example.com", now=now - timedelta(seconds=10))
    finish(intent_of("cooldown@example.com").id)                         # sent seconds ago: cooldown
    with Session(engine) as session:
        create_user(session, email="active@example.com", password=PASSWORD, full_name="Active")
        create_user(session, email="legacy@example.com", password=PASSWORD, full_name="Legacy",
                    email_verified=False)
        session.commit()
    client = http()
    answers = [client.post(RESEND, json={"email": email}) for email in (
        "unknown@example.com", "active@example.com", "legacy@example.com", "merge@example.com",
        "queue@example.com", "cooldown@example.com", "  Queue@Example.com ".strip())]
    for response in answers:
        assert (response.status_code, response.json()) == (202, GENERIC)
        assert "set-cookie" not in response.headers and response.headers["cache-control"] == "no-store"
    assert {response.content for response in answers} == {answers[0].content}
    by_email = {}
    with Session(engine) as session:
        for user in session.exec(select(UserAccount)).all():
            by_email[user.email] = [row.state for row in session.exec(
                select(SecurityEmailIntent).where(SecurityEmailIntent.user_id == user.id)
                .order_by(SecurityEmailIntent.created_at)).all()]
    assert by_email == {"merge@example.com": ["PENDING"], "queue@example.com": ["SENT", "PENDING"],
                        "cooldown@example.com": ["SENT"], "active@example.com": [], "legacy@example.com": []}
    assert snapshot()["AuthSession"] == []


@pytest.mark.parametrize("body", [{}, {"email": "not-an-address"}, {"email": EMAIL, "password": PASSWORD},
                                  {"email": None}])
def test_a_malformed_request_is_a_validation_error_and_changes_nothing(body):
    register()
    before = snapshot()
    assert http().post(RESEND, json=body).status_code == 422
    assert snapshot() == before


def test_resend_is_throttled_per_client_before_any_identity_work(monkeypatch):
    monkeypatch.setattr(settings, "RESEND_VERIFICATION_THROTTLE_MAX_ATTEMPTS_PER_IP", 2)
    work = []
    real = apply_verification_resend
    monkeypatch.setattr("app.api.routes.auth.apply_verification_resend",
                        lambda session, email: work.append(email) or real(session, email))
    client = http("198.51.100.77")
    assert client.post(RESEND, json={"email": "a@example.com"}).status_code == 202
    assert client.post(RESEND, json={"email": "b@example.com"}).status_code == 202
    throttled = [client.post(RESEND, json={"email": email}) for email in ("c@example.com", "a@example.com")]
    window = settings.LOGIN_THROTTLE_WINDOW_SECONDS
    for response in throttled:
        assert response.status_code == 429
        assert response.json()["detail"]["code"] == "resend_verification_throttled"
        assert 0 < int(response.headers["Retry-After"]) <= window
    assert throttled[0].json() == throttled[1].json()  # never per address
    assert work == ["a@example.com", "b@example.com"]  # nothing past the counter
    with Session(engine) as session:
        assert [row.attempts for row in session.exec(select(LoginThrottle)).all()] == [4]  # every request counted
    assert http("198.51.100.78").post(RESEND, json={"email": "c@example.com"}).status_code == 202


def test_the_resend_counter_is_its_own_namespace(monkeypatch):
    from app.services.login_throttle import (
        email_verification_throttle_key,
        registration_throttle_key,
        verification_resend_throttle_key,
    )
    keys = {f(settings, client_ip="198.51.100.9") for f in (
        email_verification_throttle_key, registration_throttle_key, verification_resend_throttle_key)}
    assert len(keys) == 3


def test_the_endpoint_queues_the_email_the_worker_then_sends():
    from app.core.time import utc_now_naive
    now = utc_now_naive()
    register(now=now - timedelta(hours=2))
    finish(latest_intent().id)
    assert http().post(RESEND, json={"email": EMAIL}).status_code == 202
    queued = latest_intent()
    provider = RecordingProvider()
    assert process_intent(engine, provider, queued.id, queued.user_id) == ProcessResult.SENT
    assert [message.recipient for message in provider.sent] == [EMAIL]
    assert usable(token_in(provider.sent[0]), utc_now_naive())
