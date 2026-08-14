import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.models.enums import SubscriptionStatus


class SubscriptionResponse(BaseModel):
    id: uuid.UUID
    enrollment_id: uuid.UUID
    status: SubscriptionStatus
    started_at: datetime
    next_billing_date: date


class SubscriptionStatusUpdateRequest(BaseModel):
    status: SubscriptionStatus