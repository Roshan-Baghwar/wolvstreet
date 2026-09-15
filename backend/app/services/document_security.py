import uuid
from dataclasses import dataclass
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.models import ConsentArtifact, ConsentArtifactSecurityEvent, ConsentTemplateVersion
from app.models.enums import (
    ConsentArtifactKind,
    ConsentArtifactSecurityStatus,
    ConsentSecurityEventType,
)
from app.services.consent_storage import InvalidStorageKey, LocalConsentDocumentStorage
from app.services.malware_scanner import MalwareScanner
from app.services.pdf_security import PdfValidationResult, validate_pdf


SECURITY_MESSAGES = {
    "pdf_malformed": "The PDF is malformed or incomplete.",
    "pdf_encrypted": "Encrypted or password-protected PDFs are not accepted.",
    "pdf_page_limit_exceeded": "The PDF exceeds the permitted page count.",
    "pdf_object_limit_exceeded": "The PDF is too structurally complex.",
    "pdf_active_content_detected": "The PDF contains prohibited active content.",
    "pdf_javascript_detected": "The PDF contains prohibited JavaScript.",
    "pdf_embedded_file_detected": "The PDF contains a prohibited embedded file.",
    "pdf_unsafe_action_detected": "The PDF contains a prohibited action or link.",
    "pdf_malware_detected": "The document failed malware screening.",
    "pdf_scan_unavailable": "Document malware screening is temporarily unavailable.",
    "pdf_scan_failed": "Document malware screening could not complete.",
    "malware_scan_disabled": "Malware screening is disabled in this non-production environment.",
    "artifact_quarantined": "The document is quarantined pending security clearance.",
    "artifact_not_security_cleared": "The document has not passed required security checks.",
    "artifact_legacy_unscanned": "The legacy document has not completed security reconciliation.",
    "artifact_promotion_failed": "The cleared document could not be promoted to trusted storage.",
    "artifact_checksum_mismatch": "The stored document failed its integrity check.",
    "artifact_missing": "The stored document is unavailable.",
    "template_artifact_not_clean": "The template document is not security cleared.",
    "consent_artifact_not_clean": "The signed consent document is not security cleared.",
    "security_checks_passed": "Document security checks passed.",
}


SecurityTarget = ConsentTemplateVersion | ConsentArtifact


@dataclass(frozen=True)
class SecurityAssessment:
    status: ConsentArtifactSecurityStatus
    reason_code: str
    validation: PdfValidationResult | None = None
    scanner_name: str | None = None
    scanner_version: str | None = None
    scanner_signature_version: str | None = None


class ArtifactSecurityError(RuntimeError):
    def __init__(self, reason_code: str):
        self.reason_code = reason_code
        super().__init__(SECURITY_MESSAGES.get(reason_code, "Document security clearance failed."))


def security_message(reason_code: str | None) -> str | None:
    return SECURITY_MESSAGES.get(reason_code or "")


def _kind(target: SecurityTarget) -> ConsentArtifactKind:
    return ConsentArtifactKind.TEMPLATE if isinstance(target, ConsentTemplateVersion) else ConsentArtifactKind.SIGNED_CONSENT


def _event(
    session: Session,
    target: SecurityTarget,
    event_type: ConsentSecurityEventType,
    *,
    previous: ConsentArtifactSecurityStatus | None = None,
    new: ConsentArtifactSecurityStatus | None = None,
    assessment: SecurityAssessment | None = None,
    reason_code: str | None = None,
) -> None:
    session.add(ConsentArtifactSecurityEvent(
        artifact_kind=_kind(target),
        template_version_id=target.id if isinstance(target, ConsentTemplateVersion) else None,
        consent_artifact_id=target.id if isinstance(target, ConsentArtifact) else None,
        event_type=event_type,
        previous_status=previous,
        new_status=new,
        reason_code=reason_code or (assessment.reason_code if assessment else None),
        validator_name=assessment.validation.validator_name if assessment and assessment.validation else None,
        validator_version=assessment.validation.validator_version if assessment and assessment.validation else None,
        scanner_name=assessment.scanner_name if assessment else None,
        scanner_version=assessment.scanner_version if assessment else None,
        scanner_signature_version=assessment.scanner_signature_version if assessment else None,
    ))


def record_quarantined(session: Session, target: SecurityTarget) -> None:
    _event(
        session, target, ConsentSecurityEventType.QUARANTINED,
        previous=None, new=ConsentArtifactSecurityStatus.QUARANTINED,
        reason_code="artifact_quarantined",
    )


def assess_document(storage: LocalConsentDocumentStorage, key: str, size_bytes: int, scanner: MalwareScanner) -> SecurityAssessment:
    settings = get_settings()
    try:
        with storage.open(key) as source:
            validation = validate_pdf(
                source,
                max_pages=settings.MAX_CONSENT_PDF_PAGES,
                max_objects=settings.MAX_CONSENT_PDF_OBJECTS,
                max_depth=settings.MAX_CONSENT_PDF_TRAVERSAL_DEPTH,
            )
            if not validation.safe:
                return SecurityAssessment(ConsentArtifactSecurityStatus.REJECTED, validation.reason_code, validation)
            result = scanner.scan(source, size_bytes)
    except (FileNotFoundError, InvalidStorageKey):
        return SecurityAssessment(ConsentArtifactSecurityStatus.SCAN_ERROR, "artifact_missing")
    if result.outcome == "clean":
        status = ConsentArtifactSecurityStatus.CLEAN
    elif result.outcome == "infected":
        status = ConsentArtifactSecurityStatus.REJECTED
    elif result.outcome == "disabled":
        status = ConsentArtifactSecurityStatus.STRUCTURAL_ONLY
    else:
        status = ConsentArtifactSecurityStatus.SCAN_ERROR
    return SecurityAssessment(
        status, result.reason_code, validation,
        result.scanner_name, result.scanner_version, result.signature_version,
    )


def _apply_assessment(target: SecurityTarget, assessment: SecurityAssessment) -> None:
    target.security_status = assessment.status
    target.security_reason_code = assessment.reason_code
    target.security_checked_at = utc_now_naive()
    if assessment.validation:
        target.validator_name = assessment.validation.validator_name
        target.validator_version = assessment.validation.validator_version
    target.scanner_name = assessment.scanner_name
    target.scanner_version = assessment.scanner_version
    target.scanner_signature_version = assessment.scanner_signature_version


def process_quarantined_document(
    session: Session,
    target_type: type[ConsentTemplateVersion] | type[ConsentArtifact],
    target_id: uuid.UUID,
    *,
    scanner: MalwareScanner,
    quarantine: LocalConsentDocumentStorage,
    trusted: LocalConsentDocumentStorage,
    destination_key: str,
) -> SecurityTarget:
    """Clear one quarantined document. Initial quarantine state must already be durable."""
    target = session.exec(select(target_type).where(target_type.id == target_id).with_for_update()).first()
    if target is None:
        raise ArtifactSecurityError("artifact_missing")
    if target.security_status != ConsentArtifactSecurityStatus.QUARANTINED:
        return target
    if not target.quarantine_key or not target.sha256 or not target.size_bytes:
        raise ArtifactSecurityError("artifact_missing")
    quarantine_key = target.quarantine_key
    assessment = assess_document(quarantine, quarantine_key, target.size_bytes, scanner)
    previous = target.security_status
    promoted = False
    if assessment.status == ConsentArtifactSecurityStatus.CLEAN:
        try:
            trusted.promote_from(
                quarantine, quarantine_key, destination_key,
                expected_sha256=target.sha256, expected_size=target.size_bytes,
                max_bytes=get_settings().MAX_CONSENT_UPLOAD_BYTES,
            )
            promoted = True
            target.storage_key = destination_key
            target.quarantine_key = None
        except Exception:
            assessment = SecurityAssessment(
                ConsentArtifactSecurityStatus.SCAN_ERROR, "artifact_promotion_failed",
                assessment.validation, assessment.scanner_name,
                assessment.scanner_version, assessment.scanner_signature_version,
            )
    _apply_assessment(target, assessment)
    session.add(target)
    _event(
        session, target,
        ConsentSecurityEventType.PROMOTED if assessment.status == ConsentArtifactSecurityStatus.CLEAN else ConsentSecurityEventType.CHECK_COMPLETED,
        previous=previous, new=assessment.status, assessment=assessment,
    )
    try:
        session.commit()
    except Exception:
        session.rollback()
        if promoted:
            trusted.delete(destination_key)
        raise
    if promoted:
        quarantine.delete(quarantine_key)
    session.refresh(target)
    return target


def require_clean_document(
    session: Session,
    target: SecurityTarget,
    trusted: LocalConsentDocumentStorage,
    *,
    denied_event: bool = True,
) -> str:
    if target.security_status != ConsentArtifactSecurityStatus.CLEAN:
        code = {
            ConsentArtifactSecurityStatus.QUARANTINED: "artifact_quarantined",
            ConsentArtifactSecurityStatus.LEGACY_UNSCANNED: "artifact_legacy_unscanned",
        }.get(target.security_status, "artifact_not_security_cleared")
        if denied_event:
            _event(session, target, ConsentSecurityEventType.DOWNLOAD_DENIED, reason_code=code)
            session.commit()
        raise ArtifactSecurityError(code)
    if not target.storage_key or not target.sha256:
        raise ArtifactSecurityError("artifact_missing")
    try:
        actual = trusted.checksum(target.storage_key)
    except (FileNotFoundError, InvalidStorageKey):
        code = "artifact_missing"
    else:
        if actual == target.sha256:
            return target.storage_key
        code = "artifact_checksum_mismatch"
    previous = target.security_status
    target.security_status = ConsentArtifactSecurityStatus.CHECKSUM_MISMATCH
    target.security_reason_code = code
    target.security_checked_at = utc_now_naive()
    session.add(target)
    _event(session, target, ConsentSecurityEventType.CHECKSUM_FAILED, previous=previous, new=target.security_status, reason_code=code)
    session.commit()
    raise ArtifactSecurityError(code)


def record_download_allowed(session: Session, target: SecurityTarget) -> None:
    _event(session, target, ConsentSecurityEventType.DOWNLOAD_ALLOWED, reason_code="security_checks_passed")
    session.commit()
