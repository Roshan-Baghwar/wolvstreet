import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel


class RewardCreateRequest(BaseModel):
    amount_retained_by_wolvstreet: Decimal
    amount_to_student: Optional[Decimal] = None


class RewardResponse(BaseModel):
    id: uuid.UUID
    evaluation_attempt_id: uuid.UUID
    amount_to_student: Decimal
    amount_retained_by_wolvstreet: Decimal
    received_at: Optional[datetime] = None
    paid_to_student_at: Optional[datetime] = None


class RewardDisburseRequest(BaseModel):
    received_at: Optional[datetime] = None