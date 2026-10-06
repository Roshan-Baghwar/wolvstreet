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
    """Public self-registration. Unknown fields (e.g. ``roles``) are rejected,
    not ignored. The password policy is enforced by the identity service."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(max_length=256)
    full_name: str = Field(min_length=1, max_length=200)


class RegistrationAcceptedResponse(BaseModel):
    """Identical for new and already-registered addresses, and carries no
    token, identifier or role: the account cannot sign in until verified."""

    verification_required: Literal[True] = True
    detail: str = "Registration received. Verify your email address before signing in."


class EmailVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=128)


class EmailVerificationResponse(BaseModel):
    email_verified: Literal[True] = True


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


class MessageError(BaseModel):
    detail: str
