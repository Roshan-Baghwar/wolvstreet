from uuid import UUID

from sqlmodel import Session, select

from app.models import LegalConsent
from app.models.enums import ConsentDocumentType

REQUIRED_CONSENT_TYPES = {
    ConsentDocumentType.ENROLLMENT_AGREEMENT,
    ConsentDocumentType.RISK_DISCLOSURE,
    ConsentDocumentType.EVALUATION_TERMS,
}


def get_missing_consents(session: Session, enrollment_id: UUID) -> set[ConsentDocumentType]:
    signed = set(
        session.exec(
            select(LegalConsent.document_type).where(LegalConsent.enrollment_id == enrollment_id)
        )
    )
    return REQUIRED_CONSENT_TYPES - signed