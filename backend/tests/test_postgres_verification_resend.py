"""Verification-email resend and D-48 overlap against real PostgreSQL
(opt-in, like the other test_postgres_*.py modules): resend serialises on
the identity row with resend, the worker's T1, T2 (which locks only the
intent row), verification and registration restart, and the D-48 cap
commits atomically with an issuance's first token (architecture D-36, D-48
to D-53; delivery protocol P-2, P-6, P-9, P-10, P-12, P-14; I-OVL).

Ordering is made deterministic as in test_postgres_auth_cutover.py: one
transaction holds its locks open, the other runs in a thread, and the test
waits until PostgreSQL reports the thread's backend waiting on a lock before
the first commits. Times are passed explicitly wherever expiry matters.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os
import threading
import uuid
from datetime import timedelta

import pytest
from sqlmodel import Session

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.models import AccountStatus
from app.services import security_email_worker as worker
from app.services.auth_sessions import lock_identity
from app.services.identity import (
    EmailVerificationFailed,
    RegistrationOutcome,
    ResendOutcome,
    apply_email_verification,
    apply_registration,
    apply_verification_resend,
    prepare_email_verification,
    prepare_registration,
)
from app.services.security_email_worker import AttemptRecord, ProcessResult, prepare_attempt, process_intent
from tests.security_email_helpers import (
    ACCEPTED,
    NEW_PASSWORD,
    PASSWORD,
    PERMANENT,
    PRIVACY,
    RETRYABLE,
    TERMS,
    RecordingProvider,
    identity,
    intent,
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
from tests.test_postgres_security_email_worker import claim, report, wait_until_blocked


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL,
                                reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL resend tests.")

MINUTE = timedelta(minutes=1)
settings = get_settings()
LIFETIME = timedelta(seconds=settings.EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS)
DEADLINE = timedelta(seconds=settings.SECURITY_EMAIL_SEND_DEADLINE_SECONDS)
LEASE = timedelta(seconds=settings.SECURITY_EMAIL_LEASE_SECONDS)


@pytest.fixture(autouse=True)
def deterministic(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_COOLDOWN_SECONDS", 0)  # resends may follow each other
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1000)
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: high)  # no jitter


# --- Helpers ---------------------------------------------------------------------------

def register(engine, now, password=PASSWORD, email=None):
    email = email or f"{uuid.uuid4().hex}@example.com"
    prepared = prepare_registration(email=email, password=password, full_name="Pending Person",
                                    accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    with Session(engine) as session:
        outcome = apply_registration(session, prepared, now=now)
        session.commit()
    return identity(engine, email).id, email, outcome


def resend(engine, email, now=None) -> ResendOutcome:
    with Session(engine) as session:
        outcome = apply_verification_resend(session, email, now=now)
        session.commit()
        return outcome


def states(engine, user_id) -> list[str]:
    return [row.state for row in intents_of(engine, user_id)]


def unsent(engine, user_id):
    rows = [row for row in intents_of(engine, user_id) if row.state == "PENDING"]
    assert len(rows) <= 1  # uq_security_email_intent_unsent, observed
    return rows[0] if rows else None


def mark(engine, intent_id, **fields):
    from app.models import SecurityEmailIntent
    with Session(engine) as session:
        row = session.get(SecurityEmailIntent, intent_id)
        for name, value in fields.items():
            setattr(row, name, value)
        session.add(row)
        session.commit()


def sent_issuance(engine, now) -> tuple:
    """Registration at ``now``, its email sent at once: issuance A and its token."""
    user_id, email, _ = register(engine, now)
    a = unsent(engine, user_id)
    provider = RecordingProvider()
    assert process_intent(engine, provider, a.id, user_id, now=now) == ProcessResult.SENT
    [token] = provider.tokens
    return user_id, email, a, token


def prepared_verification(engine, token, now, password=PASSWORD):
    with Session(engine) as session:
        return prepare_email_verification(session, token, password, now=now)


def apply_verification(engine, prepared, now):
    with Session(engine) as session:
        apply_email_verification(session, prepared, now=now)
        session.commit()


def no_active_identity_with_unsent_work(engine, user_id, email):
    if identity(engine, email).status == AccountStatus.ACTIVE:
        assert unsent(engine, user_id) is None


# --- 1. Two concurrent resends ------------------------------------------------------------

def test_a_resend_waiting_on_another_merges_into_the_intent_it_committed(engine, executor):
    now = utc_now_naive()
    user_id, email, a, _ = sent_issuance(engine, now - 2 * MINUTE)
    holder = Session(engine)
    try:
        assert apply_verification_resend(holder, email) == ResendOutcome.QUEUED
        second = executor.submit(resend, engine, email)
        wait_until_something_blocks(engine)  # waiting for the identity lock, not already decided
        holder.commit()
    finally:
        holder.close()
    assert second.result(WAIT) == ResendOutcome.MERGED
    assert states(engine, user_id) == ["SENT", "PENDING"]


def test_many_simultaneous_resends_commit_exactly_one_new_issuance(engine, executor, monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 2)  # room for exactly one more unit
    now = utc_now_naive()
    user_id, email, a, _ = sent_issuance(engine, now - 2 * MINUTE)
    barrier = threading.Barrier(8)

    def one():
        barrier.wait(WAIT)
        return resend(engine, email)

    outcomes = [future.result(WAIT) for future in [executor.submit(one) for _ in range(8)]]
    assert sorted(outcome.value for outcome in outcomes) == ["merged"] * 7 + ["queued"]
    assert states(engine, user_id) == ["SENT", "PENDING"]  # one budget unit, one unsent intent


# --- 2. Resend vs the worker's T1 -------------------------------------------------------------

def test_a_resend_waiting_on_t1_merges_into_the_claimed_attempt(engine, executor):
    now = utc_now_naive()
    user_id, email, _ = register(engine, now)
    a = unsent(engine, user_id)
    holder = Session(engine)
    try:
        attempt = prepare_attempt(holder, a.id, user_id, now=now)  # T1: identity, intent, token
        assert attempt is not None
        waiting = executor.submit(resend, engine, email, now + MINUTE)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == ResendOutcome.MERGED  # a live lease is never touched
    claimed = intent(engine, a.id)
    assert (claimed.state, claimed.attempt_count, claimed.next_attempt_at) == ("PENDING", 1, now + LEASE)
    assert states(engine, user_id) == ["PENDING"] and len(tokens_of(engine, a.id)) == 1


def test_t1_waiting_on_a_merging_resend_claims_normally(engine, executor):
    now = utc_now_naive()
    user_id, email, _ = register(engine, now)
    a = unsent(engine, user_id)
    provider = RecordingProvider()
    holder = Session(engine)
    try:
        assert apply_verification_resend(holder, email, now=now) == ResendOutcome.MERGED
        waiting = executor.submit(process_intent, engine, provider, a.id, user_id, now=now)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == ProcessResult.SENT and len(provider.sent) == 1
    assert states(engine, user_id) == ["SENT"]


# --- 3. Resend vs T2 (which locks only the intent row) ----------------------------------------

@pytest.mark.parametrize("result, expected_states, expected", [
    (ACCEPTED, ["SENT", "PENDING"], ResendOutcome.QUEUED),
    (PERMANENT, ["FAILED", "PENDING"], ResendOutcome.QUEUED),
    (RETRYABLE, ["PENDING"], ResendOutcome.MERGED),
])
def test_a_resend_waiting_on_t2_is_decided_by_what_t2_committed(engine, executor, result, expected_states,
                                                                  expected):
    """The resend holds the identity lock and waits on the intent row T2
    holds; PostgreSQL then re-evaluates ``state = 'PENDING'`` against T2's
    committed row: finished → a new issuance, retry scheduled → merge."""
    now = utc_now_naive()
    user_id, email, _ = register(engine, now)
    a = unsent(engine, user_id)
    attempt = claim(engine, a, now)
    holder = Session(engine)
    try:
        worker.record_outcome(holder, attempt.intent_id, attempt.fence, result, now=now + MINUTE)
        waiting = executor.submit(resend, engine, email, now + MINUTE)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == expected
    assert states(engine, user_id) == expected_states


def test_t2_waiting_on_a_merging_resend_still_records_its_outcome(engine, executor):
    now = utc_now_naive()
    user_id, email, _ = register(engine, now)
    a = unsent(engine, user_id)
    attempt = claim(engine, a, now)
    holder = Session(engine)
    try:
        assert apply_verification_resend(holder, email, now=now + MINUTE) == ResendOutcome.MERGED
        waiting = executor.submit(report, engine, attempt, ACCEPTED, now + MINUTE)
        wait_until_something_blocks(engine)  # T2 waits on the intent row the resend locked
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == AttemptRecord.SENT
    assert states(engine, user_id) == ["SENT"]


# --- 4. Resend vs verification ------------------------------------------------------------------

def test_a_resend_waiting_on_an_activation_changes_nothing(engine, executor):
    now = utc_now_naive()
    user_id, email, a, token = sent_issuance(engine, now)
    prepared = prepared_verification(engine, token, now + MINUTE)
    holder = Session(engine)
    try:
        apply_email_verification(holder, prepared, now=now + MINUTE)
        waiting = executor.submit(resend, engine, email, now + 2 * MINUTE)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == ResendOutcome.NOT_ELIGIBLE
    assert states(engine, user_id) == ["SENT"]
    no_active_identity_with_unsent_work(engine, user_id, email)


def test_an_activation_waiting_on_a_resend_cancels_the_new_issuance(engine, executor):
    now = utc_now_naive()
    user_id, email, a, token = sent_issuance(engine, now)
    prepared = prepared_verification(engine, token, now + MINUTE)
    holder = Session(engine)
    try:
        assert apply_verification_resend(holder, email, now=now + MINUTE) == ResendOutcome.QUEUED
        waiting = executor.submit(apply_verification, engine, prepared, now + MINUTE)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    waiting.result(WAIT)
    assert identity(engine, email).status == AccountStatus.ACTIVE and sessions_of(engine, user_id) == []
    assert states(engine, user_id) == ["SENT", "CANCELLED"]
    no_active_identity_with_unsent_work(engine, user_id, email)


# --- 5. Resend vs registration restart (D-53 stays authoritative) ---------------------------------

def test_a_restart_waiting_on_a_resend_supersedes_every_earlier_proof(engine, executor):
    now = utc_now_naive()
    user_id, email, a, token_a = sent_issuance(engine, now)
    holder = Session(engine)
    try:
        assert apply_verification_resend(holder, email, now=now + MINUTE) == ResendOutcome.QUEUED
        prepared = prepare_registration(email=email, password=NEW_PASSWORD, full_name="Pending Person",
                                        accepted_terms_of_service_version=TERMS,
                                        accepted_privacy_policy_version=PRIVACY)
        waiting = executor.submit(lambda: _apply_restart(engine, prepared, now + 2 * MINUTE))
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == RegistrationOutcome.RESTARTED
    assert states(engine, user_id) == ["SENT", "CANCELLED", "PENDING"]  # B cancelled, C queued
    assert tokens_of(engine, a.id) == []
    for password in (PASSWORD, NEW_PASSWORD):
        with pytest.raises(EmailVerificationFailed):
            prepared_verification(engine, token_a, now + 3 * MINUTE, password)


def test_a_resend_waiting_on_a_restart_merges_into_the_restarts_intent(engine, executor):
    now = utc_now_naive()
    user_id, email, a, _ = sent_issuance(engine, now)
    prepared = prepare_registration(email=email, password=NEW_PASSWORD, full_name="Pending Person",
                                    accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    holder = Session(engine)
    try:
        assert apply_registration(holder, prepared, now=now + MINUTE) == RegistrationOutcome.RESTARTED
        waiting = executor.submit(resend, engine, email, now + 2 * MINUTE)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == ResendOutcome.MERGED
    assert states(engine, user_id) == ["SENT", "PENDING"]
    assert identity(engine, email).created_at == now  # the pending deadline never moved


def test_a_restart_waiting_on_a_resend_is_held_back_by_the_shared_cooldown(engine, executor, monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_COOLDOWN_SECONDS", 60)
    now = utc_now_naive()
    user_id, email, a, _ = sent_issuance(engine, now - 5 * MINUTE)
    candidate = identity(engine, email).hashed_password
    holder = Session(engine)
    try:
        assert apply_verification_resend(holder, email, now=now) == ResendOutcome.QUEUED
        prepared = prepare_registration(email=email, password=NEW_PASSWORD, full_name="Someone Else",
                                        accepted_terms_of_service_version=TERMS,
                                        accepted_privacy_policy_version=PRIVACY)
        waiting = executor.submit(lambda: _apply_restart(engine, prepared, now + timedelta(seconds=30)))
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == RegistrationOutcome.REFUSED  # refused restart changes nothing (D-53)
    assert identity(engine, email).hashed_password == candidate
    assert states(engine, user_id) == ["SENT", "PENDING"]


def _apply_restart(engine, prepared, now):
    with Session(engine) as session:
        outcome = apply_registration(session, prepared, now=now)
        session.commit()
        return outcome


# --- 6. B': a dead intent replaced while the worker reaches it ----------------------------------

def _dead_intent(engine, attempts):
    """An intent whose deadline passed while the worker was down."""
    now = utc_now_naive()
    then = now - DEADLINE - 10 * MINUTE
    user_id, email, _ = register(engine, then)
    a = unsent(engine, user_id)
    mark(engine, a.id, attempt_count=attempts, next_attempt_at=then + 5 * MINUTE)
    return user_id, email, a, now


@pytest.mark.parametrize("attempts, finished", [(0, ("CANCELLED", None)), (2, ("FAILED", "RETRIES_EXHAUSTED"))])
def test_t1_waiting_on_a_replacing_resend_sends_nothing_for_the_dead_intent(engine, executor, attempts, finished):
    user_id, email, a, now = _dead_intent(engine, attempts)
    provider = RecordingProvider()
    holder = Session(engine)
    try:
        assert apply_verification_resend(holder, email, now=now) == ResendOutcome.QUEUED
        waiting = executor.submit(process_intent, engine, provider, a.id, user_id, now=now)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == ProcessResult.SKIPPED and provider.sent == []
    old = intent(engine, a.id)
    assert (old.state, old.failure_class, old.attempt_count, old.finished_at) == (*finished, attempts, now)
    assert tokens_of(engine, a.id) == []
    assert states(engine, user_id)[1:] == ["PENDING"] and unsent(engine, user_id).attempt_count == 0


@pytest.mark.parametrize("attempts, finished", [(0, ("CANCELLED", None)), (2, ("FAILED", "RETRIES_EXHAUSTED"))])
def test_a_resend_waiting_on_t1_finishing_the_dead_intent_queues_a_new_one(engine, executor, attempts, finished):
    user_id, email, a, now = _dead_intent(engine, attempts)
    holder = Session(engine)
    try:
        assert prepare_attempt(holder, a.id, user_id, now=now) is None  # T1 finishes it (P-12)
        waiting = executor.submit(resend, engine, email, now + MINUTE)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == ResendOutcome.QUEUED
    old = intent(engine, a.id)
    assert (old.state, old.failure_class, old.finished_at) == (*finished, now)  # one terminal write: T1's
    assert states(engine, user_id) == [finished[0], "PENDING"]


def test_many_resends_on_a_dead_intent_finish_it_once_and_queue_once(engine, executor):
    user_id, email, a, now = _dead_intent(engine, 1)
    barrier = threading.Barrier(6)

    def one():
        barrier.wait(WAIT)
        return resend(engine, email, now)

    outcomes = [future.result(WAIT) for future in [executor.submit(one) for _ in range(6)]]
    assert sorted(outcome.value for outcome in outcomes) == ["merged"] * 5 + ["queued"]
    assert states(engine, user_id) == ["FAILED", "PENDING"]


# --- 7. D-48 materialisation vs verification -------------------------------------------------------

def test_a_verification_waiting_on_the_newer_issuances_first_t1_sees_the_cap(engine, executor):
    """Token A (T) and the password are verified at T+26 while A still
    expires at T+30; B's first token (T+15) caps A to T+25 in the T1 the
    final transition waits for. It re-reads A under the lock and refuses."""
    t = utc_now_naive()
    user_id, email, a, token_a = sent_issuance(engine, t)
    assert resend(engine, email, t + 14 * MINUTE) == ResendOutcome.QUEUED
    b = unsent(engine, user_id)
    prepared = prepared_verification(engine, token_a, t + 26 * MINUTE)  # A not yet capped
    holder = Session(engine)
    try:
        assert prepare_attempt(holder, b.id, user_id, now=t + 15 * MINUTE) is not None  # B materialises
        waiting = executor.submit(apply_verification, engine, prepared, t + 26 * MINUTE)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    with pytest.raises(EmailVerificationFailed):
        waiting.result(WAIT)
    assert identity(engine, email).status == AccountStatus.PENDING_VERIFICATION
    [row_a] = tokens_of(engine, a.id)
    assert (row_a.expires_at, row_a.consumed_at) == (t + 25 * MINUTE, None)


def test_the_newer_issuances_first_t1_waiting_on_an_activation_mints_nothing(engine, executor):
    t = utc_now_naive()
    user_id, email, a, token_a = sent_issuance(engine, t)
    assert resend(engine, email, t + 14 * MINUTE) == ResendOutcome.QUEUED
    b = unsent(engine, user_id)
    prepared = prepared_verification(engine, token_a, t + 20 * MINUTE)
    provider = RecordingProvider()
    holder = Session(engine)
    try:
        apply_email_verification(holder, prepared, now=t + 20 * MINUTE)
        waiting = executor.submit(process_intent, engine, provider, b.id, user_id, now=t + 20 * MINUTE)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert waiting.result(WAIT) == ProcessResult.SKIPPED and provider.sent == []
    assert intent(engine, b.id).state == "CANCELLED" and tokens_of(engine, b.id) == []
    [row_a] = tokens_of(engine, a.id)
    assert (row_a.consumed_at, row_a.expires_at) == (t + 20 * MINUTE, t + LIFETIME)


def test_a_verification_with_the_earlier_token_inside_the_overlap_still_activates(engine, executor):
    t = utc_now_naive()
    user_id, email, a, token_a = sent_issuance(engine, t)
    assert resend(engine, email, t + 14 * MINUTE) == ResendOutcome.QUEUED
    b = unsent(engine, user_id)
    prepared = prepared_verification(engine, token_a, t + 20 * MINUTE)
    holder = Session(engine)
    try:
        assert prepare_attempt(holder, b.id, user_id, now=t + 15 * MINUTE) is not None
        waiting = executor.submit(apply_verification, engine, prepared, t + 20 * MINUTE)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    waiting.result(WAIT)
    assert identity(engine, email).status == AccountStatus.ACTIVE
    assert tokens_of(engine, b.id) == []  # B's token, committed by T1, deleted by the activation
    assert intent(engine, b.id).state == "CANCELLED"  # cancelled while its provider call was in flight
    with Session(engine) as session:  # B's T2 arrives later: no resurrection (P-10)
        assert worker.record_outcome(session, b.id, 1, ACCEPTED, now=t + 21 * MINUTE) == AttemptRecord.NO_CHANGE
        session.commit()
    assert intent(engine, b.id).state == "CANCELLED"


# --- 8. Several workers on the same newer issuance ------------------------------------------------

def test_two_workers_on_the_newer_issuance_mint_one_first_token_and_cap_once(engine, executor, monkeypatch):
    calls = []
    real = worker.cap_earlier_issuances
    monkeypatch.setattr(worker, "cap_earlier_issuances",
                        lambda session, user_id, intent_id, *, now: calls.append(intent_id)
                        or real(session, user_id, intent_id, now=now))
    t = utc_now_naive()
    user_id, email, a, _ = sent_issuance(engine, t)
    assert resend(engine, email, t + 5 * MINUTE) == ResendOutcome.QUEUED
    b = unsent(engine, user_id)
    provider = RecordingProvider()
    holder = Session(engine)
    try:
        lock_identity(holder, user_id)
        futures = [executor.submit(process_intent, engine, provider, b.id, user_id, now=t + 6 * MINUTE)
                   for _ in range(2)]
        wait_until_blocked(engine, 2)
        holder.rollback()
    finally:
        holder.close()
    assert sorted(future.result(WAIT) for future in futures) == [ProcessResult.SENT, ProcessResult.SKIPPED]
    assert len(provider.sent) == 1 and len(tokens_of(engine, b.id)) == 1
    assert calls == [a.id, b.id]  # A's own materialisation, then B's -- once
    assert tokens_of(engine, a.id)[0].expires_at == t + 16 * MINUTE


def test_a_lease_takeover_of_the_newer_issuance_keeps_one_issuance_and_the_first_cap(engine):
    t = utc_now_naive()
    user_id, email, a, _ = sent_issuance(engine, t)
    assert resend(engine, email, t + 5 * MINUTE) == ResendOutcome.QUEUED
    b = unsent(engine, user_id)
    stale = claim(engine, b, t + 6 * MINUTE)                    # worker 1 claims B, then stalls
    taken = claim(engine, intent(engine, b.id), t + 6 * MINUTE + LEASE)  # worker 2 after the lease
    assert (stale.fence, taken.fence) == (1, 2)
    b_tokens = tokens_of(engine, b.id)
    assert len(b_tokens) == 2 and {row.intent_id for row in b_tokens} == {b.id}
    assert [row.expires_at - row.created_at for row in b_tokens] == [LIFETIME, LIFETIME]
    assert tokens_of(engine, a.id)[0].expires_at == t + 16 * MINUTE  # anchored at B's first token
    assert report(engine, stale, ACCEPTED, t + 12 * MINUTE) == AttemptRecord.SENT  # P-6a
    assert report(engine, taken, ACCEPTED, t + 12 * MINUTE) == AttemptRecord.NO_CHANGE
    assert states(engine, user_id) == ["SENT", "SENT"]
