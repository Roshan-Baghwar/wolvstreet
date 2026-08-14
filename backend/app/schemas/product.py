import uuid
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.models.enums import BillingCycle, ProductType


class ProductCreateRequest(BaseModel):
    name: str
    type: ProductType
    price: Decimal
    billing_cycle: BillingCycle
    duration_months: Optional[int] = None


class ProductResponse(BaseModel):
    id: uuid.UUID
    name: str
    type: ProductType
    price: Decimal
    billing_cycle: BillingCycle
    duration_months: Optional[int] = None
    is_active: bool