import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.models.enums import PaymentStatus


class PaymentCreateRequest(BaseModel):
    amount: Decimal
    gateway_ref: Optional[str] = None


class PaymentResponse(BaseModel):
    id: uuid.UUID
    enrollment_id: uuid.UUID
    amount: Decimal
    status: PaymentStatus
    gateway_ref: Optional[str] = None
    paid_at: Optional[datetime] = None


class PaymentStatusUpdateRequest(BaseModel):
    status: PaymentStatus
    gateway_ref: Optional[str] = None