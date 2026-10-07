"""The security-email worker against real PostgreSQL (opt-in, like the other
test_postgres_*.py modules): the T1 / provider / T2 boundaries, crash
recovery, the attempt fence and its SENT exception, cancellation during an
in-flight provider call, deadline semantics, same-issuance tokens under D-53,
and concurrent workers (architecture D-36, D-51, D-52, D-53; delivery
protocol P-1 to P-15).

Ordering is made deterministic as in test_postgres_auth_cutover.py: one
transaction holds its locks open, the other runs in a thread, and the test
waits until PostgreSQL reports the thread's backend waiting on a lock before
the first commits. A provider call "in flight" is the fake provider's
``on_send`` hook, which runs between the worker's T1 and T2.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os
import threading
import time
from collections import Counter
from datetime import timedelta

import pytest
from sqlalchemy import delete, text
from sqlmodel import Session

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.models import AccountStatus, LegalConsent, UserAccount
from app.services import security_email_worker as worker
from app.services.auth_sessions import lock_identity
from app.services.identity import EmailVerificationFailed, apply_registration, prepare_registration
from app.services.security_email_worker import (
    AttemptRecord,
    ProcessResult,
    prepare_attempt,
    process_due_intents,
    process_intent,
    record_outcome,
)
from tests.security_email_helpers import (
    ACCEPTED,
    CONFIGURATION,
    NEW_PASSWORD,
    PASSWORD,
    PERMANENT,
    PRIVACY,
    RETRYABLE,
    TERMS,
    UNKNOWN,
    RaisingProvider,
    RecordingProvider,
    digest,
    failing_first_commit,
    identity,
    intent,
    intents_of,
    pending_intent,
    register,
    sessions_of,
    token_in,
    tokens_of,
    verify,
)
from tests.test_postgres_auth_cutover import (  # noqa: F401 -- fixtures
    WAIT,
    blocked_backends,
    engine,
    executor,
    wait_until_something_blocks,
)


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL,
                                reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL security-email worker tests.")

LEASE = timedelta(seconds=get_settings().SECURITY_EMAIL_LEASE_SECONDS)
BASE = timedelta(seconds=get_settings().SECURITY_EMAIL_RETRY_BASE_SECONDS)


@pytest.fixture(autouse=True)
def deterministic(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_COOLDOWN_SECONDS", 0)  # restarts may follow each other
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1000)
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: high)  # no jitter


def claim(engine, intent_row, now):
    """T1 committed by a worker that then stops: the attempt it would report later."""
    with Session(engine) as session:
        attempt = prepare_attempt(session, intent_row.id, intent_row.user_id, now=now)
        session.commit()
    assert attempt is not None
    return attempt


def report(engine, attempt, result, now=None) -> AttemptRecord:
    """That worker's T2, whenever it gets there."""
    with Session(engine) as session:
        record = record_outcome(session, attempt.intent_id, attempt.fence, result, now=now)
        session.commit()
        return record


def restart(engine, email, password=NEW_PASSWORD):
    prepared = prepare_registration(email=email, password=password, full_name="Pending Person",
                                    accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    with Session(engine) as session:
        apply_registration(session, prepared)
        session.commit()


def wait_until_blocked(engine, count):
    deadline = time.monotonic() + WAIT
    while time.monotonic() < deadline:
        if len(blocked_backends(engine)) >= count:
            return
        time.sleep(0.005)
    raise AssertionError(f"fewer than {count} backends ever waited on a lock")


# --- Basic lifecycle and the T1 / provider boundary ----------------------------------------

def test_a_pending_intent_is_claimed_tokenised_at_send_time_and_sent(engine):
    user_id, email = register(engine)
    queued = pending_intent(engine, user_id)
    assert tokens_of(engine, queued.id) == []
    provider = RecordingProvider()

    assert process_intent(engine, provider, queued.id, user_id) == ProcessResult.SENT

    [message] = provider.sent
    assert message.recipient == email
    [row] = tokens_of(engine, queued.id)
    assert row.token_hash == digest(token_in(message)) and row.expires_at - row.created_at == timedelta(minutes=30)
    sent = intent(engine, queued.id)
    assert (sent.state, sent.attempt_count, sent.next_attempt_at) == ("SENT", 1, None)
    assert identity(engine, email).status == AccountStatus.PENDING_VERIFICATION and sessions_of(engine, user_id) == []


def test_the_digest_is_committed_and_nothing_is_locked_while_the_provider_runs(engine):
    """P-4, P-7, P-14: when the plaintext leaves, its digest is already
    visible to other transactions, and neither the identity nor the intent
    is locked -- the worker has no transaction open at all."""
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    observed, errors = {}, []

    def probe(message):
        try:
            with engine.connect() as connection:
                observed["digest_rows"] = connection.execute(text(
                    "SELECT count(*) FROM email_verification_token WHERE token_hash = :h"),
                    {"h": digest(token_in(message))}).scalar()
                connection.execute(text("SELECT id FROM useraccount WHERE id = :id FOR UPDATE NOWAIT"), {"id": user_id})
                connection.execute(text("SELECT id FROM security_email_intent WHERE id = :id FOR UPDATE NOWAIT"),
                                   {"id": queued.id})
                observed["open_transactions"] = connection.execute(text(
                    "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                    "AND state LIKE 'idle in transaction%' AND pid <> pg_backend_pid()")).scalar()
                connection.rollback()
        except Exception as exc:  # recorded: the worker would swallow it
            errors.append(exc)

    assert process_intent(engine, RecordingProvider(on_send=probe), queued.id, user_id) == ProcessResult.SENT
    assert errors == []
    assert observed == {"digest_rows": 1, "open_transactions": 0}


# --- Crash boundaries ----------------------------------------------------------------------

@pytest.mark.parametrize("after_commit", [False, True], ids=["crash-before-commit", "acknowledgement-lost"])
def test_a_token_whose_t1_commit_is_not_confirmed_is_never_sent(engine, monkeypatch, after_commit):
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    t0 = utc_now_naive()
    provider = RecordingProvider()
    with monkeypatch.context() as patch:
        patch.setattr(worker, "Session", failing_first_commit(after_commit))
        assert process_intent(engine, provider, queued.id, user_id, now=t0) == ProcessResult.DISCARDED
    assert provider.sent == []
    after = intent(engine, queued.id)
    assert after.attempt_count == (1 if after_commit else 0)
    assert len(tokens_of(engine, queued.id)) == (1 if after_commit else 0)
    retry_at = t0 + LEASE if after_commit else t0
    if after_commit:
        assert process_due_intents(engine, provider, now=t0) == []  # the unconfirmed claim's lease holds
    assert process_intent(engine, provider, queued.id, user_id, now=retry_at) == ProcessResult.SENT
    [sent] = provider.tokens
    assert tokens_of(engine, queued.id)[-1].token_hash == digest(sent)  # only a confirmed token ever left


def test_a_provider_failure_after_t1_is_retried_with_a_fresh_token_of_the_same_issuance(engine):
    user_id, email = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider(RETRYABLE)
    t0 = utc_now_naive()
    assert process_intent(engine, provider, queued.id, user_id, now=t0) == ProcessResult.RETRY_SCHEDULED
    assert intent(engine, queued.id).next_attempt_at == t0 + BASE
    assert process_intent(engine, provider, queued.id, user_id, now=t0 + BASE) == ProcessResult.SENT

    first, second = provider.tokens
    rows = tokens_of(engine, queued.id)
    assert [row.token_hash for row in rows] == [digest(first), digest(second)]
    assert {row.intent_id for row in rows} == {queued.id} and intent(engine, queued.id).attempt_count == 2
    # D-52.3: B never superseded A; D-53: either needs the current candidate credential.
    with pytest.raises(EmailVerificationFailed):
        verify(engine, first, "a-wrong-candidate-phrase")
    assert verify(engine, first).status == AccountStatus.ACTIVE
    with pytest.raises(EmailVerificationFailed):
        verify(engine, second)  # activation closed the rest of the issuance
    assert sessions_of(engine, user_id) == []


def test_an_acceptance_lost_before_t2_is_delivered_again_and_both_emails_work(engine):
    """Provider accepted, worker died before T2: the lease expires, a second
    attempt sends again (at-least-once, D-51). Both tokens are one issuance;
    whichever email the user opens works."""
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    t0 = utc_now_naive()
    lost = claim(engine, queued, t0)  # ... provider accepted lost.token, then the worker died
    provider = RecordingProvider()
    assert process_due_intents(engine, provider, now=t0 + LEASE - timedelta(seconds=1)) == []
    assert process_due_intents(engine, provider, now=t0 + LEASE) == [ProcessResult.SENT]
    assert intent(engine, queued.id).attempt_count == 2 and len(tokens_of(engine, queued.id)) == 2
    assert report(engine, lost, ACCEPTED) == AttemptRecord.NO_CHANGE  # a zombie's late T2 changes nothing
    assert verify(engine, lost.token).status == AccountStatus.ACTIVE


def test_an_ambiguous_outcome_keeps_its_token_valid_while_retrying(engine):
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider(UNKNOWN, ACCEPTED)
    t0 = utc_now_naive()
    process_intent(engine, provider, queued.id, user_id, now=t0)
    process_intent(engine, provider, queued.id, user_id, now=t0 + BASE)
    assert intent(engine, queued.id).state == "SENT" and len(provider.sent) == 2
    assert verify(engine, provider.tokens[0]).status == AccountStatus.ACTIVE  # the possibly-delivered one


# --- The attempt fence and the SENT exception (P-6, P-6a, P-9) -------------------------------

def two_claims(engine):
    """Worker A claimed attempt 1; its lease expired; worker B claimed attempt 2."""
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    t0 = utc_now_naive()
    a = claim(engine, queued, t0)
    b = claim(engine, queued, t0 + LEASE)
    assert (a.fence, b.fence) == (1, 2) and a.token != b.token
    return queued, a, b, t0 + LEASE


def test_a_stale_attempt_cannot_touch_the_later_attempts_schedule_or_fail_it(engine):
    queued, a, b, t1 = two_claims(engine)
    lease_of_b = intent(engine, queued.id).next_attempt_at
    for result in (RETRYABLE, UNKNOWN, PERMANENT, CONFIGURATION):
        assert report(engine, a, result, now=t1) == AttemptRecord.NO_CHANGE
    held = intent(engine, queued.id)
    assert (held.state, held.attempt_count, held.next_attempt_at) == ("PENDING", 2, lease_of_b)
    assert report(engine, b, RETRYABLE, now=t1) == AttemptRecord.RETRY_SCHEDULED
    scheduled = intent(engine, queued.id).next_attempt_at
    assert scheduled == t1 + 2 * BASE  # B's backoff after its second attempt
    assert report(engine, a, RETRYABLE, now=t1) == AttemptRecord.NO_CHANGE
    assert intent(engine, queued.id).next_attempt_at == scheduled and intent(engine, queued.id).attempt_count == 2


def test_a_stale_attempt_records_sent_while_the_intent_is_pending(engine):
    queued, a, b, t1 = two_claims(engine)
    assert report(engine, a, ACCEPTED, now=t1) == AttemptRecord.SENT  # a fact about the issuance
    sent = intent(engine, queued.id)
    assert (sent.state, sent.attempt_count, sent.next_attempt_at) == ("SENT", 2, None)
    for result in (ACCEPTED, RETRYABLE, PERMANENT):
        assert report(engine, b, result, now=t1) == AttemptRecord.NO_CHANGE
    assert intent(engine, queued.id).state == "SENT"


def test_a_stale_acceptance_cannot_change_a_failed_intent(engine):
    queued, a, b, t1 = two_claims(engine)
    assert report(engine, b, PERMANENT, now=t1) == AttemptRecord.FAILED
    assert report(engine, a, ACCEPTED, now=t1) == AttemptRecord.NO_CHANGE  # first terminal write wins
    failed = intent(engine, queued.id)
    assert (failed.state, failed.failure_class) == ("FAILED", "PERMANENT")


def test_no_attempt_can_change_a_cancelled_intent(engine):
    user_id, email = register(engine)
    queued = pending_intent(engine, user_id)
    a = claim(engine, queued, utc_now_naive())
    restart(engine, email)
    for result in (ACCEPTED, RETRYABLE, PERMANENT):
        assert report(engine, a, result) == AttemptRecord.NO_CHANGE
    assert intent(engine, queued.id).state == "CANCELLED"


@pytest.mark.parametrize("stale_result,expected", [(RETRYABLE, ProcessResult.NO_CHANGE),
                                                   (PERMANENT, ProcessResult.NO_CHANGE),
                                                   (ACCEPTED, ProcessResult.SENT)])
def test_a_slow_worker_returning_after_a_takeover(engine, executor, stale_result, expected):
    """End to end: A's provider call outlives its lease; B takes over and
    schedules a retry; then A returns. Only an acceptance from A counts."""
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    t0 = utc_now_naive()
    entered, release = threading.Event(), threading.Event()
    slow = RecordingProvider(stale_result, on_send=lambda message: (entered.set(), release.wait(WAIT)))
    a = executor.submit(process_intent, engine, slow, queued.id, user_id, now=t0)
    assert entered.wait(WAIT)

    assert process_intent(engine, RecordingProvider(RETRYABLE), queued.id, user_id,
                          now=t0 + LEASE) == ProcessResult.RETRY_SCHEDULED
    b_schedule = intent(engine, queued.id).next_attempt_at
    release.set()
    assert a.result(WAIT) == expected
    after = intent(engine, queued.id)
    assert after.attempt_count == 2
    if expected == ProcessResult.SENT:
        assert (after.state, after.next_attempt_at) == ("SENT", None)
    else:
        assert (after.state, after.next_attempt_at) == ("PENDING", b_schedule)


# --- Cancellation while the provider call is in flight (P-10) ----------------------------------

def test_a_restart_during_the_provider_call_wins_and_starts_a_new_issuance(engine):
    user_id, email = register(engine)
    old = pending_intent(engine, user_id)
    provider = RecordingProvider(on_send=lambda message: restart(engine, email))  # then the provider accepts

    assert process_intent(engine, provider, old.id, user_id) == ProcessResult.NO_CHANGE
    assert intent(engine, old.id).state == "CANCELLED"  # never SENT
    assert tokens_of(engine, old.id) == []              # the emailed token was deleted by the restart
    with pytest.raises(EmailVerificationFailed):
        verify(engine, provider.tokens[0], PASSWORD)

    new = pending_intent(engine, user_id)
    assert new.id != old.id and new.attempt_count == 0  # a new intent: a new issuance
    assert process_intent(engine, provider, new.id, user_id) == ProcessResult.NO_CHANGE  # restarts again in flight
    provider.on_send = None
    newest = pending_intent(engine, user_id)
    assert process_intent(engine, provider, newest.id, user_id) == ProcessResult.SENT
    assert verify(engine, provider.tokens[-1], NEW_PASSWORD).status == AccountStatus.ACTIVE


def test_a_verification_during_the_provider_call_cancels_and_is_never_resurrected(engine):
    """The user opens the email before the worker records the outcome."""
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    activated = []
    provider = RecordingProvider(on_send=lambda message: activated.append(verify(engine, token_in(message))))
    assert process_intent(engine, provider, queued.id, user_id) == ProcessResult.NO_CHANGE
    assert activated[0].status == AccountStatus.ACTIVE
    assert intent(engine, queued.id).state == "CANCELLED" and sessions_of(engine, user_id) == []


def test_t2_waiting_on_a_cancelling_restart_records_nothing(engine, executor):
    user_id, email = register(engine)
    queued = pending_intent(engine, user_id)
    a = claim(engine, queued, utc_now_naive())
    holder = Session(engine)
    try:
        apply_registration(holder, prepare_registration(
            email=email, password=NEW_PASSWORD, full_name="Pending Person",
            accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY))
        future = executor.submit(report, engine, a, ACCEPTED)
        wait_until_something_blocks(engine)  # T2 waits on the intent row the restart cancelled
        holder.commit()
    finally:
        holder.close()
    assert future.result(WAIT) == AttemptRecord.NO_CHANGE
    assert intent(engine, queued.id).state == "CANCELLED"


def test_t1_waiting_on_a_restart_sends_nothing_for_the_superseded_intent(engine, executor):
    user_id, email = register(engine)
    old = pending_intent(engine, user_id)
    provider = RecordingProvider()
    holder = Session(engine)
    try:
        apply_registration(holder, prepare_registration(
            email=email, password=NEW_PASSWORD, full_name="Pending Person",
            accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY))
        future = executor.submit(process_intent, engine, provider, old.id, user_id)
        wait_until_something_blocks(engine)  # T1 waits on the identity lock
        holder.commit()
    finally:
        holder.close()
    assert future.result(WAIT) == ProcessResult.SKIPPED and provider.sent == []
    assert intent(engine, old.id).state == "CANCELLED" and tokens_of(engine, old.id) == []
    assert pending_intent(engine, user_id).attempt_count == 0


def test_a_deleted_identity_is_never_emailed(engine):
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    with Session(engine) as session:
        session.exec(delete(LegalConsent).where(LegalConsent.user_id == user_id))  # consent does not cascade
        session.exec(delete(UserAccount).where(UserAccount.id == user_id))  # intents and tokens cascade
        session.commit()
    provider = RecordingProvider()
    assert process_intent(engine, provider, queued.id, user_id) == ProcessResult.SKIPPED
    assert provider.sent == [] and intent(engine, queued.id) is None


# --- Deadline and provider classification -----------------------------------------------------

def test_deadline_semantics(engine):
    never_tried, _ = register(engine)
    tried, _ = register(engine)
    a, b = pending_intent(engine, never_tried), pending_intent(engine, tried)
    provider = RecordingProvider(UNKNOWN)
    process_intent(engine, provider, b.id, tried, now=b.created_at)
    assert process_intent(engine, provider, a.id, never_tried, now=a.send_deadline) == ProcessResult.SKIPPED
    assert process_intent(engine, provider, b.id, tried, now=b.send_deadline) == ProcessResult.SKIPPED
    assert (intent(engine, a.id).state, intent(engine, a.id).attempt_count) == ("CANCELLED", 0)
    failed = intent(engine, b.id)
    assert (failed.state, failed.failure_class, failed.attempt_count) == ("FAILED", "RETRIES_EXHAUSTED", 1)
    assert len(provider.sent) == 1


def test_no_retry_is_scheduled_past_the_deadline(engine):
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    late = queued.send_deadline - BASE
    assert process_intent(engine, RecordingProvider(RETRYABLE), queued.id, user_id, now=late) == ProcessResult.FAILED
    failed = intent(engine, queued.id)
    assert (failed.state, failed.failure_class, failed.next_attempt_at) == ("FAILED", "RETRIES_EXHAUSTED", None)


@pytest.mark.parametrize("provider,expected,state,failure_class", [
    (RecordingProvider(RETRYABLE), ProcessResult.RETRY_SCHEDULED, "PENDING", None),
    (RecordingProvider(PERMANENT), ProcessResult.FAILED, "FAILED", "PERMANENT"),
    (RecordingProvider(CONFIGURATION), ProcessResult.FAILED, "FAILED", "PERMANENT"),  # D-51
    (RaisingProvider(), ProcessResult.RETRY_SCHEDULED, "PENDING", None),
], ids=["transient", "permanent", "invalid-configuration", "provider-exception"])
def test_provider_classification(engine, provider, expected, state, failure_class):
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    assert process_intent(engine, provider, queued.id, user_id) == expected
    after = intent(engine, queued.id)
    assert (after.state, after.failure_class, after.attempt_count) == (state, failure_class, 1)


# --- Concurrent workers --------------------------------------------------------------------------

def test_two_workers_waiting_on_one_intent_claim_it_once(engine, executor):
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider()
    holder = Session(engine)
    try:
        lock_identity(holder, user_id)
        futures = [executor.submit(process_intent, engine, provider, queued.id, user_id) for _ in range(2)]
        wait_until_blocked(engine, 2)
        holder.rollback()
    finally:
        holder.close()
    assert sorted(future.result(WAIT) for future in futures) == [ProcessResult.SENT, ProcessResult.SKIPPED]
    assert len(provider.sent) == 1 and intent(engine, queued.id).attempt_count == 1
    assert len(tokens_of(engine, queued.id)) == 1


@pytest.mark.parametrize("round_", range(5))
def test_many_workers_send_every_due_intent_exactly_once(engine, round_):
    identities = [register(engine) for _ in range(10)]
    provider = RecordingProvider(on_send=lambda message: time.sleep(0.01))
    barrier = threading.Barrier(6)
    results, errors = [], []

    def work():
        try:
            barrier.wait(WAIT)
            results.extend(process_due_intents(engine, provider, limit=100))
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=work) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(WAIT * 2)
    assert errors == [] and ProcessResult.DISCARDED not in results
    mine = {email for _, email in identities}
    sends = Counter(message.recipient for message in provider.sent)
    assert {email: sends[email] for email in mine} == {email: 1 for email in mine}
    for user_id, _ in identities:
        [only] = intents_of(engine, user_id)
        assert (only.state, only.attempt_count) == ("SENT", 1)
        assert len(tokens_of(engine, only.id)) == 1
