import uuid
from decimal import Decimal
from typing import Optional

from sqlmodel import Field, SQLModel

from app.models.enums import BillingCycle, ProductType


class Product(SQLModel, table=True):
    """Catalog metadata; commercial availability is policy-controlled.

    A Product row may represent a lead-only offering such as WOLVS Floor and
    does not itself authorize enrollment, billing, or access. Enrollment fee
    amounts snapshot ``price`` when a supported enrollment is created.
    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str  # e.g. "WOLVS Academy — 3-Month Training", "WOLVS Floor — Guided Trading"
    type: ProductType
    price: Decimal
    billing_cycle: BillingCycle
    duration_months: Optional[int] = None  # e.g. 3 for Academy; None for open-ended Floor
    is_active: bool = Field(default=True)  # retire a product without deleting its history
