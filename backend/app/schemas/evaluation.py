import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.models.enums import (
    EvaluationPhase,
    EvaluationRetryPaymentStatus,
    EvaluationStatus,
    PaymentSource,
)


class EvaluationCycleCreateRequest(BaseModel):
    enrollment_id: uuid.UUID
    opportunity_number: Optional[int] = None
    retry_of_cycle_id: Optional[uuid.UUID] = None


class EvaluationCycleResponse(BaseModel):
    id: uuid.UUID
    enrollment_id: uuid.UUID
    cycle_number: int
    opportunity_number: Optional[int] = None
    created_at: datetime
    retry_of_cycle_id: Optional[uuid.UUID] = None


class EvaluationAttemptCreateRequest(BaseModel):
    phase: EvaluationPhase
    account_provider: Optional[str] = None
    account_size: Optional[Decimal] = None


class EvaluationAttemptResponse(BaseModel):
    id: uuid.UUID
    evaluation_cycle_id: uuid.UUID
    enrollment_id: uuid.UUID
    phase: EvaluationPhase
    status: EvaluationStatus
    account_provider: Optional[str] = None
    account_size: Optional[Decimal] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    notes: Optional[str] = None


class EvaluationAttemptStatusUpdateRequest(BaseModel):
    status: EvaluationStatus
    notes: Optional[str] = None


class EvaluationRetryPaymentResponse(BaseModel):
    id: uuid.UUID
    enrollment_id: uuid.UUID
    retry_of_cycle_id: Optional[uuid.UUID] = None
    opportunity_number: Optional[int] = None
    amount: Decimal
    currency: str
    status: EvaluationRetryPaymentStatus
    source: PaymentSource
    gateway_ref: Optional[str] = None
    gateway_order_id: Optional[str] = None
    gateway_payment_id: Optional[str] = None
    paid_at: Optional[datetime] = None


class EvaluationRetryPaymentStatusUpdateRequest(BaseModel):
    status: EvaluationRetryPaymentStatus
    gateway_ref: Optional[str] = None
