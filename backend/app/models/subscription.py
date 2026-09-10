import uuid
from datetime import date, datetime
from typing import Optional

from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import SubscriptionStatus


class Subscription(SQLModel, table=True):
    """One per enrollment, only meaningful for MONTHLY-billing products
    (Guided Trading). Billing itself is manual-link-based to start: an
    admin calls the 'generate this cycle's link' endpoint, and once the
    webhook confirms payment, next_billing_date advances by one month
    automatically. No Razorpay Subscriptions API auto-charging yet —
    that's a clean upgrade path later without a schema change."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True, unique=True)
    status: SubscriptionStatus = Field(default=SubscriptionStatus.ACTIVE)
    started_at: datetime = Field(default_factory=utc_now_naive)
    next_billing_date: date
    cancel_at_period_end: bool = Field(default=False)
    cancelled_at: Optional[datetime] = None
    updated_at: datetime = Field(default_factory=utc_now_naive)
