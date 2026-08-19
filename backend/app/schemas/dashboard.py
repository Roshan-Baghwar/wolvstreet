from decimal import Decimal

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
