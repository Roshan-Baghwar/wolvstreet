from typing import List
from uuid import UUID

import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Enrollment, LegalConsent
from app.schemas.consent import LegalConsentCreateRequest, LegalConsentResponse
from app.services.enrollment_guards import require_consent_writable
from app.core.config import get_settings
from app.models.enums import ConsentDocumentType
from app.services.consent_storage import (
    ConsentDocumentTooLarge,
    InvalidConsentDocument,
    InvalidStorageKey,
    LocalConsentDocumentStorage,
    get_consent_document_storage,
    iter_file,
    sanitize_filename,
)

router = APIRouter(prefix="/enrollments", tags=["consents"])
document_router = APIRouter(prefix="/consents", tags=["consents"])


def _get_enrollment_or_404(enrollment_id: UUID, session: Session) -> Enrollment:
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")
    return enrollment


@router.post(
    "/{enrollment_id}/consents",
    response_model=LegalConsentResponse,
    status_code=status.HTTP_201_CREATED,
    deprecated=True,
)
def create_consent(
    enrollment_id: UUID,
    payload: LegalConsentCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> LegalConsent:
    require_consent_writable(session, enrollment_id)

    existing = session.exec(
        select(LegalConsent).where(
            LegalConsent.enrollment_id == enrollment_id,
            LegalConsent.document_type == payload.document_type,
        )
    ).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This consent document has already been recorded for this enrollment.",
        )

    consent = LegalConsent(
        enrollment_id=enrollment_id,
        document_type=payload.document_type,
        document_url=payload.document_url,
        ip_address=payload.ip_address,
    )
    session.add(consent)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This consent document has already been recorded for this enrollment.",
        ) from exc
    session.refresh(consent)
    return consent


@router.post(
    "/{enrollment_id}/consents/upload",
    response_model=LegalConsentResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_consent_document(
    enrollment_id: UUID,
    document_type: ConsentDocumentType = Form(...),
    document: UploadFile = File(...),
    ip_address: str | None = Form(default=None),
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
    storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage),
) -> LegalConsent:
    require_consent_writable(session, enrollment_id)
    existing = session.exec(
        select(LegalConsent).where(
            LegalConsent.enrollment_id == enrollment_id,
            LegalConsent.document_type == document_type,
        )
    ).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This consent document has already been recorded for this enrollment.",
        )
    if document.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Consent document must be a PDF.",
        )

    consent_id = uuid.uuid4()
    storage_key = f"consents/{enrollment_id}/{consent_id}/document.pdf"
    try:
        size_bytes = storage.save_pdf(
            storage_key,
            document.file,
            get_settings().MAX_CONSENT_UPLOAD_BYTES,
        )
    except ConsentDocumentTooLarge as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
    except InvalidConsentDocument as exc:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc

    consent = LegalConsent(
        id=consent_id,
        enrollment_id=enrollment_id,
        document_type=document_type,
        document_storage_key=storage_key,
        document_original_name=sanitize_filename(document.filename),
        document_content_type="application/pdf",
        document_size_bytes=size_bytes,
        ip_address=ip_address,
    )
    session.add(consent)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        storage.delete(storage_key)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This consent document has already been recorded for this enrollment.",
        ) from exc
    except Exception:
        session.rollback()
        storage.delete(storage_key)
        raise
    session.refresh(consent)
    return consent


@router.get("/{enrollment_id}/consents", response_model=List[LegalConsentResponse])
def list_consents(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[LegalConsent]:
    _get_enrollment_or_404(enrollment_id, session)
    query = (
        select(LegalConsent)
        .where(LegalConsent.enrollment_id == enrollment_id)
        .order_by(LegalConsent.signed_at.desc())
    )
    return list(session.exec(query))


@document_router.get("/{consent_id}/document")
def get_consent_document(
    consent_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
    storage: LocalConsentDocumentStorage = Depends(get_consent_document_storage),
) -> StreamingResponse:
    consent = session.get(LegalConsent, consent_id)
    if consent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consent not found.")
    if not consent.document_storage_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored consent document is not available.")
    try:
        handle = storage.open(consent.document_storage_key)
    except (FileNotFoundError, InvalidStorageKey) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored consent document is not available.",
        ) from exc
    filename = sanitize_filename(consent.document_original_name)
    return StreamingResponse(
        iter_file(handle),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
