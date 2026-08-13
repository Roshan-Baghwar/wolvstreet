from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.core.deps import get_current_admin, get_session
from app.core.razorpay_client import create_payment_link
from app.models import AdminUser, Enrollment, Payment, Student
from app.models.enums import PaymentSource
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
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")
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
            description="WolvStreet Academy — enrollment fee",
            reference_payment_id=str(payment.id),
            customer_name=student.full_name if student else None,
            customer_contact=student.phone if student else None,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to create Razorpay payment link: {exc}",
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