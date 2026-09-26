"""Test factories for identities. Administrator access requires an explicit
ADMIN role grant, so fixtures that act as administrators build them here."""
from app.models import IdentityRole, UserAccount, UserRole


def user_account(*roles: IdentityRole, **fields) -> UserAccount:
    fields["email"] = fields.get("email", "user@example.com").lower()
    user = UserAccount(**fields)
    user.role_grants = [UserRole(role=role) for role in roles]
    return user


def admin_account(**fields) -> UserAccount:
    return user_account(IdentityRole.ADMIN, **fields)
