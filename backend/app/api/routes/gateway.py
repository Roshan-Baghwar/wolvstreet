from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.core.deps import get_current_admin, get_session
from app.services.enrollment_guards import lock_enrollment
from app.models import UserAccount, Product
from app.core.product_operations import ProductOperation, require_operation
from app.schemas.gateway import PaymentLinkResponse


router = APIRouter(prefix="/enrollments", tags=["payments"])


@router.post(
    "/{enrollment_id}/payments/link",
    response_model=PaymentLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_payment_link_for_enrollment(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> PaymentLinkResponse:
    """
    Compatibility route retained to return a stable product-policy error.

    Academy and Lab links are created only from their BillingOrder routes.
    """

    enrollment = lock_enrollment(session, enrollment_id)
    product = session.get(Product, enrollment.product_id)
    if product is None:
        raise HTTPException(409, {"reason_code": "unsupported_product_operation", "message": "The enrollment product is unavailable."})
    require_operation(product.type, ProductOperation.GENERIC_PAYMENT)
    raise AssertionError("Generic payment-link creation is closed for every current product.")
