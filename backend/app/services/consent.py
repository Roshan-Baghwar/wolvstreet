from uuid import UUID

from sqlmodel import Session, select

from app.models import ConsentArtifact, Enrollment, LegalConsent, Product
from app.models.enums import ConsentArtifactSecurityStatus, ConsentDocumentType, ConsentStatus, ProductType

REQUIRED_CONSENT_TYPES = (
    ConsentDocumentType.ENROLLMENT_AGREEMENT,
    ConsentDocumentType.RISK_DISCLOSURE,
    ConsentDocumentType.PROGRAMME_POLICIES,
)

LAB_REQUIRED_CONSENT_TYPES = (
    ConsentDocumentType.LAB_MEMBERSHIP_AGREEMENT,
    ConsentDocumentType.LAB_RISK_ACKNOWLEDGEMENT,
)


def required_consent_types(product_type: ProductType) -> tuple[ConsentDocumentType, ...]:
    if product_type == ProductType.LAB:
        return LAB_REQUIRED_CONSENT_TYPES
    if product_type == ProductType.ACADEMY:
        return REQUIRED_CONSENT_TYPES
    return ()


def enrollment_product_type(session: Session, enrollment_id: UUID) -> ProductType | None:
    return session.exec(
        select(Product.type)
        .join(Enrollment, Enrollment.product_id == Product.id)
        .where(Enrollment.id == enrollment_id)
    ).first()


def get_missing_consents(session: Session, enrollment_id: UUID) -> set[ConsentDocumentType]:
    product_type = enrollment_product_type(session, enrollment_id)
    required = set(required_consent_types(product_type)) if product_type else set()
    conditions = [
        LegalConsent.enrollment_id == enrollment_id,
        LegalConsent.document_type.in_(required),
    ]
    query = select(LegalConsent.document_type).join(ConsentArtifact, ConsentArtifact.consent_id == LegalConsent.id, isouter=True).where(*conditions)
    clean_uploaded = (
        (LegalConsent.status == ConsentStatus.VERIFIED)
        & (ConsentArtifact.security_status == ConsentArtifactSecurityStatus.CLEAN)
    )
    if product_type == ProductType.LAB:
        query = query.where(clean_uploaded, LegalConsent.template_version_id.is_not(None))
    else:
        # Explicit historical URL-only acceptance is retained. It is visibly
        # legacy provenance, not a claim that an uploaded artifact was scanned.
        legacy_url = LegalConsent.is_legacy_accepted.is_(True) & LegalConsent.document_storage_key.is_(None)
        query = query.where(clean_uploaded | legacy_url)
    signed = set(session.exec(query))
    return required - signed
