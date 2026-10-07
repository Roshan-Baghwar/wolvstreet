"""Shared helpers for the security-email worker tests (SQLite and
PostgreSQL): an in-memory fake provider and small registration/inspection
helpers. The fake never writes a token anywhere but its own memory."""
import hashlib
import threading
import uuid
from typing import Callable, Optional

from sqlmodel import Session, select

from app.models import AuthSession, EmailVerificationToken, SecurityEmailIntent, UserAccount
from app.services.identity import (
    apply_email_verification,
    apply_registration,
    prepare_email_verification,
    prepare_registration,
)
from app.services.security_email_delivery import DeliveryOutcome, DeliveryResult, SecurityEmailMessage

TERMS, PRIVACY = "terms-test-1", "privacy-test-1"  # tests/conftest.py
PASSWORD, NEW_PASSWORD = "candidate-alpha-phrase", "candidate-bravo-phrase"

ACCEPTED = DeliveryResult(DeliveryOutcome.ACCEPTED)
RETRYABLE = DeliveryResult(DeliveryOutcome.RETRYABLE, "throttled")
PERMANENT = DeliveryResult(DeliveryOutcome.PERMANENT, "invalid_recipient")
CONFIGURATION = DeliveryResult(DeliveryOutcome.PERMANENT, "configuration")  # D-51: invalid configuration is Permanent
UNKNOWN = DeliveryResult(DeliveryOutcome.UNKNOWN, "timeout")


class RecordingProvider:
    """Answers with the queued results (then ACCEPTED), recording every
    message. ``on_send`` runs inside ``send``, i.e. while the worker is
    between T1 and T2 -- where a real provider call would be in flight."""

    def __init__(self, *results: DeliveryResult, on_send: Optional[Callable[[SecurityEmailMessage], None]] = None):
        self.results = list(results)
        self.sent: list[SecurityEmailMessage] = []
        self.on_send = on_send
        self._lock = threading.Lock()

    def send(self, message: SecurityEmailMessage) -> DeliveryResult:
        with self._lock:
            self.sent.append(message)
            result = self.results.pop(0) if self.results else ACCEPTED
        if self.on_send:
            self.on_send(message)
        return result

    @property
    def tokens(self) -> list[str]:
        return [token_in(message) for message in self.sent]


class RaisingProvider:
    """Breaks the provider contract by raising (the worker must treat it as UNKNOWN)."""

    def __init__(self):
        self.calls = 0

    def send(self, message):
        self.calls += 1
        raise ConnectionResetError("connection reset by peer")


def failing_first_commit(after_commit: bool) -> type[Session]:
    """A Session class whose first commit fails -- before reaching the
    database, or after it (durable, but the caller never learns it: a lost
    acknowledgement). Patch it over the worker's ``Session``: the first
    commit ``process_intent`` makes is T1's."""

    class FailingFirstCommit(Session):
        calls = 0

        def commit(self):
            type(self).calls += 1
            if type(self).calls == 1:
                if after_commit:
                    super().commit()
                raise ConnectionError("connection lost")
            super().commit()

    return FailingFirstCommit


def token_in(message: SecurityEmailMessage) -> str:
    return message.action_url.split("#token=", 1)[1]


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def register(engine, email: Optional[str] = None, password: str = PASSWORD) -> tuple[uuid.UUID, str]:
    """A new PENDING_VERIFICATION identity with consent and one PENDING intent."""
    email = email or f"{uuid.uuid4().hex}@example.com"
    prepared = prepare_registration(email=email, password=password, full_name="Pending Person",
                                    accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    with Session(engine) as session:
        apply_registration(session, prepared)
        session.commit()
    return identity(engine, email).id, email


def identity(engine, email: str) -> UserAccount:
    with Session(engine) as session:
        user = session.exec(select(UserAccount).where(UserAccount.email == email)).one()
        session.expunge(user)
        return user


def intents_of(engine, user_id) -> list[SecurityEmailIntent]:
    with Session(engine) as session:
        return list(session.exec(select(SecurityEmailIntent).where(SecurityEmailIntent.user_id == user_id)
                                 .order_by(SecurityEmailIntent.created_at)).all())


def pending_intent(engine, user_id) -> SecurityEmailIntent:
    [intent] = [intent for intent in intents_of(engine, user_id) if intent.state == "PENDING"]
    return intent


def intent(engine, intent_id) -> Optional[SecurityEmailIntent]:
    with Session(engine) as session:
        return session.get(SecurityEmailIntent, intent_id)


def tokens_of(engine, intent_id) -> list[EmailVerificationToken]:
    with Session(engine) as session:
        return list(session.exec(select(EmailVerificationToken).where(EmailVerificationToken.intent_id == intent_id)
                                 .order_by(EmailVerificationToken.created_at)).all())


def sessions_of(engine, user_id) -> list[AuthSession]:
    with Session(engine) as session:
        return list(session.exec(select(AuthSession).where(AuthSession.user_id == user_id)).all())


def verify(engine, token: str, password: str = PASSWORD) -> UserAccount:
    """Both proofs, exactly as the route applies them; raises EmailVerificationFailed."""
    with Session(engine) as session:
        prepared = prepare_email_verification(session, token, password)
    with Session(engine) as session:
        user = apply_email_verification(session, prepared)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user
