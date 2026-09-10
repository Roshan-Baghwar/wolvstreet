from uuid import UUID

from sqlmodel import Session, select

from app.models import Enrollment, LegalConsent, Product
from app.models.enums import ConsentDocumentType, ConsentStatus, ProductType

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
    if product_type == ProductType.LAB:
        conditions.append(LegalConsent.status == ConsentStatus.VERIFIED)
        conditions.append(LegalConsent.template_version_id.is_not(None))
    else:
        conditions.append(
            (LegalConsent.status == ConsentStatus.VERIFIED)
            | (LegalConsent.is_legacy_accepted.is_(True))
            | (LegalConsent.template_version_id.is_(None))
        )
    signed = set(session.exec(select(LegalConsent.document_type).where(*conditions)))
    return required - signed
