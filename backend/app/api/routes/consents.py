import json
import uuid
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import case, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.deps import get_current_admin, get_session
from app.core.time import utc_now_naive
from app.models import UserAccount, ConsentArtifact, ConsentAuditEvent, ConsentTemplateVersion, Enrollment, LegalConsent, Product
from app.models.enums import ConsentArtifactSecurityStatus, ConsentAuditEventType, ConsentCaptureMethod, ConsentDocumentType, ConsentIntegrityStatus, ConsentStatus, ConsentTemplateStatus
from app.schemas.consent import ConsentArtifactResponse, ConsentAuditEventResponse, ConsentReviewRequest, ConsentTemplateResponse, LegalConsentResponse
from app.services.consent_storage import ConsentDocumentTooLarge, InvalidConsentDocument, InvalidStorageKey, LocalConsentDocumentStorage, get_consent_document_storage, get_consent_quarantine_storage, iter_file, sanitize_filename
from app.services.document_security import ArtifactSecurityError, process_quarantined_document, record_download_allowed, record_quarantined, require_clean_document, security_message
from app.services.malware_scanner import MalwareScanner, get_malware_scanner
from app.services.consent_security_reconciliation import reconcile_consent_artifact_security
from app.services.enrollment_guards import require_consent_writable
from app.services.consent import required_consent_types
from app.services.enrollment_activation import activate_if_eligible

router = APIRouter(prefix="/enrollments", tags=["consents"])
document_router = APIRouter(prefix="/consents", tags=["consents"])
template_router = APIRouter(prefix="/consent-templates", tags=["consent templates"])


def _audit(session, consent, event_type, actor=None, previous=None, new=None, metadata=None):
    session.add(ConsentAuditEvent(consent_id=consent.id, event_type=event_type, actor_admin_id=actor.id if actor else None, occurred_at=utc_now_naive(), previous_status=previous, new_status=new, metadata_json=json.dumps(metadata, sort_keys=True) if metadata else None, system_generated=actor is None))


def _template(session, template_id):
    row = session.get(ConsentTemplateVersion, template_id)
    if row is None: raise _template_error(404, "consent_template_not_found", "Consent template version not found.")
    return row


def _template_error(status_code: int, reason_code: str, message: str) -> HTTPException:
    return HTTPException(status_code, {"reason_code": reason_code, "message": message})


def _security_error(exc: ArtifactSecurityError, *, template: bool = False) -> HTTPException:
    default_code = "template_artifact_not_clean" if template else "consent_artifact_not_clean"
    return _template_error(404 if exc.reason_code == "artifact_missing" else 409, exc.reason_code or default_code, str(exc))


def _consent_response(session: Session, consent: LegalConsent) -> dict:
    data = consent.model_dump()
    data["has_stored_document"] = consent.has_stored_document
    artifact = session.exec(select(ConsentArtifact).where(ConsentArtifact.consent_id == consent.id)).first()
    if artifact:
        data.update({
            "artifact_security_status": artifact.security_status,
            "artifact_security_reason_code": artifact.security_reason_code,
            "artifact_security_reason": security_message(artifact.security_reason_code),
            "artifact_security_checked_at": artifact.security_checked_at,
        })
    return data


@template_router.post("", response_model=ConsentTemplateResponse, status_code=201)
def create_template_draft(document_type: ConsentDocumentType = Form(...), title: str = Form(...), version: str = Form(...), document: UploadFile = File(...), effective_date: datetime | None = Form(default=None), session: Session = Depends(get_session), admin: UserAccount = Depends(get_current_admin), storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage), quarantine: LocalConsentDocumentStorage = Depends(get_consent_quarantine_storage), scanner: MalwareScanner = Depends(get_malware_scanner)):
    if document_type == ConsentDocumentType.EVALUATION_TERMS: raise _template_error(409, "historical_template_type", "Evaluation Terms is deprecated and cannot be used for new templates.")
    if document.content_type != "application/pdf" or not title.strip() or not version.strip(): raise _template_error(422, "invalid_template_draft", "Title, version, and PDF content are required.")
    template_id = uuid.uuid4()
    quarantine_key = f"templates/{template_id}/{uuid.uuid4()}.pdf"
    destination_key = f"templates/{document_type.value}/{template_id}/template.pdf"
    try: stored = quarantine.save_upload(quarantine_key, document.file, get_settings().MAX_CONSENT_UPLOAD_BYTES)
    except ConsentDocumentTooLarge as exc: raise _template_error(status.HTTP_413_CONTENT_TOO_LARGE, "template_file_too_large", str(exc)) from exc
    except InvalidConsentDocument as exc: raise _template_error(415, "invalid_template_pdf", str(exc)) from exc
    row = ConsentTemplateVersion(id=template_id, document_type=document_type, title=title.strip(), version=version.strip(), effective_date=effective_date, quarantine_key=quarantine_key, security_status=ConsentArtifactSecurityStatus.QUARANTINED, original_name=sanitize_filename(document.filename), content_type="application/pdf", size_bytes=stored.size_bytes, sha256=stored.sha256, created_by_admin_id=admin.id)
    try:
        # Flush the parent before its append-only security event. PostgreSQL
        # may otherwise insert the event first and reject its foreign key.
        session.add(row); session.flush(); record_quarantined(session, row)
        session.commit()
    except IntegrityError as exc: session.rollback(); quarantine.delete(quarantine_key); raise _template_error(409, "template_version_conflict", "This template version already exists.") from exc
    except Exception: session.rollback(); quarantine.delete(quarantine_key); raise
    row = process_quarantined_document(session, ConsentTemplateVersion, template_id, scanner=scanner, quarantine=quarantine, trusted=storage, destination_key=destination_key)
    return row


@template_router.get("", response_model=list[ConsentTemplateResponse])
def list_templates(document_type: ConsentDocumentType | None = None, template_status: ConsentTemplateStatus | None = Query(default=None, alias="status"), limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0), session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin)):
    query = select(ConsentTemplateVersion)
    if document_type is not None: query = query.where(ConsentTemplateVersion.document_type == document_type)
    if template_status is not None: query = query.where(ConsentTemplateVersion.status == template_status)
    return list(session.exec(query.order_by(ConsentTemplateVersion.created_at.desc(), ConsentTemplateVersion.id).offset(offset).limit(limit)))


@template_router.get("/{template_id}", response_model=ConsentTemplateResponse)
def get_template(template_id: UUID, session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin)): return _template(session, template_id)


@template_router.post("/{template_id}/publish", response_model=ConsentTemplateResponse)
def publish_template(template_id: UUID, expected_published_id: str | None = Query(default=None), session: Session = Depends(get_session), admin: UserAccount = Depends(get_current_admin), storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage)):
    row = session.exec(select(ConsentTemplateVersion).where(ConsentTemplateVersion.id == template_id).with_for_update()).first()
    if row is None: raise _template_error(404, "consent_template_not_found", "Consent template version not found.")
    if row.document_type == ConsentDocumentType.EVALUATION_TERMS: raise _template_error(409, "historical_template_type", "Evaluation Terms is deprecated and cannot be published for new use.")
    if row.status != ConsentTemplateStatus.DRAFT: raise _template_error(409, "template_not_draft", "Only a draft template can be published.")
    try: require_clean_document(session, row, storage, denied_event=False)
    except ArtifactSecurityError as exc: raise _security_error(exc, template=True) from exc
    if session.get_bind().dialect.name == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:document_type))"), {"document_type": f"consent-template:{row.document_type.value}"})
    current = session.exec(select(ConsentTemplateVersion).where(ConsentTemplateVersion.document_type == row.document_type, ConsentTemplateVersion.status == ConsentTemplateStatus.PUBLISHED).with_for_update()).first(); now = utc_now_naive()
    if expected_published_id is not None:
        try: expected = None if expected_published_id == "none" else UUID(expected_published_id)
        except ValueError as exc: raise _template_error(422, "invalid_publication_precondition", "The expected published template reference is invalid.") from exc
        if (current.id if current else None) != expected:
            raise _template_error(409, "template_publication_conflict", "The published version changed. Refresh before publishing this draft.")
    if current: current.status = ConsentTemplateStatus.RETIRED; current.retired_by_admin_id = admin.id; current.retired_at = now; session.add(current); session.flush()
    row.status = ConsentTemplateStatus.PUBLISHED; row.published_by_admin_id = admin.id; row.published_at = now; session.add(row)
    try: session.commit()
    except IntegrityError as exc: session.rollback(); raise _template_error(409, "template_publication_conflict", "Another template is already published for this document type.") from exc
    session.refresh(row); return row


@template_router.post("/{template_id}/retire", response_model=ConsentTemplateResponse)
def retire_template(template_id: UUID, session: Session = Depends(get_session), admin: UserAccount = Depends(get_current_admin)):
    row = session.exec(select(ConsentTemplateVersion).where(ConsentTemplateVersion.id == template_id).with_for_update()).first()
    if row is None: raise _template_error(404, "consent_template_not_found", "Consent template version not found.")
    if row.status != ConsentTemplateStatus.PUBLISHED: raise _template_error(409, "template_not_published", "Only a published template can be retired.")
    row.status = ConsentTemplateStatus.RETIRED; row.retired_by_admin_id = admin.id; row.retired_at = utc_now_naive(); session.add(row); session.commit(); session.refresh(row); return row


@template_router.get("/{template_id}/document")
def get_template_document(template_id: UUID, session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin), storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage)):
    row = _template(session, template_id)
    try: key = require_clean_document(session, row, storage)
    except ArtifactSecurityError as exc: raise _security_error(exc, template=True) from exc
    record_download_allowed(session, row)
    return StreamingResponse(iter_file(storage.open(key)), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="consent-template-{row.id}.pdf"', "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store, max-age=0", "Pragma": "no-cache"})


@router.post("/{enrollment_id}/consents", status_code=410, deprecated=True)
def retired_url_consent(enrollment_id: UUID, _admin: UserAccount = Depends(get_current_admin)): raise HTTPException(410, "URL-based consent recording is retired; upload a signed PDF against a published template.")


@router.post("/{enrollment_id}/consents/upload", response_model=LegalConsentResponse, status_code=201)
def upload_consent_document(enrollment_id: UUID, document_type: ConsentDocumentType = Form(...), template_version_id: UUID = Form(...), document: UploadFile = File(...), ip_address: str | None = Form(default=None), session: Session = Depends(get_session), admin: UserAccount = Depends(get_current_admin), storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage), quarantine: LocalConsentDocumentStorage = Depends(get_consent_quarantine_storage), scanner: MalwareScanner = Depends(get_malware_scanner)):
    if document_type == ConsentDocumentType.EVALUATION_TERMS: raise HTTPException(409, "Evaluation Terms is historical and cannot be submitted for new consent.")
    enrollment = require_consent_writable(session, enrollment_id)
    product = session.get(Product, enrollment.product_id)
    if product is None or document_type not in required_consent_types(product.type):
        raise HTTPException(409, "This consent document type does not apply to the enrollment product.")
    template = _template(session, template_version_id)
    if template.document_type != document_type or template.status != ConsentTemplateStatus.PUBLISHED: raise HTTPException(409, "Consent must reference the current published template for this document type.")
    try: require_clean_document(session, template, storage, denied_event=False)
    except ArtifactSecurityError as exc: raise _security_error(exc, template=True) from exc
    existing = session.exec(select(LegalConsent).where(LegalConsent.enrollment_id == enrollment_id, LegalConsent.document_type == document_type, LegalConsent.status != ConsentStatus.SUPERSEDED).with_for_update()).first()
    existing_artifact = session.exec(select(ConsentArtifact).where(ConsentArtifact.consent_id == existing.id)).first() if existing else None
    recoverable_security_failure = existing_artifact is not None and existing_artifact.security_status in {
        ConsentArtifactSecurityStatus.REJECTED, ConsentArtifactSecurityStatus.SCAN_ERROR,
        ConsentArtifactSecurityStatus.STRUCTURAL_ONLY, ConsentArtifactSecurityStatus.CHECKSUM_MISMATCH,
    }
    if existing and existing.status != ConsentStatus.REJECTED and not recoverable_security_failure: raise HTTPException(409, "A current consent submission already exists for this document type.")
    if document.content_type != "application/pdf": raise HTTPException(415, "Consent document must be a PDF.")
    consent_id, artifact_id = uuid.uuid4(), uuid.uuid4()
    quarantine_key = f"artifacts/{artifact_id}/{uuid.uuid4()}.pdf"
    destination_key = f"artifacts/{enrollment_id}/{consent_id}/{artifact_id}.pdf"
    try: stored = quarantine.save_upload(quarantine_key, document.file, get_settings().MAX_CONSENT_UPLOAD_BYTES)
    except ConsentDocumentTooLarge as exc: raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, str(exc)) from exc
    except InvalidConsentDocument as exc: raise HTTPException(415, str(exc)) from exc
    now = utc_now_naive(); name = sanitize_filename(document.filename)
    consent = LegalConsent(id=consent_id, enrollment_id=enrollment_id, document_type=document_type, template_version_id=template.id, status=ConsentStatus.PENDING_VERIFICATION, capture_method=ConsentCaptureMethod.SIGNED_PDF_UPLOAD, submitted_by_admin_id=admin.id, document_original_name=name, document_content_type="application/pdf", document_size_bytes=stored.size_bytes, signed_at=now, updated_at=now, ip_address=ip_address)
    artifact = ConsentArtifact(id=artifact_id, consent_id=consent_id, quarantine_key=quarantine_key, security_status=ConsentArtifactSecurityStatus.QUARANTINED, original_name=name, size_bytes=stored.size_bytes, sha256=stored.sha256, integrity_status=ConsentIntegrityStatus.VERIFIED, uploaded_by_admin_id=admin.id)
    try:
        if existing:
            previous = existing.status; existing.status = ConsentStatus.SUPERSEDED; existing.updated_at = now; session.add(existing); _audit(session, existing, ConsentAuditEventType.SUPERSEDED, admin, previous, existing.status, {"replacement_consent_id": str(consent_id)})
            session.flush()
        # These models intentionally expose IDs rather than ORM relationships.
        # Flush the parent first so PostgreSQL never inserts FK children ahead
        # of the consent row (SQLite does not enforce this ordering failure).
        session.add(consent)
        session.flush()
        session.add(artifact); session.flush(); record_quarantined(session, artifact); _audit(session, consent, ConsentAuditEventType.CONSENT_CREATED, admin, new=consent.status); _audit(session, consent, ConsentAuditEventType.ARTIFACT_UPLOADED, admin, metadata={"artifact_id": str(artifact_id), "sha256": stored.sha256}); _audit(session, consent, ConsentAuditEventType.SUBMITTED_FOR_VERIFICATION, admin, new=consent.status)
        session.commit()
    except IntegrityError as exc: session.rollback(); quarantine.delete(quarantine_key); raise HTTPException(409, "A current consent submission already exists for this document type.") from exc
    except Exception: session.rollback(); quarantine.delete(quarantine_key); raise
    artifact = process_quarantined_document(session, ConsentArtifact, artifact_id, scanner=scanner, quarantine=quarantine, trusted=storage, destination_key=destination_key)
    consent = session.get(LegalConsent, consent_id)
    if artifact.security_status == ConsentArtifactSecurityStatus.CLEAN:
        consent.document_storage_key = artifact.storage_key
    elif artifact.security_status == ConsentArtifactSecurityStatus.REJECTED:
        consent.status = ConsentStatus.REJECTED
        consent.rejection_reason = security_message(artifact.security_reason_code)
        _audit(session, consent, ConsentAuditEventType.REJECTED, previous=ConsentStatus.PENDING_VERIFICATION, new=ConsentStatus.REJECTED, metadata={"reason_code": artifact.security_reason_code})
    session.add(consent); session.commit(); session.refresh(consent)
    return _consent_response(session, consent)


@router.get("/{enrollment_id}/consents", response_model=list[LegalConsentResponse])
def list_consents(enrollment_id: UUID, consent_status: ConsentStatus | None = Query(default=None, alias="status"), limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0), session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin)):
    if session.get(Enrollment, enrollment_id) is None: raise HTTPException(404, "Enrollment not found.")
    query = select(LegalConsent).where(LegalConsent.enrollment_id == enrollment_id)
    if consent_status is not None: query = query.where(LegalConsent.status == consent_status)
    return [_consent_response(session, row) for row in session.exec(query.order_by(LegalConsent.signed_at.desc(), LegalConsent.id).offset(offset).limit(limit))]


@document_router.get("", response_model=list[LegalConsentResponse])
def search_consents(student_id: UUID | None = None, enrollment_id: UUID | None = None, document_type: ConsentDocumentType | None = None, template_version_id: UUID | None = None, consent_status: ConsentStatus | None = Query(default=None, alias="status"), submitted_from: datetime | None = None, submitted_to: datetime | None = None, unreconciled_legacy: bool | None = None, limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0), session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin)):
    query = select(LegalConsent)
    if student_id is not None: query = query.join(Enrollment).where(Enrollment.student_id == student_id)
    if enrollment_id is not None: query = query.where(LegalConsent.enrollment_id == enrollment_id)
    if document_type is not None: query = query.where(LegalConsent.document_type == document_type)
    if template_version_id is not None: query = query.where(LegalConsent.template_version_id == template_version_id)
    if consent_status is not None: query = query.where(LegalConsent.status == consent_status)
    if submitted_from is not None: query = query.where(LegalConsent.signed_at >= submitted_from)
    if submitted_to is not None: query = query.where(LegalConsent.signed_at <= submitted_to)
    if unreconciled_legacy is not None:
        query = query.join(ConsentArtifact, isouter=True).where(ConsentArtifact.integrity_status == ConsentIntegrityStatus.UNRECONCILED if unreconciled_legacy else ConsentArtifact.integrity_status != ConsentIntegrityStatus.UNRECONCILED)
    return [_consent_response(session, row) for row in session.exec(query.order_by(LegalConsent.signed_at.desc(), LegalConsent.id).offset(offset).limit(limit))]


@document_router.post("/security/reconcile")
def reconcile_artifact_security(apply: bool = Query(False), limit: int = Query(100, ge=1, le=1000), session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin), storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage), quarantine: LocalConsentDocumentStorage = Depends(get_consent_quarantine_storage), scanner: MalwareScanner = Depends(get_malware_scanner)):
    return reconcile_consent_artifact_security(session, storage, quarantine, scanner, apply=apply, limit=limit)


@document_router.get("/{consent_id}", response_model=LegalConsentResponse)
def get_consent(consent_id: UUID, session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin)):
    row = session.get(LegalConsent, consent_id)
    if row is None: raise HTTPException(404, "Consent not found.")
    return _consent_response(session, row)


def _transition(consent_id, target, session, admin, reason=None, storage=None):
    consent = session.exec(select(LegalConsent).where(LegalConsent.id == consent_id).with_for_update()).first()
    if consent is None: raise HTTPException(404, "Consent not found.")
    if consent.status != ConsentStatus.PENDING_VERIFICATION: raise HTTPException(409, "Only pending consent can be reviewed.")
    if target == ConsentStatus.REJECTED and not (reason or "").strip(): raise HTTPException(422, "A rejection reason is required.")
    if target == ConsentStatus.VERIFIED:
        artifact = session.exec(select(ConsentArtifact).where(ConsentArtifact.consent_id == consent.id).with_for_update()).first()
        if artifact is None:
            raise _template_error(409, "consent_artifact_not_clean", "The consent artifact is not security cleared.")
        try: require_clean_document(session, artifact, storage, denied_event=False)
        except ArtifactSecurityError as exc: raise _security_error(exc) from exc
    previous = consent.status; consent.status = target; consent.updated_at = utc_now_naive()
    if target == ConsentStatus.VERIFIED: consent.verified_by_admin_id = admin.id; consent.verified_at = consent.updated_at
    else: consent.rejection_reason = reason.strip()
    session.add(consent); _audit(session, consent, ConsentAuditEventType.VERIFIED if target == ConsentStatus.VERIFIED else ConsentAuditEventType.REJECTED, admin, previous, target, {"reason": consent.rejection_reason} if consent.rejection_reason else None); session.commit(); session.refresh(consent); return consent


@document_router.post("/{consent_id}/verify", response_model=LegalConsentResponse)
def verify_consent(consent_id: UUID, session: Session = Depends(get_session), admin: UserAccount = Depends(get_current_admin), storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage)):
    consent = _transition(consent_id, ConsentStatus.VERIFIED, session, admin, storage=storage)
    # Verification/audit are durable before activation is evaluated. A later
    # activation failure must not erase the administrator's review decision.
    activate_if_eligible(session, consent.enrollment_id, actor_admin_id=admin.id)
    # A gateway-settled Academy order may have been waiting on this review.
    from app.services.academy_billing import clear_resolved_academy_billing_blocker
    clear_resolved_academy_billing_blocker(session, consent.enrollment_id)
    session.commit()
    session.refresh(consent)
    return _consent_response(session, consent)


@document_router.post("/{consent_id}/reject", response_model=LegalConsentResponse)
def reject_consent(consent_id: UUID, payload: ConsentReviewRequest, session: Session = Depends(get_session), admin: UserAccount = Depends(get_current_admin)): return _consent_response(session, _transition(consent_id, ConsentStatus.REJECTED, session, admin, payload.reason))


@document_router.get("/{consent_id}/audit-events", response_model=list[ConsentAuditEventResponse])
def list_audit_events(consent_id: UUID, limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0), session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin)):
    if session.get(LegalConsent, consent_id) is None: raise HTTPException(404, "Consent not found.")
    event_order = case(
        (ConsentAuditEvent.event_type == ConsentAuditEventType.CONSENT_CREATED, 1),
        (ConsentAuditEvent.event_type == ConsentAuditEventType.ARTIFACT_UPLOADED, 2),
        (ConsentAuditEvent.event_type == ConsentAuditEventType.SUBMITTED_FOR_VERIFICATION, 3),
        else_=4,
    )
    return list(session.exec(select(ConsentAuditEvent).where(ConsentAuditEvent.consent_id == consent_id).order_by(ConsentAuditEvent.occurred_at, event_order, ConsentAuditEvent.id).offset(offset).limit(limit)))


def _artifact(session, consent_id):
    consent = session.get(LegalConsent, consent_id)
    if consent is None: raise HTTPException(404, "Consent not found.")
    artifact = session.exec(select(ConsentArtifact).where(ConsentArtifact.consent_id == consent_id)).first()
    if artifact is None: raise HTTPException(409, "Consent artifact has not been reconciled.")
    return consent, artifact


def _integrity(session, admin, storage, consent, artifact):
    try: return require_clean_document(session, artifact, storage)
    except ArtifactSecurityError as exc:
        _audit(session, consent, ConsentAuditEventType.INTEGRITY_FAILED, admin, metadata={"reason_code": exc.reason_code}); session.commit()
        raise _security_error(exc) from exc


@document_router.post("/{consent_id}/integrity", response_model=ConsentArtifactResponse)
def verify_integrity(consent_id: UUID, session: Session = Depends(get_session), admin: UserAccount = Depends(get_current_admin), storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage)):
    consent, artifact = _artifact(session, consent_id); _integrity(session, admin, storage, consent, artifact); _audit(session, consent, ConsentAuditEventType.INTEGRITY_VERIFIED, admin, metadata={"artifact_id": str(artifact.id)}); session.commit(); session.refresh(artifact); return artifact


@document_router.get("/{consent_id}/document")
def get_consent_document(consent_id: UUID, session: Session = Depends(get_session), admin: UserAccount = Depends(get_current_admin), storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage)):
    consent, artifact = _artifact(session, consent_id); key = _integrity(session, admin, storage, consent, artifact); _audit(session, consent, ConsentAuditEventType.INTEGRITY_VERIFIED, admin, metadata={"artifact_id": str(artifact.id)}); _audit(session, consent, ConsentAuditEventType.DOWNLOADED, admin, metadata={"artifact_id": str(artifact.id)}); record_download_allowed(session, artifact); session.commit()
    try: handle = storage.open(key)
    except (FileNotFoundError, InvalidStorageKey) as exc: raise HTTPException(404, "Stored consent document is not available.") from exc
    return StreamingResponse(iter_file(handle), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="signed-consent-{consent.id}.pdf"', "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store, max-age=0", "Pragma": "no-cache"})
