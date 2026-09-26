from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import UserAccount, Enrollment, Product, Subscription
from app.core.product_operations import ProductOperation, require_operation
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
    _admin: UserAccount = Depends(get_current_admin),
) -> Subscription:
    enrollment = _get_enrollment_or_404(enrollment_id, session)

    product = session.get(Product, enrollment.product_id)
    if product is None:
        raise HTTPException(409, {"reason_code": "unsupported_product_operation", "message": "The enrollment product is unavailable."})
    require_operation(product.type, ProductOperation.GENERIC_SUBSCRIPTION)
    raise AssertionError("Generic subscription creation is closed for every current product.")


@router.get("/enrollments/{enrollment_id}/subscription", response_model=SubscriptionResponse)
def get_subscription(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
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
    _admin: UserAccount = Depends(get_current_admin),
) -> Subscription:
    subscription = session.get(Subscription, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found.")
    enrollment = session.get(Enrollment, subscription.enrollment_id)
    product = session.get(Product, enrollment.product_id) if enrollment else None
    if product is None:
        raise HTTPException(409, {"reason_code": "unsupported_product_operation", "message": "The enrollment product is unavailable."})
    require_operation(product.type, ProductOperation.GENERIC_SUBSCRIPTION)
    raise AssertionError("Generic subscription status mutation is closed for every current product.")


@router.post(
    "/subscriptions/{subscription_id}/generate-link",
    response_model=PaymentLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_cycle_payment_link(
    subscription_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> PaymentLinkResponse:
    """Compatibility route; current products use purpose-aware orders."""
    subscription = session.get(Subscription, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found.")

    enrollment = session.get(Enrollment, subscription.enrollment_id)
    product = session.get(Product, enrollment.product_id)
    if product is None:
        raise HTTPException(409, {"reason_code": "unsupported_product_operation", "message": "The enrollment product is unavailable."})
    require_operation(product.type, ProductOperation.GENERIC_SUBSCRIPTION)
    raise AssertionError("Generic subscription billing is closed for every current product.")
