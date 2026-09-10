from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import (
    AdminUser, BillingOrder, Enrollment, EvaluationCycle, EvaluationRetryPayment, Payment,
    Product, Reward, Student, Subscription,
)
from app.models.enums import (
    EvaluationRetryPaymentStatus, PaymentSource, PaymentStatus, SubscriptionStatus,
)
from app.schemas.finance import (
    FinanceEnrollment, FinancePaymentProduct, FinancePaymentRow,
    FinancePaymentsResponse, FinanceRewardProduct, FinanceRewardRow,
    FinanceStudent, FinanceSubscriptionProduct, FinanceSubscriptionRow,
    FinanceSummaryResponse, RewardState,
)

router = APIRouter(prefix="/admin/finance", tags=["admin-finance"])
BUSINESS_TIMEZONE = ZoneInfo("Asia/Kolkata")


def _month_bounds(now: datetime) -> tuple[datetime, datetime]:
    start = datetime(now.year, now.month, 1)
    end = datetime(now.year + (now.month == 12), 1 if now.month == 12 else now.month + 1, 1)
    return start, end


def _utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _date_start(value: date) -> datetime:
    return datetime.combine(value, time.min)


def _student(student: Student) -> FinanceStudent:
    return FinanceStudent(id=student.id, full_name=student.full_name, email=student.email, phone=student.phone)


@router.get("/summary", response_model=FinanceSummaryResponse)
def get_finance_summary(
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> FinanceSummaryResponse:
    now = datetime.now(timezone.utc)
    month_start, next_month_start = _month_bounds(now)
    payment_month = (
        Payment.status == PaymentStatus.PAID,
        Payment.paid_at >= month_start,
        Payment.paid_at < next_month_start,
    )
    retry_month = (
        EvaluationRetryPayment.status == EvaluationRetryPaymentStatus.PAID,
        EvaluationRetryPayment.paid_at >= month_start,
        EvaluationRetryPayment.paid_at < next_month_start,
    )
    payment_revenue = session.exec(select(func.sum(Payment.amount)).where(*payment_month)).one()
    retry_revenue = session.exec(select(func.sum(EvaluationRetryPayment.amount)).where(*retry_month)).one()
    local_today = now.astimezone(BUSINESS_TIMEZONE).date()
    due_end = local_today + timedelta(days=30)

    def count(model, *conditions):
        return session.exec(select(func.count()).select_from(model).where(*conditions)).one()

    return FinanceSummaryResponse(
        revenue_received_this_month=(Decimal(payment_revenue or 0) + Decimal(retry_revenue or 0)).quantize(Decimal("0.01")),
        paid_enrollment_payments_this_month=count(Payment, *payment_month),
        pending_payment_attempts=count(Payment, Payment.status == PaymentStatus.PENDING),
        failed_payment_attempts=count(Payment, Payment.status == PaymentStatus.FAILED),
        refunded_payment_records=count(Payment, Payment.status == PaymentStatus.REFUNDED),
        active_subscriptions=count(Subscription, Subscription.status == SubscriptionStatus.ACTIVE),
        past_due_subscriptions=count(Subscription, Subscription.status == SubscriptionStatus.PAST_DUE),
        active_renewals_due_within_30_days=count(
            Subscription,
            Subscription.status == SubscriptionStatus.ACTIVE,
            Subscription.next_billing_date >= local_today,
            Subscription.next_billing_date <= due_end,
        ),
        rewards_ready_to_disburse=count(Reward, Reward.received_at.is_not(None), Reward.paid_to_student_at.is_(None)),
        rewards_disbursed_this_month=count(
            Reward,
            Reward.paid_to_student_at >= month_start,
            Reward.paid_to_student_at < next_month_start,
        ),
    )


@router.get("/payments", response_model=FinancePaymentsResponse)
def list_finance_payments(
    search: Optional[str] = None,
    payment_status: Optional[PaymentStatus] = Query(default=None, alias="status"),
    source: Optional[PaymentSource] = None,
    product_id: Optional[UUID] = None,
    paid_from: Optional[date] = None,
    paid_to: Optional[date] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> FinancePaymentsResponse:
    conditions = []
    if search and (term := search.strip()):
        pattern = f"%{term}%"
        conditions.append(or_(Student.full_name.ilike(pattern), Student.email.ilike(pattern), Student.phone.ilike(pattern)))
    if payment_status is not None:
        conditions.append(Payment.status == payment_status)
    if source is not None:
        conditions.append(Payment.source == source)
    if product_id is not None:
        conditions.append(Product.id == product_id)
    if paid_from is not None:
        conditions.append(Payment.paid_at >= _date_start(paid_from))
    if paid_to is not None:
        conditions.append(Payment.paid_at < _date_start(paid_to + timedelta(days=1)))

    base = (
        select(Payment, Enrollment, Student, Product, BillingOrder)
        .select_from(Payment)
        .join(Enrollment, Enrollment.id == Payment.enrollment_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Product, Product.id == Enrollment.product_id)
        .outerjoin(BillingOrder, BillingOrder.id == Payment.billing_order_id)
        .where(*conditions)
    )
    total = session.exec(
        select(func.count()).select_from(Payment)
        .join(Enrollment, Enrollment.id == Payment.enrollment_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Product, Product.id == Enrollment.product_id)
        .where(*conditions)
    ).one()
    rows = session.exec(
        base.order_by(Payment.paid_at.is_(None), Payment.paid_at.desc(), Student.full_name, Payment.id)
        .offset(offset).limit(limit)
    ).all()
    return FinancePaymentsResponse(
        items=[FinancePaymentRow(
            id=payment.id, amount=payment.amount, currency=payment.currency,
            status=payment.status, source=payment.source, gateway_ref=payment.gateway_ref,
            gateway_order_id=payment.gateway_order_id, gateway_payment_id=payment.gateway_payment_id,
            consent_warning=payment.consent_warning, paid_at=_utc(payment.paid_at),
            billing_order_id=payment.billing_order_id,
            billing_order_purpose=order.purpose if order else None,
            financial_purpose=(order.purpose.value if order else "academy_course" if product.type.value == "academy" else "legacy_unclassified"),
            enrollment=FinanceEnrollment(id=enrollment.id, status=enrollment.status, fee_amount=enrollment.fee_amount),
            student=_student(student),
            product=FinancePaymentProduct(id=product.id, name=product.name, type=product.type),
        ) for payment, enrollment, student, product, order in rows],
        total=int(total), limit=limit, offset=offset,
    )


@router.get("/subscriptions", response_model=list[FinanceSubscriptionRow])
def list_finance_subscriptions(
    search: Optional[str] = None,
    subscription_status: Optional[SubscriptionStatus] = Query(default=None, alias="status"),
    product_id: Optional[UUID] = None,
    due_within_days: Optional[int] = Query(default=None, ge=0, le=365),
    billing_date_passed: Optional[bool] = None,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> list[FinanceSubscriptionRow]:
    ranked_payments = (
        select(
            Payment.enrollment_id.label("enrollment_id"),
            Payment.paid_at.label("latest_paid_at"),
            Payment.amount.label("latest_amount"),
            func.row_number().over(
                partition_by=Payment.enrollment_id,
                order_by=(Payment.paid_at.desc(), Payment.id),
            ).label("payment_rank"),
        )
        .where(Payment.status == PaymentStatus.PAID, Payment.paid_at.is_not(None))
        .subquery()
    )
    paid = (
        select(
            ranked_payments.c.enrollment_id,
            ranked_payments.c.latest_paid_at,
            ranked_payments.c.latest_amount,
        )
        .where(ranked_payments.c.payment_rank == 1)
        .subquery()
    )
    conditions = []
    if search and (term := search.strip()):
        pattern = f"%{term}%"
        conditions.append(or_(Student.full_name.ilike(pattern), Student.email.ilike(pattern), Student.phone.ilike(pattern)))
    if subscription_status is not None:
        conditions.append(Subscription.status == subscription_status)
    if product_id is not None:
        conditions.append(Product.id == product_id)
    today = datetime.now(timezone.utc).astimezone(BUSINESS_TIMEZONE).date()
    if due_within_days is not None:
        conditions.extend((Subscription.next_billing_date >= today, Subscription.next_billing_date <= today + timedelta(days=due_within_days)))
    if billing_date_passed is True:
        conditions.append(Subscription.next_billing_date < today)
    elif billing_date_passed is False:
        conditions.append(Subscription.next_billing_date >= today)

    rows = session.exec(
        select(Subscription, Enrollment, Student, Product, paid.c.latest_paid_at, paid.c.latest_amount)
        .select_from(Subscription)
        .join(Enrollment, Enrollment.id == Subscription.enrollment_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Product, Product.id == Enrollment.product_id)
        .outerjoin(paid, paid.c.enrollment_id == Enrollment.id)
        .where(*conditions)
        .order_by(Subscription.next_billing_date, Student.full_name, Subscription.id)
    ).all()
    return [FinanceSubscriptionRow(
        id=subscription.id, status=subscription.status, started_at=_utc(subscription.started_at),
        next_billing_date=subscription.next_billing_date,
        billing_date_passed=subscription.next_billing_date < today,
        enrollment=FinanceEnrollment(id=enrollment.id, status=enrollment.status, fee_amount=enrollment.fee_amount),
        student=_student(student),
        product=FinanceSubscriptionProduct(id=product.id, name=product.name, billing_cycle=product.billing_cycle, current_price=product.price),
        last_successful_payment_at=_utc(latest_paid_at), last_successful_payment_amount=latest_amount,
    ) for subscription, enrollment, student, product, latest_paid_at, latest_amount in rows]


def _reward_state(reward: Reward) -> RewardState:
    if reward.paid_to_student_at is not None:
        return "disbursed"
    if reward.received_at is not None:
        return "ready_to_disburse"
    return "awaiting_receipt"


@router.get("/rewards", response_model=list[FinanceRewardRow])
def list_finance_rewards(
    search: Optional[str] = None,
    state: Optional[RewardState] = None,
    product_id: Optional[UUID] = None,
    received_from: Optional[date] = None,
    received_to: Optional[date] = None,
    disbursed_from: Optional[date] = None,
    disbursed_to: Optional[date] = None,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> list[FinanceRewardRow]:
    conditions = []
    if search and (term := search.strip()):
        pattern = f"%{term}%"
        conditions.append(or_(Student.full_name.ilike(pattern), Student.email.ilike(pattern), Student.phone.ilike(pattern)))
    if product_id is not None:
        conditions.append(Product.id == product_id)
    if state == "awaiting_receipt":
        conditions.extend((Reward.received_at.is_(None), Reward.paid_to_student_at.is_(None)))
    elif state == "ready_to_disburse":
        conditions.extend((Reward.received_at.is_not(None), Reward.paid_to_student_at.is_(None)))
    elif state == "disbursed":
        conditions.append(Reward.paid_to_student_at.is_not(None))
    for column, start, end in ((Reward.received_at, received_from, received_to), (Reward.paid_to_student_at, disbursed_from, disbursed_to)):
        if start is not None:
            conditions.append(column >= _date_start(start))
        if end is not None:
            conditions.append(column < _date_start(end + timedelta(days=1)))

    rows = session.exec(
        select(Reward, EvaluationCycle, Enrollment, Student, Product)
        .select_from(Reward)
        .join(EvaluationCycle, EvaluationCycle.id == Reward.evaluation_cycle_id)
        .join(Enrollment, Enrollment.id == EvaluationCycle.enrollment_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Product, Product.id == Enrollment.product_id)
        .where(*conditions)
        .order_by(Reward.paid_to_student_at.is_(None), Reward.paid_to_student_at.desc(), Reward.received_at.is_(None), Reward.received_at.desc(), Student.full_name, Reward.id)
    ).all()
    return [FinanceRewardRow(
        id=reward.id, amount_to_student=reward.amount_to_student,
        amount_retained_by_wolvstreet=reward.amount_retained_by_wolvstreet,
        received_at=_utc(reward.received_at), paid_to_student_at=_utc(reward.paid_to_student_at),
        state=_reward_state(reward), evaluation_cycle_id=cycle.id,
        cycle_number=cycle.cycle_number, enrollment_id=enrollment.id,
        student=_student(student), product=FinanceRewardProduct(id=product.id, name=product.name),
    ) for reward, cycle, enrollment, student, product in rows]
