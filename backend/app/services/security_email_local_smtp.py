"""The local SMTP catcher provider: a non-production ``SecurityEmailProvider``
(Issue #90 task B; delivery protocol Q12, P-7, P-8).

It hands each security email to an SMTP catcher on this machine (for example
Mailpit, its SMTP port published on 127.0.0.1), so the security-email worker
runs end to end in development without a transactional email vendor
(D-22). It is a real implementation of the provider contract in
``security_email_delivery.py``, not a test double, and is held to the same
rules a vendor adapter will be.

**Envelope (fail closed).** It exists only when explicitly enabled, with
ENVIRONMENT explicitly development or test, against a loopback host
(``local_smtp_refusal`` in app/core/config.py). ``Settings`` refuses any
other combination at startup, and the provider re-checks it when built.
A catcher reached by a hostname such as a Docker service name is outside
the envelope on purpose: publish its SMTP port on 127.0.0.1 instead. No TLS
or authentication: the connection never leaves the machine.

**Time bound (P-7).** ``send`` returns within ``timeout``. Every socket
operation gets the time left as its timeout, and a watchdog shuts the
socket down when the overall deadline passes, so a catcher that answers
slowly, or trickles bytes, cannot stretch an attempt. A reply read after
that shutdown is never trusted: it may be a fragment (a cut-off "250" must
not become ACCEPTED), so the attempt ends as a timeout for its stage.

**Classification (P-7, P-8)** depends on the stage the failure happens in:

    connect refused, or no answer, before the DATA terminator   RETRYABLE
    4xx reply at any stage (greeting, EHLO, MAIL, RCPT, DATA,
      or the reply to the terminator)                            RETRYABLE
    5xx reply at any stage                                       PERMANENT
    other unexpected reply before the terminator                 RETRYABLE
    2xx reply to the terminator                                  ACCEPTED
    timeout, connection loss or an unexpected reply after the
      terminator was sent and before its 2xx/4xx/5xx reply       UNKNOWN

A failure while sending the message itself is RETRYABLE: the terminator is
its last bytes, so the catcher cannot have accepted it.

**Secrecy (Q12, D-52.6).** The catcher stores the delivered email, token
included, as a real mailbox does: that is the delivery destination, not
WOLVSTREET-side persistence. This module logs nothing, keeps ``smtplib``
debug output off, and returns only coarse reason codes, never a server
reply, recipient, URL or body.
"""
import re
import smtplib
import socket
import threading
import time
from email.message import EmailMessage
from email.policy import SMTP as SMTP_POLICY

from app.core.config import Settings, local_smtp_refusal
from app.services.security_email_delivery import DeliveryOutcome, DeliveryResult, SecurityEmailMessage

_EHLO_NAME = "wolvstreet.localhost"
_DOT_AT_LINE_START = re.compile(rb"(?m)^\.")


class _DeadlineExpired(Exception):
    pass


def _payload(sender: str, message: SecurityEmailMessage) -> bytes:
    """The message as dot-stuffed SMTP DATA, ending with CRLF (the
    terminator is sent separately)."""
    email = EmailMessage(policy=SMTP_POLICY)
    email["From"] = sender
    email["To"] = message.recipient
    email["Subject"] = message.subject
    email.set_content(message.text_body)
    data = _DOT_AT_LINE_START.sub(b"..", email.as_bytes())
    return data if data.endswith(b"\r\n") else data + b"\r\n"


def _by_reply(code: int) -> DeliveryResult:
    if 400 <= code < 500:
        return DeliveryResult(DeliveryOutcome.RETRYABLE, "smtp_transient")
    if 500 <= code < 600:
        return DeliveryResult(DeliveryOutcome.PERMANENT, "smtp_rejected")
    return DeliveryResult(DeliveryOutcome.RETRYABLE, "smtp_protocol")


class LocalSmtpProvider:
    """Delivers security email to a local SMTP catcher; see the module docstring."""

    def __init__(self, settings: Settings):
        refusal = local_smtp_refusal(settings)
        if refusal is not None or not settings.SECURITY_EMAIL_LOCAL_SMTP_ENABLED:
            raise ValueError(refusal or "The local SMTP email provider is not enabled.")
        self._host = settings.SECURITY_EMAIL_LOCAL_SMTP_HOST
        self._port = settings.SECURITY_EMAIL_LOCAL_SMTP_PORT
        self._sender = settings.SECURITY_EMAIL_LOCAL_SMTP_SENDER

    def send(self, message: SecurityEmailMessage, *, timeout: float) -> DeliveryResult:
        deadline = time.monotonic() + timeout
        try:
            payload = _payload(self._sender, message)
        except (ValueError, TypeError):  # e.g. a header that cannot be encoded safely
            return DeliveryResult(DeliveryOutcome.PERMANENT, "invalid_message")

        # A fixed EHLO name: without one, smtplib looks up this machine's
        # FQDN, a DNS query outside any timeout.
        smtp = smtplib.SMTP(local_hostname=_EHLO_NAME)
        smtp.set_debuglevel(0)
        expired = threading.Event()

        def remaining() -> float:
            left = deadline - time.monotonic()
            if left <= 0 or expired.is_set():
                raise _DeadlineExpired()
            return left

        def abort() -> None:
            # The overall deadline: unblock whatever socket call is running.
            expired.set()
            sock = smtp.sock
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        def trusted(code: int) -> int:
            # Once the watchdog has shut the socket down, a reply may be a
            # fragment cut off by that shutdown (on Linux the read just ends,
            # and smtplib parses what arrived): never act on it.
            if expired.is_set():
                raise _DeadlineExpired()
            return code

        def reply_to(command) -> int:
            smtp.sock.settimeout(remaining())
            code, _ = command()
            return trusted(code)

        watchdog = threading.Timer(timeout, abort)
        watchdog.daemon = True
        terminator_sent = False
        try:
            watchdog.start()
            smtp.timeout = remaining()
            code, _ = smtp.connect(self._host, self._port)
            if trusted(code) != 220:
                return _by_reply(code)
            for command, accepted in ((smtp.ehlo, range(200, 300)),
                                      (lambda: smtp.mail(self._sender), range(200, 300)),
                                      (lambda: smtp.rcpt(message.recipient), range(200, 300)),
                                      (lambda: smtp.docmd("DATA"), (354,))):
                code = reply_to(command)
                if code not in accepted:
                    return _by_reply(code)
            smtp.sock.settimeout(remaining())
            smtp.send(payload + b".\r\n")
            terminator_sent = True
            code = reply_to(smtp.getreply)
            if 200 <= code < 300:
                return DeliveryResult(DeliveryOutcome.ACCEPTED)
            if 400 <= code < 600:
                return _by_reply(code)
            return DeliveryResult(DeliveryOutcome.UNKNOWN, "smtp_protocol")
        except (_DeadlineExpired, OSError, smtplib.SMTPException):
            # OSError covers refused connections and socket timeouts;
            # smtplib reports a lost or timed-out connection as
            # SMTPServerDisconnected.
            timed_out = expired.is_set() or time.monotonic() >= deadline
            if terminator_sent:
                return DeliveryResult(DeliveryOutcome.UNKNOWN, "timeout" if timed_out else "connection_lost")
            return DeliveryResult(DeliveryOutcome.RETRYABLE, "timeout" if timed_out else "connection_failed")
        finally:
            watchdog.cancel()
            smtp.close()
