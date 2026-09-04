from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class DashboardSummaryResponse(BaseModel):
    students: int
    active_leads: int
    active_enrollments: int
    payments_this_month: int
    active_subscriptions: int
    open_evaluations: int
    rewards_ready_to_disburse: int
    revenue_this_month: Decimal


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
