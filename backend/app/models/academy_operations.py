import uuid
from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import AcademySessionStatus, AttendanceStatus


class AcademySession(SQLModel, table=True):
    __tablename__ = "academysession"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    cohort_id: uuid.UUID = Field(foreign_key="cohort.id", index=True)
    title: str
    session_date: date = Field(index=True)
    start_time: time
    end_time: time
    status: AcademySessionStatus = Field(default=AcademySessionStatus.SCHEDULED)
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now_naive)


class Attendance(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint(
            "academy_session_id",
            "enrollment_id",
            name="uq_attendance_session_enrollment",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    academy_session_id: uuid.UUID = Field(
        foreign_key="academysession.id", index=True
    )
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    status: AttendanceStatus
    checked_in_at: Optional[datetime] = None
    notes: Optional[str] = None
    recorded_at: datetime = Field(default_factory=utc_now_naive)
