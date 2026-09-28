from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import AccountStatus, IdentityRole


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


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


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CurrentUserResponse(BaseModel):
    id: UUID
    email: str  # stored identity is authoritative; not re-validated on output
    full_name: str
    status: AccountStatus
    roles: list[IdentityRole]
