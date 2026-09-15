import uuid
from datetime import date, datetime
from typing import Optional

from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import SubscriptionStatus


class Subscription(SQLModel, table=True):
    """Preserved legacy monthly-subscription history.

    Current Lab entitlement uses MembershipPeriod rows and Academy access uses
    AcademyEnrollmentTerm. Generic Subscription mutations are deliberately
    closed by the central product-operation policy.
    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True, unique=True)
    status: SubscriptionStatus = Field(default=SubscriptionStatus.ACTIVE)
    started_at: datetime = Field(default_factory=utc_now_naive)
    next_billing_date: date
    cancel_at_period_end: bool = Field(default=False)
    cancelled_at: Optional[datetime] = None
    updated_at: datetime = Field(default_factory=utc_now_naive)
