"""The security-email worker on SQLite (architecture D-49, D-51, D-52, D-53;
delivery protocol P-1 to P-15): attempt lifecycle, provider classification,
deadline and limit semantics, the confirmed-commit plaintext boundary, and
secrecy. Lock and race behaviour needs real row locks and is tested on
PostgreSQL in tests/test_postgres_security_email_worker.py."""
import logging
import socket
from datetime import timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, delete, select

from app.core.config import Settings, get_settings
from app.core.time import utc_now_naive
from app.models import AccountStatus, EmailVerificationToken, LegalConsent, SecurityEmailIntent, UserAccount
from app.services import security_email_worker as worker
from app.services.identity import EmailVerificationFailed
from app.services.security_email_delivery import (
    DeliveryOutcome,
    DeliveryResult,
    SecurityEmailMessage,
    build_verification_email,
    verification_link,
)
from app.services.security_email_worker import ProcessResult, process_due_intents, process_intent, retry_delay
from tests.security_email_helpers import (
    ACCEPTED,
    CONFIGURATION,
    PASSWORD,
    PERMANENT,
    RETRYABLE,
    UNKNOWN,
    RaisingProvider,
    RecordingProvider,
    check_send_is_bounded,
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

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
LEASE = timedelta(seconds=get_settings().SECURITY_EMAIL_LEASE_SECONDS)


@pytest.fixture(autouse=True)
def database(monkeypatch):
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    settings = get_settings()
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1000)
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: high)  # no jitter: deterministic backoff


def run(provider, now=None):
    return process_due_intents(engine, provider, now=now)


# --- Basic lifecycle -------------------------------------------------------------------

def test_a_pending_intent_is_sent_once_with_a_token_generated_at_send_time():
    user_id, email = register(engine)
    queued = pending_intent(engine, user_id)
    assert tokens_of(engine, queued.id) == []  # registration generated nothing (D-52.1)
    provider = RecordingProvider()

    assert run(provider) == [ProcessResult.SENT]

    [message] = provider.sent
    assert message.recipient == email == identity(engine, email).email  # resolved from the identity at send time
    token = token_in(message)
    assert message.action_url == verification_link(token)
    assert message.action_url.startswith(f"{get_settings().APP_ORIGIN}/verify-email#token=")  # fragment (D-07)
    [row] = tokens_of(engine, queued.id)
    assert row.token_hash == digest(token) and token not in row.token_hash
    assert row.user_id == user_id and row.consumed_at is None
    assert row.expires_at - row.created_at == timedelta(minutes=30)  # D-49, from generation (D-52.1)
    sent = intent(engine, queued.id)
    assert (sent.state, sent.attempt_count, sent.next_attempt_at, sent.failure_class) == ("SENT", 1, None, None)
    assert sent.finished_at >= sent.created_at
    assert identity(engine, email).status == AccountStatus.PENDING_VERIFICATION
    assert sessions_of(engine, user_id) == []  # delivery creates no session
    assert run(provider) == [] and len(provider.sent) == 1  # nothing left to do


def test_the_sent_token_and_the_current_password_activate_without_a_session():
    user_id, email = register(engine)
    provider = RecordingProvider()
    run(provider)
    with pytest.raises(EmailVerificationFailed):
        verify(engine, provider.tokens[0], "not-the-candidate-password")  # token alone never activates (D-53)
    user = verify(engine, provider.tokens[0])
    assert user.status == AccountStatus.ACTIVE and sessions_of(engine, user_id) == []  # D-18


def test_the_message_never_reveals_its_secrets_in_repr():
    message = build_verification_email("person@example.com", "plaintext-token-value")
    assert isinstance(message, SecurityEmailMessage)
    assert "plaintext-token-value" in message.text_body and "plaintext-token-value" in message.action_url
    assert "plaintext-token-value" not in repr(message) and "person@example.com" not in repr(message)


def test_the_token_lifetime_is_configured_not_hard_coded(monkeypatch):
    monkeypatch.setattr(get_settings(), "EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS", 600)
    user_id, _ = register(engine)
    run(RecordingProvider())
    [row] = tokens_of(engine, pending_or_finished(user_id).id)
    assert row.expires_at - row.created_at == timedelta(minutes=10)


def pending_or_finished(user_id) -> SecurityEmailIntent:
    [only] = intents_of(engine, user_id)
    return only


# --- Retry, classification, same issuance ----------------------------------------------

def test_a_retryable_failure_is_retried_as_the_same_issuance():
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider(RETRYABLE)
    t0 = utc_now_naive()

    assert run(provider, now=t0) == [ProcessResult.RETRY_SCHEDULED]
    waiting = intent(engine, queued.id)
    base = timedelta(seconds=get_settings().SECURITY_EMAIL_RETRY_BASE_SECONDS)
    assert (waiting.state, waiting.attempt_count, waiting.next_attempt_at) == ("PENDING", 1, t0 + base)
    assert run(provider, now=t0 + base - timedelta(seconds=1)) == []  # not due before the backoff

    assert run(provider, now=t0 + base) == [ProcessResult.SENT]
    first, second = provider.tokens
    rows = tokens_of(engine, queued.id)
    assert [row.token_hash for row in rows] == [digest(first), digest(second)]  # one issuance, two tokens
    assert all(row.intent_id == queued.id and row.consumed_at is None for row in rows)
    assert intent(engine, queued.id).attempt_count == 2 == len(rows)  # P-3
    # Token B did not supersede token A (D-52.3): A still activates, and
    # activation then removes B.
    assert verify(engine, first).status == AccountStatus.ACTIVE
    with Session(engine) as session:
        assert session.exec(select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == digest(second))).first() is None


@pytest.mark.parametrize("result", [UNKNOWN, RETRYABLE])
def test_transient_and_ambiguous_outcomes_keep_the_token_and_retry(result):
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider(result)
    assert run(provider) == [ProcessResult.RETRY_SCHEDULED]
    [row] = tokens_of(engine, queued.id)
    assert row.token_hash == digest(provider.tokens[0])  # may already be in a mailbox: still valid
    assert verify(engine, provider.tokens[0]).status == AccountStatus.ACTIVE


@pytest.mark.parametrize("result", [PERMANENT, CONFIGURATION])
def test_permanent_failures_and_invalid_configuration_fail_the_intent(result):
    """D-51: invalid provider configuration is in the Permanent class."""
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider(result)
    assert run(provider) == [ProcessResult.FAILED]
    failed = intent(engine, queued.id)
    assert (failed.state, failed.failure_class, failed.next_attempt_at, failed.attempt_count) == (
        "FAILED", "PERMANENT", None, 1)
    assert run(provider, now=utc_now_naive() + timedelta(days=1)) == [] and len(provider.sent) == 1


def test_a_provider_that_raises_is_treated_as_an_unknown_outcome():
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RaisingProvider()
    assert run(provider) == [ProcessResult.RETRY_SCHEDULED]
    assert provider.calls == 1 and len(tokens_of(engine, queued.id)) == 1


def test_backoff_is_exponential_capped_and_jittered(monkeypatch):
    settings = get_settings()
    assert [retry_delay(n).total_seconds() for n in (1, 2, 3)] == [30, 60, 120]
    assert retry_delay(40).total_seconds() == settings.SECURITY_EMAIL_RETRY_MAX_SECONDS
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: low)
    assert retry_delay(1).total_seconds() == 15


def test_the_provider_timeout_must_fit_well_inside_the_lease():
    with pytest.raises(ValidationError):
        Settings(DATABASE_URL="sqlite://", LOGIN_THROTTLE_SECRET="x", SECURITY_EMAIL_LEASE_SECONDS=60,
                 SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS=31)


# --- Deadline and attempt limit (P-11, P-12) ----------------------------------------------

def test_an_intent_never_attempted_before_its_deadline_is_cancelled_unsent():
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider()
    assert run(provider, now=queued.send_deadline) == [ProcessResult.SKIPPED]
    expired = intent(engine, queued.id)
    assert (expired.state, expired.attempt_count, expired.failure_class) == ("CANCELLED", 0, None)
    assert expired.finished_at >= expired.send_deadline  # distinguishable from a restart/verification cancel
    assert provider.sent == [] and tokens_of(engine, queued.id) == []


def test_an_attempted_intent_that_reaches_its_deadline_fails_as_retries_exhausted():
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider(UNKNOWN)
    run(provider, now=queued.created_at)
    assert run(provider, now=queued.send_deadline) == [ProcessResult.SKIPPED]
    failed = intent(engine, queued.id)
    assert (failed.state, failed.failure_class, failed.attempt_count) == ("FAILED", "RETRIES_EXHAUSTED", 1)
    assert len(provider.sent) == 1


def test_no_retry_is_scheduled_that_could_only_run_after_the_deadline():
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider(RETRYABLE)
    late = queued.send_deadline - timedelta(seconds=get_settings().SECURITY_EMAIL_RETRY_BASE_SECONDS)
    assert run(provider, now=late) == [ProcessResult.FAILED]
    failed = intent(engine, queued.id)
    assert (failed.state, failed.failure_class, failed.next_attempt_at) == ("FAILED", "RETRIES_EXHAUSTED", None)


def test_the_attempt_limit_ends_retrying(monkeypatch):
    monkeypatch.setattr(get_settings(), "SECURITY_EMAIL_MAX_ATTEMPTS", 2)
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider(RETRYABLE, RETRYABLE, RETRYABLE)
    t0 = utc_now_naive()
    assert run(provider, now=t0) == [ProcessResult.RETRY_SCHEDULED]
    assert run(provider, now=t0 + timedelta(minutes=1)) == [ProcessResult.FAILED]
    failed = intent(engine, queued.id)
    assert (failed.state, failed.failure_class, failed.attempt_count) == ("FAILED", "RETRIES_EXHAUSTED", 2)
    assert len(provider.sent) == 2 and len(tokens_of(engine, queued.id)) == 2


def test_an_intent_whose_last_claim_crashed_at_the_limit_fails_when_it_comes_due(monkeypatch):
    monkeypatch.setattr(get_settings(), "SECURITY_EMAIL_MAX_ATTEMPTS", 1)
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    t0 = utc_now_naive()
    with Session(engine) as session:  # T1 committed, then the worker died
        assert worker.prepare_attempt(session, queued.id, user_id, now=t0) is not None
        session.commit()
    provider = RecordingProvider()
    assert run(provider, now=t0 + LEASE) == [ProcessResult.SKIPPED]
    failed = intent(engine, queued.id)
    assert (failed.state, failed.failure_class, failed.attempt_count) == ("FAILED", "RETRIES_EXHAUSTED", 1)
    assert provider.sent == []


# --- Send-time validity (D-52.2, D-20) ------------------------------------------------------

def test_an_identity_without_recorded_consent_is_never_emailed():
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    with Session(engine) as session:
        session.exec(delete(LegalConsent).where(LegalConsent.user_id == user_id))
        session.commit()
    provider = RecordingProvider()
    assert run(provider) == [ProcessResult.SKIPPED]
    assert intent(engine, queued.id).state == "CANCELLED" and provider.sent == []


@pytest.mark.parametrize("status", [AccountStatus.ACTIVE, AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED])
def test_an_identity_that_is_no_longer_pending_is_never_emailed(status):
    user_id, email = register(engine)
    queued = pending_intent(engine, user_id)
    with Session(engine) as session:  # a state change that bypassed the cancelling transaction
        user = session.get(UserAccount, user_id)
        user.status, user.email_verified_at = status, utc_now_naive()
        session.add(user)
        session.commit()
    provider = RecordingProvider()
    assert run(provider) == [ProcessResult.SKIPPED]
    assert intent(engine, queued.id).state == "CANCELLED" and provider.sent == []
    assert tokens_of(engine, queued.id) == []


def test_a_verified_identity_has_no_intent_left_to_send():
    user_id, _ = register(engine)
    provider = RecordingProvider(RETRYABLE)
    run(provider)
    verify(engine, provider.tokens[0])  # verification cancels the unsent intent (D-52.2)
    assert run(provider, now=utc_now_naive() + timedelta(hours=1)) == [] and len(provider.sent) == 1
    assert [i.state for i in intents_of(engine, user_id)] == ["CANCELLED"]


def test_a_deleted_identity_leaves_nothing_to_send():
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    with Session(engine) as session:
        session.exec(delete(SecurityEmailIntent).where(SecurityEmailIntent.user_id == user_id))  # SQLite: no cascade
        session.exec(delete(UserAccount).where(UserAccount.id == user_id))
        session.commit()
    provider = RecordingProvider()
    assert process_intent(engine, provider, queued.id, user_id) == ProcessResult.SKIPPED
    assert provider.sent == []


# --- The confirmed-commit boundary (P-4) ------------------------------------------------------

@pytest.mark.parametrize("after_commit", [False, True], ids=["before-commit", "acknowledgement-lost"])
def test_a_token_whose_commit_is_not_confirmed_is_never_sent(monkeypatch, after_commit):
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    monkeypatch.setattr(worker, "Session", failing_first_commit(after_commit))
    provider = RecordingProvider()
    t0 = utc_now_naive()

    assert process_intent(engine, provider, queued.id, user_id, now=t0) == ProcessResult.DISCARDED
    assert provider.sent == []
    claimed = intent(engine, queued.id)
    if after_commit:  # T1 is durable: its lease must expire before anyone retries
        assert claimed.attempt_count == 1 and len(tokens_of(engine, queued.id)) == 1
        assert claimed.next_attempt_at == t0 + LEASE
        assert run(provider, now=t0) == []
        later = t0 + LEASE
    else:  # rolled back: nothing happened
        assert claimed.attempt_count == 0 and tokens_of(engine, queued.id) == []
        later = t0
    assert run(provider, now=later) == [ProcessResult.SENT]
    [sent] = provider.tokens
    assert tokens_of(engine, queued.id)[-1].token_hash == digest(sent)
    assert intent(engine, queued.id).attempt_count == (2 if after_commit else 1)


# --- Secrecy -----------------------------------------------------------------------------------

def test_tokens_recipients_and_bodies_are_never_logged(caplog):
    caplog.set_level(logging.DEBUG)
    user_id, email = register(engine)
    provider = RecordingProvider(UNKNOWN, PERMANENT)
    run(provider)
    run(provider, now=utc_now_naive() + timedelta(minutes=5))
    run(RaisingProvider(), now=utc_now_naive() + timedelta(hours=2))
    logged = caplog.text
    assert "security_email.attempt" in logged
    for token in provider.tokens:
        assert token not in logged and digest(token) not in logged
    assert email not in logged and "verify-email" not in logged


def test_the_intent_row_still_holds_no_secret_or_recipient():
    user_id, email = register(engine)
    provider = RecordingProvider()
    run(provider)
    [row] = intents_of(engine, user_id)
    values = " ".join(str(value) for value in row.model_dump().values())
    assert email not in values and provider.tokens[0] not in values and digest(provider.tokens[0]) not in values


# --- Provider time bound (P-7): the adapter owns it; the worker passes and watches it --------------

def test_the_worker_hands_the_configured_bound_to_the_provider(monkeypatch):
    monkeypatch.setattr(get_settings(), "SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS", 7)
    register(engine)
    provider = RecordingProvider()
    run(provider)
    assert provider.timeouts == [7]


class _Clock:
    def __init__(self, *readings):
        self.readings = list(readings)

    def monotonic(self):
        return self.readings.pop(0)


@pytest.mark.parametrize("result,expected", [(RETRYABLE, ProcessResult.RETRY_SCHEDULED),
                                             (ACCEPTED, ProcessResult.SENT)])
def test_an_overrunning_provider_is_logged_but_its_result_is_recorded_as_classified(monkeypatch, caplog,
                                                                                    result, expected):
    caplog.set_level(logging.WARNING, logger="app.security_email")
    timeout = get_settings().SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS
    register(engine)
    monkeypatch.setattr(worker, "time", _Clock(0.0, timeout + 5.0))
    assert run(RecordingProvider(result)) == [expected]  # a contract breach, not a delivery outcome
    assert "security_email.provider_overran" in caplog.text


def test_a_provider_within_its_bound_is_not_reported(caplog):
    caplog.set_level(logging.WARNING, logger="app.security_email")
    register(engine)
    assert run(RecordingProvider()) == [ProcessResult.SENT]  # well under the bound
    assert "provider_overran" not in caplog.text


class _SocketAdapter:
    """A minimal stand-in for a network adapter: connect, write, read one
    response. ``bounded`` applies the timeout to every step, as P-7 requires."""

    def __init__(self, host, port, bounded):
        self.address, self.bounded = (host, port), bounded

    def send(self, message, *, timeout):
        sent = False
        try:
            with socket.create_connection(self.address, timeout=timeout if self.bounded else None) as connection:
                connection.settimeout(timeout if self.bounded else None)
                connection.sendall(b"SUBMIT\r\n")
                sent = True
                connection.recv(1024)
            return DeliveryResult(DeliveryOutcome.UNKNOWN, "no_answer")
        except OSError:  # socket.timeout included
            return DeliveryResult(DeliveryOutcome.UNKNOWN if sent else DeliveryOutcome.RETRYABLE, "timeout")


def test_the_adapter_contract_check_accepts_an_adapter_that_bounds_its_io():
    elapsed = check_send_is_bounded(lambda host, port: _SocketAdapter(host, port, bounded=True), timeout=0.3)
    assert elapsed < 2.3


def test_the_adapter_contract_check_catches_an_adapter_that_ignores_its_bound():
    with pytest.raises(AssertionError, match="ignored its"):
        check_send_is_bounded(lambda host, port: _SocketAdapter(host, port, bounded=False),
                              timeout=0.2, margin=0.5)


# --- The worker loop and its entrypoint -----------------------------------------------------------

def test_the_worker_loop_processes_due_intents_until_stopped():
    import threading
    import time

    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)
    provider = RecordingProvider()
    stop = threading.Event()
    loop = threading.Thread(target=worker.run_worker, args=(engine, provider, stop), kwargs={"poll_interval": 0.01})
    loop.start()
    try:
        deadline = time.monotonic() + 10  # watch the fake, not the shared SQLite connection
        while not provider.sent and time.monotonic() < deadline:
            time.sleep(0.01)
        time.sleep(0.2)  # let T2 finish; the loop then idles
    finally:
        stop.set()
        loop.join(10)
    assert not loop.is_alive() and intent(engine, queued.id).state == "SENT" and len(provider.sent) == 1


def test_the_worker_entrypoint_refuses_to_start_without_a_provider_adapter():
    from app.scripts import security_email_worker as script

    with pytest.raises(SystemExit, match="vendor is not selected"):
        script.build_provider(get_settings())
