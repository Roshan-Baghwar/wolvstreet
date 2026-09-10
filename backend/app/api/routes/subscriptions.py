from app.services.academy_operations import academy_local_now
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.core.razorpay_client import create_payment_link
from app.models import AdminUser, Enrollment, Product, Student, Subscription
from app.models.enums import BillingCycle, PaymentSource
from app.models.enums import ProductType
from app.core.lab_policy import LAB_BILLING_UNAVAILABLE
from app.models.academy_flow import Payment
from app.schemas.gateway import PaymentLinkResponse
from app.schemas.subscription import SubscriptionResponse, SubscriptionStatusUpdateRequest

router = APIRouter(tags=["subscriptions"])


def _get_enrollment_or_404(enrollment_id: UUID, session: Session) -> Enrollment:
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")
    return enrollment


@router.post(
    "/enrollments/{enrollment_id}/subscription",
    response_model=SubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_subscription(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Subscription:
    enrollment = _get_enrollment_or_404(enrollment_id, session)

    product = session.get(Product, enrollment.product_id)
    if product is not None and product.type == ProductType.LAB:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=LAB_BILLING_UNAVAILABLE)
    if product is None or product.billing_cycle != BillingCycle.MONTHLY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This enrollment's product is not a recurring (monthly) product.",
        )

    existing = session.exec(
        select(Subscription).where(Subscription.enrollment_id == enrollment_id)
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="A subscription already exists for this enrollment."
        )

    subscription = Subscription(enrollment_id=enrollment_id, next_billing_date=academy_local_now().date())
    session.add(subscription)
    session.commit()
    session.refresh(subscription)
    return subscription


@router.get("/enrollments/{enrollment_id}/subscription", response_model=SubscriptionResponse)
def get_subscription(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Subscription:
    _get_enrollment_or_404(enrollment_id, session)
    subscription = session.exec(
        select(Subscription).where(Subscription.enrollment_id == enrollment_id)
    ).first()
    if subscription is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No subscription for this enrollment.")
    return subscription


@router.patch("/subscriptions/{subscription_id}/status", response_model=SubscriptionResponse)
def update_subscription_status(
    subscription_id: UUID,
    payload: SubscriptionStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Subscription:
    subscription = session.get(Subscription, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found.")
    enrollment = session.get(Enrollment, subscription.enrollment_id)
    product = session.get(Product, enrollment.product_id) if enrollment else None
    if product is not None and product.type == ProductType.LAB:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=LAB_BILLING_UNAVAILABLE)
    subscription.status = payload.status
    session.add(subscription)
    session.commit()
    session.refresh(subscription)
    return subscription


@router.post(
    "/subscriptions/{subscription_id}/generate-link",
    response_model=PaymentLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_cycle_payment_link(
    subscription_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> PaymentLinkResponse:
    """Manual-billing approach: call this once per cycle to generate that
    month's payment link. Once Razorpay confirms it via webhook,
    next_billing_date auto-advances (see services/subscription.py)."""
    subscription = session.get(Subscription, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found.")

    enrollment = session.get(Enrollment, subscription.enrollment_id)
    product = session.get(Product, enrollment.product_id)
    if product.type == ProductType.LAB:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=LAB_BILLING_UNAVAILABLE)
    student = session.get(Student, enrollment.student_id)

    payment = Payment(
        enrollment_id=enrollment.id,
        amount=product.price,
        source=PaymentSource.GATEWAY_LINK,
    )
    session.add(payment)
    session.commit()
    session.refresh(payment)

    try:
        link = create_payment_link(
            amount=payment.amount,
            description=f"WolvStreet Guided Trading — {subscription.next_billing_date.strftime('%B %Y')} cycle",
            reference_payment_id=str(payment.id),
            customer_name=student.full_name if student else None,
            customer_contact=student.phone if student else None,
        )
    except Exception as exc:
        logging.getLogger("academy.gateway").error("Subscription gateway failure payment=%s type=%s", payment.id, type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to create Razorpay payment link. Check the gateway before retrying.",
        )

    payment.gateway_order_id = link["id"]
    session.add(payment)
    session.commit()
    session.refresh(payment)

    return PaymentLinkResponse(
        payment_id=payment.id,
        payment_link_url=link["short_url"],
        gateway_order_id=link["id"],
    )
