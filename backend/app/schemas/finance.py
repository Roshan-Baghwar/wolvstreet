import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel

from app.models.enums import (
    BillingCycle,
    BillingOrderPurpose,
    EnrollmentStatus,
    PaymentSource,
    PaymentStatus,
    ProductType,
    SubscriptionStatus,
)


class FinanceSummaryResponse(BaseModel):
    # Deprecated compatibility field; new clients use gross collection fields.
    revenue_received_this_month: Decimal
    gross_collections_this_month: Decimal
    academy_gross_collections_this_month: Decimal
    lab_initial_gross_collections_this_month: Decimal
    lab_renewal_gross_collections_this_month: Decimal
    legacy_evaluation_gross_collections_this_month: Decimal
    legacy_unclassified_gross_collections_this_month: Decimal
    other_unclassified_gross_collections_this_month: Decimal
    pending_billing_orders: int
    unclassified_payment_records: int
    paid_enrollment_payments_this_month: int
    pending_payment_attempts: int
    failed_payment_attempts: int
    refunded_payment_records: int
    active_subscriptions: int
    past_due_subscriptions: int
    active_renewals_due_within_30_days: int
    rewards_ready_to_disburse: int
    rewards_disbursed_this_month: int


class FinanceStudent(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    phone: str


class FinancePaymentProduct(BaseModel):
    id: uuid.UUID
    name: str
    type: ProductType


class FinanceEnrollment(BaseModel):
    id: uuid.UUID
    status: EnrollmentStatus
    fee_amount: Decimal


class FinancePaymentRow(BaseModel):
    id: uuid.UUID
    amount: Decimal
    currency: str
    status: PaymentStatus
    source: PaymentSource
    gateway_ref: Optional[str] = None
    gateway_order_id: Optional[str] = None
    gateway_payment_id: Optional[str] = None
    consent_warning: bool
    paid_at: Optional[datetime] = None
    billing_order_id: Optional[uuid.UUID] = None
    billing_order_purpose: Optional[BillingOrderPurpose] = None
    financial_purpose: str
    enrollment: FinanceEnrollment
    student: FinanceStudent
    product: FinancePaymentProduct


class FinancePaymentsResponse(BaseModel):
    items: list[FinancePaymentRow]
    total: int
    limit: int
    offset: int


FinancialCategory = Literal[
    "academy_course_fee", "lab_initial_membership", "lab_membership_renewal",
    "legacy_evaluation", "legacy_unclassified", "other_unclassified",
]


class FinanceCollectionRow(BaseModel):
    id: uuid.UUID
    record_kind: Literal["payment", "legacy_evaluation_payment"]
    financial_category: FinancialCategory
    amount: Decimal
    currency: str
    status: str
    source: PaymentSource
    paid_at: Optional[datetime] = None
    billing_order_id: Optional[uuid.UUID] = None
    enrollment_id: uuid.UUID
    student: FinanceStudent
    product: FinancePaymentProduct
    requires_review: bool = False


class FinanceCollectionsResponse(BaseModel):
    items: list[FinanceCollectionRow]
    total: int
    limit: int
    offset: int


class FinanceSubscriptionProduct(BaseModel):
    id: uuid.UUID
    name: str
    billing_cycle: BillingCycle
    current_price: Decimal


class FinanceSubscriptionRow(BaseModel):
    id: uuid.UUID
    status: SubscriptionStatus
    started_at: datetime
    next_billing_date: date
    billing_date_passed: bool
    enrollment: FinanceEnrollment
    student: FinanceStudent
    product: FinanceSubscriptionProduct
    last_successful_payment_at: Optional[datetime] = None
    last_successful_payment_amount: Optional[Decimal] = None


RewardState = Literal["awaiting_receipt", "ready_to_disburse", "disbursed"]


class FinanceRewardProduct(BaseModel):
    id: uuid.UUID
    name: str


class FinanceRewardRow(BaseModel):
    id: uuid.UUID
    amount_to_student: Decimal
    amount_retained_by_wolvstreet: Decimal
    received_at: Optional[datetime] = None
    paid_to_student_at: Optional[datetime] = None
    state: RewardState
    evaluation_cycle_id: uuid.UUID
    cycle_number: int
    enrollment_id: uuid.UUID
    student: FinanceStudent
    product: FinanceRewardProduct
