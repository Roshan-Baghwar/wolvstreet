"""Identity provisioning, public registration, email verification and
credential verification.

This module knows about identities, credentials and roles only. It must not
decide Academy, Lab, Floor or Mind participation.
"""
import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable, Optional

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlmodel import Session, select

from app.core.security import hash_password, verify_password
from app.core.time import utc_now_naive
from app.models import AccountStatus, EmailVerificationToken, IdentityRole, UserAccount, UserRole

# Verified against when the email is unknown so that response time does not
# reveal whether an account exists.
_UNKNOWN_ACCOUNT_HASH = hash_password("wolvstreet-unknown-account-placeholder")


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
    """
    user = UserAccount(email=validated_email(email), hashed_password=hash_password(password), full_name=full_name.strip(),
                       status=AccountStatus.ACTIVE if email_verified else AccountStatus.PENDING_VERIFICATION,
                       email_verified_at=utc_now_naive() if email_verified else None)
    user.role_grants = [UserRole(role=role) for role in dict.fromkeys(roles)]
    session.add(user)
    return user


def grant_role(session: Session, user: UserAccount, role: IdentityRole) -> None:
    if role not in user.roles:
        user.role_grants.append(UserRole(role=role))
        session.add(user)


def revoke_role(session: Session, user: UserAccount, role: IdentityRole) -> None:
    user.role_grants = [grant for grant in user.role_grants if grant.role != role]
    session.add(user)


def authenticate(session: Session, email: str, password: str) -> Optional[UserAccount]:
    """Return the active identity for these credentials, else None.

    Unknown, wrong-password and non-ACTIVE accounts are indistinguishable to the
    caller. Role checks are not performed here.
    """
    user = find_user_by_email(session, email)
    if user is None:
        verify_password(password, _UNKNOWN_ACCOUNT_HASH)
        return None
    if not verify_password(password, user.hashed_password) or not user.can_authenticate:
        return None
    return user


# --- Public registration --------------------------------------------------------

# Password policy for self-registered accounts (NIST SP 800-63B style: length,
# no composition rules). bcrypt only reads the first 72 bytes, so longer
# passwords are refused rather than silently truncated.
PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_BYTES = 72
FULL_NAME_MAX_LENGTH = 200


class RegistrationError(ValueError):
    """The submitted registration details are not acceptable. The message is
    safe to show: it describes the input, never the state of any account."""


def validate_new_password(password: str, *, email: str) -> None:
    if len(password) < PASSWORD_MIN_LENGTH:
        raise RegistrationError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters.")
    if len(password.encode("utf-8")) > PASSWORD_MAX_BYTES:
        raise RegistrationError(f"Password must be at most {PASSWORD_MAX_BYTES} bytes.")
    if not password.strip():
        raise RegistrationError("Password must not be blank.")
    if password.strip().lower() == normalise_email(email):
        raise RegistrationError("Password must not be your email address.")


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
    validate_new_password(password, email=email)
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
