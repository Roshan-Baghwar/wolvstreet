import uuid
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import BillingCycle, ProductType


class ProductCreateRequest(BaseModel):
    name: str
    type: ProductType
    price: Decimal = Field(ge=0)
    billing_cycle: BillingCycle
    duration_months: Optional[int] = Field(default=None, gt=0)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name must not be blank.")
        return value


class ProductUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = None
    price: Optional[Decimal] = Field(default=None, ge=0)
    billing_cycle: Optional[BillingCycle] = None
    duration_months: Optional[int] = Field(default=None, gt=0)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            raise ValueError("Name must not be null.")
        value = value.strip()
        if not value:
            raise ValueError("Name must not be blank.")
        return value

    @field_validator("price", "billing_cycle", "is_active")
    @classmethod
    def validate_non_null(cls, value, info):
        if value is None:
            raise ValueError(f"{info.field_name} must not be null.")
        return value


class ProductResponse(BaseModel):
    id: uuid.UUID
    name: str
    type: ProductType
    price: Decimal
    billing_cycle: BillingCycle
    duration_months: Optional[int] = None
    is_active: bool


class ProductSummaryResponse(BaseModel):
    product_id: uuid.UUID
    total_enrollment_count: int
    active_enrollment_count: int
