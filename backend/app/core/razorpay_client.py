from decimal import Decimal
from typing import Optional

import razorpay

from app.core.config import get_settings

settings = get_settings()


class GatewayConfigurationError(RuntimeError):
    """Local configuration failed before any request could reach the gateway."""


def _get_client() -> razorpay.Client:
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise GatewayConfigurationError(
            "RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET are not set. "
            "Add them to backend/.env once your Razorpay account is approved."
        )
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def fetch_payment_link(link_id: str) -> dict:
    return _get_client().payment_link.fetch(link_id)


def create_payment_link(
    amount: Decimal,
    description: str,
    reference_payment_id: str,
    reference_billing_order_id: Optional[str] = None,
    customer_name: Optional[str] = None,
    customer_contact: Optional[str] = None,
) -> dict:
    """Creates a Razorpay Payment Link and returns the raw API response.
    `reference_payment_id` is stashed in `notes` so the webhook can match
    the incoming payment back to our internal Payment row."""
    client = _get_client()
    if not amount.is_finite() or amount < 0 or amount * 100 != (amount * 100).to_integral_value():
        raise GatewayConfigurationError("Payment amount must be non-negative and use whole paise.")

    notes = {"payment_id": reference_payment_id}
    if reference_billing_order_id:
        notes["billing_order_id"] = reference_billing_order_id
    payload: dict = {
        "amount": int(amount * 100),  # Razorpay wants the amount in paise
        "currency": "INR",
        "description": description,
        "notes": notes,
        "notify": {"sms": True, "email": False},
        "reminder_enable": True,
    }
    if customer_name or customer_contact:
        payload["customer"] = {
            "name": customer_name or "",
            "contact": customer_contact or "",
        }

    return client.payment_link.create(payload)
