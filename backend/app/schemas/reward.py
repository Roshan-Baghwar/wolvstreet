import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class RewardCreateRequest(BaseModel):
    amount_to_student: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    amount_retained_by_wolvstreet: Decimal = Field(ge=0, decimal_places=2)


class RewardResponse(BaseModel):
    id: uuid.UUID
    evaluation_cycle_id: uuid.UUID
    amount_to_student: Decimal
    amount_retained_by_wolvstreet: Decimal
    received_at: Optional[datetime] = None
    paid_to_student_at: Optional[datetime] = None


class RewardDisburseRequest(BaseModel):
    received_at: Optional[datetime] = None
