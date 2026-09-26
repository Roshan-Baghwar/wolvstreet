import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.core.razorpay_client import GatewayConfigurationError, create_payment_link, fetch_payment_link
from app.core.time import utc_now_naive
from app.models import UserAccount, Enrollment, Payment, Student
from app.models.enums import BillingOrderStatus, PaymentSource, PaymentStatus
from app.schemas.academy_billing import (
    AcademyBillingDetailResponse,
    AcademyBillingOrderResponse,
    AcademyBillingPaymentResponse,
    AcademyBillingReconciliationResponse,
    AcademyPaymentLinkResponse,
    ManualAcademySettlementRequest,
)
from app.services.academy_billing import (
    academy_billing_detail,
    create_academy_order,
    lock_billing_order,
    reconcile_academy_billing,
    settle_academy_order,
)


router = APIRouter(tags=["academy billing"])
logger = logging.getLogger("academy.billing")


def _payment(payment: Payment | None) -> AcademyBillingPaymentResponse | None:
    return AcademyBillingPaymentResponse(**payment.model_dump()) if payment else None


def _order(order, payment=None) -> AcademyBillingOrderResponse:
    return AcademyBillingOrderResponse(**order.model_dump(), payment=_payment(payment))


def _detail(session: Session, enrollment_id: UUID) -> AcademyBillingDetailResponse:
    value = academy_billing_detail(session, enrollment_id)
    readiness, order, payment = value["readiness"], value["order"], value["payment"]
    return AcademyBillingDetailResponse(
        enrollment_id=enrollment_id, enrollment_status=value["enrollment"].status,
        course_fee=value["enrollment"].fee_amount, currency="INR",
        consent_complete=readiness.consent_complete, missing_consent_types=readiness.missing_types,
        payment_ready=readiness.payment_actions_allowed and not value["reconciliation_required"],
        lifecycle_activation_state=readiness.activation_state,
        reconciliation_required=value["reconciliation_required"], blockers=value["blockers"],
        order=_order(order, payment) if order else None,
    )


@router.get("/enrollments/{enrollment_id}/academy-billing", response_model=AcademyBillingDetailResponse)
def get_academy_billing(enrollment_id: UUID, session: Session = Depends(get_session),
                        _admin: UserAccount = Depends(get_current_admin)):
    return _detail(session, enrollment_id)


@router.post("/enrollments/{enrollment_id}/academy-billing-orders", response_model=AcademyBillingOrderResponse, status_code=201)
def create_course_fee_order(enrollment_id: UUID, session: Session = Depends(get_session),
                            admin: UserAccount = Depends(get_current_admin)):
    try:
        order = create_academy_order(session, enrollment_id, admin.id)
        session.commit(); session.refresh(order)
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, {"reason_code": "academy_order_already_exists", "message": "A current Academy course-fee order already exists."}) from exc
    payment = session.exec(select(Payment).where(Payment.billing_order_id == order.id)).first()
    return _order(order, payment)


@router.post("/academy-billing-orders/{order_id}/manual-settlement", response_model=AcademyBillingOrderResponse)
def record_manual_academy_settlement(order_id: UUID, payload: ManualAcademySettlementRequest,
                                     session: Session = Depends(get_session),
                                     admin: UserAccount = Depends(get_current_admin)):
    order = lock_billing_order(session, order_id)
    reference = payload.external_reference.strip()
    if len(reference) < 3:
        raise HTTPException(422, {"reason_code": "payment_reference_required", "message": "A meaningful external payment reference is required."})
    existing = session.exec(select(Payment).where(Payment.billing_order_id == order.id)).first()
    if existing and order.status == BillingOrderStatus.PAID and existing.status == PaymentStatus.PAID:
        return _order(order, existing)
    if existing and existing.source != PaymentSource.MANUAL:
        raise HTTPException(409, {"reason_code": "payment_attempt_conflict", "message": "This billing order already has a gateway payment attempt."})
    if existing is None:
        existing = Payment(enrollment_id=order.enrollment_id, billing_order_id=order.id,
            amount=order.amount, currency=order.currency, source=PaymentSource.MANUAL,
            gateway_ref=reference, recorded_by_admin_id=admin.id)
        session.add(existing); session.flush()
    elif existing.status != PaymentStatus.PENDING:
        raise HTTPException(409, {"reason_code": "payment_attempt_conflict", "message": "This billing order already has a non-pending payment attempt."})
    else:
        existing.gateway_ref = reference
        existing.recorded_by_admin_id = admin.id
    try:
        settle_academy_order(session, order.id, existing, actor_admin_id=admin.id)
        session.commit(); session.refresh(order); session.refresh(existing)
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, {"reason_code": "academy_settlement_concurrency_conflict", "message": "The Academy order was settled concurrently. Refresh billing status."}) from exc
    return _order(order, existing)


@router.post("/academy-billing-orders/{order_id}/payment-link", response_model=AcademyPaymentLinkResponse, status_code=201)
def create_academy_payment_link(order_id: UUID, session: Session = Depends(get_session),
                                admin: UserAccount = Depends(get_current_admin)):
    order = lock_billing_order(session, order_id)
    if order.status != BillingOrderStatus.PENDING:
        raise HTTPException(409, {"reason_code": "billing_order_not_pending", "message": "Only a pending Academy order can create a payment link."})
    payment = session.exec(select(Payment).where(Payment.billing_order_id == order.id)).first()
    if payment and payment.source != PaymentSource.GATEWAY_LINK:
        raise HTTPException(409, {"reason_code": "payment_attempt_conflict", "message": "This billing order already has a manual payment attempt."})
    if order.provider_link_id and payment:
        try:
            link = fetch_payment_link(order.provider_link_id)
        except Exception as exc:
            raise HTTPException(502, {"reason_code": "gateway_link_retrieval_failed", "message": "Unable to retrieve the existing Academy payment link."}) from exc
        if link.get("status") in ("cancelled", "expired"):
            order.status = BillingOrderStatus.EXPIRED; order.updated_at = utc_now_naive()
            payment.status = PaymentStatus.FAILED
            session.add(order); session.add(payment); session.commit()
            raise HTTPException(409, {"reason_code": "gateway_link_expired", "message": "The payment link expired; create a new Academy course-fee order."})
        url = link.get("short_url") or order.provider_link_url
        if link.get("status") != "created" or not url:
            raise HTTPException(409, {"reason_code": "gateway_reconciliation_required", "message": "The existing payment link requires reconciliation."})
        return AcademyPaymentLinkResponse(billing_order_id=order.id, payment_id=payment.id,
            payment_link_url=url, gateway_order_id=order.provider_link_id, existing=True)
    if payment and payment.gateway_ref == "outcome_unknown":
        raise HTTPException(409, {"reason_code": "gateway_outcome_unknown", "message": "Reconcile the previous provider request before retrying."})
    if payment is None:
        payment = Payment(enrollment_id=order.enrollment_id, billing_order_id=order.id,
            amount=order.amount, currency=order.currency, source=PaymentSource.GATEWAY_LINK,
            recorded_by_admin_id=admin.id)
        session.add(payment); session.commit(); session.refresh(payment)
        order = lock_billing_order(session, order.id)
    elif payment.gateway_ref == "configuration_failed":
        payment.status = PaymentStatus.PENDING; payment.gateway_ref = None
        session.add(payment); session.commit(); order = lock_billing_order(session, order.id)
    else:
        raise HTTPException(409, {"reason_code": "payment_attempt_conflict", "message": "The existing gateway attempt requires reconciliation."})
    student = session.exec(
        select(Student)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .where(Enrollment.id == order.enrollment_id)
    ).first()
    try:
        link = create_payment_link(amount=order.amount, description="WOLVS Academy course fee",
            reference_payment_id=str(payment.id), reference_billing_order_id=str(order.id),
            customer_name=student.full_name if student else None,
            customer_contact=student.phone if student else None)
    except Exception as exc:
        payment = session.get(Payment, payment.id)
        if isinstance(exc, GatewayConfigurationError):
            payment.status = PaymentStatus.FAILED; payment.gateway_ref = "configuration_failed"
        else:
            payment.gateway_ref = "outcome_unknown"
        session.add(payment); session.commit()
        logger.warning("Academy payment-link creation failed order_id=%s type=%s", order.id, type(exc).__name__)
        message = "Gateway configuration is unavailable." if isinstance(exc, GatewayConfigurationError) else "Razorpay link outcome is unknown; reconcile before retrying."
        raise HTTPException(502, {"reason_code": "gateway_link_creation_failed", "message": message}) from exc
    link_id, short_url = link.get("id"), link.get("short_url")
    if not link_id or not short_url:
        payment.gateway_ref = "outcome_unknown"; session.add(payment); session.commit()
        raise HTTPException(502, {"reason_code": "gateway_response_incomplete", "message": "Razorpay returned an incomplete payment-link response."})
    order.provider_link_id = link_id; order.provider_link_url = short_url; order.updated_at = utc_now_naive()
    payment.gateway_order_id = link_id
    session.add(order); session.add(payment); session.commit()
    return AcademyPaymentLinkResponse(billing_order_id=order.id, payment_id=payment.id,
        payment_link_url=short_url, gateway_order_id=link_id, existing=False)


@router.post("/admin/academy-billing/reconcile", response_model=AcademyBillingReconciliationResponse)
def reconcile_billing(apply: bool = Query(False), limit: int = Query(500, ge=1, le=1000),
                      session: Session = Depends(get_session),
                      _admin: UserAccount = Depends(get_current_admin)):
    report = reconcile_academy_billing(session, apply=apply, limit=limit)
    return AcademyBillingReconciliationResponse(apply=apply, **report.__dict__)
