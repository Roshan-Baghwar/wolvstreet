from enum import Enum


class AccountStatus(str, Enum):
    """Identity lifecycle state: whether this identity may authenticate
    (docs/WOLVSTREET_Layer1_Authentication_Identity_Architecture.md §5).

    Not participation and not authorisation: no state means membership of
    Academy, Lab, Floor or Mind, and no state implies a role.
    """

    PENDING_VERIFICATION = "pending_verification"  # exists; email ownership not yet proven
    ACTIVE = "active"                              # email ownership proven; may authenticate
    SUSPENDED = "suspended"                        # temporary restriction by an ADMIN; cannot authenticate
    DEACTIVATED = "deactivated"                    # closed by an ADMIN (formerly DISABLED); not deleted


class IdentityRole(str, Enum):
    """Global operator roles. Not hierarchical, and not product memberships:
    Academy, Lab, Floor and Mind participation belong to their own domains.
    An ordinary participant holds no role; the generic MEMBER role is retired."""

    STAFF = "staff"
    MENTOR = "mentor"
    ADMIN = "admin"


class LegalDocumentType(str, Enum):
    """A legal document an identity accepts at registration."""

    TERMS_OF_SERVICE = "terms_of_service"
    PRIVACY_POLICY = "privacy_policy"
