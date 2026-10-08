"""The local SMTP catcher provider (app/services/security_email_local_smtp.py;
Issue #90 task B; delivery protocol Q12, P-7, P-8).

Against a scripted SMTP server on 127.0.0.1: classification by the stage a
failure happens in, the overall time bound, secrecy, and the fail-closed
configuration envelope. Then the real worker boundary: an intent processed
through this provider is SENT, and the emailed token activates the identity
with the candidate password (D-53).
"""
import email
import logging
import socket
import threading
import time
from email.policy import default as default_policy

import pytest
from pydantic import ValidationError
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, create_engine

from app.core.config import Settings, get_settings
from app.models import AccountStatus, SecurityEmailPurpose
from app.scripts.security_email_worker import build_provider
from app.services import security_email_worker as worker
from app.services.security_email_delivery import DeliveryOutcome, SecurityEmailMessage, build_verification_email
from app.services.security_email_local_smtp import LocalSmtpProvider
from app.services.security_email_worker import ProcessResult, process_intent
from tests.security_email_helpers import (
    check_send_is_bounded,
    intent,
    pending_intent,
    register,
    tokens_of,
    verify,
)

RECIPIENT = "pending.person@example.com"
TOKEN = "local-smtp-test-token-value"
SENDER = "security@wolvstreet.localhost"
TIMEOUT = 0.5
MARGIN = 1.5
REASONS = {"", "smtp_transient", "smtp_rejected", "smtp_protocol", "timeout", "connection_failed",
           "connection_lost", "invalid_message"}


def local_settings(port: int = 1025, **overrides) -> Settings:
    values = dict(ENVIRONMENT="test", DATABASE_URL="sqlite://", LOGIN_THROTTLE_SECRET="test-only-secret",
                  SECURITY_EMAIL_LOCAL_SMTP_ENABLED=True, SECURITY_EMAIL_LOCAL_SMTP_HOST="127.0.0.1",
                  SECURITY_EMAIL_LOCAL_SMTP_PORT=port)
    return Settings(_env_file=None, **(values | overrides))


class Catcher:
    """A one-connection SMTP server on 127.0.0.1 that answers by script.

    Each step -- ``greeting``, ``EHLO``, ``MAIL``, ``RCPT``, ``DATA`` and
    ``END`` (the reply to the DATA terminator) -- is a reply code, or
    ``"stall"`` (never answer), ``"close"`` (drop the connection),
    ``"trickle"`` (send a byte at a time, never a full line) or
    ``("slow", code)`` (answer after a delay)."""

    def __init__(self, **script):
        self.script = {"greeting": 220, "EHLO": 250, "MAIL": 250, "RCPT": 250, "DATA": 354, "END": 250} | script
        self.server = socket.create_server(("127.0.0.1", 0))
        self.port = self.server.getsockname()[1]
        self.release = threading.Event()
        self.commands: list[bytes] = []
        self.data = b""          # the message as received, dot-unstuffed
        self.raw = b""           # the DATA lines as transmitted
        threading.Thread(target=self._serve, daemon=True).start()

    def _act(self, connection, step) -> bool:
        action = self.script[step]
        if action == "stall":
            self.release.wait(10)
            return False
        if action == "close":
            connection.close()
            return False
        if action == "trickle":
            while not self.release.wait(0.05):
                connection.sendall(b"2")
            return False
        if isinstance(action, str) and action.startswith("partial:"):
            connection.sendall(action.split(":", 1)[1].encode())  # a reply cut short: no CRLF, ever
            self.release.wait(10)
            return False
        if isinstance(action, tuple):
            time.sleep(action[1] if len(action) > 2 else 0.2)
            action = action[1] if len(action) == 2 else action[2]
        connection.sendall(f"{action} scripted\r\n".encode())
        return True

    def _serve(self):
        try:
            connection, _ = self.server.accept()
        except OSError:
            return
        try:
            stream = connection.makefile("rb")
            if not self._act(connection, "greeting"):
                return
            while line := stream.readline():
                self.commands.append(line)
                verb = line.split()[0].upper().decode() if line.split() else ""
                if verb == "QUIT":
                    connection.sendall(b"221 bye\r\n")
                    return
                step = verb if verb in self.script else "MAIL"
                if not self._act(connection, step):
                    return
                if verb == "DATA" and self.script["DATA"] == 354:
                    data = raw = b""
                    while (chunk := stream.readline()) != b".\r\n":
                        if not chunk:
                            return
                        raw += chunk
                        data += chunk[1:] if chunk.startswith(b".") else chunk
                    self.data, self.raw = data, raw
                    if not self._act(connection, "END"):
                        return
        except OSError:
            pass
        finally:
            connection.close()

    def close(self):
        self.release.set()
        self.server.close()

    def delivered(self) -> email.message.EmailMessage:
        return email.message_from_bytes(self.data, policy=default_policy)


@pytest.fixture
def catcher_factory():
    catchers = []

    def make(**script) -> Catcher:
        catchers.append(Catcher(**script))
        return catchers[-1]

    yield make
    for catcher in catchers:
        catcher.close()


def send(catcher: Catcher, message: SecurityEmailMessage | None = None, timeout: float = TIMEOUT):
    provider = LocalSmtpProvider(local_settings(catcher.port))
    started = time.monotonic()
    result = provider.send(message or build_verification_email(RECIPIENT, TOKEN), timeout=timeout)
    return result, time.monotonic() - started


# --- Delivery and classification -------------------------------------------------------

def test_an_accepted_submission_reaches_the_catcher_with_the_verification_link(catcher_factory):
    catcher = catcher_factory()
    result, _ = send(catcher)
    assert result.outcome == DeliveryOutcome.ACCEPTED
    delivered = catcher.delivered()
    assert delivered["From"] == SENDER and delivered["To"] == RECIPIENT
    assert delivered["Subject"] == "Confirm your WOLVSTREET email address"
    assert f"/verify-email#token={TOKEN}" in delivered.get_content()
    assert catcher.commands[1].upper() == f"MAIL FROM:<{SENDER}>\r\n".upper().encode()
    assert catcher.commands[2].upper() == f"RCPT TO:<{RECIPIENT}>\r\n".upper().encode()


@pytest.mark.parametrize("step", ["greeting", "EHLO", "MAIL", "RCPT", "DATA", "END"])
@pytest.mark.parametrize("code, outcome", [(421, DeliveryOutcome.RETRYABLE), (451, DeliveryOutcome.RETRYABLE),
                                           (550, DeliveryOutcome.PERMANENT), (554, DeliveryOutcome.PERMANENT)])
def test_4xx_is_retryable_and_5xx_permanent_at_every_stage(catcher_factory, step, code, outcome):
    result, _ = send(catcher_factory(**{step: code}))
    assert result.outcome == outcome
    assert result.reason == ("smtp_transient" if outcome == DeliveryOutcome.RETRYABLE else "smtp_rejected")


def test_an_unexpected_reply_before_the_terminator_is_retryable(catcher_factory):
    result, _ = send(catcher_factory(DATA=250))  # DATA must be answered 354
    assert (result.outcome, result.reason) == (DeliveryOutcome.RETRYABLE, "smtp_protocol")


def test_an_unexpected_reply_to_the_terminator_is_unknown(catcher_factory):
    result, _ = send(catcher_factory(END=354))
    assert (result.outcome, result.reason) == (DeliveryOutcome.UNKNOWN, "smtp_protocol")


@pytest.mark.parametrize("step", ["greeting", "EHLO", "MAIL", "RCPT", "DATA"])
def test_no_answer_before_the_terminator_is_retryable_within_the_bound(catcher_factory, step):
    result, elapsed = send(catcher_factory(**{step: "stall"}))
    assert (result.outcome, result.reason) == (DeliveryOutcome.RETRYABLE, "timeout")
    assert elapsed < TIMEOUT + MARGIN


@pytest.mark.parametrize("step", ["greeting", "EHLO", "MAIL", "RCPT", "DATA"])
def test_a_dropped_connection_before_the_terminator_is_retryable(catcher_factory, step):
    result, _ = send(catcher_factory(**{step: "close"}))
    assert result.outcome == DeliveryOutcome.RETRYABLE


def test_no_answer_after_the_terminator_is_unknown(catcher_factory):
    catcher = catcher_factory(END="stall")
    result, elapsed = send(catcher)
    assert (result.outcome, result.reason) == (DeliveryOutcome.UNKNOWN, "timeout")
    assert elapsed < TIMEOUT + MARGIN
    assert TOKEN.encode() in catcher.data  # the whole message was transmitted: it may have been accepted


def test_a_dropped_connection_after_the_terminator_is_unknown(catcher_factory):
    result, _ = send(catcher_factory(END="close"))
    assert (result.outcome, result.reason) == (DeliveryOutcome.UNKNOWN, "connection_lost")


def test_a_refused_connection_is_retryable():
    unused = socket.create_server(("127.0.0.1", 0))
    port = unused.getsockname()[1]
    unused.close()
    provider = LocalSmtpProvider(local_settings(port))
    result = provider.send(build_verification_email(RECIPIENT, TOKEN), timeout=TIMEOUT)
    assert result.outcome == DeliveryOutcome.RETRYABLE


# --- The time bound (P-7) --------------------------------------------------------------

def test_the_bound_covers_the_whole_attempt_not_each_step(catcher_factory):
    # Every reply arrives 0.2 s late: each step is within the timeout, the sum is not.
    slow = {step: ("slow", code) for step, code in
            {"greeting": 220, "EHLO": 250, "MAIL": 250, "RCPT": 250, "DATA": 354}.items()}
    result, elapsed = send(catcher_factory(**slow))
    assert (result.outcome, result.reason) == (DeliveryOutcome.RETRYABLE, "timeout")
    assert elapsed < TIMEOUT + MARGIN


def test_a_catcher_trickling_bytes_cannot_stretch_the_attempt(catcher_factory):
    result, elapsed = send(catcher_factory(greeting="trickle"))
    assert (result.outcome, result.reason) == (DeliveryOutcome.RETRYABLE, "timeout")
    assert elapsed < TIMEOUT + MARGIN


@pytest.mark.parametrize("step, outcome", [("greeting", DeliveryOutcome.RETRYABLE),
                                           ("RCPT", DeliveryOutcome.RETRYABLE),
                                           ("END", DeliveryOutcome.UNKNOWN)])
def test_a_reply_cut_off_by_the_deadline_is_never_trusted(catcher_factory, step, outcome):
    # "250" arrives without its CRLF; the deadline then shuts the socket
    # down. The fragment must not read as a 2xx -- after the terminator that
    # would turn an unconfirmed submission into ACCEPTED.
    code = {"greeting": "220", "RCPT": "250", "END": "250"}[step]
    result, elapsed = send(catcher_factory(**{step: f"partial:{code}"}))
    assert (result.outcome, result.reason) == (outcome, "timeout")
    assert elapsed < TIMEOUT + MARGIN


def test_the_provider_passes_the_shared_adapter_contract_check():
    check_send_is_bounded(lambda host, port: LocalSmtpProvider(local_settings(port)), timeout=TIMEOUT)


# --- Message encoding and secrecy (Q12, D-52.6) ----------------------------------------

def test_lines_starting_with_a_dot_are_stuffed_and_arrive_intact(catcher_factory):
    catcher = catcher_factory()
    message = SecurityEmailMessage(purpose=SecurityEmailPurpose.EMAIL_VERIFICATION, subject="Subject",
                                   recipient=RECIPIENT, action_url="https://app.example/verify-email#token=x",
                                   text_body="first\n.\n.hidden line\nlast\n")
    result, _ = send(catcher, message)
    assert result.outcome == DeliveryOutcome.ACCEPTED
    assert b"\r\n..hidden line\r\n" in catcher.raw and b"\r\n..\r\n" in catcher.raw
    assert catcher.delivered().get_content().replace("\r\n", "\n") == "first\n.\n.hidden line\nlast\n"


def test_a_message_that_cannot_be_encoded_safely_is_permanent_and_nothing_is_sent(catcher_factory):
    catcher = catcher_factory()
    result, _ = send(catcher, build_verification_email("victim@example.com\r\nBcc: other@example.com", TOKEN))
    assert (result.outcome, result.reason) == (DeliveryOutcome.PERMANENT, "invalid_message")
    assert catcher.commands == []


@pytest.mark.parametrize("script", [{}, {"RCPT": 550}, {"END": "close"}, {"MAIL": "stall"}])
def test_nothing_secret_is_logged_or_printed_and_reasons_are_coarse(catcher_factory, caplog, capsys, script):
    with caplog.at_level(logging.DEBUG):
        result, _ = send(catcher_factory(**script))
    output = caplog.text + "".join(capsys.readouterr())
    for secret in (TOKEN, RECIPIENT, "verify-email", "scripted"):
        assert secret not in output and secret not in result.reason
    assert result.reason in REASONS


# --- The configuration envelope (fail closed) ------------------------------------------

def test_the_provider_is_off_by_default_and_the_worker_then_refuses_to_start(monkeypatch):
    settings = Settings(_env_file=None, DATABASE_URL="sqlite://", LOGIN_THROTTLE_SECRET="test-only-secret")
    assert settings.SECURITY_EMAIL_LOCAL_SMTP_ENABLED is False
    with pytest.raises(SystemExit, match="No security-email provider is configured"):
        build_provider(settings)


def test_the_worker_builds_the_local_provider_inside_the_envelope():
    assert isinstance(build_provider(local_settings()), LocalSmtpProvider)


@pytest.mark.parametrize("environment", ["staging", "production"])
def test_staging_and_production_refuse_it_at_startup(environment):
    with pytest.raises(ValidationError, match="explicitly set to development or test"):
        local_settings(ENVIRONMENT=environment)


def test_the_default_environment_does_not_count_as_development(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    values = dict(DATABASE_URL="sqlite://", LOGIN_THROTTLE_SECRET="test-only-secret",
                  SECURITY_EMAIL_LOCAL_SMTP_ENABLED=True)
    with pytest.raises(ValidationError, match="explicitly set to development or test"):
        Settings(_env_file=None, **values)
    assert Settings(_env_file=None, ENVIRONMENT="development", **values).SECURITY_EMAIL_LOCAL_SMTP_ENABLED


@pytest.mark.parametrize("host", ["mailpit", "smtp.example.com", "10.0.0.5", "0.0.0.0", "", "localhost.example.com",
                                  "127.0.0.1.nip.io", "127.1", " 127.0.0.1", "LOCALHOST."])
def test_only_a_loopback_host_is_accepted(host):
    with pytest.raises(ValidationError, match="loopback host"):
        local_settings(SECURITY_EMAIL_LOCAL_SMTP_HOST=host)


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.53", "::1", "localhost"])
def test_loopback_hosts_are_accepted(host):
    assert local_settings(SECURITY_EMAIL_LOCAL_SMTP_HOST=host).SECURITY_EMAIL_LOCAL_SMTP_HOST == host


@pytest.mark.parametrize("sender", ["no-at-sign", "two@at@signs", "Name <a@b.example>", "a b@b.example",
                                    "a@b.example\r\nBcc: x@y.example"])
def test_the_sender_must_be_a_plain_address(sender):
    with pytest.raises(ValidationError, match="plain email address"):
        local_settings(SECURITY_EMAIL_LOCAL_SMTP_SENDER=sender)


def test_settings_outside_the_envelope_are_ignored_while_the_provider_is_disabled():
    settings = local_settings(SECURITY_EMAIL_LOCAL_SMTP_ENABLED=False, SECURITY_EMAIL_LOCAL_SMTP_HOST="mailpit",
                              ENVIRONMENT="development")
    assert settings.SECURITY_EMAIL_LOCAL_SMTP_HOST == "mailpit"


def test_the_provider_rechecks_the_envelope_when_validation_was_bypassed():
    bypassed = local_settings().model_copy(update={"ENVIRONMENT": "production"})
    with pytest.raises(ValueError, match="development or test"):
        LocalSmtpProvider(bypassed)
    with pytest.raises(ValueError, match="not enabled"):
        LocalSmtpProvider(local_settings().model_copy(update={"SECURITY_EMAIL_LOCAL_SMTP_ENABLED": False}))
    with pytest.raises(ValueError, match="loopback"):
        LocalSmtpProvider(local_settings().model_copy(update={"SECURITY_EMAIL_LOCAL_SMTP_HOST": "mailpit"}))


# --- The real worker boundary -----------------------------------------------------------

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@pytest.fixture
def database(monkeypatch):
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    settings = get_settings()
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: high)


def test_the_worker_sends_through_the_catcher_and_the_emailed_token_activates_the_identity(database,
                                                                                         catcher_factory):
    catcher = catcher_factory()
    user_id, email_address = register(engine)
    queued = pending_intent(engine, user_id)

    result = process_intent(engine, LocalSmtpProvider(local_settings(catcher.port)), queued.id, user_id)

    assert result == ProcessResult.SENT and intent(engine, queued.id).state == "SENT"
    delivered = catcher.delivered()
    assert delivered["To"] == email_address
    token = delivered.get_content().split("#token=", 1)[1].split()[0]
    assert len(tokens_of(engine, queued.id)) == 1  # its digest was committed before the catcher saw it
    assert verify(engine, token).status == AccountStatus.ACTIVE


def test_an_ambiguous_submission_through_the_worker_keeps_its_token_and_retries(database, catcher_factory):
    catcher = catcher_factory(END="stall")
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)

    result = process_intent(engine, LocalSmtpProvider(local_settings(catcher.port)), queued.id, user_id)

    assert result == ProcessResult.RETRY_SCHEDULED
    after = intent(engine, queued.id)
    assert after.state == "PENDING" and after.attempt_count == 1
    assert len(tokens_of(engine, queued.id)) == 1  # UNKNOWN keeps the token: it may already be in the inbox


def test_a_rejected_recipient_through_the_worker_fails_the_intent_permanently(database, catcher_factory):
    catcher = catcher_factory(RCPT=550)
    user_id, _ = register(engine)
    queued = pending_intent(engine, user_id)

    result = process_intent(engine, LocalSmtpProvider(local_settings(catcher.port)), queued.id, user_id)

    assert result == ProcessResult.FAILED
    finished = intent(engine, queued.id)
    assert (finished.state, finished.failure_class) == ("FAILED", "PERMANENT")
