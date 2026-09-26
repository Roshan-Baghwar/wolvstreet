"""Identity provisioning and credential verification.

This module knows about identities, credentials and roles only. It must not
decide Academy, Lab, Floor or Mind participation.
"""
from typing import Iterable, Optional

from pydantic import EmailStr, TypeAdapter
from sqlmodel import Session, select

from app.core.security import hash_password, verify_password
from app.models import IdentityRole, UserAccount, UserRole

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
) -> UserAccount:
    """Stage a new identity (and any roles) on ``session``; the caller commits.

    No role is implied: an identity created without ``roles`` holds none, and
    ADMIN is only ever granted when explicitly requested.
    """
    user = UserAccount(email=validated_email(email), hashed_password=hash_password(password), full_name=full_name.strip())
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

    Unknown, wrong-password and disabled accounts are indistinguishable to the
    caller. Role checks are not performed here.
    """
    user = find_user_by_email(session, email)
    if user is None:
        verify_password(password, _UNKNOWN_ACCOUNT_HASH)
        return None
    if not verify_password(password, user.hashed_password) or not user.is_active:
        return None
    return user
