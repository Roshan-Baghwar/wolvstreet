import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.models.enums import EnrollmentStatus


class EnrollmentCreateRequest(BaseModel):
    student_id: uuid.UUID
    cohort_id: uuid.UUID
    fee_amount: Optional[Decimal] = None  # falls back to the model default (45000.00) if omitted


class EnrollmentResponse(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    cohort_id: uuid.UUID
    status: EnrollmentStatus
    fee_amount: Decimal
    enrolled_at: datetime


class EnrollmentStatusUpdateRequest(BaseModel):
    status: EnrollmentStatus