from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Enrollment, LegalConsent
from app.schemas.consent import LegalConsentCreateRequest, LegalConsentResponse

router = APIRouter(prefix="/enrollments", tags=["consents"])


def _get_enrollment_or_404(enrollment_id: UUID, session: Session) -> Enrollment:
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")
    return enrollment


@router.post(
    "/{enrollment_id}/consents",
    response_model=LegalConsentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_consent(
    enrollment_id: UUID,
    payload: LegalConsentCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> LegalConsent:
    _get_enrollment_or_404(enrollment_id, session)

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
