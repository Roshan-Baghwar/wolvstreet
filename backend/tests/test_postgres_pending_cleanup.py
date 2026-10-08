"""D-17 pending-identity cleanup against real PostgreSQL (opt-in, like the
other test_postgres_*.py modules): cleanup serialises on the identity row
with verification, registration restart, resend and the worker's T1, and on
the intent row with T2; whichever commits first wins (architecture D-17,
D-36, D-52.6, D-53; delivery protocol P-2, P-9, P-14, §14 case 14).

Cleanup locks the identity FOR UPDATE SKIP LOCKED, so it never waits for a
flow holding that lock: it skips the identity, and a later pass removes it if
it is still eligible. A flow that arrives while cleanup holds the lock waits
and then finds no identity -- in particular a registration restart, whose
``SELECT ... FOR UPDATE`` on the deleted row returns nothing under READ
COMMITTED, so it creates a new identity. SQLite cannot reproduce these
row-lock semantics; test_pending_cleanup.py covers the rest.

Ordering is made deterministic as in test_postgres_auth_cutover.py: one
transaction holds its locks open, the other runs in a thread, and the test
waits until PostgreSQL reports the thread's backend waiting on a lock before
the first commits or rolls back. Times are explicit wherever the deadline
matters.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os
import threading
import uuid
from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.models import AccountStatus, IdentityRole, LegalConsent, UserAccount, UserRole
from app.models.academy import AcademyParticipant
from app.services import security_email_worker as worker
from app.services.auth_sessions import lock_identity
from app.services.identity import (
    PENDING_IDENTITY_LIFETIME,
    EmailVerificationFailed,
    RegistrationOutcome,
    ResendOutcome,
    apply_email_verification,
    apply_registration,
    apply_verification_resend,
    delete_expired_pending_identities,
    delete_expired_pending_identity,
    expired_pending_identities,
    prepare_email_verification,
    prepare_registration,
)
from app.services.security_email_worker import AttemptRecord, ProcessResult, prepare_attempt, process_intent
from tests.security_email_helpers import (
    ACCEPTED,
    NEW_PASSWORD,
    PASSWORD,
    PRIVACY,
    RETRYABLE,
    TERMS,
    RecordingProvider,
    identity,
    intents_of,
    sessions_of,
    tokens_of,
)
from tests.test_postgres_auth_cutover import (  # noqa: F401 -- fixtures
    WAIT,
    blocked_backends,
    engine,
    executor,
    wait_until_something_blocks,
)
from tests.test_postgres_security_email_worker import claim, report


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL,
                                reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL pending-cleanup tests.")

MINUTE = timedelta(minutes=1)
settings = get_settings()


@pytest.fixture(autouse=True)
def deterministic(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1000)
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: high)


# --- Helpers ---------------------------------------------------------------------------

def register(engine, registered_at, password=PASSWORD, email=None):
    email = email or f"{uuid.uuid4().hex}@example.com"
    prepared = prepare_registration(email=email, password=password, full_name="Pending Person",
                                    accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    with Session(engine) as session:
        outcome = apply_registration(session, prepared, now=registered_at)
        session.commit()
    return identity(engine, email).id, email, outcome


def expired(engine, now, email=None):
    """A pending identity whose cleanup deadline is exactly ``now``."""
    user_id, email, _ = register(engine, now - PENDING_IDENTITY_LIFETIME, email=email)
    return user_id, email


def with_fresh_intent(engine, email, now):
    """The registration's intent is days past its send deadline: a resend at
    ``now`` finishes it and commits a new one the worker can claim (B')."""
    with Session(engine) as session:
        assert apply_verification_resend(session, email, now=now) == ResendOutcome.QUEUED
        session.commit()


def unsent(engine, user_id):
    [row] = [row for row in intents_of(engine, user_id) if row.state == "PENDING"]
    return row


def rows(engine, model, user_id) -> list:
    with Session(engine) as session:
        return list(session.exec(select(model).where(model.user_id == user_id)).all())


def gone(engine, user_id, email) -> bool:
    """The identity and every row that refers to it no longer exist."""
    with Session(engine) as session:
        account = session.get(UserAccount, user_id)
    return (account is None and find(engine, email) is None and rows(engine, LegalConsent, user_id) == []
            and rows(engine, UserRole, user_id) == [] and intents_of(engine, user_id) == []
            and sessions_of(engine, user_id) == [])


def find(engine, email):
    with Session(engine) as session:
        return session.exec(select(UserAccount).where(UserAccount.email == email)).first()


def clean(engine, user_id, now) -> bool:
    with Session(engine) as session:
        deleted = delete_expired_pending_identity(session, user_id, now=now)
        session.commit()
        return deleted


def holding_cleanup(engine, user_id, now) -> Session:
    """A cleanup transaction that has deleted the identity but not committed:
    it holds the identity row and, through the cascade, its intents and tokens."""
    holder = Session(engine)
    assert delete_expired_pending_identity(holder, user_id, now=now) is True
    return holder


def restart(engine, email, password=NEW_PASSWORD) -> RegistrationOutcome:
    prepared = prepare_registration(email=email, password=password, full_name="Pending Person",
                                    accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    with Session(engine) as session:
        outcome = apply_registration(session, prepared)
        session.commit()
        return outcome


def resend(engine, email, now=None) -> ResendOutcome:
    with Session(engine) as session:
        outcome = apply_verification_resend(session, email, now=now)
        session.commit()
        return outcome


def sent_token(engine, user_id, email, now) -> str:
    with_fresh_intent(engine, email, now - MINUTE)
    provider = RecordingProvider()
    assert process_intent(engine, provider, unsent(engine, user_id).id, user_id, now=now) == ProcessResult.SENT
    return provider.tokens[-1]


def prepared_verification(engine, token, now, password=PASSWORD):
    with Session(engine) as session:
        return prepare_email_verification(session, token, password, now=now)


def apply_verification(engine, prepared, now=None):
    with Session(engine) as session:
        apply_email_verification(session, prepared, now=now)
        session.commit()


# --- Boundary, scope and idempotency on PostgreSQL ----------------------------------------------

def test_the_exact_deadline_is_inclusive_and_cleanup_is_repeatable(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    assert clean(engine, user_id, now - timedelta(microseconds=1)) is False and find(engine, email) is not None
    assert clean(engine, user_id, now) is True and gone(engine, user_id, email)
    assert clean(engine, user_id, now) is False


def test_consent_role_intent_and_token_rows_go_with_the_identity(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    sent_token(engine, user_id, email, now - 2 * MINUTE)
    with Session(engine) as session:
        session.add(UserRole(user_id=user_id, role=IdentityRole.ADMIN))
        session.commit()
    intent_ids = [row.id for row in intents_of(engine, user_id)]
    assert len(rows(engine, LegalConsent, user_id)) == 2 and len(intent_ids) == 2
    assert sum(len(tokens_of(engine, intent_id)) for intent_id in intent_ids) == 1
    assert clean(engine, user_id, now) is True
    assert gone(engine, user_id, email) and all(tokens_of(engine, intent_id) == [] for intent_id in intent_ids)


def test_an_active_identity_is_skipped_and_keeps_its_consent(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    token = sent_token(engine, user_id, email, now - 2 * MINUTE)
    apply_verification(engine, prepared_verification(engine, token, now - MINUTE), now - MINUTE)
    assert clean(engine, user_id, now + timedelta(days=365)) is False
    assert find(engine, email).status == AccountStatus.ACTIVE and len(rows(engine, LegalConsent, user_id)) == 2


def test_an_unexpected_dependent_row_rolls_back_that_identity_alone(engine):
    now = utc_now_naive()
    blocked_id, blocked_email = expired(engine, now - 2 * MINUTE)
    other_id, other_email = expired(engine, now - MINUTE)
    with Session(engine) as session:
        session.add(AcademyParticipant(user_id=blocked_id))
        session.commit()
    delete_expired_pending_identities(engine, now=now, limit=1000)
    assert gone(engine, other_id, other_email)
    assert find(engine, blocked_email) is not None
    assert len(rows(engine, LegalConsent, blocked_id)) == 2 and len(intents_of(engine, blocked_id)) == 1


def test_concurrent_passes_remove_each_identity_once(engine, executor):
    now = utc_now_naive()
    created = [expired(engine, now) for _ in range(12)]
    barrier = threading.Barrier(4)

    def one_pass():
        barrier.wait(WAIT)
        return delete_expired_pending_identities(engine, now=now, limit=1000)

    [future.result(WAIT) for future in [executor.submit(one_pass) for _ in range(4)]]
    assert all(gone(engine, user_id, email) for user_id, email in created)


def test_cleanup_skips_a_locked_identity_without_waiting_and_a_later_pass_removes_it(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    holder = Session(engine)
    try:
        assert lock_identity(holder, user_id) is not None
        assert clean(engine, user_id, now) is False  # returned at once: no lock wait
    finally:
        holder.rollback()
        holder.close()
    assert clean(engine, user_id, now) is True


def test_a_rolled_back_cleanup_releases_a_waiting_restart_onto_the_unchanged_identity(engine, executor):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    holder = holding_cleanup(engine, user_id, now)
    try:
        waiting = executor.submit(restart, engine, email)
        wait_until_something_blocks(engine)
        holder.rollback()
    finally:
        holder.close()
    assert waiting.result(WAIT) == RegistrationOutcome.RESTARTED
    user = find(engine, email)
    assert user.id == user_id and user.created_at == now - PENDING_IDENTITY_LIFETIME  # still due
    assert clean(engine, user_id, now) is True and gone(engine, user_id, email)


# --- Verification ---------------------------------------------------------------------------------

def test_verification_waiting_on_cleanup_finds_no_identity(engine, executor):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    token = sent_token(engine, user_id, email, now - MINUTE)
    prepared = prepared_verification(engine, token, now)  # both proofs passed before cleanup
    holder = holding_cleanup(engine, user_id, now)
    try:
        waiting = executor.submit(apply_verification, engine, prepared)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    with pytest.raises(EmailVerificationFailed):
        waiting.result(WAIT)
    assert gone(engine, user_id, email)


def test_an_activation_holding_the_identity_wins_and_cleanup_never_removes_it(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    token = sent_token(engine, user_id, email, now - MINUTE)
    prepared = prepared_verification(engine, token, now)
    holder = Session(engine)
    try:
        apply_email_verification(holder, prepared, now=now)
        assert clean(engine, user_id, now) is False  # skipped, not waited for
        holder.commit()
    finally:
        holder.close()
    assert clean(engine, user_id, now) is False
    assert find(engine, email).status == AccountStatus.ACTIVE


def test_a_stale_candidate_activated_after_discovery_is_rechecked_and_skipped(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    token = sent_token(engine, user_id, email, now - MINUTE)
    with Session(engine) as session:
        assert user_id in expired_pending_identities(session, now=now, limit=1000)  # the hint
    apply_verification(engine, prepared_verification(engine, token, now), now)
    assert clean(engine, user_id, now) is False
    assert find(engine, email).status == AccountStatus.ACTIVE and len(rows(engine, LegalConsent, user_id)) == 2


# --- Registration restart (the actual apply_registration) -----------------------------------------

def test_a_restart_waiting_on_cleanup_finds_no_row_and_creates_a_new_identity(engine, executor):
    """``apply_registration`` waits in ``SELECT ... FOR UPDATE`` on the
    identity cleanup holds; once cleanup commits the delete, PostgreSQL drops
    the row from the waiting SELECT, so the request takes the new-identity
    branch: a fresh identity, deadline and consent -- not a restart."""
    now = utc_now_naive()
    old_id, email = expired(engine, now)
    holder = holding_cleanup(engine, old_id, now)
    try:
        waiting = executor.submit(restart, engine, email)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == RegistrationOutcome.CREATED
    with Session(engine) as session:
        assert session.get(UserAccount, old_id) is None
    assert rows(engine, LegalConsent, old_id) == [] and intents_of(engine, old_id) == []
    user = find(engine, email)
    assert user.id != old_id and user.status == AccountStatus.PENDING_VERIFICATION
    assert user.created_at > now - PENDING_IDENTITY_LIFETIME
    assert len(rows(engine, LegalConsent, user.id)) == 2 and len(intents_of(engine, user.id)) == 1
    assert clean(engine, user.id, now) is False  # a new seven days


def test_a_restart_holding_the_identity_is_skipped_then_removed_without_extending_the_lifetime(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    prepared = prepare_registration(email=email, password=NEW_PASSWORD, full_name="Pending Person",
                                    accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    holder = Session(engine)
    try:
        assert apply_registration(holder, prepared, now=now) == RegistrationOutcome.RESTARTED
        assert clean(engine, user_id, now) is False
        holder.commit()
    finally:
        holder.close()
    assert len(rows(engine, LegalConsent, user_id)) == 4
    assert clean(engine, user_id, now) is True and gone(engine, user_id, email)


# --- Resend -----------------------------------------------------------------------------------

def test_a_resend_waiting_on_cleanup_is_not_eligible(engine, executor):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    holder = holding_cleanup(engine, user_id, now)
    try:
        waiting = executor.submit(resend, engine, email, now)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == ResendOutcome.NOT_ELIGIBLE and gone(engine, user_id, email)


def test_a_resend_holding_the_identity_is_skipped_then_removed_with_its_new_intent(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    holder = Session(engine)
    try:
        assert apply_verification_resend(holder, email, now=now) == ResendOutcome.QUEUED
        assert clean(engine, user_id, now) is False
        holder.commit()
    finally:
        holder.close()
    assert len(intents_of(engine, user_id)) == 2
    assert clean(engine, user_id, now) is True and gone(engine, user_id, email)


# --- Worker T1, T2 and the provider call ------------------------------------------------------------

def test_t1_waiting_on_cleanup_finds_nothing_and_sends_nothing(engine, executor):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    with_fresh_intent(engine, email, now - MINUTE)
    intent_id = unsent(engine, user_id).id
    provider = RecordingProvider()
    holder = holding_cleanup(engine, user_id, now)
    try:
        waiting = executor.submit(process_intent, engine, provider, intent_id, user_id, now=now)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == ProcessResult.SKIPPED and provider.sent == []
    assert gone(engine, user_id, email)


def test_a_t1_holding_the_identity_is_skipped_then_its_attempt_is_removed_with_it(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    with_fresh_intent(engine, email, now - MINUTE)
    intent_id = unsent(engine, user_id).id
    holder = Session(engine)
    try:
        attempt = prepare_attempt(holder, intent_id, user_id, now=now)
        assert attempt is not None
        assert clean(engine, user_id, now) is False
        holder.commit()
    finally:
        holder.close()
    assert len(tokens_of(engine, intent_id)) == 1
    assert clean(engine, user_id, now) is True and gone(engine, user_id, email)
    assert tokens_of(engine, intent_id) == []
    assert report(engine, attempt, ACCEPTED, now + MINUTE) == AttemptRecord.NO_CHANGE  # T2 resurrects nothing


@pytest.mark.parametrize("result", [ACCEPTED, RETRYABLE])
def test_cleanup_waits_for_a_t2_holding_the_intent_then_removes_everything(engine, executor, result):
    """T2 locks only the intent row; cleanup takes the identity (not locked by
    T2) and then waits in the cascade for the intent row. No deadlock: T2
    never asks for the identity."""
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    with_fresh_intent(engine, email, now - MINUTE)
    attempt = claim(engine, unsent(engine, user_id), now - MINUTE)
    holder = Session(engine)
    try:
        worker.record_outcome(holder, attempt.intent_id, attempt.fence, result, now=now)
        waiting = executor.submit(clean, engine, user_id, now)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) is True and gone(engine, user_id, email)


def test_t2_waiting_on_cleanup_records_nothing(engine, executor):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    with_fresh_intent(engine, email, now - MINUTE)
    attempt = claim(engine, unsent(engine, user_id), now - MINUTE)
    holder = holding_cleanup(engine, user_id, now)
    try:
        waiting = executor.submit(report, engine, attempt, ACCEPTED, now)
        wait_until_something_blocks(engine)  # on the intent row the cascade deleted
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == AttemptRecord.NO_CHANGE and gone(engine, user_id, email)


def test_cleanup_during_a_provider_call_leaves_t2_nothing_and_the_token_verifies_nothing(engine):
    now = utc_now_naive()
    user_id, email = expired(engine, now)
    with_fresh_intent(engine, email, now - MINUTE)
    intent_id = unsent(engine, user_id).id
    removed = []
    provider = RecordingProvider(on_send=lambda _message: removed.append(clean(engine, user_id, now)))
    assert process_intent(engine, provider, intent_id, user_id, now=now) == ProcessResult.NO_CHANGE
    assert removed == [True] and len(provider.sent) == 1  # no lock was held across the provider call
    assert gone(engine, user_id, email) and tokens_of(engine, intent_id) == []
    with pytest.raises(EmailVerificationFailed):
        prepared_verification(engine, provider.tokens[0], now)
