from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import UserAccount, Enrollment, Payment
from app.schemas.payment import (
    PaymentCreateRequest,
    PaymentResponse,
    PaymentStatusUpdateRequest,
)
from app.services.enrollment_guards import lock_enrollment
from app.core.product_operations import ProductOperation, require_operation
from app.models import Product


router = APIRouter(tags=["payments"])


def _get_enrollment_or_404(
    enrollment_id: UUID,
    session: Session,
) -> Enrollment:
    enrollment = session.get(Enrollment, enrollment_id)

    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found.",
        )

    return enrollment


@router.post(
    "/enrollments/{enrollment_id}/payments",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_payment(
    enrollment_id: UUID,
    payload: PaymentCreateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Payment:
    """
    Compatibility route retained to return stable product-policy errors.

    Academy and Lab payments are created only by their BillingOrder routes.
    """

    enrollment = lock_enrollment(session, enrollment_id)
    product = session.get(Product, enrollment.product_id)
    if product is None:
        raise HTTPException(409, {"reason_code": "unsupported_product_operation", "message": "The enrollment product is unavailable."})
    require_operation(product.type, ProductOperation.GENERIC_PAYMENT)
    raise AssertionError("Generic payment creation is closed for every current product.")


@router.get(
    "/enrollments/{enrollment_id}/payments",
    response_model=List[PaymentResponse],
)
def list_payments(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> List[Payment]:
    """List all payments associated with an enrollment."""

    _get_enrollment_or_404(enrollment_id, session)

    query = (
        select(Payment)
        .where(Payment.enrollment_id == enrollment_id)
        .order_by(Payment.paid_at.desc())
    )

    return list(session.exec(query))


@router.patch(
    "/payments/{payment_id}/status",
    response_model=PaymentResponse,
)
def update_payment_status(
    payment_id: UUID,
    payload: PaymentStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Payment:
    """
    Compatibility route; trusted settlement belongs to a BillingOrder.
    """

    payment = session.get(Payment, payment_id)

    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found.",
        )

    enrollment = lock_enrollment(session, payment.enrollment_id)
    product = session.get(Product, enrollment.product_id)
    if product is None:
        raise HTTPException(409, {"reason_code": "unsupported_product_operation", "message": "The enrollment product is unavailable."})
    require_operation(product.type, ProductOperation.GENERIC_PAYMENT)
    raise AssertionError("Generic payment status mutation is closed for every current product.")
