import calendar
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from fastapi import HTTPException
from sqlmodel import Session, select

from app.core.lab_policy import LAB_LAUNCH_PRICE
from app.core.time import utc_now_naive
from app.models import (
    BillingOrder,
    ConsentArtifact,
    Enrollment,
    LegalConsent,
    MembershipPeriod,
    Payment,
    Product,
    Subscription,
)
from app.models.enums import (
    BillingOrderPurpose,
    BillingOrderStatus,
    ConsentArtifactSecurityStatus,
    ConsentStatus,
    EnrollmentStatus,
    PaymentSource,
    PaymentStatus,
    ProductType,
    SubscriptionStatus,
)
from app.services.consent import LAB_REQUIRED_CONSENT_TYPES, get_missing_consents
from app.services.enrollment_guards import lock_enrollment
from app.services.lab_eligibility import evaluate_lab_eligibility
from app.core.product_operations import require_billing_purpose


def add_calendar_month(value: datetime) -> datetime:
    month = value.month + 1
    year = value.year + (month - 1) // 12
    month = ((month - 1) % 12) + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


def require_lab_enrollment(session: Session, enrollment_id: UUID, *, lock: bool = True) -> tuple[Enrollment, Product]:
    enrollment = lock_enrollment(session, enrollment_id) if lock else session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(404, "Enrollment not found.")
    product = session.get(Product, enrollment.product_id)
    if product is None or product.type != ProductType.LAB:
        raise HTTPException(409, "This operation requires a WOLVS Lab enrollment.")
    return enrollment, product


def lab_consent_readiness(session: Session, enrollment_id: UUID) -> dict:
    rows = list(session.exec(
        select(LegalConsent, ConsentArtifact)
        .join(ConsentArtifact, ConsentArtifact.consent_id == LegalConsent.id, isouter=True)
        .where(LegalConsent.enrollment_id == enrollment_id)
    ))
    verified = {
        row.document_type for row, artifact in rows
        if row.status == ConsentStatus.VERIFIED and row.template_version_id is not None
        and artifact is not None and artifact.security_status == ConsentArtifactSecurityStatus.CLEAN
    }
    pending = {row.document_type for row, _artifact in rows if row.status == ConsentStatus.PENDING_VERIFICATION}
    rejected = {row.document_type for row, _artifact in rows if row.status == ConsentStatus.REJECTED}
    required = list(LAB_REQUIRED_CONSENT_TYPES)
    missing = [item for item in required if item not in verified]
    return {
        "required_types": required,
        "verified_types": [item for item in required if item in verified],
        "missing_types": missing,
        "pending_types": [item for item in required if item in pending],
        "rejected_types": [item for item in required if item in rejected],
        "complete": not missing,
    }


def lock_billing_order(session: Session, order_id: UUID) -> BillingOrder:
    order = session.exec(
        select(BillingOrder).where(BillingOrder.id == order_id)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    if order is None:
        raise HTTPException(404, "Billing order not found.")
    return order


def lock_subscription(session: Session, subscription_id: UUID) -> Subscription:
    subscription = session.exec(
        select(Subscription).where(Subscription.id == subscription_id)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    if subscription is None:
        raise HTTPException(404, "Subscription not found.")
    return subscription


def _periods(session: Session, subscription_id: UUID) -> list[MembershipPeriod]:
    return list(session.exec(
        select(MembershipPeriod)
        .where(MembershipPeriod.subscription_id == subscription_id)
        .order_by(MembershipPeriod.starts_at, MembershipPeriod.id)
    ))


def active_period(periods: list[MembershipPeriod], now: datetime) -> MembershipPeriod | None:
    return next((period for period in periods if period.starts_at <= now < period.ends_at), None)


def create_initial_order(session: Session, enrollment_id: UUID, admin_id: UUID) -> BillingOrder:
    enrollment, product = require_lab_enrollment(session, enrollment_id)
    require_billing_purpose(product.type, BillingOrderPurpose.LAB_INITIAL_MEMBERSHIP)
    if enrollment.status in (EnrollmentStatus.COMPLETED, EnrollmentStatus.WITHDRAWN):
        raise HTTPException(409, "Historical or withdrawn Lab enrollment cannot start billing.")
    if not product.is_active:
        raise HTTPException(409, "The WOLVS Lab product is not active.")
    eligibility = evaluate_lab_eligibility(session, enrollment.student_id)
    if not eligibility.eligible:
        raise HTTPException(409, {"reason_code": eligibility.reason_code.value, "message": eligibility.message})
    missing = get_missing_consents(session, enrollment_id)
    if missing:
        raise HTTPException(409, {"reason_code": "lab_consent_incomplete", "missing_types": sorted(item.value for item in missing)})
    subscription = session.exec(select(Subscription).where(Subscription.enrollment_id == enrollment_id)).first()
    if subscription is not None:
        raise HTTPException(409, "Initial membership has already been established; create a renewal order instead.")
    existing = session.exec(select(BillingOrder).where(
        BillingOrder.enrollment_id == enrollment_id,
        BillingOrder.purpose == BillingOrderPurpose.LAB_INITIAL_MEMBERSHIP,
        BillingOrder.status == BillingOrderStatus.PENDING,
    )).first()
    if existing:
        return existing
    if session.exec(select(BillingOrder.id).where(
        BillingOrder.enrollment_id == enrollment_id,
        BillingOrder.purpose == BillingOrderPurpose.LAB_INITIAL_MEMBERSHIP,
        BillingOrder.status == BillingOrderStatus.PAID,
    )).first():
        raise HTTPException(409, "The initial membership order is already paid.")
    order = BillingOrder(
        enrollment_id=enrollment_id,
        purpose=BillingOrderPurpose.LAB_INITIAL_MEMBERSHIP,
        amount=LAB_LAUNCH_PRICE,
        currency="INR",
        created_by_admin_id=admin_id,
    )
    session.add(order)
    session.flush()
    return order


def create_renewal_order(session: Session, enrollment_id: UUID, admin_id: UUID, now: datetime | None = None) -> BillingOrder:
    now = now or utc_now_naive()
    enrollment, product = require_lab_enrollment(session, enrollment_id)
    require_billing_purpose(product.type, BillingOrderPurpose.LAB_MEMBERSHIP_RENEWAL)
    if enrollment.status == EnrollmentStatus.WITHDRAWN:
        raise HTTPException(409, "Cancelled Lab membership cannot be renewed.")
    eligibility = evaluate_lab_eligibility(session, enrollment.student_id)
    if not eligibility.eligible:
        raise HTTPException(409, {"reason_code": eligibility.reason_code.value, "message": eligibility.message})
    if get_missing_consents(session, enrollment_id):
        raise HTTPException(409, "Verified Lab consent is required before renewal billing.")
    subscription = session.exec(
        select(Subscription).where(Subscription.enrollment_id == enrollment_id)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    if subscription is None:
        raise HTTPException(409, "Create and settle the initial membership order first.")
    if subscription.cancel_at_period_end:
        raise HTTPException(409, "Undo scheduled cancellation before creating a renewal order.")
    existing = session.exec(select(BillingOrder).where(
        BillingOrder.subscription_id == subscription.id,
        BillingOrder.purpose == BillingOrderPurpose.LAB_MEMBERSHIP_RENEWAL,
        BillingOrder.status == BillingOrderStatus.PENDING,
    )).first()
    if existing:
        return existing
    periods = _periods(session, subscription.id)
    if not periods:
        raise HTTPException(409, "The subscription has no paid membership period.")
    current = active_period(periods, now)
    future = [period for period in periods if period.starts_at > now]
    if future:
        raise HTTPException(409, "Only one future paid renewal period is supported.")
    start = max(period.ends_at for period in periods) if current else None
    end = add_calendar_month(start) if start else None
    order = BillingOrder(
        enrollment_id=enrollment_id,
        subscription_id=subscription.id,
        purpose=BillingOrderPurpose.LAB_MEMBERSHIP_RENEWAL,
        amount=LAB_LAUNCH_PRICE,
        currency="INR",
        service_period_start=start,
        service_period_end=end,
        created_by_admin_id=admin_id,
    )
    session.add(order)
    session.flush()
    return order


def _advance_membership_for_paid_order(session: Session, order: BillingOrder, settled_at: datetime) -> MembershipPeriod | None:
    existing_period = session.exec(select(MembershipPeriod).where(MembershipPeriod.billing_order_id == order.id)).first()
    if existing_period:
        order.reconciliation_reason = None
        return existing_period
    enrollment, product = require_lab_enrollment(session, order.enrollment_id)
    require_billing_purpose(product.type, order.purpose)
    eligibility = evaluate_lab_eligibility(session, enrollment.student_id)
    missing = get_missing_consents(session, enrollment.id)
    if missing or not eligibility.eligible:
        order.reconciliation_reason = "lab_consent_incomplete" if missing else eligibility.reason_code.value
        order.updated_at = utc_now_naive()
        session.add(order)
        return None
    subscription = None
    if order.subscription_id:
        subscription = lock_subscription(session, order.subscription_id)
    else:
        subscription = session.exec(
            select(Subscription).where(Subscription.enrollment_id == enrollment.id)
            .with_for_update().execution_options(populate_existing=True)
        ).first()
    start = order.service_period_start or settled_at
    end = order.service_period_end or add_calendar_month(start)
    if subscription is None:
        subscription = Subscription(
            enrollment_id=enrollment.id,
            status=SubscriptionStatus.ACTIVE,
            started_at=start,
            next_billing_date=end.date(),
        )
        session.add(subscription)
        session.flush()
    periods = _periods(session, subscription.id)
    if any(start < period.ends_at and period.starts_at < end for period in periods):
        order.reconciliation_reason = "service_period_overlap"
        order.updated_at = utc_now_naive()
        session.add(order)
        return None
    period = MembershipPeriod(
        subscription_id=subscription.id,
        billing_order_id=order.id,
        starts_at=start,
        ends_at=end,
    )
    session.add(period)
    order.subscription_id = subscription.id
    order.service_period_start = start
    order.service_period_end = end
    order.reconciliation_reason = None
    order.updated_at = utc_now_naive()
    subscription.next_billing_date = max(end, *(item.ends_at for item in periods)).date() if periods else end.date()
    subscription.status = SubscriptionStatus.ACTIVE
    subscription.cancelled_at = None
    subscription.updated_at = utc_now_naive()
    if start <= settled_at < end:
        enrollment.status = EnrollmentStatus.ACTIVE
    session.add(order)
    session.add(subscription)
    session.add(enrollment)
    session.flush()
    return period


def settle_billing_order(
    session: Session,
    order_id: UUID,
    payment: Payment,
    *,
    settled_at: datetime | None = None,
    duplicate_ok: bool = False,
) -> tuple[BillingOrder, MembershipPeriod | None, bool]:
    settled_at = settled_at or utc_now_naive()
    order = lock_billing_order(session, order_id)
    _enrollment, product = require_lab_enrollment(session, order.enrollment_id)
    require_billing_purpose(product.type, order.purpose)
    if payment.billing_order_id != order.id or payment.enrollment_id != order.enrollment_id:
        raise HTTPException(409, "Payment does not belong to this billing order.")
    if payment.amount != order.amount or payment.currency.upper() != order.currency:
        raise HTTPException(409, "Payment amount or currency does not match the billing order.")
    if order.status == BillingOrderStatus.PAID:
        if payment.status == PaymentStatus.PAID and duplicate_ok:
            period = _advance_membership_for_paid_order(session, order, order.paid_at or settled_at)
            return order, period, True
        raise HTTPException(409, "Billing order is already paid.")
    if order.status != BillingOrderStatus.PENDING:
        raise HTTPException(409, f"A {order.status.value} billing order cannot be settled.")
    if payment.status == PaymentStatus.PAID:
        raise HTTPException(409, "Payment is already settled against another state.")
    payment.status = PaymentStatus.PAID
    payment.paid_at = settled_at
    payment.consent_warning = bool(get_missing_consents(session, order.enrollment_id))
    order.status = BillingOrderStatus.PAID
    order.paid_at = settled_at
    order.updated_at = settled_at
    session.add(payment)
    session.add(order)
    session.flush()
    period = _advance_membership_for_paid_order(session, order, settled_at)
    return order, period, False


def schedule_cancellation(session: Session, subscription_id: UUID) -> Subscription:
    subscription = lock_subscription(session, subscription_id)
    enrollment, _product = require_lab_enrollment(session, subscription.enrollment_id)
    periods = _periods(session, subscription.id)
    now = utc_now_naive()
    if not active_period(periods, now):
        raise HTTPException(409, "Only an active paid Lab membership can schedule cancellation.")
    if subscription.cancel_at_period_end:
        return subscription
    subscription.cancel_at_period_end = True
    subscription.updated_at = now
    pending = list(session.exec(select(BillingOrder).where(
        BillingOrder.subscription_id == subscription.id,
        BillingOrder.purpose == BillingOrderPurpose.LAB_MEMBERSHIP_RENEWAL,
        BillingOrder.status == BillingOrderStatus.PENDING,
    )))
    for order in pending:
        if session.exec(select(Payment.id).where(Payment.billing_order_id == order.id)).first():
            continue
        order.status = BillingOrderStatus.CANCELLED
        order.cancelled_at = now
        order.updated_at = now
        session.add(order)
    session.add(subscription)
    return subscription


def undo_cancellation(session: Session, subscription_id: UUID) -> Subscription:
    subscription = lock_subscription(session, subscription_id)
    require_lab_enrollment(session, subscription.enrollment_id)
    periods = _periods(session, subscription.id)
    now = utc_now_naive()
    if not subscription.cancel_at_period_end:
        return subscription
    if not active_period(periods, now) or subscription.status == SubscriptionStatus.CANCELLED:
        raise HTTPException(409, "Scheduled cancellation can no longer be reversed.")
    subscription.cancel_at_period_end = False
    subscription.updated_at = now
    session.add(subscription)
    return subscription


@dataclass(frozen=True)
class ReconciliationChange:
    subscription_id: UUID
    enrollment_id: UUID
    previous_status: SubscriptionStatus
    next_status: SubscriptionStatus
    reason: str


def reconcile_memberships(
    session: Session,
    *,
    now: datetime | None = None,
    apply: bool = False,
) -> tuple[int, list[ReconciliationChange], int]:
    now = now or utc_now_naive()
    recovered = 0
    if apply:
        stranded = list(session.exec(
            select(BillingOrder)
            .where(BillingOrder.status == BillingOrderStatus.PAID, BillingOrder.reconciliation_reason.is_not(None))
            .with_for_update(skip_locked=True)
        ))
        for order in stranded:
            if _advance_membership_for_paid_order(session, order, order.paid_at or now):
                recovered += 1
    subscriptions = list(session.exec(
        select(Subscription)
        .join(Enrollment, Enrollment.id == Subscription.enrollment_id)
        .join(Product, Product.id == Enrollment.product_id)
        .where(Product.type == ProductType.LAB)
        .order_by(Subscription.id)
    ))
    changes: list[ReconciliationChange] = []
    for item in subscriptions:
        subscription = lock_subscription(session, item.id) if apply else item
        enrollment = session.get(Enrollment, subscription.enrollment_id)
        periods = _periods(session, subscription.id)
        current = active_period(periods, now)
        if current:
            target = SubscriptionStatus.ACTIVE
            reason = "paid_period_active"
        elif periods and max(period.ends_at for period in periods) <= now:
            target = SubscriptionStatus.CANCELLED if subscription.cancel_at_period_end else SubscriptionStatus.EXPIRED
            reason = "cancellation_effective" if subscription.cancel_at_period_end else "paid_period_ended"
        else:
            target = SubscriptionStatus.PAST_DUE
            reason = "no_current_paid_period"
        if target != subscription.status:
            changes.append(ReconciliationChange(subscription.id, subscription.enrollment_id, subscription.status, target, reason))
            if apply:
                subscription.status = target
                subscription.updated_at = now
                if target == SubscriptionStatus.CANCELLED:
                    subscription.cancelled_at = now
                    enrollment.status = EnrollmentStatus.WITHDRAWN
                elif target == SubscriptionStatus.EXPIRED:
                    enrollment.status = EnrollmentStatus.PENDING
                elif target == SubscriptionStatus.ACTIVE:
                    enrollment.status = EnrollmentStatus.ACTIVE
                session.add(subscription)
                session.add(enrollment)
    if apply:
        session.commit()
    return len(subscriptions), changes, recovered
