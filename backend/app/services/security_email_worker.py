"""The security-email worker: processes durable security-email intents
asynchronously (architecture D-51, D-52, D-53), following the agreed
processing protocol, P-1 to P-15
(docs/WOLVSTREET_Security_Email_Delivery_Processing_Protocol_Discussion.md §14).

One attempt, for one due intent:

    T1  prepare_attempt   one short transaction, identity → intent → token
                          (P-2, P-14): lock the identity (D-36 anchor), lock
                          and re-read the intent, re-check validity (D-52.2,
                          D-20). Then either finish the intent (CANCELLED /
                          FAILED) or claim one attempt: attempt_count + 1
                          (the fence), next_attempt_at = now + lease, a new
                          token whose digest only is inserted into the
                          purpose's token table, bound to the intent (the
                          issuance, P-1); on the intent's first attempt, the
                          purpose's rule for earlier issuances' tokens
                          (verification: the D-48 overlap cap, I-OVL;
                          password reset: invalidation, I-NEW; below). COMMIT.
    --  provider          only after T1's commit is confirmed (P-4): build
                          the message in memory and submit it, with no
                          transaction open and no lock held (P-7, P-14)
    T2  record_outcome    one short statement-sized transaction on the intent
                          row, conditional on state = PENDING (P-9):
                            ACCEPTED            → SENT, unfenced (P-6a)
                            PERMANENT           → FAILED/PERMANENT, fenced
                            RETRYABLE / UNKNOWN → next_attempt_at = backoff,
                                                  fenced; FAILED/RETRIES_EXHAUSTED
                                                  if no retry can run before the
                                                  deadline or limit (P-11)

``attempt_count`` counts committed attempts. Each one committed exactly one
token in the same T1, and nothing else creates tokens (P-3). A worker
remembers the value it claimed with (its fence). Only the current fence may
write scheduling or failure state. A stale worker, whose lease expired and
whose intent was claimed again, may record only SENT, and only while the
intent is still PENDING (P-6, P-6a). The first terminal write wins, so a
cancellation committed while a provider call is in flight is never undone
(P-10). A crash anywhere is recovered by the lease: the intent becomes due
again once ``next_attempt_at`` passes, and the next attempt generates a fresh
token for the same issuance (D-52.3). Delivery is at-least-once (D-51).

Token validity never depends on the intent (P-13): verification and reset
(app/services/identity.py) check the token and the identity's current state,
whatever became of the intent.

Purposes. Each purpose has its own send-time validity rule, token table,
token lifetime, rule for earlier issuances and message:

    EMAIL_VERIFICATION  PENDING_VERIFICATION, unverified, consent recorded;
                        email_verification_token; D-48 overlap cap (I-OVL)
    PASSWORD_RESET      ACTIVE and verified (D-10); password_reset_token;
                        newest issuance wins (I-NEW)

The worker raises on any other purpose.

D-48 bounded overlap (I-OVL). One EMAIL_VERIFICATION intent is one
verification issuance; every token generated while processing it -- retries
included -- belongs to it (D-52.3). An issuance *materialises* in the T1 that
commits its first token (``attempt_count`` 0 → 1), and only that T1 shortens
other tokens: each unconsumed token of the identity that belongs to another
intent gets ``expires_at = LEAST(expires_at, now + overlap)``. Nothing else
does -- not committing an intent, not SENT or any provider outcome, not a
retry of the same intent, not an issuance that never materialises. This is
sound because an older issuance can never mint a token after a newer one
exists: tokens are inserted only here, under the identity lock, for a
PENDING intent; intents are created only under the identity lock and only
when no PENDING intent of the purpose remains
(``uq_security_email_intent_unsent``); a finished intent never becomes
PENDING again. A registration restart is invalidation, not overlap: it
deletes every unconsumed token (D-53).

Newest reset issuance wins (I-NEW; Issue #136, Q2). D-48 overlap does not
apply to reset (D-52.3). In the T1 that commits a PASSWORD_RESET issuance's
first token, every unconsumed reset token of the identity that belongs to
another intent is deleted, in that same transaction. Committing a reset
intent invalidates nothing, so an older link keeps working until a newer
token actually exists; a T1 that fails or rolls back invalidates nothing;
retries of the same intent never touch its own tokens (D-52.3). The same
soundness argument as I-OVL applies: an older issuance can never mint a
token after a newer one materialised.

Logs carry intent ids, attempt numbers, outcomes and coarse reason codes,
never a token, URL, body, recipient address or raw provider response
(D-22, D-52.6).
"""
import logging
import random
import secrets
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional

from sqlalchemy import delete, update
from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.models import (
    AccountStatus,
    EmailVerificationToken,
    PasswordResetToken,
    SecurityEmailFailureClass,
    SecurityEmailIntent,
    SecurityEmailIntentState,
    SecurityEmailPurpose,
)
from app.services.auth_sessions import lock_identity
from app.services.identity import has_registration_consent, verification_token_digest
from app.services.security_email import finish_exhausted_intent, finish_intent, intent_exhausted
from app.services.security_email_delivery import (
    DeliveryOutcome,
    DeliveryResult,
    SecurityEmailMessage,
    SecurityEmailProvider,
    build_password_reset_email,
    build_verification_email,
)

logger = logging.getLogger("app.security_email")

PENDING = SecurityEmailIntentState.PENDING.value
VERIFICATION = SecurityEmailPurpose.EMAIL_VERIFICATION.value
RESET = SecurityEmailPurpose.PASSWORD_RESET.value


@dataclass(frozen=True)
class PreparedAttempt:
    """One claimed attempt, as T1 committed it. ``fence`` is the
    ``attempt_count`` it claimed. The plaintext token and the recipient
    address exist only here, in memory, until the provider submission."""

    intent_id: uuid.UUID
    user_id: uuid.UUID
    fence: int
    purpose: SecurityEmailPurpose
    recipient: str = field(repr=False)
    token: str = field(repr=False)


class AttemptRecord(str, Enum):
    """What T2 did with a provider result."""

    SENT = "sent"
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"
    NO_CHANGE = "no_change"   # the intent was finished, gone, or claimed again (stale fence)


class ProcessResult(str, Enum):
    """What one ``process_intent`` call ended with (for callers and tests)."""

    SKIPPED = "skipped"       # nothing to send: not due, already finished or gone, or finished by T1
    DISCARDED = "discarded"   # T1 failed or its commit is unconfirmed: nothing was sent
    SENT = "sent"
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"
    NO_CHANGE = "no_change"


def retry_delay(attempt: int) -> timedelta:
    """Backoff after the ``attempt``-th attempt: exponential from the base,
    capped, with jitter in [50 %, 100 %] (D-51 "bounded backoff")."""
    settings = get_settings()
    ceiling = min(settings.SECURITY_EMAIL_RETRY_MAX_SECONDS,
                  settings.SECURITY_EMAIL_RETRY_BASE_SECONDS * 2 ** min(attempt - 1, 30))
    return timedelta(seconds=ceiling * random.uniform(0.5, 1.0))


# --- T1: prepare one attempt ------------------------------------------------------

def due_intents(session: Session, *, now: datetime, limit: int) -> list[tuple[uuid.UUID, uuid.UUID]]:
    """``(intent id, identity id)`` of PENDING intents due by ``now``, oldest
    first. A hint, not a claim: T1 re-checks everything under its locks."""
    return list(session.exec(
        select(SecurityEmailIntent.id, SecurityEmailIntent.user_id)
        .where(SecurityEmailIntent.state == PENDING, SecurityEmailIntent.next_attempt_at <= now)
        .order_by(SecurityEmailIntent.next_attempt_at).limit(limit)
    ).all())


def prepare_attempt(session: Session, intent_id: uuid.UUID, user_id: uuid.UUID, *,
                    now: Optional[datetime] = None) -> Optional[PreparedAttempt]:
    """T1: stage one attempt for a due intent, or finish an intent that may no
    longer send; the caller commits, and only a **confirmed** commit lets the
    returned token leave the process (P-4).

    Returns None when there is nothing to send: the intent is gone, already
    finished, not yet due (another worker's live lease or a scheduled retry),
    or was finished here because it is no longer valid (CANCELLED),
    out of time or attempts (CANCELLED with no attempt, otherwise
    FAILED/RETRIES_EXHAUSTED, P-12).
    """
    user = lock_identity(session, user_id)          # identity first (P-2, D-36)
    intent = session.exec(
        select(SecurityEmailIntent).where(SecurityEmailIntent.id == intent_id)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    now = now or utc_now_naive()  # read after any wait for the locks
    if (intent is None or intent.user_id != user_id or intent.state != PENDING
            or intent.next_attempt_at > now):
        return None
    if intent.purpose not in (VERIFICATION, RESET):
        raise ValueError(f"No security-email worker handles purpose {intent.purpose!r}.")
    settings = get_settings()

    # D-52.2: an identity the email can no longer serve gets no email. (Every
    # invalidating event already cancels the intent in its own transaction;
    # this is the send-time hygiene check, not the boundary.)
    if user is None or not _still_valid(session, user, intent.purpose):
        finish_intent(intent, SecurityEmailIntentState.CANCELLED, now)
        session.add(intent)
        logger.info("security_email.finished intent=%s attempts=%d state=CANCELLED reason=invalid",
                    intent.id, intent.attempt_count)
        return None
    if intent_exhausted(intent, now=now):  # P-12; a resend applies the same rule
        finish_exhausted_intent(intent, now=now)
        session.add(intent)
        logger.info("security_email.finished intent=%s attempts=%d state=%s reason=deadline_or_limit",
                    intent.id, intent.attempt_count, intent.state)
        return None

    # Claim: one attempt, one token, one transaction (P-3).
    token = secrets.token_urlsafe(32)
    intent.attempt_count += 1
    intent.next_attempt_at = now + timedelta(seconds=settings.SECURITY_EMAIL_LEASE_SECONDS)
    session.add(intent)
    if intent.purpose == VERIFICATION:
        session.add(EmailVerificationToken(
            user_id=user.id, intent_id=intent.id, token_hash=verification_token_digest(token), created_at=now,
            expires_at=now + timedelta(seconds=settings.EMAIL_VERIFICATION_TOKEN_LIFETIME_SECONDS)))
        if intent.attempt_count == 1:
            # This verification issuance materialises now (I-OVL, D-48).
            cap_earlier_issuances(session, user.id, intent.id, now=now)
    else:
        session.add(PasswordResetToken(
            user_id=user.id, intent_id=intent.id, token_hash=verification_token_digest(token), created_at=now,
            expires_at=now + timedelta(seconds=settings.PASSWORD_RESET_TOKEN_LIFETIME_SECONDS)))
        if intent.attempt_count == 1:
            # This reset issuance materialises now: the newest wins (I-NEW).
            invalidate_earlier_reset_issuances(session, user.id, intent.id)
    session.flush()
    return PreparedAttempt(intent_id=intent.id, user_id=user.id, fence=intent.attempt_count,
                           purpose=SecurityEmailPurpose(intent.purpose), recipient=user.email, token=token)


def _still_valid(session: Session, user, purpose: str) -> bool:
    """The send-time validity rule of ``purpose`` (D-52.2)."""
    if purpose == VERIFICATION:  # D-20: only a completed registration is verified
        return (user.status == AccountStatus.PENDING_VERIFICATION and user.email_verified_at is None
                and has_registration_consent(session, user.id))
    return user.status == AccountStatus.ACTIVE and user.email_verified_at is not None  # D-10


def cap_earlier_issuances(session: Session, user_id: uuid.UUID, intent_id: uuid.UUID, *, now: datetime) -> int:
    """D-48 overlap (I-OVL): stage ``expires_at = LEAST(expires_at, now +
    overlap)`` on every unconsumed verification token of the identity that
    belongs to an intent other than ``intent_id`` -- the issuance
    materialising now. Only ever shortens; never touches the materialising
    issuance's own tokens. Runs in T1, under the identity lock, so it commits
    atomically with the issuance's first token. Returns how many were cut.

    A token whose ``created_at`` is not before the new expiry (possible only
    if another process's clock runs ahead by more than the overlap) is left
    alone rather than given an expiry before its creation."""
    cap = now + timedelta(seconds=get_settings().EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS)
    result = session.execute(
        update(EmailVerificationToken)
        .where(EmailVerificationToken.user_id == user_id, EmailVerificationToken.intent_id != intent_id,
               EmailVerificationToken.consumed_at.is_(None), EmailVerificationToken.expires_at > cap,
               EmailVerificationToken.created_at < cap)
        .values(expires_at=cap)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount


def invalidate_earlier_reset_issuances(session: Session, user_id: uuid.UUID, intent_id: uuid.UUID) -> int:
    """I-NEW: stage the deletion of every unconsumed reset token of the
    identity that belongs to an intent other than ``intent_id`` -- the reset
    issuance materialising now. Runs in T1, under the identity lock, so it
    commits atomically with the issuance's first token, or not at all.
    Returns how many."""
    result = session.execute(
        delete(PasswordResetToken)
        .where(PasswordResetToken.user_id == user_id, PasswordResetToken.intent_id != intent_id,
               PasswordResetToken.consumed_at.is_(None))
        .execution_options(synchronize_session=False)
    )
    return result.rowcount


_MESSAGE_BUILDERS = {
    SecurityEmailPurpose.EMAIL_VERIFICATION: build_verification_email,
    SecurityEmailPurpose.PASSWORD_RESET: build_password_reset_email,
}


def build_message(attempt: PreparedAttempt) -> SecurityEmailMessage:
    """The purpose's message for a claimed attempt, built in memory."""
    return _MESSAGE_BUILDERS[attempt.purpose](attempt.recipient, attempt.token)


# --- T2: record the provider's answer --------------------------------------------

def record_outcome(session: Session, intent_id: uuid.UUID, fence: int, result: DeliveryResult, *,
                   now: Optional[datetime] = None) -> AttemptRecord:
    """T2: stage what the provider result means for the intent; the caller
    commits. Locks only the intent row.

    Nothing changes unless the intent is still PENDING (first terminal write
    wins; CANCELLED never becomes SENT, P-9, P-10). ACCEPTED records SENT
    whatever the fence: acceptance is a fact about the issuance, not about
    the lease (P-6a). Every other outcome changes scheduling or failure
    state and is applied only if ``fence`` is still the intent's
    ``attempt_count`` (P-6).
    """
    intent = session.exec(
        select(SecurityEmailIntent).where(SecurityEmailIntent.id == intent_id)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    now = now or utc_now_naive()
    if intent is None or intent.state != PENDING:
        return AttemptRecord.NO_CHANGE
    if result.outcome == DeliveryOutcome.ACCEPTED:
        finish_intent(intent, SecurityEmailIntentState.SENT, now)
        record = AttemptRecord.SENT
    elif intent.attempt_count != fence:
        return AttemptRecord.NO_CHANGE
    elif result.outcome == DeliveryOutcome.PERMANENT:
        finish_intent(intent, SecurityEmailIntentState.FAILED, now, SecurityEmailFailureClass.PERMANENT)
        record = AttemptRecord.FAILED
    else:  # RETRYABLE or UNKNOWN: retry the same intent, the same issuance
        retry_at = now + retry_delay(fence)
        if fence >= get_settings().SECURITY_EMAIL_MAX_ATTEMPTS or retry_at >= intent.send_deadline:
            finish_intent(intent, SecurityEmailIntentState.FAILED, now, SecurityEmailFailureClass.RETRIES_EXHAUSTED)
            record = AttemptRecord.FAILED
        else:
            intent.next_attempt_at = retry_at
            record = AttemptRecord.RETRY_SCHEDULED
    session.add(intent)
    session.flush()
    return record


# --- One attempt, end to end ----------------------------------------------------------

def process_intent(engine: Engine, provider: SecurityEmailProvider, intent_id: uuid.UUID, user_id: uuid.UUID, *,
                   now: Optional[datetime] = None) -> ProcessResult:
    """Run one attempt for one intent: T1, then the provider with nothing
    open or locked, then T2."""
    try:
        with Session(engine) as session:
            attempt = prepare_attempt(session, intent_id, user_id, now=now)
            session.commit()
    except Exception as exc:
        # The commit failed or its outcome is unknown. The plaintext token is
        # dropped unsent (P-4); if T1 did commit, its lease expires and a later
        # attempt sends a fresh token for the same issuance.
        logger.warning("security_email.attempt_discarded intent=%s error=%s", intent_id, type(exc).__name__)
        return ProcessResult.DISCARDED
    if attempt is None:
        return ProcessResult.SKIPPED

    # The token's digest is durably committed: only now may the plaintext
    # become an email (P-4).
    message = build_message(attempt)
    timeout = get_settings().SECURITY_EMAIL_PROVIDER_TIMEOUT_SECONDS
    started = time.monotonic()
    try:
        # The adapter enforces the bound on its own I/O (P-7); the worker
        # only passes it and watches for adapters that break it.
        result = provider.send(message, timeout=timeout)
    except Exception as exc:  # a provider that broke its contract: it may have sent
        logger.warning("security_email.provider_error intent=%s attempt=%d error=%s",
                       attempt.intent_id, attempt.fence, type(exc).__name__)
        result = DeliveryResult(DeliveryOutcome.UNKNOWN, "provider_exception")
    del message
    elapsed = time.monotonic() - started
    if elapsed > timeout:
        # A contract breach, not a delivery outcome: the result is recorded as
        # classified. T2's fence keeps a late answer from touching a newer
        # attempt; past the lease, a duplicate email is possible (D-51).
        logger.warning("security_email.provider_overran intent=%s attempt=%d elapsed=%.1fs timeout=%ss",
                       attempt.intent_id, attempt.fence, elapsed, timeout)

    with Session(engine) as session:
        record = record_outcome(session, attempt.intent_id, attempt.fence, result, now=now)
        session.commit()
    logger.info("security_email.attempt intent=%s attempt=%d outcome=%s reason=%s recorded=%s",
                attempt.intent_id, attempt.fence, result.outcome.value, result.reason or "-", record.value)
    return ProcessResult(record.value)


def process_due_intents(engine: Engine, provider: SecurityEmailProvider, *, now: Optional[datetime] = None,
                        limit: Optional[int] = None) -> list[ProcessResult]:
    """One pass: process up to ``limit`` due intents, one attempt each. An
    attempt whose T2 fails is left to its lease (at-least-once)."""
    with Session(engine) as session:
        due = due_intents(session, now=now or utc_now_naive(),
                          limit=limit or get_settings().SECURITY_EMAIL_BATCH_SIZE)
    results = []
    for intent_id, user_id in due:
        try:
            results.append(process_intent(engine, provider, intent_id, user_id, now=now))
        except Exception as exc:
            logger.warning("security_email.attempt_error intent=%s error=%s", intent_id, type(exc).__name__)
    return results


def run_worker(engine: Engine, provider: SecurityEmailProvider, stop: threading.Event, *,
               poll_interval: Optional[float] = None) -> None:
    """Process due intents until ``stop`` is set, waiting ``poll_interval``
    seconds whenever a pass finds nothing. Any number of workers may run at
    once, in any processes: T1 serialises them per identity and intent."""
    interval = poll_interval or get_settings().SECURITY_EMAIL_POLL_INTERVAL_SECONDS
    while not stop.is_set():
        try:
            busy = bool(process_due_intents(engine, provider))
        except Exception as exc:  # e.g. the database is unreachable: wait and try again
            logger.warning("security_email.pass_error error=%s", type(exc).__name__)
            busy = False
        if not busy:
            stop.wait(interval)
