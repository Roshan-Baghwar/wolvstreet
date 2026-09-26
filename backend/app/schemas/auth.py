from uuid import UUID

from pydantic import BaseModel, EmailStr

from app.models.enums import AccountStatus, IdentityRole


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CurrentUserResponse(BaseModel):
    id: UUID
    email: str  # stored identity is authoritative; not re-validated on output
    full_name: str
    status: AccountStatus
    roles: list[IdentityRole]
