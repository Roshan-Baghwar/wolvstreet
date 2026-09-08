import uuid
from datetime import date, datetime
from typing import Optional

from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive


class Student(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    full_name: str
    email: str = Field(index=True, unique=True)
    phone: str
    created_at: datetime = Field(default_factory=utc_now_naive)


class Cohort(SQLModel, table=True):
    """A single training batch, e.g. 'Ranchi — Jan 2027'. Lets you run multiple
    cohorts (and eventually multiple cities) without changing the schema."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str
    city: str
    start_date: date
    end_date: date
    capacity: Optional[int] = None
