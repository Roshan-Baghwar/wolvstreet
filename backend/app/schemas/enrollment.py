import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.models.enums import EnrollmentStatus


class EnrollmentCreateRequest(BaseModel):
    student_id: uuid.UUID
    product_id: uuid.UUID
    cohort_id: Optional[uuid.UUID] = None
    fee_amount: Optional[Decimal] = None


class EnrollmentResponse(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    product_id: uuid.UUID
    cohort_id: Optional[uuid.UUID] = None
    status: EnrollmentStatus
    fee_amount: Decimal
    enrolled_at: datetime


class EnrollmentStatusUpdateRequest(BaseModel):
    status: EnrollmentStatus