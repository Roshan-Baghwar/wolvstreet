from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.time import utc_now_naive
from app.models import BillingOrder, Enrollment, EvaluationRetryPayment, MembershipPeriod, Payment, Product
from app.models.enums import (
    BillingCycle,
    BillingOrderPurpose,
    BillingOrderStatus,
    EnrollmentStatus,
    PaymentStatus,
    ProductType,
)
from app.services.enrollment_activation import activate_if_eligible, enrollment_readiness
from app.services.enrollment_guards import lock_enrollment
from app.core.product_operations import require_billing_purpose


ACADEMY_PURPOSE = BillingOrderPurpose.ACADEMY_COURSE_FEE


def lock_billing_order(session: Session, order_id: UUID) -> BillingOrder:
    order = session.exec(select(BillingOrder).where(BillingOrder.id == order_id)
                         .with_for_update().execution_options(populate_existing=True)).first()
    if order is None:
        raise HTTPException(404, {"reason_code": "billing_order_not_found", "message": "Billing order not found."})
    return order


def require_academy_enrollment(session: Session, enrollment_id: UUID, *, lock: bool = True) -> tuple[Enrollment, Product]:
    enrollment = lock_enrollment(session, enrollment_id) if lock else session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(404, {"reason_code": "enrollment_not_found", "message": "Enrollment not found."})
    product = session.get(Product, enrollment.product_id)
    if product is None or product.type != ProductType.ACADEMY:
        raise HTTPException(409, {"reason_code": "academy_billing_product_mismatch", "message": "Academy billing requires an Academy enrollment."})
    return enrollment, product


def _current_order(session: Session, enrollment_id: UUID) -> BillingOrder | None:
    return session.exec(select(BillingOrder).where(
        BillingOrder.enrollment_id == enrollment_id,
        BillingOrder.purpose == ACADEMY_PURPOSE,
        BillingOrder.status.in_((BillingOrderStatus.PENDING, BillingOrderStatus.PAID)),
    ).order_by(BillingOrder.created_at, BillingOrder.id)).first()


def create_academy_order(session: Session, enrollment_id: UUID, admin_id: UUID) -> BillingOrder:
    enrollment, product = require_academy_enrollment(session, enrollment_id)
    require_billing_purpose(product.type, ACADEMY_PURPOSE)
    if enrollment.status != EnrollmentStatus.PENDING:
        raise HTTPException(409, {"reason_code": "academy_billing_invalid_enrollment_state", "message": "Only a pending Academy enrollment can start course-fee billing."})
    if not product.is_active or product.billing_cycle != BillingCycle.ONE_TIME or product.duration_months != 3:
        raise HTTPException(409, {"reason_code": "academy_billing_product_invalid", "message": "The Academy product is not an active one-time three-month programme."})
    readiness = enrollment_readiness(session, enrollment_id)
    if not readiness.consent_complete:
        raise HTTPException(409, {"reason_code": "academy_consent_incomplete", "message": "All required Academy consents must be satisfied before billing.", "missing_types": [item.value for item in readiness.missing_types]})
    existing = _current_order(session, enrollment_id)
    if existing:
        return existing
    if session.exec(select(Payment.id).where(Payment.enrollment_id == enrollment_id,
                                             Payment.billing_order_id.is_(None))).first():
        raise HTTPException(409, {"reason_code": "academy_billing_reconciliation_required", "message": "Historical payment records must be reconciled before creating an Academy billing order."})
    order = BillingOrder(
        enrollment_id=enrollment.id,
        purpose=ACADEMY_PURPOSE,
        amount=Decimal(enrollment.fee_amount).quantize(Decimal("0.01")),
        currency="INR",
        subscription_id=None,
        service_period_start=None,
        service_period_end=None,
        created_by_admin_id=admin_id,
    )
    session.add(order)
    session.flush()
    return order


def settle_academy_order(session: Session, order_id: UUID, payment: Payment, *,
                         actor_admin_id: UUID | None = None, settled_at: datetime | None = None,
                         duplicate_ok: bool = False) -> tuple[BillingOrder, str, bool]:
    settled_at = settled_at or utc_now_naive()
    order = lock_billing_order(session, order_id)
    if order.purpose != ACADEMY_PURPOSE:
        raise HTTPException(409, {"reason_code": "billing_order_purpose_mismatch", "message": "This is not an Academy course-fee order."})
    enrollment, product = require_academy_enrollment(session, order.enrollment_id)
    require_billing_purpose(product.type, order.purpose)
    session.refresh(payment)
    if payment.billing_order_id != order.id or payment.enrollment_id != enrollment.id:
        raise HTTPException(409, {"reason_code": "payment_order_mismatch", "message": "Payment does not belong to this billing order."})
    if Decimal(payment.amount) != Decimal(order.amount) or payment.currency.upper() != order.currency:
        raise HTTPException(409, {"reason_code": "payment_amount_currency_mismatch", "message": "Payment amount or currency does not match the trusted billing order."})
    if order.subscription_id or order.service_period_start or order.service_period_end:
        raise HTTPException(409, {"reason_code": "academy_billing_shape_invalid", "message": "Academy course-fee orders cannot contain subscription service periods."})
    if order.status == BillingOrderStatus.PAID:
        if payment.status == PaymentStatus.PAID and duplicate_ok:
            state = enrollment_readiness(session, enrollment.id).activation_state
            return order, state, True
        raise HTTPException(409, {"reason_code": "billing_order_already_paid", "message": "Billing order is already paid."})
    if order.status != BillingOrderStatus.PENDING:
        raise HTTPException(409, {"reason_code": "billing_order_not_settleable", "message": f"A {order.status.value} billing order cannot be settled."})
    if payment.status == PaymentStatus.PAID:
        raise HTTPException(409, {"reason_code": "payment_already_paid", "message": "Payment is already settled against another state."})
    readiness = enrollment_readiness(session, enrollment.id)
    payment.status = PaymentStatus.PAID
    payment.paid_at = settled_at
    payment.consent_warning = not readiness.consent_complete
    order.status = BillingOrderStatus.PAID
    order.paid_at = settled_at
    order.updated_at = settled_at
    session.add(payment); session.add(order); session.flush()
    activation = activate_if_eligible(session, enrollment.id, actor_admin_id=actor_admin_id)
    session.refresh(enrollment)
    if enrollment.status == EnrollmentStatus.ACTIVE:
        order.reconciliation_reason = None
    else:
        order.reconciliation_reason = activation.activation_state
    session.add(order); session.flush()
    if session.exec(select(MembershipPeriod.id).where(MembershipPeriod.billing_order_id == order.id)).first():
        raise HTTPException(409, {"reason_code": "academy_membership_period_forbidden", "message": "Academy orders cannot create Lab membership periods."})
    return order, activation.activation_state, False


def clear_resolved_academy_billing_blocker(session: Session, enrollment_id: UUID) -> None:
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        return
    product = session.get(Product, enrollment.product_id)
    if product is None or product.type != ProductType.ACADEMY:
        return
    if enrollment.status != EnrollmentStatus.ACTIVE:
        return
    order = _current_order(session, enrollment_id)
    if order and order.status == BillingOrderStatus.PAID and order.reconciliation_reason:
        order.reconciliation_reason = None
        order.updated_at = utc_now_naive()
        session.add(order)


def academy_billing_detail(session: Session, enrollment_id: UUID) -> dict:
    enrollment, _product = require_academy_enrollment(session, enrollment_id, lock=False)
    readiness = enrollment_readiness(session, enrollment_id)
    order = _current_order(session, enrollment_id)
    payment = session.exec(select(Payment).where(Payment.billing_order_id == order.id)).first() if order else None
    blockers = []
    blockers.extend(f"consent_required:{item.value}" for item in readiness.missing_types)
    if order and order.reconciliation_reason and enrollment.status != EnrollmentStatus.ACTIVE:
        blockers.append(order.reconciliation_reason)
    unlinked = session.exec(select(Payment.id).where(Payment.enrollment_id == enrollment_id,
                                                     Payment.billing_order_id.is_(None))).first()
    if unlinked:
        blockers.append("academy_billing_reconciliation_required")
    return {
        "enrollment": enrollment,
        "readiness": readiness,
        "order": order,
        "payment": payment,
        "blockers": list(dict.fromkeys(blockers)),
        "reconciliation_required": bool(unlinked or (order and order.reconciliation_reason and enrollment.status != EnrollmentStatus.ACTIVE)),
    }


@dataclass
class AcademyBillingReconciliationReport:
    enrollments_checked: int = 0
    orders_created: int = 0
    payments_linked: int = 0
    existing_links: int = 0
    ambiguous: int = 0
    skipped: int = 0
    legacy_evaluation_payments_excluded: int = 0
    issues: list[dict] = field(default_factory=list)


def reconcile_academy_billing(session: Session, *, apply: bool = False, limit: int = 500,
                              now: datetime | None = None) -> AcademyBillingReconciliationReport:
    now = now or utc_now_naive()
    rows = list(session.exec(select(Enrollment).join(Product, Product.id == Enrollment.product_id)
        .where(Product.type == ProductType.ACADEMY).order_by(Enrollment.enrolled_at, Enrollment.id).limit(limit)))
    report = AcademyBillingReconciliationReport(
        enrollments_checked=len(rows),
        legacy_evaluation_payments_excluded=len(list(session.exec(select(EvaluationRetryPayment.id)))),
    )

    def issue(enrollment_id, reason, payment_id=None, *, ambiguous=True):
        if ambiguous: report.ambiguous += 1
        else: report.skipped += 1
        report.issues.append({"enrollment_id": enrollment_id, "payment_id": payment_id, "reason_code": reason})

    for snapshot in rows:
        enrollment = lock_enrollment(session, snapshot.id) if apply else snapshot
        orders = list(session.exec(select(BillingOrder).where(
            BillingOrder.enrollment_id == enrollment.id,
            BillingOrder.purpose == ACADEMY_PURPOSE,
        ).order_by(BillingOrder.created_at, BillingOrder.id)))
        payments = list(session.exec(select(Payment).where(Payment.enrollment_id == enrollment.id)
                                     .order_by(Payment.paid_at, Payment.id)))
        linked = [payment for payment in payments if payment.billing_order_id is not None]
        unlinked = [payment for payment in payments if payment.billing_order_id is None]
        report.existing_links += len(linked)
        if not unlinked:
            continue
        if len(unlinked) != 1:
            issue(enrollment.id, "multiple_unlinked_academy_payments")
            continue
        payment = unlinked[0]
        if Decimal(payment.amount) != Decimal(enrollment.fee_amount) or payment.currency.upper() != "INR":
            issue(enrollment.id, "academy_payment_amount_currency_mismatch", payment.id)
            continue
        if payment.status not in (PaymentStatus.PENDING, PaymentStatus.PAID):
            issue(enrollment.id, "academy_payment_status_not_classifiable", payment.id, ambiguous=False)
            continue
        current = [order for order in orders if order.status in (BillingOrderStatus.PENDING, BillingOrderStatus.PAID)]
        if len(current) > 1:
            issue(enrollment.id, "multiple_current_academy_orders", payment.id)
            continue
        order = current[0] if current else None
        if order:
            occupied = session.exec(select(Payment.id).where(Payment.billing_order_id == order.id)).first()
            if occupied or Decimal(order.amount) != Decimal(payment.amount) or order.currency != payment.currency.upper():
                issue(enrollment.id, "academy_order_payment_link_conflict", payment.id)
                continue
        creating = order is None
        if apply:
            if order is None:
                order = BillingOrder(
                    enrollment_id=enrollment.id, purpose=ACADEMY_PURPOSE,
                    status=BillingOrderStatus.PAID if payment.status == PaymentStatus.PAID else BillingOrderStatus.PENDING,
                    amount=Decimal(enrollment.fee_amount).quantize(Decimal("0.01")), currency="INR",
                    paid_at=payment.paid_at if payment.status == PaymentStatus.PAID else None,
                    created_by_admin_id=None, created_at=now, updated_at=now,
                    reconciliation_reason="historical_academy_payment_classified",
                )
                session.add(order); session.flush()
            order.status = BillingOrderStatus.PAID if payment.status == PaymentStatus.PAID else BillingOrderStatus.PENDING
            order.paid_at = payment.paid_at if payment.status == PaymentStatus.PAID else None
            payment.billing_order_id = order.id
            session.add(order)
            session.add(payment); session.flush()
        if creating:
            report.orders_created += 1
        report.payments_linked += 1
    if apply:
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(409, {"reason_code": "academy_billing_concurrency_conflict", "message": "Academy billing reconciliation conflicted with another writer; rerun the report."}) from exc
    else:
        session.rollback()
    return report
