import uuid
from enum import Enum

from pydantic import BaseModel, Field

from app.models.enums import EnrollmentStatus


class LabEligibilityReason(str, Enum):
    ELIGIBLE_ACTIVE_ACADEMY = "eligible_active_academy"
    ELIGIBLE_ACADEMY_GRADUATE = "eligible_academy_graduate"
    STUDENT_NOT_FOUND = "student_not_found"
    ACADEMY_ENROLLMENT_REQUIRED = "academy_enrollment_required"
    ACADEMY_ENROLLMENT_PENDING = "academy_enrollment_pending"
    EXISTING_LAB_ENROLLMENT = "existing_lab_enrollment"


class LabEligibilityEnrollment(BaseModel):
    id: uuid.UUID
    status: EnrollmentStatus


class LabEligibilityResponse(BaseModel):
    eligible: bool = Field(description="True only when persisted Academy enrollment status is active or completed.")
    reason_code: LabEligibilityReason
    message: str
    qualifying_academy_enrollment: LabEligibilityEnrollment | None = None
    existing_lab_enrollment: LabEligibilityEnrollment | None = None
    may_create_enrollment: bool
    blocking_reason: LabEligibilityReason | None = None
