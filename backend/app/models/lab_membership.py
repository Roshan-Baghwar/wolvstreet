import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, text
from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import BillingOrderPurpose, BillingOrderStatus


class BillingOrder(SQLModel, table=True):
    __table_args__ = (
        CheckConstraint("amount = 4999.00", name="ck_billingorder_lab_amount"),
        CheckConstraint("currency = 'INR'", name="ck_billingorder_lab_currency"),
        CheckConstraint(
            "(service_period_start IS NULL AND service_period_end IS NULL) OR "
            "(service_period_start IS NOT NULL AND service_period_end > service_period_start)",
            name="ck_billingorder_service_period",
        ),
        Index("ix_billingorder_enrollment_status", "enrollment_id", "status"),
        Index(
            "uq_billingorder_pending_initial",
            "enrollment_id",
            unique=True,
            postgresql_where=text("purpose = 'LAB_INITIAL_MEMBERSHIP' AND status = 'PENDING'"),
            sqlite_where=text("purpose = 'LAB_INITIAL_MEMBERSHIP' AND status = 'PENDING'"),
        ),
        Index(
            "uq_billingorder_pending_renewal",
            "subscription_id",
            unique=True,
            postgresql_where=text("purpose = 'LAB_MEMBERSHIP_RENEWAL' AND status = 'PENDING'"),
            sqlite_where=text("purpose = 'LAB_MEMBERSHIP_RENEWAL' AND status = 'PENDING'"),
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    subscription_id: Optional[uuid.UUID] = Field(default=None, foreign_key="subscription.id", index=True)
    purpose: BillingOrderPurpose = Field(index=True)
    status: BillingOrderStatus = Field(default=BillingOrderStatus.PENDING, index=True)
    amount: Decimal = Field(default=Decimal("4999.00"), decimal_places=2)
    currency: str = Field(default="INR", max_length=3)
    service_period_start: Optional[datetime] = None
    service_period_end: Optional[datetime] = None
    due_at: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    provider_link_id: Optional[str] = Field(default=None, unique=True)
    provider_link_url: Optional[str] = None
    reconciliation_reason: Optional[str] = None
    created_by_admin_id: uuid.UUID = Field(foreign_key="adminuser.id")
    created_at: datetime = Field(default_factory=utc_now_naive)
    updated_at: datetime = Field(default_factory=utc_now_naive)


class MembershipPeriod(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("billing_order_id", name="uq_membershipperiod_billing_order"),
        UniqueConstraint(
            "subscription_id", "starts_at", "ends_at",
            name="uq_membershipperiod_subscription_bounds",
        ),
        CheckConstraint("ends_at > starts_at", name="ck_membershipperiod_positive_range"),
        Index("ix_membershipperiod_subscription_bounds", "subscription_id", "starts_at", "ends_at"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    subscription_id: uuid.UUID = Field(foreign_key="subscription.id", index=True)
    billing_order_id: uuid.UUID = Field(foreign_key="billingorder.id", index=True)
    starts_at: datetime
    ends_at: datetime
    created_at: datetime = Field(default_factory=utc_now_naive)
