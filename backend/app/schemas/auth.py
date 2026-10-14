from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import AccountStatus, IdentityRole


class LoginRequest(BaseModel):
    """Sign-in. The password is not policy-checked here (it is verified), only
    bounded, so an oversized value is refused before any hashing."""

    email: EmailStr
    password: str = Field(max_length=1024)


class PasswordChangeRequest(BaseModel):
    """Authenticated password change. The current password is verified, not
    policy-checked, so it is only bounded (as at sign-in); the new password is
    judged by the credential policy in the identity service."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=1, max_length=256)


class RegistrationRequest(BaseModel):
    """Public self-registration (D-06, D-20). Unknown fields (e.g. ``roles``)
    are rejected, not ignored. The password policy and the accepted Terms of
    Service and Privacy Policy versions -- which must be the currently
    published ones -- are checked by the identity service."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(max_length=256)
    full_name: str = Field(min_length=1, max_length=200)
    accepted_terms_of_service_version: str = Field(min_length=1, max_length=64)
    accepted_privacy_policy_version: str = Field(min_length=1, max_length=64)


class RegistrationTermsResponse(BaseModel):
    """The currently published consent versions (D-20), as opaque strings a
    registration sends back unchanged. Version identifiers only."""

    terms_of_service_version: str
    privacy_policy_version: str


class RegistrationAcceptedResponse(BaseModel):
    """Identical for a new address, a restarted pending registration and an
    address whose identity is left unchanged, and carries no token,
    identifier or role: the identity cannot sign in until verified."""

    verification_required: Literal[True] = True
    detail: str = "Registration received. Verify your email address before signing in."


class EmailVerificationRequest(BaseModel):
    """Two proofs (D-53): the token from the verification link, and the
    password most recently registered for the address -- the pending
    identity's current candidate credential. The password is verified, not
    policy-checked, so it is only bounded (as at sign-in)."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024)


class EmailVerificationResponse(BaseModel):
    email_verified: Literal[True] = True


class VerificationResendRequest(BaseModel):
    """Ask for another verification email for a pending registration. Only
    the address: no password (activation already requires the candidate
    credential, D-53) and no session."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class VerificationResendAcceptedResponse(BaseModel):
    """Identical whatever the address and whatever was done: it says nothing
    about whether an identity exists, its state, or whether an email was
    queued."""

    detail: str = "If a pending registration exists for this address, a verification email will be sent."


class PasswordResetRequest(BaseModel):
    """Ask for a password-reset email (D-10). Only the address, checked for
    syntax alone, so the answer is the same for every address."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class PasswordResetRequestAcceptedResponse(BaseModel):
    """Identical whatever the address and whatever was done (Issue #136):
    deliberately empty, so it says nothing about any account."""


RESET_TOKEN_FIELD_MAX_LENGTH = 1024


class PasswordResetCompletion(BaseModel):
    """Complete a password reset: the token from the reset link and the new
    password. The token is a string of at most ``RESET_TOKEN_FIELD_MAX_LENGTH``
    characters; the identity service judges its content (1-128 base64url
    characters). Every malformed string token -- empty, with any other
    character, over 128 or over this schema bound -- fails exactly like an
    unknown one (400 ``password_reset_failed``, Issue #136): the route claims
    the schema's token-too-long error for that answer
    (``coded_validation_error``). A missing or non-string token is a 422.
    This bounds the field, not the HTTP body, which is parsed first. The new
    password is judged by the credential policy in the identity service."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(max_length=RESET_TOKEN_FIELD_MAX_LENGTH)
    new_password: str = Field(min_length=1, max_length=256)


class CurrentUserResponse(BaseModel):
    """The authenticated identity and its authorization snapshot: ``roles``
    are those the request was authorized with (``ResolvedSession.roles``).
    Never carries a credential, session token or token digest."""

    id: UUID
    email: str  # stored identity is authoritative; not re-validated on output
    full_name: str
    status: AccountStatus
    roles: list[IdentityRole]


class ErrorCode(BaseModel):
    code: str
    message: str


class CodedError(BaseModel):
    """Error body with a stable machine-readable ``code``."""

    detail: ErrorCode
