from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import EnrollmentStatus, ProductType
from app.schemas.evaluation import EvaluationAttemptResponse, EvaluationCycleResponse, EvaluationRetryPaymentResponse
from app.schemas.reward import RewardResponse


class LifecycleProduct(BaseModel):
    id: UUID
    name: str
    type: ProductType
    duration_months: int | None


class LifecycleStudent(BaseModel):
    id: UUID
    full_name: str
    email: str
    phone: str


class LifecycleCohort(BaseModel):
    id: UUID
    name: str
    start_date: date
    end_date: date | None


class LifecycleCycle(EvaluationCycleResponse):
    is_legacy: bool
    attempts: list[EvaluationAttemptResponse]
    result: Literal["in_progress", "failed", "passed"]
    reward: RewardResponse | None
    reward_state: Literal["none", "awaiting_receipt", "ready_to_disburse", "disbursed"]


class EvaluationOpportunity(BaseModel):
    opportunity_number: int
    available_from: date | None
    is_available: bool
    is_used: bool
    state: Literal["available", "not_yet_available", "used", "cycle_in_progress", "inactive", "earlier_milestone", "historical"]
    payment: EvaluationRetryPaymentResponse | None
    cycle: LifecycleCycle | None


class EvaluationLifecycle(BaseModel):
    enrollment_id: UUID
    student: LifecycleStudent
    fee_amount: Decimal
    evaluation_fee_amount: Decimal
    status: EnrollmentStatus
    product: LifecycleProduct
    cohort: LifecycleCohort | None
    start_date: date | None
    end_date: date | None
    timing_unknown_reason: str | None
    early_completion_eligible: bool
    normal_completion_eligible: bool | None
    completed: bool
    evaluation_complete: bool = Field(description="Historical summary: at least one cycle passed; does not block later milestone participation.")
    opportunities: list[EvaluationOpportunity]
    cycles: list[LifecycleCycle]
    legacy_payments: list[EvaluationRetryPaymentResponse]


class AcademyCompletionResponse(BaseModel):
    mode: Literal["early", "normal"]
    lifecycle: EvaluationLifecycle


class EvaluationRegistryRow(BaseModel):
    enrollment_id: UUID
    status: EnrollmentStatus
    enrolled_at: datetime
    fee_amount: Decimal
    student: LifecycleStudent
    product: LifecycleProduct
    cohort: LifecycleCohort | None
    opportunity_count: int
    used_opportunity_count: int
    available_opportunity: int | None
    next_opportunity: int | None
    next_available_from: date | None
    active_stage: str | None
    latest_result: str
    payment_state: str
    reward_state: str
    early_completion_eligible: bool
    normal_completion_eligible: bool | None
    completed: bool


class EvaluationRegistryResponse(BaseModel):
    items: list[EvaluationRegistryRow]
    total: int
    limit: int
    offset: int
