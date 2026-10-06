"""Layer 1 password credential boundary (architecture D-08, D-21).

    password input
          │
          ▼
    canonical form ────────── app.core.passwords.canonical_password (NFKC)
          │
          ▼
    local policy ─────────── policy.py: length, context, common/weak (authoritative)
          │
          ▼
    breached-password check ─ breach.py: k-anonymity lookup, fail-open
          │
          ▼
    hashing / verification ── app.core.passwords: Argon2id (the only scheme, D-42)
          │
          ▼
    UserAccount.hashed_password

Registration, login, password reset and authenticated password change all go
through these functions; none of them handles hashes directly. Nothing here
commits: callers own the transaction.
"""
from typing import Optional

from sqlalchemy import update
from sqlmodel import Session

from app.core.config import get_settings
from app.core.passwords import PasswordCheck, canonical_password, hash_password, verify_for_authentication
from app.models import UserAccount
from app.services.credentials.breach import BreachedPasswordChecker, BreachStatus, NoBreachCheck, hibp_checker
from app.services.credentials.policy import (
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    PasswordPolicyViolation,
    validate_password_policy,
)

__all__ = [
    "PASSWORD_MAX_LENGTH", "PASSWORD_MIN_LENGTH", "PasswordRejected", "assess_new_password",
    "default_breach_checker", "hash_new_password", "set_password", "stage_credential_upgrade",
    "store_new_password", "verify_credential",
]


class PasswordRejected(PasswordPolicyViolation):
    """A new password failed the policy or breached-password screening. The
    message is safe to show; it never contains the password."""


_BREACHED_MESSAGE = "This password has appeared in a data breach. Choose a different one."


def default_breach_checker() -> BreachedPasswordChecker:
    return hibp_checker() if get_settings().BREACHED_PASSWORD_CHECK == "hibp" else NoBreachCheck()


def assess_new_password(
    password: str,
    *,
    email: Optional[str] = None,
    full_name: Optional[str] = None,
    breach_checker: Optional[BreachedPasswordChecker] = None,
) -> None:
    """Raise ``PasswordRejected`` unless ``password`` may become a credential.

    Every check sees the canonical form, the exact representation that
    ``set_password`` will hash, so the password judged is the credential
    stored. The local policy runs first and alone decides most cases, so it
    holds even when the external lookup is unavailable (in which case the
    password is accepted on the local policy alone).
    """
    candidate = canonical_password(password) if isinstance(password, str) else password
    try:
        validate_password_policy(candidate, email=email, full_name=full_name)
    except PasswordPolicyViolation as exc:
        raise PasswordRejected(str(exc)) from None
    checker = breach_checker if breach_checker is not None else default_breach_checker()
    if checker.check(candidate) is BreachStatus.BREACHED:
        raise PasswordRejected(_BREACHED_MESSAGE)


def set_password(user: UserAccount, password: str) -> None:
    """Store a new credential on ``user`` (staged, not committed). The caller
    must have run ``assess_new_password`` for any user-chosen password."""
    user.hashed_password = hash_password(password)


def hash_new_password(password: str) -> str:
    """The Argon2id credential for a new password, computed ahead of the
    transaction that stores it, so no lock is held while hashing (D-39).
    The caller must have run ``assess_new_password``; ``store_new_password``
    stores the result."""
    return hash_password(password)


def store_new_password(user: UserAccount, new_hash: str) -> None:
    """Store a credential from ``hash_new_password`` on ``user`` (staged,
    not committed)."""
    user.hashed_password = new_hash


def verify_credential(password: str, stored_hash: Optional[str]) -> PasswordCheck:
    """Verify a sign-in password against an identity's stored credential
    (``stored_hash=None`` for an email with no account).

    Call with no transaction or lock open: this is the expensive Argon2id step
    (D-39, D-41). A failure costs the same whatever was stored, so response
    time reveals neither whether the account exists nor what it stores. On
    success ``replacement_hash`` is set when the stored hash uses outdated
    Argon2id parameters; ``stage_credential_upgrade`` applies it.
    """
    return verify_for_authentication(password, stored_hash)


def stage_credential_upgrade(session: Session, user_id, *, verified_hash: str, replacement_hash: Optional[str]) -> str:
    """Stage ``replacement_hash`` (from ``verify_credential``) on ``session``
    and return the credential hash now in effect in this transaction: the
    replacement if it applied, else ``verified_hash``.

    The replacement applies only while the stored hash is still the one that
    was verified, so it never overwrites a credential changed concurrently;
    session creation then refuses, because the credential is not the one
    verified (D-39). Run it in the serialization transaction, before
    ``create_session``.
    """
    if replacement_hash is None:
        return verified_hash
    result = session.execute(
        update(UserAccount)
        .where(UserAccount.id == user_id, UserAccount.hashed_password == verified_hash)
        .values(hashed_password=replacement_hash)
        .execution_options(synchronize_session=False)
    )
    return replacement_hash if result.rowcount == 1 else verified_hash
