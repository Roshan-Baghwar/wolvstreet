import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, text
from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import AppointmentMode, AppointmentStatus


class AdmissionAppointment(SQLModel, table=True):
    __table_args__ = (
        ForeignKeyConstraint(
            ["lead_id"], ["lead.id"], name="fk_admissionappointment_lead_id_lead"
        ),
        ForeignKeyConstraint(
            ["created_by_admin_id"],
            ["useraccount.id"],
            name="fk_admissionappointment_created_by_admin_id_adminuser",
        ),
        ForeignKeyConstraint(
            ["rescheduled_from_id"],
            ["admissionappointment.id"],
            name="fk_admissionappointment_rescheduled_from_id_self",
        ),
        CheckConstraint(
            "duration_minutes >= 15 AND duration_minutes <= 240",
            name="ck_admissionappointment_duration_minutes",
        ),
        CheckConstraint(
            "rescheduled_from_id IS NULL OR rescheduled_from_id <> id",
            name="ck_admissionappointment_not_self_rescheduled",
        ),
        Index("ix_admissionappointment_lead_id", "lead_id"),
        Index("ix_admissionappointment_scheduled_at", "scheduled_at"),
        Index("ix_admissionappointment_status", "status"),
        Index(
            "uq_admissionappointment_active_lead",
            "lead_id",
            unique=True,
            postgresql_where=text("status = 'SCHEDULED'"),
            sqlite_where=text("status = 'SCHEDULED'"),
        ),
        Index(
            "uq_admissionappointment_rescheduled_from",
            "rescheduled_from_id",
            unique=True,
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    lead_id: uuid.UUID
    scheduled_at: datetime
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    duration_minutes: int = Field(default=30)
    mode: AppointmentMode
    location: Optional[str] = Field(default=None, max_length=1000)
    status: AppointmentStatus = Field(default=AppointmentStatus.SCHEDULED)
    internal_notes: Optional[str] = Field(default=None, max_length=4000)
    rescheduled_from_id: Optional[uuid.UUID] = None
    created_by_admin_id: uuid.UUID
    created_at: datetime = Field(default_factory=utc_now_naive)
    updated_at: datetime = Field(default_factory=utc_now_naive)
