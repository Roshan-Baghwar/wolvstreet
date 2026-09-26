from enum import Enum


class AccountStatus(str, Enum):
    ACTIVE = "active"            # may authenticate
    DISABLED = "disabled"        # retained for audit history; cannot authenticate


class IdentityRole(str, Enum):
    """Authorisation roles. These are not product memberships: Academy, Lab,
    Floor and Mind participation belong to their own domains."""

    MEMBER = "member"
    STAFF = "staff"
    MENTOR = "mentor"
    ADMIN = "admin"
