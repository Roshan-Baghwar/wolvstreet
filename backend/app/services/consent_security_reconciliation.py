from collections import Counter
from dataclasses import asdict, dataclass
from typing import Iterable

from sqlmodel import Session, select

from app.core.config import get_settings
from app.models import ConsentArtifact, ConsentArtifactSecurityEvent, ConsentTemplateVersion
from app.models.enums import ConsentArtifactKind, ConsentArtifactSecurityStatus, ConsentSecurityEventType
from app.services.consent_storage import InvalidStorageKey, LocalConsentDocumentStorage
from app.services.document_security import SecurityAssessment, assess_document
from app.services.malware_scanner import MalwareScanner


@dataclass(frozen=True)
class ReconciliationItem:
    kind: str
    artifact_id: str
    current_status: str
    proposed_status: str
    reason_code: str


def _targets(session: Session, limit: int) -> Iterable[tuple[str, ConsentTemplateVersion | ConsentArtifact]]:
    remaining = limit
    templates = list(session.exec(
        select(ConsentTemplateVersion)
        .where(ConsentTemplateVersion.security_status == ConsentArtifactSecurityStatus.LEGACY_UNSCANNED)
        .order_by(ConsentTemplateVersion.id).limit(remaining)
    ))
    for target in templates:
        yield "template", target
    remaining -= len(templates)
    if remaining:
        artifacts = session.exec(
            select(ConsentArtifact)
            .where(ConsentArtifact.security_status == ConsentArtifactSecurityStatus.LEGACY_UNSCANNED)
            .order_by(ConsentArtifact.id).limit(remaining)
        )
        for target in artifacts:
            yield "signed_consent", target


def _problem(reason: str) -> SecurityAssessment:
    return SecurityAssessment(ConsentArtifactSecurityStatus.CHECKSUM_MISMATCH, reason)


def reconcile_consent_artifact_security(
    session: Session,
    trusted: LocalConsentDocumentStorage,
    quarantine: LocalConsentDocumentStorage,
    scanner: MalwareScanner,
    *,
    apply: bool = False,
    limit: int = 100,
) -> dict:
    items: list[ReconciliationItem] = []
    counts: Counter[str] = Counter()
    for kind, candidate in _targets(session, limit):
        target_type = ConsentTemplateVersion if kind == "template" else ConsentArtifact
        target = session.exec(select(target_type).where(target_type.id == candidate.id).with_for_update()).first()
        if target is None or target.security_status != ConsentArtifactSecurityStatus.LEGACY_UNSCANNED:
            continue
        if not target.storage_key or not target.sha256:
            assessment = _problem("artifact_missing")
        else:
            try:
                actual = trusted.checksum(target.storage_key)
            except (FileNotFoundError, InvalidStorageKey):
                assessment = _problem("artifact_missing")
            else:
                assessment = _problem("artifact_checksum_mismatch") if actual != target.sha256 else assess_document(trusted, target.storage_key, target.size_bytes or 0, scanner)
        items.append(ReconciliationItem(kind, str(target.id), target.security_status.value, assessment.status.value, assessment.reason_code))
        counts[assessment.reason_code] += 1
        if not apply:
            session.rollback()
            continue

        old_storage_key = target.storage_key
        quarantine_key = None
        copied = False
        if assessment.status != ConsentArtifactSecurityStatus.CLEAN and old_storage_key and target.sha256 and target.size_bytes:
            quarantine_key = f"legacy/{kind}/{target.id}/{target.sha256}.pdf"
            if not quarantine.exists(quarantine_key):
                if assessment.reason_code == "artifact_checksum_mismatch":
                    with trusted.open(old_storage_key) as source:
                        quarantine.save_upload(quarantine_key, source, get_settings().MAX_CONSENT_UPLOAD_BYTES)
                else:
                    quarantine.promote_from(
                        trusted, old_storage_key, quarantine_key,
                        expected_sha256=target.sha256, expected_size=target.size_bytes,
                        max_bytes=get_settings().MAX_CONSENT_UPLOAD_BYTES,
                    )
                copied = True
            target.storage_key = None
            target.quarantine_key = quarantine_key
        target.security_status = assessment.status
        target.security_reason_code = assessment.reason_code
        from app.core.time import utc_now_naive
        target.security_checked_at = utc_now_naive()
        if assessment.validation:
            target.validator_name = assessment.validation.validator_name
            target.validator_version = assessment.validation.validator_version
        target.scanner_name = assessment.scanner_name
        target.scanner_version = assessment.scanner_version
        target.scanner_signature_version = assessment.scanner_signature_version
        session.add(target)
        session.add(ConsentArtifactSecurityEvent(
            artifact_kind=ConsentArtifactKind.TEMPLATE if kind == "template" else ConsentArtifactKind.SIGNED_CONSENT,
            template_version_id=target.id if kind == "template" else None,
            consent_artifact_id=target.id if kind != "template" else None,
            event_type=ConsentSecurityEventType.CHECK_COMPLETED,
            previous_status=ConsentArtifactSecurityStatus.LEGACY_UNSCANNED,
            new_status=assessment.status,
            reason_code=assessment.reason_code,
            validator_name=target.validator_name,
            validator_version=target.validator_version,
            scanner_name=target.scanner_name,
            scanner_version=target.scanner_version,
            scanner_signature_version=target.scanner_signature_version,
        ))
        try:
            session.commit()
        except Exception:
            session.rollback()
            if copied and quarantine_key:
                quarantine.delete(quarantine_key)
            raise
        if quarantine_key and old_storage_key:
            trusted.delete(old_storage_key)
    if not apply:
        session.rollback()
    return {
        "mode": "apply" if apply else "dry_run",
        "processed": len(items),
        "counts_by_reason": dict(sorted(counts.items())),
        "items": [asdict(item) for item in items],
    }
