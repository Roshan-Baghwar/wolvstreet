from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    BillingOrderPurpose,
    BillingOrderStatus,
    ConsentDocumentType,
    EnrollmentStatus,
    PaymentSource,
    PaymentStatus,
)


class AcademyBillingPaymentResponse(BaseModel):
    id: UUID
    status: PaymentStatus
    source: PaymentSource
    amount: Decimal
    currency: str
    gateway_ref: str | None = None
    gateway_order_id: str | None = None
    gateway_payment_id: str | None = None
    paid_at: datetime | None = None
    recorded_by_admin_id: UUID | None = None


class AcademyBillingOrderResponse(BaseModel):
    id: UUID
    enrollment_id: UUID
    purpose: BillingOrderPurpose
    status: BillingOrderStatus
    amount: Decimal
    currency: str
    paid_at: datetime | None = None
    provider_link_id: str | None = None
    reconciliation_reason: str | None = None
    created_by_admin_id: UUID | None = None
    created_at: datetime
    updated_at: datetime
    payment: AcademyBillingPaymentResponse | None = None


class AcademyBillingDetailResponse(BaseModel):
    enrollment_id: UUID
    enrollment_status: EnrollmentStatus
    course_fee: Decimal
    currency: str
    consent_complete: bool
    missing_consent_types: list[ConsentDocumentType]
    payment_ready: bool
    lifecycle_activation_state: str
    reconciliation_required: bool
    blockers: list[str]
    order: AcademyBillingOrderResponse | None = None


class ManualAcademySettlementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    external_reference: str = Field(min_length=3, max_length=200)


class AcademyPaymentLinkResponse(BaseModel):
    billing_order_id: UUID
    payment_id: UUID
    payment_link_url: str
    gateway_order_id: str
    existing: bool


class AcademyBillingReconciliationIssue(BaseModel):
    enrollment_id: UUID
    payment_id: UUID | None = None
    reason_code: str


class AcademyBillingReconciliationResponse(BaseModel):
    apply: bool
    enrollments_checked: int
    orders_created: int
    payments_linked: int
    existing_links: int
    ambiguous: int
    skipped: int
    legacy_evaluation_payments_excluded: int
    issues: list[AcademyBillingReconciliationIssue]
