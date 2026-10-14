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


class SecurityEmailPurpose(str, Enum):
    """What a durable security-email intent is for (architecture D-52).

    Stored as a constrained VARCHAR (``ck_security_email_intent_purpose``).
    """

    EMAIL_VERIFICATION = "EMAIL_VERIFICATION"  # D-48 to D-53: activates a pending identity
    PASSWORD_RESET = "PASSWORD_RESET"          # D-10: replaces an ACTIVE identity's credential


class SecurityEmailIntentState(str, Enum):
    """Lifecycle of a durable security-email intent (D-52.4). ``PENDING`` is
    the only unsent state; the other three are terminal. Retrying is an
    in-progress condition of ``PENDING``, not a state of its own.

    Stored as a constrained VARCHAR (``ck_security_email_intent_state``).
    """

    PENDING = "PENDING"        # committed, not yet sent (possibly being retried)
    SENT = "SENT"              # the provider accepted the submission
    FAILED = "FAILED"          # permanent failure, or retries exhausted (D-51)
    CANCELLED = "CANCELLED"    # became invalid before sending (D-52.2); not a delivery failure


class SecurityEmailFailureClass(str, Enum):
    """Coarse terminal failure classification of a ``FAILED`` intent (D-52.6)."""

    PERMANENT = "PERMANENT"                    # non-recoverable provider or configuration failure
    RETRIES_EXHAUSTED = "RETRIES_EXHAUSTED"    # transient failures until the retry limit or deadline
