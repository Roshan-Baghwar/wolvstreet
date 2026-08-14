import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlmodel import Field, SQLModel

from app.models.enums import (
    ConsentDocumentType,
    EvaluationPhase,
    EvaluationStatus,
    PaymentStatus,
    PaymentSource,
)


class LegalConsent(SQLModel, table=True):
    """A signed document tied to one enrollment. Must exist BEFORE the
    corresponding Payment can move to PAID — enforced in the service layer,
    not the database, since it depends on business logic (which document
    types are mandatory) that may evolve."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    document_type: ConsentDocumentType
    document_url: str            # link to the stored, signed PDF/record
    signed_at: datetime = Field(default_factory=datetime.utcnow)
    ip_address: Optional[str] = None


class Payment(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    amount: Decimal
    currency: str = Field(default="INR")
    status: PaymentStatus = Field(default=PaymentStatus.PENDING)
    source: PaymentSource = Field(default=PaymentSource.MANUAL)
    gateway_ref: Optional[str] = None
    gateway_order_id: Optional[str] = None
    gateway_payment_id: Optional[str] = None
    consent_warning: bool = Field(default=False)
    paid_at: Optional[datetime] = None


class EvaluationAttempt(SQLModel, table=True):
    """One row per phase, per enrollment. A student has at most one attempt
    per phase in the normal flow, but the table allows retries if your
    program rules ever permit them."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    phase: EvaluationPhase
    status: EvaluationStatus = Field(default=EvaluationStatus.NOT_STARTED)
    account_provider: Optional[str] = None   # which prop firm's evaluation
    account_size: Optional[Decimal] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    notes: Optional[str] = None


class Reward(SQLModel, table=True):
    """Only created if a student actually clears both evaluation phases.
    Its existence in the data — rather than a flag on Enrollment — is what
    keeps 'not guaranteed' true in the schema, not just in the wording."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    evaluation_attempt_id: uuid.UUID = Field(
        foreign_key="evaluationattempt.id", index=True, unique=True
    )
    amount_to_student: Decimal = Field(default=Decimal("50000.00"))
    amount_retained_by_wolvstreet: Decimal
    received_at: Optional[datetime] = None       # when the prop firm's payout landed
    paid_to_student_at: Optional[datetime] = None
