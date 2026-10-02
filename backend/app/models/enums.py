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


class SessionRevocationReason(str, Enum):
    """Why a Layer 1 session was revoked. Revocation is terminal.

    Stored as a constrained VARCHAR (``ck_auth_session_revoked_reason``), not
    a PostgreSQL enum, so the value is the stored text. Only operations that
    exist in the architecture have a reason; routine rotation is not one.
    """

    LOGOUT = "LOGOUT"                      # the session's own sign-out
    SIGN_OUT_ALL = "SIGN_OUT_ALL"          # the identity signed out everywhere
    PASSWORD_RESET = "PASSWORD_RESET"      # D-10: reset revokes every session
    PASSWORD_CHANGE = "PASSWORD_CHANGE"    # D-29: change revokes every session
    SUSPENDED = "SUSPENDED"                # identity suspended by an ADMIN
    DEACTIVATED = "DEACTIVATED"            # identity deactivated by an ADMIN
    PRIVILEGE_CHANGE = "PRIVILEGE_CHANGE"  # D-36: ADMIN granted or removed
