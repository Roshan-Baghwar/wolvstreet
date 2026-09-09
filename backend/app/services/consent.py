from uuid import UUID

from sqlmodel import Session, select

from app.models import LegalConsent
from app.models.enums import ConsentDocumentType, ConsentStatus

REQUIRED_CONSENT_TYPES = (
    ConsentDocumentType.ENROLLMENT_AGREEMENT,
    ConsentDocumentType.RISK_DISCLOSURE,
    ConsentDocumentType.PROGRAMME_POLICIES,
)


def get_missing_consents(session: Session, enrollment_id: UUID) -> set[ConsentDocumentType]:
    signed = set(
        session.exec(
            select(LegalConsent.document_type).where(
                LegalConsent.enrollment_id == enrollment_id,
                (LegalConsent.status == ConsentStatus.VERIFIED)
                | (LegalConsent.is_legacy_accepted.is_(True))
                | (LegalConsent.template_version_id.is_(None)),
            )
        )
    )
    return set(REQUIRED_CONSENT_TYPES) - signed
