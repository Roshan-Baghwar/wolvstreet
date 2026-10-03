"""Server-managed Layer 1 sessions (architecture §7; D-04, D-16, D-29, D-35
to D-39).

The only Layer 1 browser authentication (Phase 03B, D-39, D-43): login
creates sessions, ``current_session`` (app/core/deps.py) resolves and renews
them on every authenticated request, and logout revokes them. Built in Phase
03A, activated in 03B.

Token
    ``generate_session_token`` returns a fresh 256-bit secret
    (``secrets.token_urlsafe(32)``: exactly 43 base64url characters). Only its
    lowercase hex SHA-256 digest is stored. Anything that is not a canonical
    43-character token is rejected before hashing or database access.

Validity (checked on every use, from current database state)
    revoked_at IS NULL
    AND now < absolute_expires_at                       (90 days, never extended)
    AND now < last_seen_at + idle timeout(current roles) (30 days; ADMIN 12 hours)
    AND identity is ACTIVE with a verified email address

Serialization anchor (D-36, D-39)
    The ``UserAccount`` row serialises everything that can invalidate
    authentication. Session creation re-reads it ``FOR SHARE`` after password
    verification; operations that invalidate authentication (password change
    or reset, suspend, deactivate, ADMIN grant or removal) lock it
    ``FOR UPDATE`` with ``lock_identity`` and revoke sessions in the same
    transaction. Whichever commits first, no session survives that the later
    state does not allow.

Nothing here commits: callers own the transaction, and keep the ones that
take locks short. Timestamps are naive UTC (app/core/time.py).
"""
import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Iterable, Optional

from sqlalchemy import delete, or_, update
from sqlalchemy.orm import joinedload
from sqlmodel import Session, select

from app.core.time import utc_now_naive
from app.models import AccountStatus, AuthSession, IdentityRole, SessionRevocationReason, UserAccount


SESSION_ABSOLUTE_LIFETIME = timedelta(days=90)        # D-16
SESSION_IDLE_TIMEOUT = timedelta(days=30)             # D-16
ADMIN_SESSION_IDLE_TIMEOUT = timedelta(hours=12)      # D-15, D-16
SESSION_RENEWAL_INTERVAL = timedelta(minutes=5)       # D-37
SESSION_RETENTION = timedelta(days=30)                # D-38
SESSION_CLEANUP_BATCH_SIZE = 1000

# secrets.token_urlsafe(32): 32 random bytes as unpadded base64url. 256 bits
# need 43 characters; the last one carries only two bits, so it is one of
# 16 characters. Accepting only this canonical form means one secret has
# exactly one spelling.
_TOKEN_BYTES = 32
SESSION_TOKEN_LENGTH = 43
_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]")


# --- Token ----------------------------------------------------------------------

def generate_session_token() -> str:
    """A fresh 256-bit session secret. Never log or persist it."""
    return secrets.token_urlsafe(_TOKEN_BYTES)


def is_well_formed_session_token(token: object) -> bool:
    """True only for a canonical 43-character base64url token. Checks the
    type and length before matching, so oversized input costs nothing."""
    return (isinstance(token, str) and len(token) == SESSION_TOKEN_LENGTH
            and _TOKEN_PATTERN.fullmatch(token) is not None)


def session_token_digest(token: str) -> str:
    """Lowercase hex SHA-256 of a well-formed token: the stored ``token_hash``.

    The token is uniformly random with 256 bits of entropy, so an unsalted
    digest cannot be reversed or brute-forced; no slow hash, salt or pepper.
    """
    if not is_well_formed_session_token(token):
        raise ValueError("Malformed session token.")
    return hashlib.sha256(token.encode("ascii")).hexdigest()


# --- Validity -------------------------------------------------------------------

def idle_timeout_for(roles: Iterable[IdentityRole]) -> timedelta:
    """The idle timeout for an identity holding ``roles`` right now (D-16)."""
    return ADMIN_SESSION_IDLE_TIMEOUT if IdentityRole.ADMIN in set(roles) else SESSION_IDLE_TIMEOUT


def _naive_utc(now: Optional[datetime]) -> datetime:
    if now is None:
        return utc_now_naive()
    if now.tzinfo is not None:
        raise ValueError("Session timestamps are naive UTC.")
    return now


def session_is_valid(auth_session: AuthSession, user: UserAccount, *, now: datetime) -> bool:
    """The complete server-side validity rule. ``user`` must be the session's
    identity, read from the database in the current state."""
    now = _naive_utc(now)
    return (
        auth_session.user_id == user.id
        and auth_session.revoked_at is None
        and now < auth_session.absolute_expires_at
        and now < auth_session.last_seen_at + idle_timeout_for(user.roles)
        and user.status == AccountStatus.ACTIVE
        and user.email_verified_at is not None
    )


# --- Serialization anchor -------------------------------------------------------

def lock_identity(db: Session, user_id: uuid.UUID) -> Optional[UserAccount]:
    """Lock the identity row ``FOR UPDATE`` and return it freshly read (None if
    it does not exist).

    Every operation that can invalidate authentication takes this lock first,
    then changes the identity (credential, state or ADMIN role) and revokes
    sessions in the same transaction. It waits for any session creation that
    holds the row ``FOR SHARE``, and session creation waits for it.
    """
    return db.exec(
        select(UserAccount).where(UserAccount.id == user_id)
        .with_for_update().execution_options(populate_existing=True)
    ).first()


# --- Creation -------------------------------------------------------------------

class SessionNotCreated(Exception):
    """The identity no longer permits the session the caller authenticated
    for: it is gone, not ACTIVE, unverified, or its credential changed after
    the password was verified. Deliberately one error for every case."""


@dataclass(frozen=True)
class IssuedSession:
    """A newly created session. ``token`` is the only copy of the secret: it
    goes to the session cookie and nowhere else (it is excluded from repr)."""

    session_id: uuid.UUID
    user_id: uuid.UUID
    absolute_expires_at: datetime
    token: str = field(repr=False)


def create_session(
    db: Session, *, user_id: uuid.UUID, verified_password_hash: str, now: Optional[datetime] = None,
) -> IssuedSession:
    """Stage a new session for an identity whose password the caller has
    just verified; the caller commits (D-39).

    Protocol: verify the password (Argon2id) *before* any transaction takes a
    lock, then call this in a short transaction and commit at once. It
    re-reads the identity ``FOR SHARE`` and creates the session only if the
    identity is still ACTIVE and verified and its stored credential is still
    ``verified_password_hash`` -- the hash the password was verified against
    (or, when the caller staged a credential replacement or a new credential
    in this transaction, that new hash). Otherwise raises
    ``SessionNotCreated`` and stages nothing.

    The share lock is held until commit, so a concurrent credential, state or
    ADMIN-role change (which locks the row ``FOR UPDATE``) either commits
    first -- and this call refuses -- or waits for this commit and then
    revokes the new session. (The foreign key's implicit ``KEY SHARE`` lock
    is not enough: it is taken only at insert, after the checks, so a change
    committing in between would leave a session created from stale state.)
    """
    now = _naive_utc(now)
    user = db.exec(
        select(UserAccount).where(UserAccount.id == user_id)
        .with_for_update(read=True).execution_options(populate_existing=True)
    ).first()
    if (user is None or user.status != AccountStatus.ACTIVE or user.email_verified_at is None
            or not secrets.compare_digest(user.hashed_password.encode(), verified_password_hash.encode())):
        raise SessionNotCreated()
    token = generate_session_token()
    auth_session = AuthSession(user_id=user.id, token_hash=session_token_digest(token), created_at=now,
                               last_seen_at=now, absolute_expires_at=now + SESSION_ABSOLUTE_LIFETIME)
    db.add(auth_session)
    db.flush()
    return IssuedSession(session_id=auth_session.id, user_id=user.id,
                         absolute_expires_at=auth_session.absolute_expires_at, token=token)


# --- Resolution and renewal -----------------------------------------------------

@dataclass(frozen=True)
class ResolvedSession:
    """A valid session, its identity, and the identity's roles as of the
    same database snapshot that proved the session valid.

    Authorization must use ``roles``. ``user.roles`` is the same set until
    the ORM reloads it (for example after a commit expires ``user``), and a
    reload reads a later snapshot -- possibly roles granted after this
    session was revoked (D-36)."""

    auth_session: AuthSession
    user: UserAccount
    roles: frozenset[IdentityRole]


def resolve_session(db: Session, token: object, *, now: Optional[datetime] = None) -> Optional[ResolvedSession]:
    """The valid session and identity for ``token``, else None.

    Malformed tokens are refused without hashing or database access. Unknown,
    revoked, expired (absolute or idle) and inactive or unverified identities
    all give None: callers must not tell them apart. Database errors
    propagate -- an unavailable database is not an invalid session. Reads
    only; renewal is ``renew_session``.

    The session, the identity and its roles are read by ONE statement, so
    under READ COMMITTED they come from one snapshot. An ADMIN grant or
    removal changes roles and revokes sessions in one transaction (D-36):
    this read sees either both or neither, never an unrevoked session
    together with post-change roles. (``role_grants`` is ``selectin`` by
    default -- a second statement with a newer snapshot -- so it is joined
    here instead.)
    """
    now = _naive_utc(now)
    if not is_well_formed_session_token(token):
        return None
    row = db.exec(
        select(AuthSession, UserAccount).join(UserAccount, UserAccount.id == AuthSession.user_id)
        .where(AuthSession.token_hash == session_token_digest(token))
        .options(joinedload(UserAccount.role_grants))
        .execution_options(populate_existing=True)
    ).unique().first()
    if row is None:
        return None
    auth_session, user = row
    roles = frozenset(user.roles)  # loaded by the statement above; no further SQL
    if not session_is_valid(auth_session, user, now=now):
        return None
    return ResolvedSession(auth_session=auth_session, user=user, roles=roles)


def renewal_due(auth_session: AuthSession, *, now: datetime) -> bool:
    """Whether authenticated activity at ``now`` should advance ``last_seen_at``
    (at most once per ``SESSION_RENEWAL_INTERVAL``, D-37)."""
    return auth_session.last_seen_at <= _naive_utc(now) - SESSION_RENEWAL_INTERVAL


def renew_session(db: Session, session_id: uuid.UUID, *, now: Optional[datetime] = None) -> bool:
    """Record authenticated activity (D-35, D-37): advance ``last_seen_at`` to
    ``now`` if at least five minutes have passed. Returns whether it did.

    Call only after ``resolve_session`` accepted the session in this request,
    and commit at once in a short transaction of its own, so the row lock is
    not held for the rest of the request. One conditional UPDATE: it never
    touches the revocation columns or ``absolute_expires_at``, and never
    matches a revoked or absolutely expired session -- if a revocation
    commits first, this updates nothing and the session stays revoked. The
    ``last_seen_at`` condition keeps the value monotonic (it only moves to a
    later ``now``) and makes concurrent renewals in one interval write once.
    """
    now = _naive_utc(now)
    result = db.execute(
        update(AuthSession)
        .where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None),
               AuthSession.absolute_expires_at > now, AuthSession.last_seen_at <= now - SESSION_RENEWAL_INTERVAL)
        .values(last_seen_at=now)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


# --- Revocation -----------------------------------------------------------------

def revoke_session(db: Session, session_id: uuid.UUID, reason: SessionRevocationReason,
                   *, now: Optional[datetime] = None) -> bool:
    """Revoke one session (e.g. logout). Returns whether this call revoked it;
    an already revoked session keeps its original time and reason."""
    now = _naive_utc(now)
    result = db.execute(
        update(AuthSession)
        .where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now, revoked_reason=SessionRevocationReason(reason).value)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def revoke_session_by_token(db: Session, token: object, reason: SessionRevocationReason,
                            *, now: Optional[datetime] = None) -> bool:
    """Revoke the session that ``token`` names, valid or not (logout of an
    already expired session still marks it revoked). Returns whether this call
    revoked it; unknown, malformed and already revoked tokens change nothing."""
    now = _naive_utc(now)
    if not is_well_formed_session_token(token):
        return False
    result = db.execute(
        update(AuthSession)
        .where(AuthSession.token_hash == session_token_digest(token), AuthSession.revoked_at.is_(None))
        .values(revoked_at=now, revoked_reason=SessionRevocationReason(reason).value)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def revoke_all_sessions(db: Session, user_id: uuid.UUID, reason: SessionRevocationReason,
                        *, now: Optional[datetime] = None) -> int:
    """Revoke every unrevoked session of an identity in one UPDATE; returns
    how many. Rows are kept (cleanup deletes them later).

    Used by sign-out-everywhere, password change and reset, suspension,
    deactivation and ADMIN grant or removal. Run it after ``lock_identity``
    in the transaction that makes the change, so a session created
    concurrently is either refused or revoked here.
    """
    now = _naive_utc(now)
    result = db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now, revoked_reason=SessionRevocationReason(reason).value)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount


# --- Cleanup (D-38) -------------------------------------------------------------

def delete_stale_sessions(db: Session, *, now: Optional[datetime] = None,
                          limit: int = SESSION_CLEANUP_BATCH_SIZE) -> int:
    """Delete at most ``limit`` sessions that ended more than
    ``SESSION_RETENTION`` ago; returns how many. The caller commits, and
    repeats with a fresh transaction per batch until it returns 0.

    Housekeeping only: validity never depends on it, and it never runs during
    authentication. A session ended when it was revoked, reached its
    absolute expiry, or went idle; idle expiry is taken at the longest idle
    timeout, so a session is never deleted before it can have ended.
    """
    now = _naive_utc(now)
    if limit <= 0:
        raise ValueError("limit must be positive.")
    cutoff = now - SESSION_RETENTION
    stale = (
        select(AuthSession.id)
        .where(or_(AuthSession.revoked_at < cutoff,
                   AuthSession.absolute_expires_at < cutoff,
                   AuthSession.last_seen_at < cutoff - max(SESSION_IDLE_TIMEOUT, ADMIN_SESSION_IDLE_TIMEOUT)))
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    ids = list(db.exec(stale).all())
    if not ids:
        return 0
    db.execute(delete(AuthSession).where(AuthSession.id.in_(ids)).execution_options(synchronize_session=False))
    return len(ids)
