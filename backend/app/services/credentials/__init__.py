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
    hashing / verification ── app.core.passwords: Argon2id (+ legacy bcrypt)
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
from app.core.passwords import canonical_password, equalise_failed_verification, hash_password, verify_and_update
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
    "default_breach_checker", "reject_unknown_account", "set_password", "verify_user_password",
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


def verify_user_password(session: Session, user: UserAccount, password: str) -> bool:
    """True if ``password`` is ``user``'s current credential.

    On success, a legacy bcrypt hash (or an Argon2id hash with outdated
    parameters) is replaced by a fresh Argon2id hash, staged on ``session``
    for the caller to commit. The replacement only applies if the stored hash
    is still the one that was verified, so it can never overwrite a credential
    changed concurrently. A failed verification changes nothing, and costs
    the same as for any other stored format or an unknown account.
    """
    stored = user.hashed_password
    result = verify_and_update(password, stored)
    if not result.valid:
        equalise_failed_verification(password, stored)
        return False
    if result.replacement_hash is not None:
        session.execute(
            update(UserAccount)
            .where(UserAccount.id == user.id, UserAccount.hashed_password == stored)
            .values(hashed_password=result.replacement_hash)
        )
    return True


def reject_unknown_account(password: str) -> bool:
    """Spend a failed verification's work for an email with no account, so
    that response time does not reveal whether the account exists. Always False."""
    equalise_failed_verification(password)
    return False
