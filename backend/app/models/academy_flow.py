import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, text
from sqlmodel import Field, SQLModel

from app.core.evaluation_policy import EVALUATION_FEE
from app.core.time import utc_now_naive

from app.models.enums import (
    ConsentDocumentType,
    ConsentAuditEventType,
    ConsentCaptureMethod,
    ConsentIntegrityStatus,
    ConsentStatus,
    ConsentTemplateStatus,
    EvaluationPhase,
    EvaluationRetryPaymentStatus,
    EvaluationStatus,
    PaymentStatus,
    PaymentSource,
)


class ConsentTemplateVersion(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("document_type", "version", name="uq_consenttemplateversion_type_version"),
        Index(
            "uq_consenttemplateversion_current_published",
            "document_type",
            unique=True,
            postgresql_where=text("status = 'PUBLISHED'"),
            sqlite_where=text("status = 'PUBLISHED'"),
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    document_type: ConsentDocumentType = Field(index=True)
    title: str
    version: str
    status: ConsentTemplateStatus = Field(default=ConsentTemplateStatus.DRAFT, index=True)
    effective_date: Optional[datetime] = None
    storage_key: Optional[str] = Field(default=None, unique=True)
    original_name: Optional[str] = None
    content_type: Optional[str] = None
    size_bytes: Optional[int] = None
    sha256: Optional[str] = Field(default=None, max_length=64)
    created_by_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="adminuser.id")
    created_at: datetime = Field(default_factory=utc_now_naive)
    published_by_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="adminuser.id")
    published_at: Optional[datetime] = None
    retired_by_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="adminuser.id")
    retired_at: Optional[datetime] = None
    is_legacy_placeholder: bool = Field(default=False)

    @property
    def deprecated_for_new_use(self) -> bool:
        return self.document_type == ConsentDocumentType.EVALUATION_TERMS


class LegalConsent(SQLModel, table=True):
    """A signed document tied to one enrollment."""

    __table_args__ = (
        Index("ix_legalconsent_enrollment_status", "enrollment_id", "status"),
        Index(
            "uq_legalconsent_current_enrollment_type",
            "enrollment_id", "document_type", unique=True,
            postgresql_where=text("status <> 'SUPERSEDED'"),
            sqlite_where=text("status <> 'SUPERSEDED'"),
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    document_type: ConsentDocumentType
    template_version_id: Optional[uuid.UUID] = Field(default=None, foreign_key="consenttemplateversion.id", index=True)
    status: ConsentStatus = Field(default=ConsentStatus.PENDING_VERIFICATION, index=True)
    capture_method: ConsentCaptureMethod = Field(default=ConsentCaptureMethod.SIGNED_PDF_UPLOAD)
    submitted_by_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="adminuser.id")
    verified_by_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="adminuser.id")
    verified_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    updated_at: datetime = Field(default_factory=utc_now_naive)
    is_legacy_accepted: bool = Field(default=False)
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


class ConsentArtifact(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("consent_id", name="uq_consentartifact_consent_id"),
        CheckConstraint("size_bytes > 0", name="ck_consentartifact_size_positive"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    consent_id: uuid.UUID = Field(foreign_key="legalconsent.id", index=True)
    storage_key: str = Field(unique=True)
    original_name: str
    media_type: str = Field(default="application/pdf")
    size_bytes: int
    sha256: Optional[str] = Field(default=None, max_length=64)
    integrity_status: ConsentIntegrityStatus = Field(default=ConsentIntegrityStatus.VERIFIED, index=True)
    uploaded_by_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="adminuser.id")
    uploaded_at: datetime = Field(default_factory=utc_now_naive)
    reconciled_at: Optional[datetime] = None


class ConsentAuditEvent(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    consent_id: uuid.UUID = Field(foreign_key="legalconsent.id", index=True)
    event_type: ConsentAuditEventType = Field(index=True)
    actor_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="adminuser.id")
    occurred_at: datetime = Field(default_factory=utc_now_naive, index=True)
    previous_status: Optional[ConsentStatus] = None
    new_status: Optional[ConsentStatus] = None
    metadata_json: Optional[str] = None
    system_generated: bool = Field(default=False)


class Payment(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    enrollment_id: uuid.UUID = Field(foreign_key="enrollment.id", index=True)
    billing_order_id: Optional[uuid.UUID] = Field(default=None, foreign_key="billingorder.id", unique=True, index=True)
    amount: Decimal
    currency: str = Field(default="INR")
    status: PaymentStatus = Field(default=PaymentStatus.PENDING)
    source: PaymentSource = Field(default=PaymentSource.MANUAL)
    gateway_ref: Optional[str] = None
    gateway_order_id: Optional[str] = None
    gateway_payment_id: Optional[str] = None
    consent_warning: bool = Field(default=False)
    paid_at: Optional[datetime] = None
    recorded_by_admin_id: Optional[uuid.UUID] = Field(default=None, foreign_key="adminuser.id")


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
