import hashlib
import hmac
import json
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlmodel import Session

from app.core.config import get_settings
from app.core.deps import get_session
from app.models import Enrollment, Payment
from app.models.enums import EnrollmentStatus, PaymentStatus
from app.services.consent import get_missing_consents
from app.services.subscription import advance_subscription_if_recurring

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
settings = get_settings()


def _verify_signature(body: bytes, signature: str, secret: str) -> bool:
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/razorpay")
async def razorpay_webhook(request: Request, session: Session = Depends(get_session)) -> dict:
    """No admin auth on this route — Razorpay's servers call it directly.
    Trust comes from the signature check below, not a bearer token."""
    body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")

    if not _verify_signature(body, signature, settings.RAZORPAY_WEBHOOK_SECRET):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid webhook signature."
        )

    payload = json.loads(body)
    event = payload.get("event")

    if event == "payment_link.paid":
        link_entity = payload["payload"]["payment_link"]["entity"]
        payment_entity = payload["payload"]["payment"]["entity"]
        reference_payment_id = link_entity.get("notes", {}).get("payment_id")
        gateway_order_id = link_entity.get("id")
        gateway_payment_id = payment_entity.get("id")
    elif event == "payment.captured":
        payment_entity = payload["payload"]["payment"]["entity"]
        reference_payment_id = payment_entity.get("notes", {}).get("payment_id")
        gateway_order_id = payment_entity.get("order_id")
        gateway_payment_id = payment_entity.get("id")
    else:
        return {"status": "ignored", "event": event}

    if not reference_payment_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook payload missing internal payment reference in notes.",
        )

    try:
        payment_uuid = UUID(reference_payment_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook payment reference is not a valid UUID.",
        )

    payment = session.get(Payment, payment_uuid)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced payment not found.")

    if payment.status == PaymentStatus.PAID:
        return {"status": "already_processed", "payment_id": str(payment.id)}

    missing = get_missing_consents(session, payment.enrollment_id)
    payment.status = PaymentStatus.PAID
    payment.paid_at = datetime.utcnow()
    payment.gateway_payment_id = gateway_payment_id
    payment.gateway_order_id = payment.gateway_order_id or gateway_order_id
    payment.consent_warning = bool(missing)
    session.add(payment)

    enrollment = session.get(Enrollment, payment.enrollment_id)
    if enrollment is not None and enrollment.status == EnrollmentStatus.PENDING:
        enrollment.status = EnrollmentStatus.ACTIVE
        session.add(enrollment)

    advance_subscription_if_recurring(session, payment.enrollment_id)

    session.commit()

    return {
        "status": "processed",
        "payment_id": str(payment.id),
        "consent_warning": payment.consent_warning,
    }