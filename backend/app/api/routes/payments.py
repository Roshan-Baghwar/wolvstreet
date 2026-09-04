from datetime import datetime, timezone
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Enrollment, Payment
from app.models.enums import EnrollmentStatus, PaymentStatus
from app.schemas.payment import (
    PaymentCreateRequest,
    PaymentResponse,
    PaymentStatusUpdateRequest,
)
from app.services.enrollment_guards import lock_enrollment
from app.services.course_payment import require_unpaid_course, pending_course_attempts, is_academy
from app.models.enums import PaymentSource
from app.services.consent import get_missing_consents
from app.services.subscription import advance_subscription_if_recurring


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
    _admin: AdminUser = Depends(get_current_admin),
) -> Payment:
    """
    Create a pending payment for an enrollment.

    Rules:
    - The enrollment must exist.
    - Completed/withdrawn enrollments cannot receive payments.
    - The payment amount must exactly match the enrollment fee.
    - The payment is created as PENDING.
    - Payment does not activate the enrollment.
    """

    enrollment = lock_enrollment(session, enrollment_id)
    require_unpaid_course(session, enrollment)

    if enrollment.status in {
        EnrollmentStatus.COMPLETED,
        EnrollmentStatus.WITHDRAWN,
    }:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Cannot create a payment for a completed "
                "or withdrawn enrollment."
            ),
        )

    if payload.amount != enrollment.fee_amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Payment amount must match the enrollment fee "
                f"of {enrollment.fee_amount}."
            ),
        )

    pending = pending_course_attempts(session, enrollment)
    if any(p.source == PaymentSource.GATEWAY_LINK for p in pending):
        raise HTTPException(409, "A gateway attempt is pending. Refresh/reconcile it before collecting another course payment.")
    if pending:
        return pending[0]  # Reuse the existing manual obligation; never delete history.

    payment = Payment(
        enrollment_id=enrollment_id,
        amount=enrollment.fee_amount,
        gateway_ref=payload.gateway_ref,
    )

    session.add(payment)
    session.commit()
    session.refresh(payment)

    return payment


@router.get(
    "/enrollments/{enrollment_id}/payments",
    response_model=List[PaymentResponse],
)
def list_payments(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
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
    _admin: AdminUser = Depends(get_current_admin),
) -> Payment:
    """
    Manually update a payment status.

    A payment may only be marked PAID when all required legal consents
    have already been recorded.

    Once payment becomes PAID:
    - paid_at is recorded.
    - a pending enrollment becomes ACTIVE.
    - recurring subscriptions are advanced when applicable.

    This endpoint represents a manually verified payment such as cash,
    bank transfer, or an in-office payment.
    """

    payment = session.get(Payment, payment_id)

    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found.",
        )

    enrollment = lock_enrollment(session, payment.enrollment_id)
    session.refresh(payment)
    if is_academy(session, enrollment):
        if enrollment.status in (EnrollmentStatus.COMPLETED, EnrollmentStatus.WITHDRAWN):
            raise HTTPException(409, "Historical Academy course payments are read-only.")
        if payment.source == PaymentSource.GATEWAY_LINK:
            raise HTTPException(409, "Gateway payments must be reconciled through the verified gateway workflow.")
        if payload.status == PaymentStatus.PAID:
            require_unpaid_course(session, enrollment, payment.id)
            if any(p.id != payment.id and p.source == PaymentSource.GATEWAY_LINK for p in pending_course_attempts(session, enrollment)):
                raise HTTPException(409, "A gateway attempt is still pending. Reconcile it before marking a manual course payment paid.")

    # Prevent an already-paid payment from being processed again.
    if payment.status == PaymentStatus.PAID:
        if payload.status == PaymentStatus.PAID:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Payment is already marked as paid.",
            )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A paid payment cannot be moved to another status.",
        )

    if payload.status == PaymentStatus.PAID:
        missing = get_missing_consents(
            session,
            payment.enrollment_id,
        )

        if missing:
            missing_names = ", ".join(
                sorted(document_type.value for document_type in missing)
            )

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Cannot mark payment as paid — missing signed "
                    f"consent(s): {missing_names}. "
                    "Record consent before accepting payment."
                ),
            )

        payment.paid_at = datetime.now(timezone.utc)

        enrollment = session.get(
            Enrollment,
            payment.enrollment_id,
        )

        if enrollment is not None:
            if enrollment.status == EnrollmentStatus.PENDING:
                enrollment.status = EnrollmentStatus.ACTIVE
                session.add(enrollment)

        advance_subscription_if_recurring(
            session,
            payment.enrollment_id,
        )

    if payload.gateway_ref is not None:
        payment.gateway_ref = payload.gateway_ref

    payment.status = payload.status

    session.add(payment)
    session.commit()
    session.refresh(payment)

    return payment