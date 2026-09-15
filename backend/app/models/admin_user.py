import uuid
from datetime import datetime

from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive


class AdminUser(SQLModel, table=True):
    """Staff/founder accounts only. There is deliberately no public signup
    endpoint for this table — accounts are created via the seed script
    (see app/scripts/create_admin.py) or by an existing admin, not by
    anyone visiting the site."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    email: str = Field(index=True, unique=True)
    hashed_password: str
    full_name: str
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utc_now_naive)
