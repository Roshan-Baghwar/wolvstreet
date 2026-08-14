import uuid
from decimal import Decimal
from typing import Optional

from sqlmodel import Field, SQLModel

from app.models.enums import BillingCycle, ProductType


class Product(SQLModel, table=True):
    """The catalog of things a student can enroll in. WOLVS Academy and
    WOLVS Floor are both rows here, not separate code paths — new products
    (a retake, a workshop) are added by inserting a row, not writing code.
    Enrollment.fee_amount snapshots `price` at the moment of enrollment, so
    a later price change here doesn't retroactively alter what an existing
    student agreed to pay."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str  # e.g. "WOLVS Academy — 3-Month Training", "WOLVS Floor — Guided Trading"
    type: ProductType
    price: Decimal
    billing_cycle: BillingCycle
    duration_months: Optional[int] = None  # e.g. 3 for Academy; None for open-ended Floor
    is_active: bool = Field(default=True)  # retire a product without deleting its history