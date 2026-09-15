import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.enums import ConsentDocumentType, EnrollmentStatus, PaymentStatus, ProductType


class EnrollmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: uuid.UUID
    product_id: uuid.UUID
    cohort_id: Optional[uuid.UUID] = None


class EnrollmentResponse(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    product_id: uuid.UUID
    cohort_id: Optional[uuid.UUID] = None
    status: EnrollmentStatus
    fee_amount: Decimal
    enrolled_at: datetime


class EnrollmentStatusUpdateRequest(BaseModel):
    status: EnrollmentStatus


class EnrollmentManagementStudent(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    phone: str


class EnrollmentManagementProduct(BaseModel):
    id: uuid.UUID
    name: str
    type: ProductType
    is_active: bool


class EnrollmentManagementCohort(BaseModel):
    id: uuid.UUID
    name: str
    city: str


class EnrollmentConsentProgress(BaseModel):
    required_count: int
    recorded_count: int
    complete: bool


class EnrollmentPaymentSummary(BaseModel):
    status: PaymentStatus | None = None
    paid_amount: Decimal


class EnrollmentManagementResponse(BaseModel):
    id: uuid.UUID
    status: EnrollmentStatus
    fee_amount: Decimal
    enrolled_at: datetime
    student: EnrollmentManagementStudent
    product: EnrollmentManagementProduct
    cohort: EnrollmentManagementCohort | None = None
    consent_progress: EnrollmentConsentProgress
    payment_summary: EnrollmentPaymentSummary


class EnrollmentReadinessResponse(BaseModel):
    enrollment_status: EnrollmentStatus
    required_types: list[ConsentDocumentType]
    verified_types: list[ConsentDocumentType]
    pending_types: list[ConsentDocumentType]
    rejected_types: list[ConsentDocumentType]
    superseded_types: list[ConsentDocumentType]
    compatible_legacy_types: list[ConsentDocumentType]
    missing_types: list[ConsentDocumentType]
    consent_complete: bool
    payment_paid: bool
    payment_actions_allowed: bool
    paid_awaiting_consent: bool
    consent_complete_awaiting_payment: bool
    activation_state: str
