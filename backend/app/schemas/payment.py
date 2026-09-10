import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import BillingOrderPurpose, PaymentSource, PaymentStatus


class PaymentCreateRequest(BaseModel):
    amount: Decimal = Field(ge=0, decimal_places=2)
    gateway_ref: Optional[str] = None


class PaymentResponse(BaseModel):
    id: uuid.UUID
    enrollment_id: uuid.UUID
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
    purpose: Optional[BillingOrderPurpose] = None
    recorded_by_admin_id: Optional[uuid.UUID] = None


class PaymentStatusUpdateRequest(BaseModel):
    status: PaymentStatus
    gateway_ref: Optional[str] = None
