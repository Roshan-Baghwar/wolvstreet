import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlmodel import Field, SQLModel

from app.models.enums import EnrollmentStatus


class Enrollment(SQLModel, table=True):
    """The central record tying a student to a cohort. Everything else —
    consent, payment, evaluation attempts — hangs off this row."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    student_id: uuid.UUID = Field(foreign_key="student.id", index=True)
    cohort_id: uuid.UUID = Field(foreign_key="cohort.id", index=True)
    status: EnrollmentStatus = Field(default=EnrollmentStatus.PENDING)
    fee_amount: Decimal = Field(default=Decimal("45000.00"))
    enrolled_at: datetime = Field(default_factory=datetime.utcnow)

    # Enforced in application logic, not just by convention:
    # an enrollment should not move to ACTIVE (and payment should not be
    # accepted) until at least one LegalConsent row exists for it.
