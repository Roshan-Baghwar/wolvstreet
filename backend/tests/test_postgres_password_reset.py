"""Password reset races against real PostgreSQL (opt-in, like the other
test_postgres_*.py modules; architecture D-10, D-36, D-52; Issue #136).

Every reset path serialises on the identity row, locked first (identity →
intent / token, P-14): reset completion against itself, against an
authenticated password change and against a suspension; a reset request
against the worker's T1; and concurrent requests against
``uq_security_email_intent_unsent``.

Ordering is made deterministic as in test_postgres_auth_cutover.py: one
transaction holds its locks open, the other runs in a thread, and the test
waits until PostgreSQL reports the thread's backend waiting on a lock before
the first commits.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os
import uuid

import pytest
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.passwords import verify_password
from app.models import AccountStatus, AuthSession, PasswordResetToken, SecurityEmailIntent, UserAccount
from app.services import security_email_worker as worker
from app.services.auth_sessions import create_session
from app.services.identity import (
    PasswordChangeRefused,
    PasswordResetFailed,
    ResetRequestOutcome,
    apply_password_change,
    apply_password_reset,
    apply_password_reset_request,
    prepare_password_change,
    prepare_password_reset,
    suspend_identity,
)
from app.services.security_email_worker import prepare_attempt, process_intent
from tests.security_email_helpers import RETRYABLE, RecordingProvider, digest
from tests.test_postgres_auth_cutover import (  # noqa: F401 -- fixtures
    PASSWORD,
    WAIT,
    engine,
    executor,
    http,
    make_user,
    wait_until_something_blocks,
)


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL,
                                reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL password reset tests.")

NEW_PASSWORD = "lantern-orchard-gravel"
OTHER_PASSWORD = "an-other-new-passphrase"
COMPLETE = "/api/v1/auth/password-reset/complete"
settings = get_settings()


@pytest.fixture(autouse=True)
def deterministic(monkeypatch):
    monkeypatch.setattr(settings, "PASSWORD_RESET_COOLDOWN_SECONDS", 0)  # requests may follow each other
    monkeypatch.setattr(settings, "PASSWORD_RESET_BUDGET", 1000)
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: high)  # no jitter


# --- Helpers ---------------------------------------------------------------------------

def request(engine, email) -> ResetRequestOutcome:
    with Session(engine) as session:
        outcome = apply_password_reset_request(session, email)
        session.commit()
        return outcome


def pending_intent(engine, user_id) -> SecurityEmailIntent:
    with Session(engine) as session:
        return session.exec(select(SecurityEmailIntent).where(
            SecurityEmailIntent.user_id == user_id, SecurityEmailIntent.state == "PENDING")).one()


def intents_of(engine, user_id) -> list[SecurityEmailIntent]:
    with Session(engine) as session:
        return list(session.exec(select(SecurityEmailIntent).where(SecurityEmailIntent.user_id == user_id)
                                 .order_by(SecurityEmailIntent.created_at)).all())


def tokens_of(engine, user_id) -> list[PasswordResetToken]:
    with Session(engine) as session:
        return list(session.exec(select(PasswordResetToken).where(PasswordResetToken.user_id == user_id)).all())


def issue(engine, user_id, email, *results) -> list[str]:
    """Request a reset and run the worker on it, once per result (then
    ACCEPTED); the tokens it emailed, all of one issuance."""
    assert request(engine, email) == ResetRequestOutcome.QUEUED
    intent = pending_intent(engine, user_id)
    provider = RecordingProvider(*results)
    now = None
    for _ in range(len(results) + 1):
        process_intent(engine, provider, intent.id, user_id, now=now)
        if len(provider.sent) <= len(results):  # a retry is scheduled: run it when due
            now = pending_intent(engine, user_id).next_attempt_at
    return provider.tokens


def stored_hash(engine, user_id) -> str:
    with Session(engine) as session:
        return session.get(UserAccount, user_id).hashed_password


def new_session(engine, user_id) -> uuid.UUID:
    with Session(engine) as session:
        issued = create_session(session, user_id=user_id, verified_password_hash=stored_hash(engine, user_id))
        session.commit()
        return issued.session_id


def prepared_reset(engine, token, password=NEW_PASSWORD):
    with Session(engine) as session:
        return prepare_password_reset(session, token, password)


def apply_reset(engine, prepared) -> str:
    with Session(engine) as session:
        try:
            apply_password_reset(session, prepared)
            session.commit()
            return "applied"
        except PasswordResetFailed:
            session.rollback()
            return "failed"


def hold(engine, stage) -> Session:
    """A transaction with ``stage`` applied and left uncommitted: it holds the identity FOR UPDATE."""
    tx = Session(engine)
    stage(tx)
    return tx


def race(engine, executor, first, second):
    """``first`` holds its locks; ``second`` runs in a thread and must wait
    on them; then ``first`` commits. Returns ``second``'s result."""
    tx = hold(engine, first)
    try:
        future = executor.submit(second)
        wait_until_something_blocks(engine)
        tx.commit()
    finally:
        tx.close()
    return future.result(timeout=WAIT)


def sessions_of(engine, user_id) -> list[AuthSession]:
    with Session(engine) as session:
        return list(session.exec(select(AuthSession).where(AuthSession.user_id == user_id)).all())


# --- Completion against completion ------------------------------------------------------------

def test_two_completions_of_one_token_change_the_credential_once(engine, executor):
    user_id, email = make_user(engine)
    [token] = issue(engine, user_id, email)
    first, second = prepared_reset(engine, token, NEW_PASSWORD), prepared_reset(engine, token, OTHER_PASSWORD)
    result = race(engine, executor, lambda tx: apply_password_reset(tx, first), lambda: apply_reset(engine, second))
    assert result == "failed"
    assert verify_password(NEW_PASSWORD, stored_hash(engine, user_id))


def test_two_tokens_of_one_issuance_change_the_credential_once(engine, executor):
    user_id, email = make_user(engine)
    tokens = issue(engine, user_id, email, RETRYABLE)
    assert len(tokens) == 2 and {row.intent_id for row in tokens_of(engine, user_id)} == \
        {intents_of(engine, user_id)[-1].id}
    first, second = prepared_reset(engine, tokens[0], NEW_PASSWORD), prepared_reset(engine, tokens[1], OTHER_PASSWORD)
    result = race(engine, executor, lambda tx: apply_password_reset(tx, first), lambda: apply_reset(engine, second))
    assert result == "failed"
    assert verify_password(NEW_PASSWORD, stored_hash(engine, user_id))
    assert [row.token_hash for row in tokens_of(engine, user_id)] == [digest(tokens[0])]


def test_concurrent_http_completions_of_one_token_succeed_exactly_once(engine, executor, http):
    user_id, email = make_user(engine)
    [token] = issue(engine, user_id, email)
    passwords = [f"{NEW_PASSWORD}-{n}" for n in range(6)]
    responses = list(executor.map(
        lambda password: http().post(COMPLETE, json={"token": token, "new_password": password}), passwords))
    assert sorted(response.status_code for response in responses) == [204] + [400] * 5
    [winner] = [password for password, response in zip(passwords, responses) if response.status_code == 204]
    assert verify_password(winner, stored_hash(engine, user_id))


# --- Completion against a password change and a suspension -------------------------------------

def test_a_reset_waiting_for_a_password_change_finds_its_token_gone(engine, executor):
    user_id, email = make_user(engine)
    [token] = issue(engine, user_id, email)
    reset = prepared_reset(engine, token)
    session_id = new_session(engine, user_id)
    with Session(engine) as session:
        change = prepare_password_change(session, user_id, PASSWORD, OTHER_PASSWORD)
    result = race(engine, executor, lambda tx: apply_password_change(tx, change, current_session_id=session_id),
                  lambda: apply_reset(engine, reset))
    assert result == "failed"
    assert verify_password(OTHER_PASSWORD, stored_hash(engine, user_id)) and tokens_of(engine, user_id) == []


def test_a_password_change_waiting_for_a_reset_is_refused(engine, executor):
    user_id, email = make_user(engine)
    [token] = issue(engine, user_id, email)
    reset = prepared_reset(engine, token)
    session_id = new_session(engine, user_id)
    with Session(engine) as session:
        change = prepare_password_change(session, user_id, PASSWORD, OTHER_PASSWORD)

    def apply_change():
        with Session(engine) as session:
            try:
                apply_password_change(session, change, current_session_id=session_id)
                session.commit()
                return "applied"
            except PasswordChangeRefused:
                return "refused"

    assert race(engine, executor, lambda tx: apply_password_reset(tx, reset), apply_change) == "refused"
    assert verify_password(NEW_PASSWORD, stored_hash(engine, user_id))
    assert all(row.revoked_reason == "PASSWORD_RESET" for row in sessions_of(engine, user_id))


def test_a_reset_waiting_for_a_suspension_is_refused(engine, executor):
    user_id, email = make_user(engine)
    [token] = issue(engine, user_id, email)
    reset = prepared_reset(engine, token)
    result = race(engine, executor, lambda tx: suspend_identity(tx, user_id), lambda: apply_reset(engine, reset))
    assert result == "failed"
    assert verify_password(PASSWORD, stored_hash(engine, user_id)) and tokens_of(engine, user_id) == []


def test_a_suspension_waiting_for_a_reset_still_suspends(engine, executor):
    user_id, email = make_user(engine)
    [token] = issue(engine, user_id, email)
    reset = prepared_reset(engine, token)

    def suspend():
        with Session(engine) as session:
            suspend_identity(session, user_id)
            session.commit()

    race(engine, executor, lambda tx: apply_password_reset(tx, reset), suspend)
    with Session(engine) as session:
        assert session.get(UserAccount, user_id).status == AccountStatus.SUSPENDED
    assert verify_password(NEW_PASSWORD, stored_hash(engine, user_id))


# --- Requests against the worker and each other ----------------------------------------------

def test_a_request_waiting_for_the_workers_t1_merges_into_the_claimed_intent(engine, executor):
    user_id, email = make_user(engine)
    assert request(engine, email) == ResetRequestOutcome.QUEUED
    intent = pending_intent(engine, user_id)
    outcome = race(engine, executor, lambda tx: prepare_attempt(tx, intent.id, user_id),
                   lambda: request(engine, email))
    assert outcome == ResetRequestOutcome.MERGED
    [row] = intents_of(engine, user_id)
    assert (row.state, row.attempt_count) == ("PENDING", 1) and len(tokens_of(engine, user_id)) == 1


def test_a_worker_t1_waiting_for_a_suspension_sends_nothing(engine, executor):
    user_id, email = make_user(engine)
    assert request(engine, email) == ResetRequestOutcome.QUEUED
    intent = pending_intent(engine, user_id)

    def t1():
        with Session(engine) as session:
            attempt = prepare_attempt(session, intent.id, user_id)
            session.commit()
            return attempt

    assert race(engine, executor, lambda tx: suspend_identity(tx, user_id), t1) is None
    assert [row.state for row in intents_of(engine, user_id)] == ["CANCELLED"] and tokens_of(engine, user_id) == []


def test_a_newer_issuance_materialising_waits_for_a_reset_using_an_older_token(engine, executor):
    """I-NEW under the identity lock: a reset holding an older token commits
    first, then the newer issuance's T1 materialises against the new state."""
    user_id, email = make_user(engine)
    [older] = issue(engine, user_id, email)
    assert request(engine, email) == ResetRequestOutcome.QUEUED
    newer_intent = pending_intent(engine, user_id)
    reset = prepared_reset(engine, older)

    def t1():
        with Session(engine) as session:
            attempt = prepare_attempt(session, newer_intent.id, user_id)
            session.commit()
            return attempt

    assert race(engine, executor, lambda tx: apply_password_reset(tx, reset), t1) is None  # cancelled by the reset
    assert verify_password(NEW_PASSWORD, stored_hash(engine, user_id))
    assert [row.state for row in intents_of(engine, user_id)] == ["SENT", "CANCELLED"]


def test_concurrent_requests_never_create_a_second_unsent_intent(engine, executor):
    user_id, email = make_user(engine)
    outcomes = list(executor.map(lambda _: request(engine, email), range(8)))
    assert sorted(outcomes) == sorted([ResetRequestOutcome.QUEUED] + [ResetRequestOutcome.MERGED] * 7)
    assert [row.state for row in intents_of(engine, user_id)] == ["PENDING"]
