"""Test factories for identities. Administrator access requires an explicit
ADMIN role grant, so fixtures that act as administrators build them here.

Factory accounts stand for operator-provisioned identities, which (like
``create_user``) start email-verified and ACTIVE; pass
``email_verified_at=None`` for a self-registered PENDING_VERIFICATION identity
that has not verified its address."""
from app.core.time import utc_now_naive
from app.models import AccountStatus, IdentityRole, UserAccount, UserRole


def user_account(*roles: IdentityRole, **fields) -> UserAccount:
    fields["email"] = fields.get("email", "user@example.com").lower()
    fields.setdefault("email_verified_at", utc_now_naive())
    fields.setdefault("status", AccountStatus.ACTIVE if fields["email_verified_at"] else AccountStatus.PENDING_VERIFICATION)
    user = UserAccount(**fields)
    user.role_grants = [UserRole(role=role) for role in roles]
    return user


def admin_account(**fields) -> UserAccount:
    return user_account(IdentityRole.ADMIN, **fields)
