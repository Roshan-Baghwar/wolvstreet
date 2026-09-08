import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import LeadStatus, ProductType


class Lead(SQLModel, table=True):
    """A public inquiry from the landing page's 'Join WOLVSTREET' form.
    Deliberately NOT a Student or Enrollment — no account is created, no
    payment is possible from here. This is just 'someone wants to talk,'
    which you follow up on and convert to a real Student/Enrollment
    yourself once they've actually come into the office."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    full_name: str
    email: str = Field(index=True)
    phone: str
    interested_in: Optional[ProductType] = None
    message: Optional[str] = None
    status: LeadStatus = Field(default=LeadStatus.NEW)
    created_at: datetime = Field(default_factory=utc_now_naive)
