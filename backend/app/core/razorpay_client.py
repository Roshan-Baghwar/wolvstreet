from decimal import Decimal
from typing import Optional

import razorpay

from app.core.config import get_settings

settings = get_settings()


def _get_client() -> razorpay.Client:
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise RuntimeError(
            "RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET are not set. "
            "Add them to backend/.env once your Razorpay account is approved."
        )
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def create_payment_link(
    amount: Decimal,
    description: str,
    reference_payment_id: str,
    customer_name: Optional[str] = None,
    customer_contact: Optional[str] = None,
) -> dict:
    """Creates a Razorpay Payment Link and returns the raw API response.
    `reference_payment_id` is stashed in `notes` so the webhook can match
    the incoming payment back to our internal Payment row."""
    client = _get_client()

    payload: dict = {
        "amount": int(amount * 100),  # Razorpay wants the amount in paise
        "currency": "INR",
        "description": description,
        "notes": {"payment_id": reference_payment_id},
        "notify": {"sms": True, "email": False},
        "reminder_enable": True,
    }
    if customer_name or customer_contact:
        payload["customer"] = {
            "name": customer_name or "",
            "contact": customer_contact or "",
        }

    return client.payment_link.create(payload)