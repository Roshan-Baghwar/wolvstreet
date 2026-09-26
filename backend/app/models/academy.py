import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import ForeignKeyConstraint, Index
from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive


class Student(SQLModel, table=True):
    """Legacy Academy-domain participant record.

    ``Student`` is not the WOLVSTREET identity; ``UserAccount`` is. ``id``
    (exposed as ``student_id``) remains the transitional Academy-domain
    identifier that enrollments, consents, payments and evaluation history
    reference. ``user_id`` optionally links this participant record to the
    canonical identity: NULL means the record has not been reconciled with an
    identity yet (see app/services/academy_participants.py). A link records
    who the participant is; it grants nothing and implies no other product.
    """

    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["useraccount.id"], name="fk_student_user_id_useraccount"),
        Index("uq_student_user_id", "user_id", unique=True),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    full_name: str
    email: str = Field(index=True, unique=True)
    phone: str
    created_at: datetime = Field(default_factory=utc_now_naive)
    user_id: Optional[uuid.UUID] = Field(default=None)


class Cohort(SQLModel, table=True):
    """A single training batch, e.g. 'Ranchi — Jan 2027'. Lets you run multiple
    cohorts (and eventually multiple cities) without changing the schema."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str
    city: str
    start_date: date
    end_date: date
    capacity: Optional[int] = None
