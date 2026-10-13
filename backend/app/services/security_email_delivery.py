"""The transactional security-email provider abstraction (architecture D-22,
D-51, D-52.4; delivery protocol P-7, P-8).

The security-email worker (app/services/security_email_worker.py) builds a
``SecurityEmailMessage`` in memory, after the token's digest has committed,
and hands it to a ``SecurityEmailProvider``. The provider answers with one
of four normalised outcomes, the D-51 classes refined by whether the
provider may have accepted the submission:

    ACCEPTED   the provider accepted the submission (D-52.4 "sent")
    RETRYABLE  definitely not accepted; transient (timeout before sending,
               connection refused, throttling, 5xx that guarantees nothing
               was processed) -- retried with bounded backoff
    PERMANENT  definitely not accepted, and will not be: invalid recipient,
               permanent rejection, **invalid provider configuration** (D-51)
    UNKNOWN    the submission may or may not have been accepted (timeout or
               connection loss after sending) -- retried like RETRYABLE
               (at-least-once, D-51), and its token is kept

Provider contract:

* ``send`` never raises for a provider or network condition; it classifies
  it. (The worker treats an unexpected exception as UNKNOWN anyway.)
* **The adapter owns the time bound (P-7).** ``send`` receives ``timeout``
  (``SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS``, validated at startup to be at
  most half the worker's lease) and must return within it. It applies the
  bound to every blocking step it takes: DNS, connect, TLS, writing the
  request and reading the response. That means a socket or HTTP-client
  timeout on each step, plus an overall deadline across retries inside the
  adapter (which should normally make none). When the bound expires before
  the request was sent, the result is RETRYABLE; once the request may have
  been sent, it is UNKNOWN. Only the adapter can abort its own network I/O,
  so the worker does not try. It passes the bound, measures the call and logs
  ``security_email.provider_overran`` when an adapter breaks it.
  An overrun is never a safety problem, because T2 is fenced and conditional
  on PENDING (P-6, P-9). An overrun past the lease can cost a duplicate
  email, because another worker may claim the intent meanwhile
  (at-least-once, D-51).
* It never logs, stores or returns the message body, the action URL or the
  recipient address. ``DeliveryResult.reason`` is a short, secret-free code
  for operational logs only. Raw provider responses are never kept (D-52.6).
* Provider idempotency, if a vendor offers it, is an optimisation inside an
  adapter, never a correctness dependency (P-8). An idempotency conflict or
  ambiguous answer must be UNKNOWN, never PERMANENT.
* An operational reaction to a configuration fault, such as alerting or a
  circuit breaker, is not a delivery outcome. The configuration fault itself
  is PERMANENT (D-51).

No vendor adapter exists yet: the vendor is not selected (D-22). For
development and test only, ``security_email_local_smtp.LocalSmtpProvider``
delivers to an SMTP catcher on the same machine. Tests also use an
in-memory fake (tests/security_email_helpers.py).
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

from app.core.config import get_settings
from app.models import SecurityEmailPurpose


class DeliveryOutcome(str, Enum):
    ACCEPTED = "accepted"
    RETRYABLE = "retryable"
    PERMANENT = "permanent"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class DeliveryResult:
    outcome: DeliveryOutcome
    reason: str = ""  # short, secret-free code for logs (e.g. "invalid_recipient", "configuration", "timeout")


@dataclass(frozen=True)
class SecurityEmailMessage:
    """One rendered security email. Exists only in memory, between the
    confirmed commit of its token's digest and the provider submission."""

    purpose: SecurityEmailPurpose
    subject: str
    recipient: str = field(repr=False)
    action_url: str = field(repr=False)   # carries the plaintext token
    text_body: str = field(repr=False)    # carries the action URL


class SecurityEmailProvider(Protocol):
    def send(self, message: SecurityEmailMessage, *, timeout: float) -> DeliveryResult:
        """Submit ``message`` and classify the result, returning within
        ``timeout`` seconds (see the contract above). Never raises for
        provider or network conditions."""
        ...


# The token travels in the URL fragment (D-07, D-18), so it is never sent to
# a server in a request line or Referer. The path is a frontend route on the
# application host (architecture §6.2, Issue #94), not an API endpoint: the
# page submits the token and the password to POST /api/v1/auth/verify-email,
# and no GET verifies anything. Password reset uses /auth/reset the same way:
# that page submits the token and the new password to
# POST /api/v1/auth/password-reset/complete.
VERIFICATION_LINK_PATH = "/auth/verify"
RESET_LINK_PATH = "/auth/reset"


def verification_link(token: str) -> str:
    return f"{get_settings().APP_ORIGIN}{VERIFICATION_LINK_PATH}#token={token}"


def build_verification_email(recipient: str, token: str) -> SecurityEmailMessage:
    """The email-verification message. Verifying needs the link **and** the
    password chosen at registration (D-53), and grants no session (D-18)."""
    url = verification_link(token)
    minutes = get_settings().EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS // 60
    body = (
        "Confirm your email address to finish creating your WOLVSTREET account.\n\n"
        f"Open this link and enter the password you chose when you registered:\n{url}\n\n"
        f"The link expires in {minutes} minutes and can be used once.\n"
        "If you did not create a WOLVSTREET account, ignore this email; nothing happens "
        "without the password.\n"
    )
    return SecurityEmailMessage(purpose=SecurityEmailPurpose.EMAIL_VERIFICATION,
                                subject="Confirm your WOLVSTREET email address",
                                recipient=recipient, action_url=url, text_body=body)


def password_reset_link(token: str) -> str:
    return f"{get_settings().APP_ORIGIN}{RESET_LINK_PATH}#token={token}"


def build_password_reset_email(recipient: str, token: str) -> SecurityEmailMessage:
    """The password-reset message (D-10). Completing it revokes every session
    and signs nobody in."""
    url = password_reset_link(token)
    minutes = get_settings().PASSWORD_RESET_TOKEN_LIFETIME_SECONDS // 60
    body = (
        "Someone asked to reset the password of your WOLVSTREET ID.\n\n"
        f"Open this link to choose a new password:\n{url}\n\n"
        f"The link expires in {minutes} minutes and can be used once. Resetting your password "
        "signs you out everywhere and does not sign you in: you then sign in with the new password.\n"
        "If you did not ask, ignore this email; your password stays the same.\n"
    )
    return SecurityEmailMessage(purpose=SecurityEmailPurpose.PASSWORD_RESET,
                                subject="Reset your WOLVSTREET password",
                                recipient=recipient, action_url=url, text_body=body)
