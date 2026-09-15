from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.models.enums import EvaluationPhase, EvaluationRetryPaymentStatus, EvaluationStatus, PaymentSource


class LegacyAttemptArchive(BaseModel):
    id: UUID
    phase: EvaluationPhase
    status: EvaluationStatus
    started_at: datetime | None = None
    ended_at: datetime | None = None
    legacy: bool = True
    read_only: bool = True


class LegacyEvaluationCycleArchive(BaseModel):
    id: UUID
    enrollment_id: UUID
    student_id: UUID
    student_name: str
    cycle_number: int
    opportunity_number: int | None = None
    retry_of_cycle_id: UUID | None = None
    created_at: datetime
    historical_status: str
    attempts: list[LegacyAttemptArchive]
    legacy: bool = True
    read_only: bool = True


class LegacyRewardArchive(BaseModel):
    id: UUID
    evaluation_cycle_id: UUID
    enrollment_id: UUID
    student_id: UUID
    student_name: str
    cycle_number: int
    amount_to_student: Decimal
    amount_retained_by_wolvstreet: Decimal
    received_at: datetime | None = None
    paid_to_student_at: datetime | None = None
    historical_status: str
    legacy: bool = True
    read_only: bool = True


class LegacyEvaluationPaymentArchive(BaseModel):
    id: UUID
    enrollment_id: UUID
    student_id: UUID
    student_name: str
    retry_of_cycle_id: UUID | None = None
    opportunity_number: int | None = None
    amount: Decimal
    currency: str
    status: EvaluationRetryPaymentStatus
    source: PaymentSource
    gateway_ref: str | None = None
    gateway_order_id: str | None = None
    gateway_payment_id: str | None = None
    paid_at: datetime | None = None
    reconciliation_code: str | None = None
    legacy: bool = True
    read_only: bool = True


class LegacyCycleList(BaseModel):
    items: list[LegacyEvaluationCycleArchive]
    total: int
    limit: int
    offset: int
    legacy: bool = True
    read_only: bool = True


class LegacyRewardList(BaseModel):
    items: list[LegacyRewardArchive]
    total: int
    limit: int
    offset: int
    legacy: bool = True
    read_only: bool = True


class LegacyPaymentList(BaseModel):
    items: list[LegacyEvaluationPaymentArchive]
    total: int
    limit: int
    offset: int
    legacy: bool = True
    read_only: bool = True
