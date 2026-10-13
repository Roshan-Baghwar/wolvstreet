"""Login abuse control (architecture D-41, §11.1 item 8).

Every login attempt is counted *before* the password is verified, in an
independent short transaction that the caller commits at once -- before
Argon2id runs and before the ``UserAccount`` serialization transaction
begins -- so the outcome of authentication can never roll a counter back:

    request → origin guard → record_login_attempt + COMMIT → allowed?
            → Argon2id verification → UserAccount transaction → session

Two fixed-window counters:

    client IP                                 LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP
    client IP + normalised login identifier   LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER

The IP counter is atomically incremented first. If it is over its limit, the
attempt is refused (429) without allocating or updating an identifier counter.
Otherwise, the identifier counter is incremented and can independently refuse
the attempt. This caps distinct identifier rows admitted for one IP in one
window at the configured per-IP limit, even when requests race; the IP upsert
serializes those requests in PostgreSQL. There is no identifier-only counter,
so nobody can lock a victim out from elsewhere, and no permanent lockout: a
window simply ends. Counters are named by an HMAC-SHA256 under
``LOGIN_THROTTLE_SECRET`` of a canonical key; the client IP comes from
trusted-proxy handling (app/core/client_ip.py), IPv6 grouped by /64. Each
counter is one atomic upsert. Cleanup is housekeeping only.

Authenticated password change (Phase 03C) reuses the same counters table,
secret, window and transaction boundary for its current-password check: one
counter per identity (``record_password_change_attempt``), counted and
committed before Argon2id and never under the identity lock. Only a holder of
a valid session for the identity can count against it, and a window ends, so
it cannot become a permanent lockout.

Email verification (D-53) also verifies a password -- the pending identity's
current candidate credential -- so it follows the same pattern: one counter
per client IP (``record_email_verification_attempt``), counted and committed
before Argon2id and before the identity serialization transaction.

Registration (D-50 request-level limit) screens and hashes a password too:
one counter per client IP (``record_registration_attempt``), counted and
committed before the request is validated, screened or hashed. It never
depends on whether the address has an identity.

Password reset (D-10) has two counters, each per client IP and committed
before any identity work: reset requests (``record_password_reset_request_attempt``),
before the address is looked up, and reset completions
(``record_password_reset_attempt``), before the token is read or the new
password is screened and hashed. Neither is keyed by address or identity,
so a refusal says nothing about any account.
"""
import hashlib
import hmac
import math
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import case, delete
from sqlalchemy.dialects import postgresql, sqlite
from sqlmodel import Session, select

from app.core.client_ip import throttle_subject
from app.core.config import Settings, get_settings
from app.core.time import utc_now_naive
from app.models import LoginThrottle


LOGIN_THROTTLE_CLEANUP_BATCH_SIZE = 1000


@dataclass(frozen=True)
class ThrottleDecision:
    allowed: bool
    retry_after_seconds: int = 0


def throttle_key_digest(secret: str, *parts: str) -> str:
    """Lowercase hex HMAC-SHA256 of the NUL-joined key parts."""
    return hmac.new(secret.encode(), "\x00".join(parts).encode(), hashlib.sha256).hexdigest()


def login_throttle_counters(settings: Settings, *, client_ip: str, identifier: str) -> list[tuple[str, int]]:
    """The IP (first) and IP+identifier (second) counter keys and limits.

    The IP-first order is security-significant: its atomic upsert serializes
    requests sharing a client subject and gates allocation of identifier
    counters. ``identifier`` is normalized exactly as account lookup is.
    """
    subject = throttle_subject(client_ip)
    secret = settings.LOGIN_THROTTLE_SECRET
    return [
        (throttle_key_digest(secret, "login", "ip", subject), settings.LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP),
        (throttle_key_digest(secret, "login", "ip+identifier", subject, identifier),
         settings.LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER),
    ]


def password_change_throttle_key(settings: Settings, *, user_id: uuid.UUID) -> str:
    """The per-identity current-password counter key (its own namespace,
    distinct from every login key)."""
    return throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "password-change", "identity", str(user_id))


def email_verification_throttle_key(settings: Settings, *, client_ip: str) -> str:
    """The per-client-IP email verification counter key (its own namespace)."""
    return throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "verify-email", "ip", throttle_subject(client_ip))


def registration_throttle_key(settings: Settings, *, client_ip: str) -> str:
    """The per-client-IP registration counter key (its own namespace)."""
    return throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "register", "ip", throttle_subject(client_ip))


def verification_resend_throttle_key(settings: Settings, *, client_ip: str) -> str:
    """The per-client-IP verification-email resend counter key (its own namespace)."""
    return throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "resend-verification", "ip",
                               throttle_subject(client_ip))


def password_reset_request_throttle_key(settings: Settings, *, client_ip: str) -> str:
    """The per-client-IP password-reset request counter key (its own namespace)."""
    return throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "password-reset-request", "ip",
                               throttle_subject(client_ip))


def password_reset_throttle_key(settings: Settings, *, client_ip: str) -> str:
    """The per-client-IP password-reset completion counter key (its own namespace)."""
    return throttle_key_digest(settings.LOGIN_THROTTLE_SECRET, "password-reset", "ip", throttle_subject(client_ip))


def _upsert(db: Session):
    return postgresql.insert if db.get_bind().dialect.name == "postgresql" else sqlite.insert


def _increment(db: Session, key_hash: str, *, now: datetime, window: timedelta) -> tuple[int, datetime]:
    """Count one attempt on ``key_hash``; returns (attempts in window, window start)."""
    table = LoginThrottle.__table__
    ended = table.c.window_started_at <= now - window
    statement = (
        _upsert(db)(table).values(key_hash=key_hash, window_started_at=now, attempts=1)
        .on_conflict_do_update(index_elements=[table.c.key_hash], set_={
            "attempts": case((ended, 1), else_=table.c.attempts + 1),
            "window_started_at": case((ended, now), else_=table.c.window_started_at),
        })
        .returning(table.c.attempts, table.c.window_started_at)
    )
    attempts, started = db.execute(statement).one()
    return attempts, started


def _refused(started: datetime, window: timedelta, now: datetime) -> ThrottleDecision:
    return ThrottleDecision(allowed=False, retry_after_seconds=max(math.ceil((started + window - now).total_seconds()), 1))


def record_login_attempt(db: Session, *, client_ip: str, identifier: str, now: Optional[datetime] = None,
                         settings: Optional[Settings] = None) -> ThrottleDecision:
    """Count this attempt and decide whether it may proceed to password
    verification. Stages the counters; the caller commits immediately, in a
    transaction of its own, whatever the decision."""
    settings = settings or get_settings()
    now = now or utc_now_naive()
    window = timedelta(seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS)
    (ip_key, ip_limit), (identifier_key, identifier_limit) = login_throttle_counters(
        settings, client_ip=client_ip, identifier=identifier)

    # Every request takes the same per-IP row lock first. PostgreSQL's atomic
    # upsert serializes concurrent requests from this subject through commit;
    # once the count exceeds the limit, no request can allocate a fresh
    # attacker-controlled identifier row for this window.
    attempts, started = _increment(db, ip_key, now=now, window=window)
    if attempts > ip_limit:
        return _refused(started, window, now)

    attempts, started = _increment(db, identifier_key, now=now, window=window)
    if attempts > identifier_limit:
        return _refused(started, window, now)
    return ThrottleDecision(allowed=True)


def record_password_change_attempt(db: Session, *, user_id: uuid.UUID, now: Optional[datetime] = None,
                                   settings: Optional[Settings] = None) -> ThrottleDecision:
    """Count one current-password check for ``user_id`` and decide whether
    it may proceed to verification. Like ``record_login_attempt``: stages the
    counter, and the caller commits at once, in a transaction of its own,
    whatever the decision. Successful attempts count too."""
    settings = settings or get_settings()
    now = now or utc_now_naive()
    window = timedelta(seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS)
    attempts, started = _increment(db, password_change_throttle_key(settings, user_id=user_id), now=now, window=window)
    if attempts > settings.PASSWORD_CHANGE_THROTTLE_MAX_ATTEMPTS:
        return _refused(started, window, now)
    return ThrottleDecision(allowed=True)


def record_email_verification_attempt(db: Session, *, client_ip: str, now: Optional[datetime] = None,
                                      settings: Optional[Settings] = None) -> ThrottleDecision:
    """Count one email verification attempt from ``client_ip`` and decide
    whether it may proceed to verification. Like ``record_login_attempt``:
    stages the counter, and the caller commits at once, in a transaction of
    its own, whatever the decision. Successful attempts count too."""
    settings = settings or get_settings()
    now = now or utc_now_naive()
    window = timedelta(seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS)
    attempts, started = _increment(db, email_verification_throttle_key(settings, client_ip=client_ip),
                                   now=now, window=window)
    if attempts > settings.EMAIL_VERIFICATION_THROTTLE_MAX_ATTEMPTS_PER_IP:
        return _refused(started, window, now)
    return ThrottleDecision(allowed=True)


def record_registration_attempt(db: Session, *, client_ip: str, now: Optional[datetime] = None,
                                settings: Optional[Settings] = None) -> ThrottleDecision:
    """Count one registration request from ``client_ip`` and decide whether it
    may proceed to validation and password hashing. Like
    ``record_login_attempt``: stages the counter, and the caller commits at
    once, in a transaction of its own, whatever the decision."""
    settings = settings or get_settings()
    now = now or utc_now_naive()
    window = timedelta(seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS)
    attempts, started = _increment(db, registration_throttle_key(settings, client_ip=client_ip), now=now, window=window)
    if attempts > settings.REGISTRATION_THROTTLE_MAX_ATTEMPTS_PER_IP:
        return _refused(started, window, now)
    return ThrottleDecision(allowed=True)


def record_verification_resend_attempt(db: Session, *, client_ip: str, now: Optional[datetime] = None,
                                       settings: Optional[Settings] = None) -> ThrottleDecision:
    """Count one verification-email resend request from ``client_ip`` and
    decide whether it may proceed to the identity (D-50 request-level limit,
    independent of the per-identity cooldown and budget). Like
    ``record_login_attempt``: stages the counter, and the caller commits at
    once, in a transaction of its own, whatever the decision."""
    settings = settings or get_settings()
    now = now or utc_now_naive()
    window = timedelta(seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS)
    attempts, started = _increment(db, verification_resend_throttle_key(settings, client_ip=client_ip),
                                   now=now, window=window)
    if attempts > settings.RESEND_VERIFICATION_THROTTLE_MAX_ATTEMPTS_PER_IP:
        return _refused(started, window, now)
    return ThrottleDecision(allowed=True)


def record_password_reset_request_attempt(db: Session, *, client_ip: str, now: Optional[datetime] = None,
                                          settings: Optional[Settings] = None) -> ThrottleDecision:
    """Count one password-reset request from ``client_ip`` and decide whether
    it may proceed to the identity (D-10; independent of the per-identity
    cooldown and budget). Like ``record_login_attempt``: stages the counter,
    and the caller commits at once, in a transaction of its own, whatever the
    decision."""
    settings = settings or get_settings()
    now = now or utc_now_naive()
    window = timedelta(seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS)
    attempts, started = _increment(db, password_reset_request_throttle_key(settings, client_ip=client_ip),
                                   now=now, window=window)
    if attempts > settings.PASSWORD_RESET_REQUEST_THROTTLE_MAX_ATTEMPTS_PER_IP:
        return _refused(started, window, now)
    return ThrottleDecision(allowed=True)


def record_password_reset_attempt(db: Session, *, client_ip: str, now: Optional[datetime] = None,
                                  settings: Optional[Settings] = None) -> ThrottleDecision:
    """Count one password-reset completion from ``client_ip`` and decide
    whether it may proceed to the token and the new password. Like
    ``record_login_attempt``: stages the counter, and the caller commits at
    once, in a transaction of its own, whatever the decision. Successful
    attempts count too."""
    settings = settings or get_settings()
    now = now or utc_now_naive()
    window = timedelta(seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS)
    attempts, started = _increment(db, password_reset_throttle_key(settings, client_ip=client_ip),
                                   now=now, window=window)
    if attempts > settings.PASSWORD_RESET_THROTTLE_MAX_ATTEMPTS_PER_IP:
        return _refused(started, window, now)
    return ThrottleDecision(allowed=True)


def delete_stale_login_throttles(db: Session, *, now: Optional[datetime] = None,
                                 limit: int = LOGIN_THROTTLE_CLEANUP_BATCH_SIZE,
                                 settings: Optional[Settings] = None) -> int:
    """Delete at most ``limit`` counters whose window has ended; returns how
    many. Deleting one is the same as letting its window end. The caller
    commits, repeating until it returns 0."""
    if limit <= 0:
        raise ValueError("limit must be positive.")
    settings = settings or get_settings()
    now = now or utc_now_naive()
    cutoff = now - timedelta(seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS)
    keys = list(db.exec(
        select(LoginThrottle.key_hash).where(LoginThrottle.window_started_at <= cutoff)
        .limit(limit).with_for_update(skip_locked=True)
    ).all())
    if not keys:
        return 0
    db.execute(delete(LoginThrottle).where(LoginThrottle.key_hash.in_(keys)).execution_options(synchronize_session=False))
    return len(keys)
