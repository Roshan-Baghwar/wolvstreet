"""Login abuse control (architecture D-41, §11.1 item 8).

Every login attempt is counted *before* the password is verified, in an
independent short transaction that the caller commits at once -- before
Argon2id runs and before the ``UserAccount`` serialization transaction
begins -- so the outcome of authentication can never roll a counter back:

    request → origin guard → record_login_attempt + COMMIT → allowed?
            → Argon2id verification → UserAccount transaction → session

Two fixed-window counters per attempt, both incremented every time:

    client IP + normalised login identifier   LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER
    client IP                                 LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP

The attempt is refused (429) while either is over its limit. There is no
identifier-only counter, so nobody can lock a victim out from elsewhere, and
no permanent lockout: a window simply ends. Counters are named by an
HMAC-SHA256 under ``LOGIN_THROTTLE_SECRET`` of a canonical key; the client IP
comes from trusted-proxy handling (app/core/client_ip.py), IPv6 grouped by
/64. Each counter is one atomic upsert, so concurrent attempts never lose a
count, and counters are always touched in the same order, so concurrent
attempts cannot deadlock. Cleanup is housekeeping only.
"""
import hashlib
import hmac
import math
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
    """(key digest, limit) of every counter one attempt increments, in the
    fixed order in which they are written. ``identifier`` is the normalised
    login identifier (the email exactly as account lookup normalises it)."""
    subject = throttle_subject(client_ip)
    secret = settings.LOGIN_THROTTLE_SECRET
    counters = [
        (throttle_key_digest(secret, "login", "ip+identifier", subject, identifier),
         settings.LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER),
        (throttle_key_digest(secret, "login", "ip", subject), settings.LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP),
    ]
    return sorted(counters)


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


def record_login_attempt(db: Session, *, client_ip: str, identifier: str, now: Optional[datetime] = None,
                         settings: Optional[Settings] = None) -> ThrottleDecision:
    """Count this attempt and decide whether it may proceed to password
    verification. Stages the counters; the caller commits immediately, in a
    transaction of its own, whatever the decision."""
    settings = settings or get_settings()
    now = now or utc_now_naive()
    window = timedelta(seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS)
    retry_after = 0
    for key_hash, limit in login_throttle_counters(settings, client_ip=client_ip, identifier=identifier):
        attempts, started = _increment(db, key_hash, now=now, window=window)
        if attempts > limit:
            retry_after = max(retry_after, math.ceil((started + window - now).total_seconds()), 1)
    return ThrottleDecision(allowed=retry_after == 0, retry_after_seconds=retry_after)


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
