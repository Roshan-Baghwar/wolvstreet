import json
import uuid
from dataclasses import dataclass, field

from sqlmodel import Session, select

from app.core.time import utc_now_naive
from app.models import ConsentArtifact, ConsentAuditEvent
from app.models.enums import ConsentAuditEventType, ConsentIntegrityStatus
from app.services.consent_storage import InvalidStorageKey, LocalConsentDocumentStorage


@dataclass
class ReconciliationReport:
    reconciled: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    mismatched: list[str] = field(default_factory=list)
    orphan_files: list[str] = field(default_factory=list)


def reconcile_consent_storage(session: Session, storage: LocalConsentDocumentStorage, apply: bool = False) -> ReconciliationReport:
    """Report by default; --apply only fills missing legacy checksums.

    It never deletes files and never changes a checksum that was already recorded.
    """
    report = ReconciliationReport()
    artifacts = list(session.exec(select(ConsentArtifact)))
    referenced = {item.storage_key for item in artifacts}
    for artifact in artifacts:
        try:
            actual = storage.checksum(artifact.storage_key)
        except (FileNotFoundError, InvalidStorageKey):
            report.missing.append(str(artifact.id)); continue
        if artifact.sha256 is not None and artifact.sha256 != actual:
            report.mismatched.append(str(artifact.id)); continue
        if artifact.sha256 is None and apply:
            artifact.sha256 = actual
            artifact.integrity_status = ConsentIntegrityStatus.VERIFIED
            artifact.reconciled_at = utc_now_naive()
            session.add(artifact)
            event_id = uuid.uuid5(uuid.NAMESPACE_URL, f"wolvstreet:legacy-consent-reconciled:{artifact.id}:{actual}")
            if session.get(ConsentAuditEvent, event_id) is None:
                session.add(ConsentAuditEvent(id=event_id, consent_id=artifact.consent_id, event_type=ConsentAuditEventType.LEGACY_RECONCILED, metadata_json=json.dumps({"artifact_id": str(artifact.id), "sha256": actual}, sort_keys=True), system_generated=True))
            report.reconciled.append(str(artifact.id))
    report.orphan_files = sorted(set(storage.keys()) - referenced)
    if apply: session.commit()
    else: session.rollback()
    return report
