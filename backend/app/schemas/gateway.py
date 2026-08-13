import uuid

from pydantic import BaseModel


class PaymentLinkResponse(BaseModel):
    payment_id: uuid.UUID
    payment_link_url: str
    gateway_order_id: str