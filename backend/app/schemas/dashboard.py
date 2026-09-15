from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class AcademyLifecycleCounts(BaseModel):
    pending_activation: int
    active_within_term: int
    completion_due: int
    completed: int
    withdrawn: int
    reconciliation_required: int


class DashboardSummaryResponse(BaseModel):
    students: int
    active_leads: int
    active_enrollments: int
    payments_this_month: int
    active_subscriptions: int
    open_evaluations: int
    rewards_ready_to_disburse: int
    # Deprecated compatibility field; the dashboard uses classified gross collections.
    revenue_this_month: Decimal
    academy_gross_collections_this_month: Decimal
    lab_gross_collections_this_month: Decimal
    pending_billing_orders: int
    finance_review_required: int
    academy_lifecycle: AcademyLifecycleCounts


class DashboardNotification(BaseModel):
    key: str
    message: str
    count: int
    tone: Literal["info", "warning"]
    destination: str


class DashboardActivityItem(BaseModel):
    type: str
    title: str
    context: str
    timestamp: datetime
    destination: str


class DashboardOperationsResponse(BaseModel):
    notifications: list[DashboardNotification]
    recent_activity: list[DashboardActivityItem]
