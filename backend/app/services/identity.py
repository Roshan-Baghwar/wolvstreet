"""Identity provisioning, public registration, email verification and
credential verification.

This module knows about identities, credentials and roles only. It must not
decide Academy, Lab, Floor or Mind participation.
"""
import hashlib
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Iterable, Optional

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlmodel import Session, select

from app.core.passwords import hash_password
from app.core.time import utc_now_naive
from app.models import AccountStatus, EmailVerificationToken, IdentityRole, SessionRevocationReason, UserAccount, UserRole
from app.services.auth_sessions import (
    IssuedSession,
    create_session,
    lock_identity,
    revoke_all_sessions,
    revoke_session,
)
from app.services.credentials import (
    PasswordRejected,
    assess_new_password,
    hash_new_password,
    set_password,
    stage_credential_upgrade,
    store_new_password,
    verify_credential,
)
from app.services.credentials.breach import BreachedPasswordChecker


_EMAIL = TypeAdapter(EmailStr)


def normalise_email(email: str) -> str:
    return email.strip().lower()


def validated_email(email: str) -> str:
    """Normalised, syntactically valid, deliverable-looking address; ValueError otherwise.

    Applied when provisioning identities. Stored rows are not re-validated on
    read: historical/verifier rows (e.g. ``@example.invalid``) must not break
    authentication or /auth/me.
    """
    return normalise_email(str(_EMAIL.validate_python(normalise_email(email))))


def find_user_by_email(session: Session, email: str) -> Optional[UserAccount]:
    return session.exec(select(UserAccount).where(UserAccount.email == normalise_email(email))).first()


def create_user(
    session: Session,
    *,
    email: str,
    password: str,
    full_name: str,
    roles: Iterable[IdentityRole] = (),
    email_verified: bool = True,
) -> UserAccount:
    """Stage a new identity (and any roles) on ``session``; the caller commits.

    No role is implied: an identity created without ``roles`` holds none, and
    ADMIN is only ever granted when explicitly requested. Identities
    provisioned by an operator are vouched for by that operator and start
    verified and ACTIVE; public registration passes ``email_verified=False``,
    which stages a PENDING_VERIFICATION identity.

    ``password`` is hashed as given; callers accepting a user-chosen password
    run ``assess_new_password`` first.
    """
    user = UserAccount(email=validated_email(email), full_name=full_name.strip(),
                       status=AccountStatus.ACTIVE if email_verified else AccountStatus.PENDING_VERIFICATION,
                       email_verified_at=utc_now_naive() if email_verified else None)
    set_password(user, password)
    user.role_grants = [UserRole(role=role) for role in dict.fromkeys(roles)]
    session.add(user)
    return user


# --- Authentication-affecting changes --------------------------------------------
#
# Each of these locks the identity row (the authentication serialization
# anchor, D-36/D-39; app/services/auth_sessions.py) before changing it, and
# revokes the identity's sessions in the same transaction when the change
# invalidates them. They stage; the caller commits.

def _locked(session: Session, user_id) -> UserAccount:
    user = lock_identity(session, user_id)
    if user is None:
        raise LookupError("Identity not found.")
    return user


def grant_role(session: Session, user: UserAccount, role: IdentityRole, *, now: Optional[datetime] = None) -> None:
    """Grant ``role``. Granting ADMIN shortens the idle timeout and raises
    privilege, so it revokes every session: the identity signs in afresh (D-36)."""
    user = _locked(session, user.id)
    if role in user.roles:
        return
    user.role_grants.append(UserRole(role=role))
    session.add(user)
    if role == IdentityRole.ADMIN:
        revoke_all_sessions(session, user.id, SessionRevocationReason.PRIVILEGE_CHANGE, now=now)


def revoke_role(session: Session, user: UserAccount, role: IdentityRole, *, now: Optional[datetime] = None) -> None:
    """Remove ``role``. Removing ADMIN revokes every session (D-36)."""
    user = _locked(session, user.id)
    if role not in user.roles:
        return
    user.role_grants = [grant for grant in user.role_grants if grant.role != role]
    session.add(user)
    if role == IdentityRole.ADMIN:
        revoke_all_sessions(session, user.id, SessionRevocationReason.PRIVILEGE_CHANGE, now=now)


class IdentityTransitionError(ValueError):
    """The lifecycle transition is not defined from the identity's current state (§5.1)."""


def _transition(session: Session, user_id, source: AccountStatus, target: AccountStatus) -> UserAccount:
    user = _locked(session, user_id)
    if user.status != source:
        raise IdentityTransitionError(f"Only a {source.name} identity can become {target.name}.")
    user.status = target
    session.add(user)
    return user


def suspend_identity(session: Session, user_id, *, now: Optional[datetime] = None) -> UserAccount:
    """ACTIVE -> SUSPENDED, revoking every session in the same transaction (§5.4)."""
    user = _transition(session, user_id, AccountStatus.ACTIVE, AccountStatus.SUSPENDED)
    revoke_all_sessions(session, user.id, SessionRevocationReason.SUSPENDED, now=now)
    return user


def deactivate_identity(session: Session, user_id, *, now: Optional[datetime] = None) -> UserAccount:
    """ACTIVE -> DEACTIVATED, revoking every session in the same transaction (§5.5)."""
    user = _transition(session, user_id, AccountStatus.ACTIVE, AccountStatus.DEACTIVATED)
    revoke_all_sessions(session, user.id, SessionRevocationReason.DEACTIVATED, now=now)
    return user


def restore_identity(session: Session, user_id) -> UserAccount:
    """SUSPENDED -> ACTIVE. Revoked sessions stay revoked: the identity signs in again (§5.6)."""
    return _transition(session, user_id, AccountStatus.SUSPENDED, AccountStatus.ACTIVE)


# --- Login (D-09, D-17, D-39, D-45) ---------------------------------------------
#
#   verify_login        read the identity, END the read transaction, then run
#                       Argon2id with no transaction or lock open
#   establish_session   one short transaction on the serialization anchor:
#                       stage any Argon2id parameter upgrade, re-read the
#                       identity FOR SHARE, insert the session; caller commits
#
# The login route counts the attempt (app/services/login_throttle.py) and
# commits that first, and sets the cookie only after establish_session's
# transaction has committed.


class LoginRefused(Exception):
    """Unknown identity, wrong password, or an identity that may not sign in
    (SUSPENDED, DEACTIVATED). Deliberately one error for every case, so the
    caller cannot tell them apart."""


class EmailVerificationRequired(Exception):
    """The password is correct, but the identity is PENDING_VERIFICATION (D-45).
    Only someone who knows the password learns this; no session is created."""


@dataclass(frozen=True)
class VerifiedLogin:
    """A password verified for an identity that may sign in, as of the read
    that preceded verification; ``establish_session`` re-checks it."""

    user_id: uuid.UUID
    verified_hash: str = field(repr=False)
    replacement_hash: Optional[str] = field(default=None, repr=False)


def verify_login(session: Session, email: str, password: str) -> VerifiedLogin:
    """Verify sign-in credentials. Raises ``LoginRefused`` or
    ``EmailVerificationRequired``; writes nothing.

    The identity is read and the read transaction ended *before* Argon2id runs,
    so no transaction is open while hashing. Ending it rolls back whatever is
    open on ``session``: call this with nothing uncommitted (the login route
    has already committed its throttle counters). A failure costs one Argon2id
    computation whether or not the account exists.
    """
    user = find_user_by_email(session, email)
    snapshot = None if user is None else (user.id, user.hashed_password, user.status, user.email_verified_at)
    session.rollback()  # ends the read; nothing is staged
    check = verify_credential(password, snapshot[1] if snapshot else None)
    if snapshot is None or not check.valid:
        raise LoginRefused()
    user_id, stored_hash, status, email_verified_at = snapshot
    if status == AccountStatus.PENDING_VERIFICATION:
        raise EmailVerificationRequired()
    if status != AccountStatus.ACTIVE or email_verified_at is None:
        raise LoginRefused()
    return VerifiedLogin(user_id=user_id, verified_hash=stored_hash, replacement_hash=check.replacement_hash)


def establish_session(session: Session, verified: VerifiedLogin, *, now: Optional[datetime] = None) -> IssuedSession:
    """Stage the new session for a verified login; the caller commits at once
    and only then hands the token to the browser (D-39).

    Raises ``SessionNotCreated`` if, since verification, the identity stopped
    being ACTIVE and verified or its credential changed.
    """
    credential = stage_credential_upgrade(session, verified.user_id, verified_hash=verified.verified_hash,
                                          replacement_hash=verified.replacement_hash)
    return create_session(session, user_id=verified.user_id, verified_password_hash=credential, now=now)


# --- Authenticated password change (D-10, D-29, D-36, D-39) ----------------------
#
#   prepare_password_change  read the identity, END the read transaction, then
#                            verify the current password, screen the new one
#                            (policy, breached passwords) and hash it -- with
#                            no transaction or lock open
#   apply_password_change    one short transaction on the serialization anchor:
#                            lock the identity FOR UPDATE, re-check it, store
#                            the credential, revoke EVERY session (the current
#                            one included) and create exactly one new session;
#                            caller commits
#
# The route counts the attempt first (record_password_change_attempt, committed
# on its own, D-41) and sets the new session's cookie only after
# apply_password_change's transaction has committed. Identity state, roles,
# participation and email verification are never touched.


class CurrentPasswordIncorrect(Exception):
    """The current password presented with a password change is wrong."""


class PasswordChangeRefused(Exception):
    """The identity no longer permits the change: it is gone, not ACTIVE,
    unverified, its credential or profile changed since the current password
    was verified, or the session making the change has ended meanwhile.
    Nothing is changed. Deliberately one error for every case."""


@dataclass(frozen=True)
class PreparedPasswordChange:
    """A verified current password and a screened, hashed new one, as of the
    read that preceded verification; ``apply_password_change`` re-checks it."""

    user_id: uuid.UUID
    email: str
    full_name: str
    verified_hash: str = field(repr=False)
    new_hash: str = field(repr=False)


def prepare_password_change(session: Session, user_id: uuid.UUID, current_password: str, new_password: str,
                            *, breach_checker: Optional[BreachedPasswordChecker] = None) -> PreparedPasswordChange:
    """Verify ``current_password`` and prepare ``new_password`` for the
    identity ``user_id``. Raises ``CurrentPasswordIncorrect``,
    ``PasswordRejected`` (policy, D-08/D-21) or ``PasswordChangeRefused``;
    writes nothing.

    As in ``verify_login``, the identity is read and the read transaction ended
    *before* any Argon2id computation or breached-password lookup, so nothing
    is open or locked meanwhile: call it with nothing uncommitted (the route has
    already committed its throttle counter).
    """
    user = session.exec(
        select(UserAccount).where(UserAccount.id == user_id).execution_options(populate_existing=True)
    ).first()
    snapshot = None if user is None else (user.hashed_password, user.status, user.email_verified_at,
                                          user.email, user.full_name)
    session.rollback()  # ends the read; nothing is staged
    check = verify_credential(current_password, snapshot[0] if snapshot else None)
    if snapshot is None or snapshot[1] != AccountStatus.ACTIVE or snapshot[2] is None:
        raise PasswordChangeRefused()
    if not check.valid:
        raise CurrentPasswordIncorrect()
    stored_hash, _, _, email, full_name = snapshot
    assess_new_password(new_password, email=email, full_name=full_name, breach_checker=breach_checker)
    return PreparedPasswordChange(user_id=user_id, email=email, full_name=full_name, verified_hash=stored_hash,
                                  new_hash=hash_new_password(new_password))


def apply_password_change(session: Session, prepared: PreparedPasswordChange, *, current_session_id: uuid.UUID,
                          now: Optional[datetime] = None) -> IssuedSession:
    """Stage the password change and the one session that survives it; the
    caller commits at once and only then hands the token to the browser (D-29).

    Locks the identity ``FOR UPDATE`` (D-36) and re-checks that it is still
    ACTIVE and verified, with the credential that was verified and the email
    and name the new password was screened against. Then revokes the session
    making the change -- which must still be unrevoked, so a concurrent logout
    or revocation wins -- and every other session (``PASSWORD_CHANGE``),
    stores the new credential and creates exactly one new session. Raises
    ``PasswordChangeRefused`` otherwise; the caller rolls back.
    """
    user = lock_identity(session, prepared.user_id)
    if (user is None or user.status != AccountStatus.ACTIVE or user.email_verified_at is None
            or not secrets.compare_digest(user.hashed_password.encode(), prepared.verified_hash.encode())
            or (user.email, user.full_name) != (prepared.email, prepared.full_name)):
        raise PasswordChangeRefused()
    if not revoke_session(session, current_session_id, SessionRevocationReason.PASSWORD_CHANGE, now=now):
        raise PasswordChangeRefused()
    revoke_all_sessions(session, user.id, SessionRevocationReason.PASSWORD_CHANGE, now=now)
    store_new_password(user, prepared.new_hash)
    session.add(user)
    session.flush()
    return create_session(session, user_id=user.id, verified_password_hash=prepared.new_hash, now=now)


# --- Public registration --------------------------------------------------------

FULL_NAME_MAX_LENGTH = 200


class RegistrationError(ValueError):
    """The submitted registration details are not acceptable. The message is
    safe to show: it describes the input, never the state of any account."""


@dataclass(frozen=True)
class Registration:
    """Outcome of ``register_account``.

    ``verification_token`` is the plaintext secret for the (future)
    notification step that emails it; it must never be persisted, logged or
    returned by the API. Both fields are None when the address already
    belongs to an account, which is left untouched.
    """

    user: Optional[UserAccount]
    verification_token: Optional[str]


def register_account(session: Session, *, email: str, password: str, full_name: str) -> Registration:
    """Stage a self-registered identity on ``session``; the caller commits.

    The identity is PENDING_VERIFICATION, so it cannot sign in until its email
    address is verified. It holds no role (the generic MEMBER role is retired)
    and no product participation. An address that already has an
    account yields an empty ``Registration`` after the same password-hashing
    cost, so callers can answer identically either way.
    """
    try:
        email = validated_email(email)
    except (ValueError, ValidationError):
        raise RegistrationError("A valid email address is required.")
    full_name = full_name.strip()
    if not full_name or len(full_name) > FULL_NAME_MAX_LENGTH:
        raise RegistrationError(f"Full name must be 1-{FULL_NAME_MAX_LENGTH} characters.")
    try:
        assess_new_password(password, email=email, full_name=full_name)
    except PasswordRejected as exc:
        raise RegistrationError(str(exc)) from None
    if find_user_by_email(session, email) is not None:
        hash_password(password)
        return Registration(user=None, verification_token=None)
    user = create_user(session, email=email, password=password, full_name=full_name, email_verified=False)
    return Registration(user=user, verification_token=issue_email_verification_token(session, user))


# --- Email verification ---------------------------------------------------------

EMAIL_VERIFICATION_TTL = timedelta(hours=24)


class EmailVerificationFailed(Exception):
    """Unknown, expired or already-used verification token. Deliberately one
    error for every case, so a caller cannot tell them apart."""


def _token_digest(token: str) -> str:
    # The secret carries 256 bits of entropy, so an unsalted SHA-256 digest is
    # sufficient: it cannot be brute-forced back to the secret.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_email_verification_token(session: Session, user: UserAccount, *, now: Optional[datetime] = None) -> str:
    """Stage a new single-use token for ``user`` and return its plaintext; the caller commits.

    Only the newest token is usable: the user's earlier unconsumed tokens are
    withdrawn. Only the digest is stored.
    """
    now = now or utc_now_naive()
    outstanding = select(EmailVerificationToken).where(
        EmailVerificationToken.user_id == user.id, EmailVerificationToken.consumed_at.is_(None))
    for stale in session.exec(outstanding).all():
        session.delete(stale)
    token = secrets.token_urlsafe(32)
    session.add(EmailVerificationToken(user_id=user.id, token_hash=_token_digest(token), created_at=now,
                                       expires_at=now + EMAIL_VERIFICATION_TTL))
    return token


def verify_email(session: Session, token: str, *, now: Optional[datetime] = None) -> UserAccount:
    """Consume ``token`` and mark its account's email address verified; the caller commits.

    The token identifies the account: nothing the caller supplies can point it
    at another one. A PENDING_VERIFICATION identity becomes ACTIVE; any other
    state is left unchanged, so a SUSPENDED or DEACTIVATED identity stays
    unable to sign in. No role or product record changes. Raises
    ``EmailVerificationFailed`` for any unusable token, without writing.
    """
    now = now or utc_now_naive()
    record = session.exec(
        select(EmailVerificationToken).where(EmailVerificationToken.token_hash == _token_digest(token)).with_for_update()
    ).first()  # the row lock makes a concurrent replay wait, then see the token consumed
    if record is None or record.consumed_at is not None or record.expires_at <= now:
        raise EmailVerificationFailed()
    record.consumed_at = now
    session.add(record)
    user = session.get(UserAccount, record.user_id)
    if user.email_verified_at is None:
        user.email_verified_at = now
        if user.status == AccountStatus.PENDING_VERIFICATION:
            user.status = AccountStatus.ACTIVE
        session.add(user)
    return user
