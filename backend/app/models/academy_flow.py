import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Index, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.core.evaluation_policy import EVALUATION_FEE
from app.core.time import utc_now_naive

from app.models.enums import (
    ConsentDocumentType,
    EvaluationPhase,
    EvaluationRetryPaymentStatus,
    EvaluationStatus,
    PaymentStatus,
    PaymentSource,
)


class LegalConsent(SQLModel, table=True):
    """A signed document tied to one enrollment."""

    __table_args__ = (
        UniqueConstraint(
            "enrollment_id",
            "document_type",
            name="uq_legalconsent_enrollment_document_type",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    document_type: ConsentDocumentType
    document_url: Optional[str] = None
    document_storage_key: Optional[str] = Field(default=None, unique=True)
    document_original_name: Optional[str] = None
    document_content_type: Optional[str] = None
    document_size_bytes: Optional[int] = None
    signed_at: datetime = Field(default_factory=utc_now_naive)
    ip_address: Optional[str] = None

    @property
    def has_stored_document(self) -> bool:
        return self.document_storage_key is not None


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


class EvaluationCycle(SQLModel, table=True):
    """One complete WOLVS Evaluation journey.

    A cycle always starts with Pre-Evaluation and, only if Pre-Evaluation
    passes, proceeds to Final-Evaluation.

    If either stage fails, the cycle is eliminated. A student may start a
    new cycle at a later course milestone after paying its evaluation fee.
    """

    __table_args__ = (Index("uq_cycle_opportunity", "enrollment_id", "opportunity_number", unique=True),)

    opportunity_number: Optional[int] = None  # NULL identifies unmapped history.
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    enrollment_id: uuid.UUID = Field(
        foreign_key="enrollment.id",
        index=True,
    )

    cycle_number: int

    created_at: datetime = Field(default_factory=utc_now_naive)

    # Points to the previous failed cycle when this is a retry.
    retry_of_cycle_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="evaluationcycle.id",
        index=True,
    )


class EvaluationRetryPayment(SQLModel, table=True):
    """Evaluation participation payment. Historical table/class name retained.

    New records identify a course opportunity; legacy retry linkage is optional.
    """

    __table_args__ = (Index("uq_payment_opportunity", "enrollment_id", "opportunity_number", unique=True),)

    opportunity_number: Optional[int] = None
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    enrollment_id: uuid.UUID = Field(
        foreign_key="enrollment.id",
        index=True,
    )

    retry_of_cycle_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="evaluationcycle.id",
        index=True,
    )

    amount: Decimal = Field(default=EVALUATION_FEE)
    currency: str = Field(default="INR")

    status: EvaluationRetryPaymentStatus = Field(
        default=EvaluationRetryPaymentStatus.PENDING
    )

    source: PaymentSource = Field(default=PaymentSource.MANUAL)

    gateway_ref: Optional[str] = None
    gateway_order_id: Optional[str] = None
    gateway_payment_id: Optional[str] = None

    paid_at: Optional[datetime] = None
    

class EvaluationAttempt(SQLModel, table=True):
    """One evaluation stage inside an EvaluationCycle.

    Each cycle has two elimination stages:
        WOLVS_PRE_EVALUATION
        WOLVS_FINAL_EVALUATION

    A failed stage permanently ends that cycle. A retry creates a new
    EvaluationCycle rather than reusing an old EvaluationAttempt.
    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    evaluation_cycle_id: uuid.UUID = Field(
        foreign_key="evaluationcycle.id",
        index=True,
    )
    enrollment_id: uuid.UUID = Field(
        foreign_key="enrollment.id",
        index=True,
    )
    phase: EvaluationPhase
    status: EvaluationStatus = Field(default=EvaluationStatus.NOT_STARTED)
    account_provider: Optional[str] = None
    account_size: Optional[Decimal] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    notes: Optional[str] = None


class Reward(SQLModel, table=True):
    """Reward is created only after both phases of the SAME evaluation
    cycle have been passed."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    evaluation_cycle_id: uuid.UUID = Field(
        foreign_key="evaluationcycle.id",
        index=True,
        unique=True,
    )

    amount_to_student: Decimal = Field(
        default=Decimal("50000.00")
    )

    amount_retained_by_wolvstreet: Decimal

    received_at: Optional[datetime] = None
    paid_to_student_at: Optional[datetime] = None
