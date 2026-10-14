"""ADMIN identity lifecycle API shapes (G-3A, Issue #140)."""
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.enums import AccountStatus, IdentityRole


class IdentityLookupRequest(BaseModel):
    """Find one identity by its exact address. Not syntax-checked beyond its
    bounds: stored addresses are not re-validated (app/services/identity.py
    ``validated_email``), and every stored identity must be findable. The
    match is exact after trimming and lower-casing; there is no prefix or
    partial search."""

    model_config = ConfigDict(extra="forbid")

    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=320)]


class AdminIdentity(BaseModel):
    """An identity as an ADMIN sees it. Never carries a credential, session,
    token, token digest or consent record."""

    id: UUID
    email: str  # stored identity is authoritative; not re-validated on output
    full_name: str
    status: AccountStatus
    roles: list[IdentityRole]
    email_verified_at: datetime | None
    created_at: datetime
    updated_at: datetime
