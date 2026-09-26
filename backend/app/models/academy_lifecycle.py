import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Index, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import AcademyLifecycleEventType, AcademyTermSource, EnrollmentStatus


class AcademyEnrollmentTerm(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("enrollment_id", name="uq_academyenrollmentterm_enrollment"),
        CheckConstraint("scheduled_end > scheduled_start", name="ck_academyenrollmentterm_positive_range"),
        CheckConstraint("length(coalesce(completion_reason, '')) <= 500", name="ck_academyenrollmentterm_completion_reason_length"),
        CheckConstraint("length(coalesce(withdrawal_reason, '')) <= 500", name="ck_academyenrollmentterm_withdrawal_reason_length"),
        CheckConstraint("length(coalesce(reconciliation_notes, '')) <= 1000", name="ck_academyenrollmentterm_notes_length"),
        Index("ix_academyenrollmentterm_end", "scheduled_end"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    source_cohort_id: Optional[uuid.UUID] = Field(default=None, foreign_key="cohort.id", index=True)
    source: AcademyTermSource
    scheduled_start: datetime
    scheduled_end: datetime
    activated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    withdrawn_at: Optional[datetime] = None
    completion_reason: Optional[str] = Field(default=None, max_length=500)
    withdrawal_reason: Optional[str] = Field(default=None, max_length=500)
    withdrawal_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="useraccount.id")
    reconciled_by_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="useraccount.id")
    reconciliation_notes: Optional[str] = Field(default=None, max_length=1000)
    created_at: datetime = Field(default_factory=utc_now_naive)
    updated_at: datetime = Field(default_factory=utc_now_naive)


class AcademyLifecycleEvent(SQLModel, table=True):
    __table_args__ = (
        CheckConstraint("length(coalesce(metadata_json, '')) <= 4000", name="ck_academylifecycleevent_metadata_length"),
        Index("ix_academylifecycleevent_enrollment_time", "enrollment_id", "occurred_at"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    term_id: Optional[uuid.UUID] = Field(default=None, foreign_key="academyenrollmentterm.id", index=True)
    event_type: AcademyLifecycleEventType
    actor_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="useraccount.id")
    occurred_at: datetime = Field(default_factory=utc_now_naive)
    previous_status: Optional[EnrollmentStatus] = None
    new_status: Optional[EnrollmentStatus] = None
    metadata_json: Optional[str] = Field(default=None, max_length=4000)
    system_generated: bool = False
