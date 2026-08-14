from datetime import datetime
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Enrollment, Payment
from app.models.enums import EnrollmentStatus, PaymentStatus
from app.schemas.payment import PaymentCreateRequest, PaymentResponse, PaymentStatusUpdateRequest
from app.services.consent import get_missing_consents
from app.services.subscription import advance_subscription_if_recurring

router = APIRouter(tags=["payments"])


def _get_enrollment_or_404(enrollment_id: UUID, session: Session) -> Enrollment:
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")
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
    _admin: AdminUser = Depends(get_current_admin),
) -> Payment:
    _get_enrollment_or_404(enrollment_id, session)
    payment = Payment(
        enrollment_id=enrollment_id,
        amount=payload.amount,
        gateway_ref=payload.gateway_ref,
    )
    session.add(payment)
    session.commit()
    session.refresh(payment)
    return payment


@router.get("/enrollments/{enrollment_id}/payments", response_model=List[PaymentResponse])
def list_payments(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[Payment]:
    _get_enrollment_or_404(enrollment_id, session)
    query = select(Payment).where(Payment.enrollment_id == enrollment_id)
    return list(session.exec(query))


@router.patch("/payments/{payment_id}/status", response_model=PaymentResponse)
def update_payment_status(
    payment_id: UUID,
    payload: PaymentStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Payment:
    """Manual path — you (the admin) marking a payment paid yourself, e.g. cash
    or a static in-office QR code with no webhook tied to it. Stays STRICT:
    all 3 consents must already be on file, or this is rejected outright.
    This is different from the gateway webhook path (see routes/webhooks.py),
    which represents money that has already, verifiably, changed hands."""
    payment = session.get(Payment, payment_id)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")

    if payload.status == PaymentStatus.PAID:
        missing = get_missing_consents(session, payment.enrollment_id)
        if missing:
            missing_names = ", ".join(sorted(m.value for m in missing))
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Cannot mark payment as paid — missing signed consent(s): "
                    f"{missing_names}. Record consent before accepting payment."
                ),
            )
        payment.paid_at = datetime.utcnow()

        enrollment = session.get(Enrollment, payment.enrollment_id)
        if enrollment is not None and enrollment.status == EnrollmentStatus.PENDING:
            enrollment.status = EnrollmentStatus.ACTIVE
            session.add(enrollment)

        advance_subscription_if_recurring(session, payment.enrollment_id)

    if payload.gateway_ref is not None:
        payment.gateway_ref = payload.gateway_ref
    payment.status = payload.status

    session.add(payment)
    session.commit()
    session.refresh(payment)
    return payment