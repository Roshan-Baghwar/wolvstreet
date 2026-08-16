from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.core.deps import get_current_admin, get_session
from app.core.razorpay_client import create_payment_link
from app.models import AdminUser, Enrollment, Payment, Student
from app.models.enums import EnrollmentStatus, PaymentSource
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
    _admin: AdminUser = Depends(get_current_admin),
) -> PaymentLinkResponse:
    """
    Create a Razorpay Payment Link for an enrollment.

    Rules:
    - Enrollment must exist.
    - Completed/withdrawn enrollments cannot receive a new payment link.
    - The payment amount is always taken from the enrollment fee.
    - A local Payment row is created before calling Razorpay so the
      webhook can reliably reference our internal payment ID.
    """

    enrollment = session.get(Enrollment, enrollment_id)

    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found.",
        )

    if enrollment.status in {
        EnrollmentStatus.COMPLETED,
        EnrollmentStatus.WITHDRAWN,
    }:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Cannot create a payment link for a completed "
                "or withdrawn enrollment."
            ),
        )

    student = session.get(Student, enrollment.student_id)

    payment = Payment(
        enrollment_id=enrollment_id,
        amount=enrollment.fee_amount,
        source=PaymentSource.GATEWAY_LINK,
    )

    session.add(payment)
    session.commit()
    session.refresh(payment)

    try:
        link = create_payment_link(
            amount=payment.amount,
            description="WolvStreet Academy - enrollment fee",
            reference_payment_id=str(payment.id),
            customer_name=student.full_name if student else None,
            customer_contact=student.phone if student else None,
        )
    except Exception as exc:
        # The local payment remains PENDING. This is intentional:
        # it gives us an audit trail that a payment-link creation was
        # attempted but the gateway request failed.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to create Razorpay payment link: {exc}",
        ) from exc

    gateway_link_id = link.get("id")
    short_url = link.get("short_url")

    if not gateway_link_id or not short_url:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Razorpay returned an incomplete payment-link response.",
        )

    payment.gateway_order_id = gateway_link_id

    session.add(payment)
    session.commit()
    session.refresh(payment)

    return PaymentLinkResponse(
        payment_id=payment.id,
        payment_link_url=short_url,
        gateway_order_id=gateway_link_id,
    )