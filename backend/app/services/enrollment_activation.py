from dataclasses import dataclass, replace

from fastapi import HTTPException

from sqlmodel import Session, select

from app.models import ConsentArtifact, Enrollment, LegalConsent, Payment, Product
from app.models.enums import ConsentArtifactSecurityStatus, ConsentDocumentType, ConsentStatus, EnrollmentStatus, PaymentStatus, ProductType
from app.services.consent import LAB_REQUIRED_CONSENT_TYPES, REQUIRED_CONSENT_TYPES
from app.services.enrollment_guards import lock_enrollment
from app.core.product_operations import policy_for


@dataclass(frozen=True)
class EnrollmentReadiness:
    enrollment_status: EnrollmentStatus
    required_types: list[ConsentDocumentType]
    verified_types: list[ConsentDocumentType]
    pending_types: list[ConsentDocumentType]
    rejected_types: list[ConsentDocumentType]
    superseded_types: list[ConsentDocumentType]
    compatible_legacy_types: list[ConsentDocumentType]
    missing_types: list[ConsentDocumentType]
    consent_complete: bool
    payment_paid: bool
    payment_actions_allowed: bool
    paid_awaiting_consent: bool
    consent_complete_awaiting_payment: bool
    activation_state: str


def enrollment_readiness(session: Session, enrollment_id, *, lock: bool = False) -> EnrollmentReadiness:
    enrollment = lock_enrollment(session, enrollment_id) if lock else session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise LookupError("Enrollment not found.")
    product = session.get(Product, enrollment.product_id)
    if product is None:
        return EnrollmentReadiness(
            enrollment_status=enrollment.status, required_types=[], verified_types=[], pending_types=[],
            rejected_types=[], superseded_types=[], compatible_legacy_types=[], missing_types=[],
            consent_complete=False, payment_paid=False, payment_actions_allowed=False,
            paid_awaiting_consent=False, consent_complete_awaiting_payment=False,
            activation_state="unsupported_product_operation",
        )
    operation_policy = policy_for(product.type)
    if operation_policy.activation_owner is None:
        return EnrollmentReadiness(
            enrollment_status=enrollment.status, required_types=[], verified_types=[], pending_types=[],
            rejected_types=[], superseded_types=[], compatible_legacy_types=[], missing_types=[],
            consent_complete=False, payment_paid=False, payment_actions_allowed=False,
            paid_awaiting_consent=False, consent_complete_awaiting_payment=False,
            activation_state="floor_activation_not_available",
        )
    artifact_statuses = {
        consent_id: security_status
        for consent_id, security_status in session.exec(select(ConsentArtifact.consent_id, ConsentArtifact.security_status)).all()
    }
    if product is not None and product.type == ProductType.LAB:
        rows = list(session.exec(select(LegalConsent).where(LegalConsent.enrollment_id == enrollment_id)))
        verified = {
            row.document_type for row in rows
            if row.status == ConsentStatus.VERIFIED and row.template_version_id is not None
            and artifact_statuses.get(row.id) == ConsentArtifactSecurityStatus.CLEAN
        }
        pending = {row.document_type for row in rows if row.status == ConsentStatus.PENDING_VERIFICATION}
        rejected = {row.document_type for row in rows if row.status == ConsentStatus.REJECTED}
        superseded = {row.document_type for row in rows if row.status == ConsentStatus.SUPERSEDED}
        required = list(LAB_REQUIRED_CONSENT_TYPES)
        missing = [item for item in required if item not in verified]
        complete = not missing
        return EnrollmentReadiness(
            enrollment_status=enrollment.status,
            required_types=required,
            verified_types=[item for item in required if item in verified],
            pending_types=[item for item in required if item in pending],
            rejected_types=[item for item in required if item in rejected],
            superseded_types=[item for item in required if item in superseded],
            compatible_legacy_types=[], missing_types=missing,
            consent_complete=complete, payment_paid=False, payment_actions_allowed=complete,
            paid_awaiting_consent=False, consent_complete_awaiting_payment=False,
            activation_state="lab_consent_complete_awaiting_initial_order" if complete else "awaiting_lab_consent",
        )
    rows = list(session.exec(select(LegalConsent).where(LegalConsent.enrollment_id == enrollment_id)))
    verified, pending, rejected, superseded, legacy = set(), set(), set(), set(), set()
    for row in rows:
        if row.is_legacy_accepted and row.document_storage_key is None:
            legacy.add(row.document_type)
        elif row.status == ConsentStatus.VERIFIED and artifact_statuses.get(row.id) == ConsentArtifactSecurityStatus.CLEAN:
            verified.add(row.document_type)
        elif row.status == ConsentStatus.PENDING_VERIFICATION:
            pending.add(row.document_type)
        elif row.status == ConsentStatus.REJECTED:
            rejected.add(row.document_type)
        elif row.status == ConsentStatus.SUPERSEDED:
            superseded.add(row.document_type)
    required = set(REQUIRED_CONSENT_TYPES)
    satisfied = (verified | legacy) & required
    missing = required - satisfied
    paid = session.exec(select(Payment.id).where(Payment.enrollment_id == enrollment_id, Payment.status == PaymentStatus.PAID)).first() is not None
    complete = not missing
    if enrollment.status == EnrollmentStatus.ACTIVE:
        activation_state = "already_active"
    elif enrollment.status in (EnrollmentStatus.COMPLETED, EnrollmentStatus.WITHDRAWN):
        activation_state = "terminal"
    elif paid and complete:
        activation_state = "eligible"
    elif paid:
        activation_state = "paid_awaiting_consent"
    elif complete:
        activation_state = "consent_complete_awaiting_payment"
    else:
        activation_state = "awaiting_consent_and_payment"
    order = {value: index for index, value in enumerate(REQUIRED_CONSENT_TYPES)}
    ordered = lambda values: sorted(values, key=lambda value: (order.get(value, len(order)), value.value))
    return EnrollmentReadiness(enrollment_status=enrollment.status, required_types=list(REQUIRED_CONSENT_TYPES), verified_types=ordered(verified), pending_types=ordered(pending), rejected_types=ordered(rejected), superseded_types=ordered(superseded), compatible_legacy_types=ordered(legacy), missing_types=ordered(missing), consent_complete=complete, payment_paid=paid, payment_actions_allowed=complete and not paid and enrollment.status == EnrollmentStatus.PENDING, paid_awaiting_consent=paid and not complete and enrollment.status == EnrollmentStatus.PENDING, consent_complete_awaiting_payment=complete and not paid and enrollment.status == EnrollmentStatus.PENDING, activation_state=activation_state)


def activate_if_eligible(session: Session, enrollment_id, *, actor_admin_id=None) -> EnrollmentReadiness:
    readiness = enrollment_readiness(session, enrollment_id, lock=True)
    if readiness.activation_state == "eligible":
        enrollment = session.get(Enrollment, enrollment_id)
        product = session.get(Product, enrollment.product_id)
        if product is not None and product.type == ProductType.ACADEMY:
            from app.services.academy_lifecycle import activate_academy
            try:
                _enrollment, _term, activation_state = activate_academy(
                    session, enrollment_id, actor_admin_id=actor_admin_id,
                )
            except HTTPException as exc:
                detail = exc.detail if isinstance(exc.detail, dict) else {}
                return replace(readiness, activation_state=detail.get("reason_code", "academy_activation_blocked"))
            if activation_state != "activated":
                return replace(readiness, activation_state=activation_state)
        elif product is not None and product.type == ProductType.LAB:
            enrollment.status = EnrollmentStatus.ACTIVE
            session.add(enrollment)
            session.flush()
        else:
            return replace(readiness, activation_state="unsupported_product_operation")
        return enrollment_readiness(session, enrollment_id)
    return readiness
