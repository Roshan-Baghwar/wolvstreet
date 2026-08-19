from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import (
    AdminUser,
    Enrollment,
    EvaluationAttempt,
    EvaluationRetryPayment,
    Lead,
    Payment,
    Reward,
    Student,
    Subscription,
)
from app.models.enums import (
    EnrollmentStatus,
    EvaluationRetryPaymentStatus,
    EvaluationStatus,
    LeadStatus,
    PaymentStatus,
    SubscriptionStatus,
)
from app.schemas.dashboard import DashboardSummaryResponse

router = APIRouter(prefix="/admin", tags=["admin"])


def _current_month_bounds(now: datetime) -> tuple[datetime, datetime]:
    month_start = datetime(now.year, now.month, 1)
    if now.month == 12:
        next_month_start = datetime(now.year + 1, 1, 1)
    else:
        next_month_start = datetime(now.year, now.month + 1, 1)
    return month_start, next_month_start


def _count(session: Session, model, *conditions) -> int:
    statement = select(func.count()).select_from(model)
    if conditions:
        statement = statement.where(*conditions)
    return session.exec(statement).one()


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> DashboardSummaryResponse:
    month_start, next_month_start = _current_month_bounds(datetime.utcnow())

    payment_month_conditions = (
        Payment.status == PaymentStatus.PAID,
        Payment.paid_at >= month_start,
        Payment.paid_at < next_month_start,
    )
    retry_month_conditions = (
        EvaluationRetryPayment.status == EvaluationRetryPaymentStatus.PAID,
        EvaluationRetryPayment.paid_at >= month_start,
        EvaluationRetryPayment.paid_at < next_month_start,
    )

    payment_revenue = session.exec(
        select(func.sum(Payment.amount)).where(*payment_month_conditions)
    ).one()
    retry_revenue = session.exec(
        select(func.sum(EvaluationRetryPayment.amount)).where(*retry_month_conditions)
    ).one()

    return DashboardSummaryResponse(
        students=_count(session, Student),
        active_leads=_count(
            session,
            Lead,
            Lead.status.in_(
                [
                    LeadStatus.NEW,
                    LeadStatus.ASSIGNED,
                    LeadStatus.CONTACTED,
                    LeadStatus.FOLLOW_UP,
                    LeadStatus.INTERESTED,
                    LeadStatus.VISIT_SCHEDULED,
                    LeadStatus.UNREACHABLE,
                ]
            ),
        ),
        active_enrollments=_count(
            session,
            Enrollment,
            Enrollment.status == EnrollmentStatus.ACTIVE,
        ),
        payments_this_month=_count(session, Payment, *payment_month_conditions),
        active_subscriptions=_count(
            session,
            Subscription,
            Subscription.status == SubscriptionStatus.ACTIVE,
        ),
        open_evaluations=_count(
            session,
            EvaluationAttempt,
            EvaluationAttempt.status.in_(
                [EvaluationStatus.NOT_STARTED, EvaluationStatus.IN_PROGRESS]
            ),
        ),
        rewards_ready_to_disburse=_count(
            session,
            Reward,
            Reward.received_at.is_not(None),
            Reward.paid_to_student_at.is_(None),
        ),
        revenue_this_month=(
            Decimal(payment_revenue or 0) + Decimal(retry_revenue or 0)
        ).quantize(Decimal("0.01")),
    )
