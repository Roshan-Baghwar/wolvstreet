from uuid import UUID
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.core.deps import get_current_admin, get_session
from app.core.razorpay_client import create_payment_link, fetch_payment_link, GatewayConfigurationError
from app.services.enrollment_guards import lock_enrollment, require_lab_finance_supported
from app.services.course_payment import require_unpaid_course, pending_course_attempts, is_academy
from app.services.consent import get_missing_consents
from app.models.enums import PaymentStatus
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

    enrollment = lock_enrollment(session, enrollment_id)
    require_lab_finance_supported(session, enrollment)
    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found.",
        )
    if is_academy(session, enrollment) and enrollment.status == EnrollmentStatus.PENDING:
        raise HTTPException(409, {"reason_code": "academy_billing_order_required", "message": "Create the Razorpay link from an Academy course-fee billing order."})
    require_unpaid_course(session, enrollment)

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

    if is_academy(session, enrollment) and get_missing_consents(session, enrollment_id):
        raise HTTPException(409, "Complete required consents before creating a course payment link.")
    pending = pending_course_attempts(session, enrollment)
    if pending:
        if len(pending) != 1 or pending[0].source != PaymentSource.GATEWAY_LINK:
            raise HTTPException(409, "An existing course payment attempt must be resolved before creating a gateway link.")
        existing = pending[0]
        if not existing.gateway_order_id:
            raise HTTPException(409, f"Gateway attempt {existing.id} has an unknown outcome. Reconcile this payment reference with Razorpay before retrying; no new link was created.")
        try:
            link = fetch_payment_link(existing.gateway_order_id)
        except Exception as exc:
            raise HTTPException(502, "Unable to retrieve the existing gateway link. No new link was created.") from exc
        if link.get("status") in ("cancelled", "expired"):
            existing.status = PaymentStatus.FAILED
            session.add(existing)
            session.commit()
            raise HTTPException(409, "The existing gateway link is no longer usable. Refresh Payments, then create a new attempt.")
        if link.get("status") != "created" or not link.get("short_url"):
            raise HTTPException(409, "Gateway payment needs reconciliation. Refresh Payments after its webhook is processed.")
        return PaymentLinkResponse(payment_id=existing.id, payment_link_url=link["short_url"], gateway_order_id=existing.gateway_order_id)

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
        logging.getLogger("academy.gateway").warning("Gateway link creation failed payment_id=%s type=%s", payment.id, type(exc).__name__)
        if isinstance(exc, GatewayConfigurationError):
            # No request was sent, so recovery cannot create two usable links.
            payment.status = PaymentStatus.FAILED
            session.add(payment)
            session.commit()
        # Other failures may occur after Razorpay accepted the request.
        # Keep those attempts PENDING until their outcome is reconciled.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gateway configuration is unavailable. Contact the deployment administrator." if isinstance(exc, GatewayConfigurationError) else "Failed to create Razorpay payment link. Refresh Payments and reconcile the existing attempt before retrying.",
        ) from exc

    gateway_link_id = link.get("id")
    short_url = link.get("short_url")

    if gateway_link_id:
        payment.gateway_order_id = gateway_link_id
        session.add(payment)
        session.commit()
        session.refresh(payment)

    if not gateway_link_id or not short_url:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Razorpay returned an incomplete payment-link response.",
        )

    return PaymentLinkResponse(
        payment_id=payment.id,
        payment_link_url=short_url,
        gateway_order_id=gateway_link_id,
    )
