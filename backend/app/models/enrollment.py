import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlmodel import Field, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import EnrollmentStatus


class Enrollment(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    student_id: uuid.UUID = Field(foreign_key="student.id", index=True)
    product_id: uuid.UUID = Field(foreign_key="product.id", index=True)
    cohort_id: Optional[uuid.UUID] = Field(default=None, foreign_key="cohort.id", index=True)
    status: EnrollmentStatus = Field(default=EnrollmentStatus.PENDING)
    fee_amount: Decimal
    enrolled_at: datetime = Field(default_factory=utc_now_naive)
