import hashlib
import hmac
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.deps import get_session
from app.models import BillingOrder, Enrollment, EvaluationRetryPayment, Payment
from app.models.enums import BillingOrderPurpose, EnrollmentStatus, EvaluationRetryPaymentStatus, PaymentStatus, PaymentSource
from app.core.time import utc_now_naive
from app.services.academy_billing import settle_academy_order
from app.services.enrollment_guards import lock_enrollment, require_lab_finance_supported
from app.services.course_payment import require_unpaid_course
from app.services.enrollment_activation import activate_if_eligible, enrollment_readiness
from app.services.subscription import advance_subscription_if_recurring
from app.services.lab_membership import settle_billing_order


router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _object(value):
    if not isinstance(value, dict):
        raise HTTPException(400, "Invalid webhook object structure.")
    return value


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
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook JSON payload.",
        )

    payload = _object(payload)
    event = payload.get("event")
    if not isinstance(event, str):
        raise HTTPException(400, "Invalid webhook event.")

    if event not in {
        "payment_link.paid",
        "payment.captured",
    }:
        return {
            "status": "ignored",
            "event": event,
        }

    payload_data = _object(payload.get("payload"))

    if event == "payment_link.paid":
        payment_link_payload = _object(payload_data.get("payment_link"))
        payment_payload = _object(payload_data.get("payment"))

        link_entity = _object(payment_link_payload.get("entity"))
        payment_entity = _object(payment_payload.get("entity"))

        notes = _object(link_entity.get("notes"))

        reference_payment_id = notes.get("payment_id")
        reference_billing_order_id = notes.get("billing_order_id")
        gateway_order_id = link_entity.get("id")
        gateway_payment_id = payment_entity.get("id")

        gateway_amount = payment_entity.get("amount")

        if gateway_amount is None:
            gateway_amount = link_entity.get("amount")

        gateway_currency = payment_entity.get("currency")

        if gateway_currency is None:
            gateway_currency = link_entity.get("currency")

    else:
        payment_payload = _object(payload_data.get("payment"))
        payment_entity = _object(payment_payload.get("entity"))

        notes = _object(payment_entity.get("notes"))

        reference_payment_id = notes.get("payment_id")
        reference_billing_order_id = notes.get("billing_order_id")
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
        # Narrow retirement exception: a valid provider callback may preserve
        # financial truth for a link created before the legacy domain was
        # frozen. It must never create a cycle, reward, or completion effect.
        legacy_payment = session.exec(
            select(EvaluationRetryPayment)
            .where(EvaluationRetryPayment.id == payment_uuid)
            .with_for_update().execution_options(populate_existing=True)
        ).first()
        if legacy_payment is None:
            raise HTTPException(404, "Referenced payment not found.")
        if legacy_payment.source != PaymentSource.GATEWAY_LINK:
            raise HTTPException(409, "Webhook reference is not a gateway payment.")
        if reference_billing_order_id:
            raise HTTPException(409, "Legacy payment cannot reference a billing order.")
        if not isinstance(gateway_payment_id, str) or not gateway_payment_id.startswith("pay_"):
            raise HTTPException(400, "Missing or invalid gateway payment identifier.")
        if legacy_payment.gateway_order_id and legacy_payment.gateway_order_id != gateway_order_id:
            raise HTTPException(409, "Webhook link does not match legacy payment.")
        if legacy_payment.gateway_payment_id and legacy_payment.gateway_payment_id != gateway_payment_id:
            raise HTTPException(409, "Webhook payment identifier does not match legacy payment.")
        if type(gateway_amount) is not int or gateway_amount != legacy_payment.amount * 100:
            raise HTTPException(400, "Webhook payment amount does not match legacy payment.")
        if not isinstance(gateway_currency, str) or gateway_currency.upper() != legacy_payment.currency.upper():
            raise HTTPException(400, "Webhook payment currency does not match legacy payment.")
        if legacy_payment.status == EvaluationRetryPaymentStatus.PAID:
            return {"status": "already_processed", "payment_id": str(legacy_payment.id),
                    "reason_code": "legacy_reconciliation_required", "legacy": True}
        if legacy_payment.status != EvaluationRetryPaymentStatus.PENDING:
            raise HTTPException(409, "Legacy payment is not pending settlement.")
        legacy_payment.status = EvaluationRetryPaymentStatus.PAID
        legacy_payment.paid_at = utc_now_naive()
        legacy_payment.gateway_payment_id = gateway_payment_id
        if gateway_order_id and not legacy_payment.gateway_order_id:
            legacy_payment.gateway_order_id = str(gateway_order_id)
        session.add(legacy_payment)
        session.commit()
        return {"status": "processed", "payment_id": str(legacy_payment.id),
                "reason_code": "legacy_reconciliation_required", "legacy": True,
                "lifecycle_advanced": False}
    enrollment = lock_enrollment(session, existing.enrollment_id)
    if existing.billing_order_id is None:
        require_lab_finance_supported(session, enrollment)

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

    if payment.source != PaymentSource.GATEWAY_LINK:
        raise HTTPException(409, "Webhook reference is not a gateway payment.")
    if not isinstance(gateway_payment_id, str) or not gateway_payment_id.startswith("pay_"):
        raise HTTPException(400, "Missing or invalid gateway payment identifier.")
    if event == "payment_link.paid":
        if not isinstance(gateway_order_id, str) or not gateway_order_id.startswith("plink_"):
            raise HTTPException(400, "Missing or invalid gateway link identifier.")
        if payment.gateway_order_id and payment.gateway_order_id != gateway_order_id:
            raise HTTPException(409, "Webhook link does not match internal payment.")
    elif payment.gateway_order_id and payment.gateway_order_id.startswith("plink_"):
        # A captured order ID cannot authenticate a different payment-link ID.
        # The canonical payment_link.paid event performs this transition.
        return {"status": "ignored", "event": event}
    elif payment.gateway_order_id and payment.gateway_order_id != gateway_order_id:
        raise HTTPException(409, "Webhook order does not match internal payment.")
    if payment.gateway_payment_id and payment.gateway_payment_id != gateway_payment_id:
        raise HTTPException(409, "Webhook payment identifier does not match.")
    if type(gateway_amount) is not int or gateway_amount != payment.amount * 100:
        raise HTTPException(400, "Webhook payment amount does not match internal payment.")
    if not isinstance(gateway_currency, str) or gateway_currency.upper() != "INR":
        raise HTTPException(400, "Webhook payment currency does not match INR.")

    if payment.billing_order_id is not None:
        if str(reference_billing_order_id or "") != str(payment.billing_order_id):
            raise HTTPException(409, "Webhook billing-order reference does not match the trusted payment relationship.")
        order = session.get(BillingOrder, payment.billing_order_id)
        if order is None:
            raise HTTPException(409, "Payment billing order is not available.")
        if order.provider_link_id and order.provider_link_id != gateway_order_id:
            raise HTTPException(409, "Webhook link does not match the billing order.")
        payment.gateway_payment_id = str(gateway_payment_id)
        if gateway_order_id and not payment.gateway_order_id:
            payment.gateway_order_id = str(gateway_order_id)
        if order.purpose == BillingOrderPurpose.ACADEMY_COURSE_FEE:
            order, activation_state, duplicate = settle_academy_order(
                session, order.id, payment, duplicate_ok=True,
            )
            period = None
        else:
            order, period, duplicate = settle_billing_order(
                session, order.id, payment, duplicate_ok=True,
            )
            activation_state = None
        session.commit()
        return {
            "status": "already_processed" if duplicate else "processed",
            "payment_id": str(payment.id),
            "billing_order_id": str(order.id),
            "membership_advanced": period is not None,
            "activation_state": activation_state,
            "reconciliation_reason": order.reconciliation_reason,
        }

    # Idempotency:
    # Razorpay may retry the same webhook. Once our payment is PAID,
    # do not execute the payment side effects again.
    if payment.status == PaymentStatus.PAID:
        return {
            "status": "already_processed",
            "payment_id": str(payment.id),
        }

    require_unpaid_course(session, enrollment, payment.id)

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
    readiness = enrollment_readiness(session, payment.enrollment_id)

    payment.status = PaymentStatus.PAID
    payment.paid_at = utc_now_naive()
    payment.consent_warning = not readiness.consent_complete

    session.add(payment)

    session.flush()
    activation = activate_if_eligible(session, payment.enrollment_id)

    advance_subscription_if_recurring(
        session,
        payment.enrollment_id,
    )

    session.commit()

    return {
        "status": "processed",
        "payment_id": str(payment.id),
        "consent_warning": payment.consent_warning,
        "activation_state": activation.activation_state,
    }
