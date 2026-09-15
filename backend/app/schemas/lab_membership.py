import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    BillingOrderPurpose,
    BillingOrderStatus,
    ConsentDocumentType,
    EnrollmentStatus,
    PaymentSource,
    PaymentStatus,
    SubscriptionStatus,
)
from app.schemas.lab import LabEligibilityResponse


class LabMembershipState(str, Enum):
    PENDING_CONSENT = "pending_consent"
    AWAITING_INITIAL_ORDER = "consent_complete_awaiting_initial_order"
    INITIAL_PAYMENT_PENDING = "initial_payment_pending"
    ACTIVE = "active"
    RENEWAL_PENDING = "renewal_pending"
    CANCELLATION_SCHEDULED = "cancellation_scheduled"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    RECONCILIATION_REQUIRED = "reconciliation_required"


class MembershipPeriodResponse(BaseModel):
    id: uuid.UUID
    subscription_id: uuid.UUID
    billing_order_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    created_at: datetime


class BillingOrderPaymentResponse(BaseModel):
    id: uuid.UUID
    status: PaymentStatus
    source: PaymentSource
    amount: Decimal
    currency: str
    gateway_ref: str | None = None
    gateway_order_id: str | None = None
    gateway_payment_id: str | None = None
    paid_at: datetime | None = None
    recorded_by_admin_id: uuid.UUID | None = None


class BillingOrderResponse(BaseModel):
    id: uuid.UUID
    enrollment_id: uuid.UUID
    subscription_id: uuid.UUID | None = None
    purpose: BillingOrderPurpose
    status: BillingOrderStatus
    amount: Decimal
    currency: str
    service_period_start: datetime | None = None
    service_period_end: datetime | None = None
    due_at: datetime | None = None
    paid_at: datetime | None = None
    cancelled_at: datetime | None = None
    provider_link_id: str | None = None
    reconciliation_reason: str | None = None
    created_by_admin_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    payment: BillingOrderPaymentResponse | None = None


class BillingOrderListResponse(BaseModel):
    items: list[BillingOrderResponse]
    total: int
    limit: int
    offset: int


class LabSubscriptionResponse(BaseModel):
    id: uuid.UUID
    enrollment_id: uuid.UUID
    status: SubscriptionStatus
    started_at: datetime
    next_billing_date: date | None = None
    cancel_at_period_end: bool
    cancelled_at: datetime | None = None
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    access_active: bool


class LabConsentReadinessResponse(BaseModel):
    required_types: list[ConsentDocumentType]
    verified_types: list[ConsentDocumentType]
    missing_types: list[ConsentDocumentType]
    pending_types: list[ConsentDocumentType]
    rejected_types: list[ConsentDocumentType]
    complete: bool


class LabMembershipDetailResponse(BaseModel):
    enrollment_id: uuid.UUID
    enrollment_status: EnrollmentStatus
    state: LabMembershipState
    state_code: str
    access_active: bool
    blockers: list[str]
    eligibility: LabEligibilityResponse
    consent: LabConsentReadinessResponse
    subscription: LabSubscriptionResponse | None = None
    orders: list[BillingOrderResponse]
    periods: list[MembershipPeriodResponse]


class ManualLabSettlementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(decimal_places=2)
    external_reference: str = Field(min_length=3, max_length=200)


class LabPaymentLinkResponse(BaseModel):
    billing_order_id: uuid.UUID
    payment_id: uuid.UUID
    payment_link_url: str
    gateway_order_id: str
    existing: bool


class ReconciliationTransition(BaseModel):
    subscription_id: uuid.UUID
    enrollment_id: uuid.UUID
    previous_status: SubscriptionStatus
    next_status: SubscriptionStatus
    applied: bool
    reason: str


class LabReconciliationResponse(BaseModel):
    checked: int
    transitions: list[ReconciliationTransition]
    paid_orders_recovered: int = 0
