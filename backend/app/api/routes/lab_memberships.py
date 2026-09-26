import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.core.razorpay_client import GatewayConfigurationError, create_payment_link, fetch_payment_link
from app.core.time import utc_now_naive
from app.models import UserAccount, BillingOrder, MembershipPeriod, Payment, Subscription
from app.models.enums import BillingOrderPurpose, BillingOrderStatus, PaymentSource, PaymentStatus
from app.schemas.lab_membership import (
    BillingOrderListResponse,
    BillingOrderPaymentResponse,
    BillingOrderResponse,
    LabConsentReadinessResponse,
    LabMembershipDetailResponse,
    LabMembershipState,
    LabPaymentLinkResponse,
    LabReconciliationResponse,
    LabSubscriptionResponse,
    ManualLabSettlementRequest,
    MembershipPeriodResponse,
    ReconciliationTransition,
)
from app.services.lab_eligibility import evaluate_lab_eligibility
from app.services.lab_membership import (
    active_period,
    create_initial_order,
    create_renewal_order,
    lab_consent_readiness,
    lock_billing_order,
    reconcile_memberships,
    require_lab_enrollment,
    schedule_cancellation,
    settle_billing_order,
    undo_cancellation,
)


router = APIRouter(tags=["lab memberships"])
logger = logging.getLogger("academy.lab_billing")


def _payment_response(payment: Payment | None) -> BillingOrderPaymentResponse | None:
    if payment is None:
        return None
    return BillingOrderPaymentResponse(
        id=payment.id,
        status=payment.status,
        source=payment.source,
        amount=payment.amount,
        currency=payment.currency,
        gateway_ref=payment.gateway_ref,
        gateway_order_id=payment.gateway_order_id,
        gateway_payment_id=payment.gateway_payment_id,
        paid_at=payment.paid_at,
        recorded_by_admin_id=payment.recorded_by_admin_id,
    )


def _order_response(session: Session, order: BillingOrder) -> BillingOrderResponse:
    payment = session.exec(select(Payment).where(Payment.billing_order_id == order.id)).first()
    return BillingOrderResponse(
        **order.model_dump(),
        payment=_payment_response(payment),
    )


def _period_response(period: MembershipPeriod) -> MembershipPeriodResponse:
    return MembershipPeriodResponse(**period.model_dump())


def _subscription_response(session: Session, subscription: Subscription, now: datetime | None = None) -> LabSubscriptionResponse:
    now = now or utc_now_naive()
    periods = list(session.exec(
        select(MembershipPeriod)
        .where(MembershipPeriod.subscription_id == subscription.id)
        .order_by(MembershipPeriod.starts_at, MembershipPeriod.id)
    ))
    current = active_period(periods, now)
    return LabSubscriptionResponse(
        **subscription.model_dump(),
        current_period_start=current.starts_at if current else None,
        current_period_end=current.ends_at if current else None,
        access_active=current is not None,
    )


@router.get("/enrollments/{enrollment_id}/lab-membership", response_model=LabMembershipDetailResponse)
def get_lab_membership_detail(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> LabMembershipDetailResponse:
    enrollment, _product = require_lab_enrollment(session, enrollment_id, lock=False)
    eligibility = evaluate_lab_eligibility(session, enrollment.student_id)
    consent = lab_consent_readiness(session, enrollment_id)
    orders = list(session.exec(
        select(BillingOrder).where(BillingOrder.enrollment_id == enrollment_id)
        .order_by(BillingOrder.created_at.desc(), BillingOrder.id)
    ))
    subscription = session.exec(select(Subscription).where(Subscription.enrollment_id == enrollment_id)).first()
    periods = list(session.exec(
        select(MembershipPeriod)
        .join(Subscription, Subscription.id == MembershipPeriod.subscription_id)
        .where(Subscription.enrollment_id == enrollment_id)
        .order_by(MembershipPeriod.starts_at, MembershipPeriod.id)
    )) if subscription else []
    now = utc_now_naive()
    current = active_period(periods, now)
    pending_initial = next((order for order in orders if order.purpose == BillingOrderPurpose.LAB_INITIAL_MEMBERSHIP and order.status == BillingOrderStatus.PENDING), None)
    pending_renewal = next((order for order in orders if order.purpose == BillingOrderPurpose.LAB_MEMBERSHIP_RENEWAL and order.status == BillingOrderStatus.PENDING), None)
    stranded = next((order for order in orders if order.status == BillingOrderStatus.PAID and order.reconciliation_reason), None)
    blockers: list[str] = []
    if not eligibility.eligible:
        blockers.append(eligibility.reason_code.value)
    blockers.extend(item.value for item in consent["missing_types"])
    if stranded:
        blockers.append(stranded.reconciliation_reason or "reconciliation_required")
    if stranded:
        state = LabMembershipState.RECONCILIATION_REQUIRED
    elif subscription and subscription.status.value == "cancelled":
        state = LabMembershipState.CANCELLED
    elif subscription and subscription.cancel_at_period_end and current:
        state = LabMembershipState.CANCELLATION_SCHEDULED
    elif pending_renewal and current:
        state = LabMembershipState.RENEWAL_PENDING
    elif current:
        state = LabMembershipState.ACTIVE
    elif subscription:
        state = LabMembershipState.EXPIRED
    elif pending_initial:
        state = LabMembershipState.INITIAL_PAYMENT_PENDING
    elif consent["complete"]:
        state = LabMembershipState.AWAITING_INITIAL_ORDER
    else:
        state = LabMembershipState.PENDING_CONSENT
    return LabMembershipDetailResponse(
        enrollment_id=enrollment.id,
        enrollment_status=enrollment.status,
        state=state,
        state_code=state.value,
        access_active=current is not None,
        blockers=blockers,
        eligibility=eligibility,
        consent=LabConsentReadinessResponse(**consent),
        subscription=_subscription_response(session, subscription, now) if subscription else None,
        orders=[_order_response(session, order) for order in orders],
        periods=[_period_response(period) for period in periods],
    )


def _commit_order(session: Session, creator, enrollment_id: UUID, admin_id: UUID) -> BillingOrder:
    try:
        order = creator(session, enrollment_id, admin_id)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, "A matching pending billing order already exists.") from exc
    session.refresh(order)
    return order


@router.post("/enrollments/{enrollment_id}/lab-billing-orders/initial", response_model=BillingOrderResponse, status_code=201)
def create_lab_initial_order(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    admin: UserAccount = Depends(get_current_admin),
):
    return _order_response(session, _commit_order(session, create_initial_order, enrollment_id, admin.id))


@router.post("/enrollments/{enrollment_id}/lab-billing-orders/renewal", response_model=BillingOrderResponse, status_code=201)
def create_lab_renewal_order(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    admin: UserAccount = Depends(get_current_admin),
):
    return _order_response(session, _commit_order(session, create_renewal_order, enrollment_id, admin.id))


@router.get("/admin/billing-orders", response_model=BillingOrderListResponse)
def list_billing_orders(
    enrollment_id: UUID | None = None,
    purpose: BillingOrderPurpose | None = None,
    order_status: BillingOrderStatus | None = Query(default=None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
):
    conditions = []
    if enrollment_id:
        conditions.append(BillingOrder.enrollment_id == enrollment_id)
    if purpose:
        conditions.append(BillingOrder.purpose == purpose)
    if order_status:
        conditions.append(BillingOrder.status == order_status)
    total = session.exec(select(func.count()).select_from(BillingOrder).where(*conditions)).one()
    orders = list(session.exec(
        select(BillingOrder).where(*conditions)
        .order_by(BillingOrder.created_at.desc(), BillingOrder.id)
        .offset(offset).limit(limit)
    ))
    return BillingOrderListResponse(
        items=[_order_response(session, order) for order in orders],
        total=int(total), limit=limit, offset=offset,
    )


@router.post("/lab-billing-orders/{order_id}/manual-settlement", response_model=BillingOrderResponse)
def record_manual_lab_settlement(
    order_id: UUID,
    payload: ManualLabSettlementRequest,
    session: Session = Depends(get_session),
    admin: UserAccount = Depends(get_current_admin),
):
    order = lock_billing_order(session, order_id)
    if order.status != BillingOrderStatus.PENDING:
        raise HTTPException(409, f"A {order.status.value} billing order cannot be settled.")
    if payload.amount != order.amount:
        raise HTTPException(422, "Manual payment amount must exactly match the billing order.")
    reference = payload.external_reference.strip()
    if len(reference) < 3:
        raise HTTPException(422, "A meaningful external payment reference is required.")
    existing = session.exec(select(Payment).where(Payment.billing_order_id == order.id)).first()
    if existing:
        raise HTTPException(409, "This billing order already has a payment attempt.")
    payment = Payment(
        enrollment_id=order.enrollment_id,
        billing_order_id=order.id,
        amount=order.amount,
        currency=order.currency,
        source=PaymentSource.MANUAL,
        gateway_ref=reference,
        recorded_by_admin_id=admin.id,
    )
    session.add(payment)
    session.flush()
    order, _period, _duplicate = settle_billing_order(session, order.id, payment)
    session.commit()
    session.refresh(order)
    return _order_response(session, order)


@router.post("/lab-billing-orders/{order_id}/payment-link", response_model=LabPaymentLinkResponse, status_code=201)
def create_lab_payment_link(
    order_id: UUID,
    session: Session = Depends(get_session),
    admin: UserAccount = Depends(get_current_admin),
):
    order = lock_billing_order(session, order_id)
    if order.status != BillingOrderStatus.PENDING:
        raise HTTPException(409, f"A {order.status.value} billing order cannot create a payment link.")
    payment = session.exec(select(Payment).where(Payment.billing_order_id == order.id)).first()
    if payment and payment.source != PaymentSource.GATEWAY_LINK:
        raise HTTPException(409, "This billing order already has a manual payment attempt.")
    if order.provider_link_id and payment:
        try:
            link = fetch_payment_link(order.provider_link_id)
        except Exception as exc:
            raise HTTPException(502, "Unable to retrieve the existing Lab payment link.") from exc
        if link.get("status") in ("cancelled", "expired"):
            order.status = BillingOrderStatus.EXPIRED
            order.updated_at = utc_now_naive()
            payment.status = PaymentStatus.FAILED
            session.add(order); session.add(payment); session.commit()
            raise HTTPException(409, "The Lab payment link expired or was cancelled; create a new billing order.")
        url = link.get("short_url") or order.provider_link_url
        if link.get("status") != "created" or not url:
            raise HTTPException(409, "The existing Lab payment link requires reconciliation.")
        return LabPaymentLinkResponse(
            billing_order_id=order.id, payment_id=payment.id,
            payment_link_url=url, gateway_order_id=order.provider_link_id, existing=True,
        )
    if payment and payment.gateway_ref == "outcome_unknown":
        raise HTTPException(409, "A previous provider request has an unknown outcome; reconcile it before retrying.")
    if payment is None:
        payment = Payment(
            enrollment_id=order.enrollment_id,
            billing_order_id=order.id,
            amount=order.amount,
            currency=order.currency,
            source=PaymentSource.GATEWAY_LINK,
            recorded_by_admin_id=admin.id,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)
        order = lock_billing_order(session, order.id)
    elif payment.gateway_ref == "configuration_failed":
        payment.status = PaymentStatus.PENDING
        payment.gateway_ref = None
        session.add(payment)
        session.commit()
        order = lock_billing_order(session, order.id)
    else:
        raise HTTPException(409, "The existing gateway attempt requires reconciliation.")
    try:
        link = create_payment_link(
            amount=order.amount,
            description="WOLVS Lab monthly membership",
            reference_payment_id=str(payment.id),
            reference_billing_order_id=str(order.id),
        )
    except Exception as exc:
        payment = session.get(Payment, payment.id)
        if isinstance(exc, GatewayConfigurationError):
            payment.status = PaymentStatus.FAILED
            payment.gateway_ref = "configuration_failed"
        else:
            payment.gateway_ref = "outcome_unknown"
        session.add(payment); session.commit()
        logger.warning("Lab payment-link creation failed order_id=%s type=%s", order.id, type(exc).__name__)
        raise HTTPException(502, "Gateway configuration is unavailable." if isinstance(exc, GatewayConfigurationError) else "Razorpay link outcome is unknown; reconcile before retrying.") from exc
    link_id, short_url = link.get("id"), link.get("short_url")
    if not link_id or not short_url:
        payment.gateway_ref = "outcome_unknown"
        session.add(payment); session.commit()
        raise HTTPException(502, "Razorpay returned an incomplete payment-link response.")
    order.provider_link_id = link_id
    order.provider_link_url = short_url
    order.updated_at = utc_now_naive()
    payment.gateway_order_id = link_id
    session.add(order); session.add(payment); session.commit()
    return LabPaymentLinkResponse(
        billing_order_id=order.id, payment_id=payment.id,
        payment_link_url=short_url, gateway_order_id=link_id, existing=False,
    )


@router.get("/lab-subscriptions/{subscription_id}/periods", response_model=list[MembershipPeriodResponse])
def list_membership_periods(
    subscription_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
):
    subscription = session.get(Subscription, subscription_id)
    if subscription is None:
        raise HTTPException(404, "Subscription not found.")
    require_lab_enrollment(session, subscription.enrollment_id, lock=False)
    return list(session.exec(
        select(MembershipPeriod).where(MembershipPeriod.subscription_id == subscription_id)
        .order_by(MembershipPeriod.starts_at, MembershipPeriod.id)
    ))


@router.post("/lab-subscriptions/{subscription_id}/cancel-at-period-end", response_model=LabSubscriptionResponse)
def cancel_lab_at_period_end(
    subscription_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
):
    subscription = schedule_cancellation(session, subscription_id)
    session.commit(); session.refresh(subscription)
    return _subscription_response(session, subscription)


@router.post("/lab-subscriptions/{subscription_id}/undo-cancellation", response_model=LabSubscriptionResponse)
def undo_lab_cancellation(
    subscription_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
):
    subscription = undo_cancellation(session, subscription_id)
    session.commit(); session.refresh(subscription)
    return _subscription_response(session, subscription)


@router.post("/admin/lab-memberships/reconcile", response_model=LabReconciliationResponse)
def reconcile_lab_memberships(
    apply: bool = Query(default=False),
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
):
    checked, changes, recovered = reconcile_memberships(session, apply=apply)
    return LabReconciliationResponse(
        checked=checked,
        paid_orders_recovered=recovered,
        transitions=[ReconciliationTransition(
            subscription_id=item.subscription_id,
            enrollment_id=item.enrollment_id,
            previous_status=item.previous_status,
            next_status=item.next_status,
            applied=apply,
            reason=item.reason,
        ) for item in changes],
    )
