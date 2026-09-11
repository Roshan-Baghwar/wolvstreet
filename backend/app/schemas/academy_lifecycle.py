from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import AcademyLifecycleEventType, AcademyTermSource, EnrollmentStatus


class AcademyTermResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    enrollment_id: UUID
    source_cohort_id: UUID | None
    source: AcademyTermSource
    scheduled_start: datetime
    scheduled_end: datetime
    activated_at: datetime | None
    completed_at: datetime | None
    withdrawn_at: datetime | None
    completion_reason: str | None
    withdrawal_reason: str | None
    withdrawal_admin_id: UUID | None
    reconciled_by_admin_id: UUID | None
    reconciliation_notes: str | None


class AcademyLifecycleEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    enrollment_id: UUID
    term_id: UUID | None
    event_type: AcademyLifecycleEventType
    actor_admin_id: UUID | None
    occurred_at: datetime
    previous_status: EnrollmentStatus | None
    new_status: EnrollmentStatus | None
    metadata_json: str | None
    system_generated: bool


class AcademyLifecycleResponse(BaseModel):
    enrollment_status: EnrollmentStatus
    state: str
    activation_state: str
    legacy_reconciliation_state: str
    lab_eligibility_satisfied: bool
    term: AcademyTermResponse | None
    completion_due: bool
    remaining_seconds: int | None
    blockers: list[str]
    events: list[AcademyLifecycleEventResponse]


class AcademyWithdrawalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=1, max_length=500)


class AcademyLegacyTermRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scheduled_start: datetime
    scheduled_end: datetime
    reason: str = Field(min_length=1, max_length=1000)


class AcademyReconciliationResponse(BaseModel):
    apply: bool
    checked: int
    due_completed: list[UUID]
    terms_created: list[UUID]
    already_completed: list[UUID]
    withdrawn: list[UUID]
    pending: list[UUID]
    ambiguous: list[UUID]
    failed: list[dict]
