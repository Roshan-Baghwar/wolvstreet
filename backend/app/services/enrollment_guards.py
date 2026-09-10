"""Enrollment-scoped locks shared by completion and financial mutations."""
from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Enrollment, Product
from app.models.enums import EnrollmentStatus, ProductType
from app.core.lab_policy import LAB_BILLING_UNAVAILABLE


def lock_enrollment(session: Session, enrollment_id):
    enrollment = session.exec(select(Enrollment).where(Enrollment.id == enrollment_id)
                              .with_for_update().execution_options(populate_existing=True)).first()
    if enrollment is None:
        raise HTTPException(404, "Enrollment not found.")
    return enrollment


def require_active_academy(session: Session, enrollment_id, opportunity_number=None):
    enrollment = lock_enrollment(session, enrollment_id)
    product = session.get(Product, enrollment.product_id)
    if product.type != ProductType.ACADEMY or enrollment.status != EnrollmentStatus.ACTIVE:
        raise HTTPException(409, "Lifecycle changes require an Active Academy enrollment. Historical records are read-only.")
    if opportunity_number is not None and (not product.duration_months or opportunity_number > product.duration_months):
        raise HTTPException(409, "This milestone is historical and read-only.")
    return enrollment


def require_consent_writable(session: Session, enrollment_id):
    enrollment = lock_enrollment(session, enrollment_id)
    product = session.get(Product, enrollment.product_id)
    if product.type == ProductType.LAB:
        raise HTTPException(409, "WOLVS Lab-specific consent is not configured in Batch 4A.")
    if product.type == ProductType.ACADEMY and enrollment.status in (EnrollmentStatus.COMPLETED, EnrollmentStatus.WITHDRAWN):
        raise HTTPException(409, "Historical Academy enrollments cannot receive new consents.")
    return enrollment


def require_lab_finance_supported(session: Session, enrollment):
    product = session.get(Product, enrollment.product_id)
    if product is not None and product.type == ProductType.LAB:
        raise HTTPException(409, LAB_BILLING_UNAVAILABLE)
    return product
