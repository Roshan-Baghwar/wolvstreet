"""Test factories for identities. Administrator access requires an explicit
ADMIN role grant, so fixtures that act as administrators build them here.

Factory accounts stand for operator-provisioned identities, which (like
``create_user``) start email-verified and ACTIVE; pass
``email_verified_at=None`` for a self-registered PENDING_VERIFICATION identity
that has not verified its address.

``issue_verification_token`` is a test shortcut for the security-email
worker's T1 (app/services/security_email_worker.py), for tests about
verification rather than delivery: it generates a token for the identity's
PENDING verification-email intent, without the worker's claim, validity
checks or attempt count. Production code creates tokens only in the worker's
T1 (delivery protocol P-3); the worker itself is tested in
tests/test_security_email_worker.py and
tests/test_postgres_security_email_worker.py."""
import hashlib
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Optional

from sqlmodel import Session, select

from app.core.time import utc_now_naive
from app.models import (
    AccountStatus,
    EmailVerificationToken,
    IdentityRole,
    SecurityEmailIntent,
    SecurityEmailIntentState,
    SecurityEmailPurpose,
    UserAccount,
    UserRole,
)

VERIFICATION_TOKEN_LIFETIME = timedelta(minutes=30)  # D-49


def user_account(*roles: IdentityRole, **fields) -> UserAccount:
    fields["email"] = fields.get("email", "user@example.com").lower()
    fields.setdefault("email_verified_at", utc_now_naive())
    fields.setdefault("status", AccountStatus.ACTIVE if fields["email_verified_at"] else AccountStatus.PENDING_VERIFICATION)
    user = UserAccount(**fields)
    user.role_grants = [UserRole(role=role) for role in roles]
    return user


def admin_account(**fields) -> UserAccount:
    return user_account(IdentityRole.ADMIN, **fields)


def issue_verification_token(session: Session, user_id: uuid.UUID, *, now: Optional[datetime] = None,
                             lifetime: timedelta = VERIFICATION_TOKEN_LIFETIME) -> str:
    """Generate a token for the identity's PENDING verification-email intent,
    store only its digest and return the plaintext; the caller commits."""
    now = now or utc_now_naive()
    intent = session.exec(select(SecurityEmailIntent).where(
        SecurityEmailIntent.user_id == user_id,
        SecurityEmailIntent.purpose == SecurityEmailPurpose.EMAIL_VERIFICATION.value,
        SecurityEmailIntent.state == SecurityEmailIntentState.PENDING.value,
    )).one()
    token = secrets.token_urlsafe(32)
    session.add(EmailVerificationToken(user_id=user_id, intent_id=intent.id,
                                       token_hash=hashlib.sha256(token.encode()).hexdigest(),
                                       created_at=now, expires_at=now + lifetime))
    session.flush()
    return token
