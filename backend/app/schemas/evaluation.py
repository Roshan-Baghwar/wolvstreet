import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.models.enums import EvaluationPhase, EvaluationStatus


class EvaluationAttemptCreateRequest(BaseModel):
    phase: EvaluationPhase
    account_provider: Optional[str] = None
    account_size: Optional[Decimal] = None


class EvaluationAttemptResponse(BaseModel):
    id: uuid.UUID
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