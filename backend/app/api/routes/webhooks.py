import hashlib
import hmac
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.deps import get_session
from app.models import Enrollment, Payment
from app.models.enums import EnrollmentStatus, PaymentStatus
from app.services.enrollment_guards import lock_enrollment
from app.services.course_payment import require_unpaid_course
from app.services.consent import get_missing_consents
from app.services.subscription import advance_subscription_if_recurring


router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _verify_signature(
    body: bytes,
    signature: str,
    secret: str,
) -> bool:
    if not secret or not signature:
        return False

    expected = hmac.new(
        secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(expected, signature)


@router.post("/razorpay")
async def razorpay_webhook(
    request: Request,
    session: Session = Depends(get_session),
) -> dict:
    """
    Process Razorpay webhook events.

    This endpoint intentionally has no admin authentication because
    Razorpay calls it directly.

    Trust is established through the Razorpay webhook signature.

    Supported events:
    - payment_link.paid
    - payment.captured

    The internal Payment row is identified through the payment UUID
    stored in Razorpay notes.
    """

    body = await request.body()

    signature = request.headers.get(
        "X-Razorpay-Signature",
        "",
    )

    settings = get_settings()

    if not _verify_signature(
        body,
        signature,
        settings.RAZORPAY_WEBHOOK_SECRET,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook signature.",
        )

    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook JSON payload.",
        )

    event = payload.get("event")

    if event not in {
        "payment_link.paid",
        "payment.captured",
    }:
        return {
            "status": "ignored",
            "event": event,
        }

    payload_data = payload.get("payload") or {}

    if event == "payment_link.paid":
        payment_link_payload = payload_data.get("payment_link") or {}
        payment_payload = payload_data.get("payment") or {}

        link_entity = payment_link_payload.get("entity") or {}
        payment_entity = payment_payload.get("entity") or {}

        notes = link_entity.get("notes") or {}

        reference_payment_id = notes.get("payment_id")
        gateway_order_id = link_entity.get("id")
        gateway_payment_id = payment_entity.get("id")

        gateway_amount = payment_entity.get("amount")

        if gateway_amount is None:
            gateway_amount = link_entity.get("amount")

        gateway_currency = payment_entity.get("currency")

        if gateway_currency is None:
            gateway_currency = link_entity.get("currency")

    else:
        payment_payload = payload_data.get("payment") or {}
        payment_entity = payment_payload.get("entity") or {}

        notes = payment_entity.get("notes") or {}

        reference_payment_id = notes.get("payment_id")
        gateway_order_id = payment_entity.get("order_id")
        gateway_payment_id = payment_entity.get("id")

        gateway_amount = payment_entity.get("amount")
        gateway_currency = payment_entity.get("currency")

    if not reference_payment_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Webhook payload missing internal payment "
                "reference in notes."
            ),
        )

    try:
        payment_uuid = UUID(str(reference_payment_id))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Webhook payment reference is not a valid UUID."
            ),
        )

    existing = session.get(Payment, payment_uuid)
    if existing is None:
        raise HTTPException(404, "Referenced payment not found.")
    enrollment = lock_enrollment(session, existing.enrollment_id)

    # Lock the payment row so concurrent duplicate webhooks cannot
    # both process the same payment.
    payment = session.exec(
        select(Payment)
        .where(Payment.id == payment_uuid)
        .with_for_update().execution_options(populate_existing=True)
    ).first()

    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced payment not found.",
        )

    # Idempotency:
    # Razorpay may retry the same webhook. Once our payment is PAID,
    # do not execute the payment side effects again.
    if payment.status == PaymentStatus.PAID:
        return {
            "status": "already_processed",
            "payment_id": str(payment.id),
        }

    require_unpaid_course(session, enrollment, payment.id)

    # Verify the gateway amount against our internal payment amount.
    # Razorpay sends amounts in paise while our database stores INR.
    if gateway_amount is not None:
        expected_amount = int(payment.amount * 100)

        try:
            received_amount = int(gateway_amount)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid payment amount in webhook payload.",
            )

        if received_amount != expected_amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Webhook payment amount does not match internal payment.",
            )

    # We currently create all WOLVSTREET payments in INR.
    if gateway_currency and gateway_currency.upper() != "INR":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook payment currency does not match INR.",
        )

    # If this is a gateway payment, retain the identifiers Razorpay
    # supplied to us for reconciliation and audit.
    if gateway_payment_id:
        payment.gateway_payment_id = str(gateway_payment_id)

    if gateway_order_id and not payment.gateway_order_id:
        payment.gateway_order_id = str(gateway_order_id)

    # A verified webhook means Razorpay has confirmed that money moved.
    # Therefore the payment itself becomes PAID even if legal consents
    # are missing. The consent_warning field records that exception so
    # it is visible to administrators and can be handled separately.
    missing = get_missing_consents(
        session,
        payment.enrollment_id,
    )

    payment.status = PaymentStatus.PAID
    payment.paid_at = datetime.now(timezone.utc)
    payment.consent_warning = bool(missing)

    session.add(payment)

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

    session.commit()

    return {
        "status": "processed",
        "payment_id": str(payment.id),
        "consent_warning": payment.consent_warning,
    }