from typing import List, Optional
from uuid import UUID

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, or_
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Cohort, Enrollment, LegalConsent, Payment, Product, Student
from app.models.enums import ConsentStatus, EnrollmentStatus, PaymentStatus
from app.services.enrollment_guards import lock_enrollment
from app.models.enums import ProductType, BillingCycle
from app.services.lab_eligibility import evaluate_lab_eligibility
from app.core.lab_policy import LAB_LAUNCH_PRICE, LAB_BILLING_UNAVAILABLE
from app.services.consent import REQUIRED_CONSENT_TYPES
from app.services.consent import LAB_REQUIRED_CONSENT_TYPES
from app.schemas.enrollment import (
    EnrollmentConsentProgress,
    EnrollmentCreateRequest,
    EnrollmentManagementCohort,
    EnrollmentManagementProduct,
    EnrollmentManagementResponse,
    EnrollmentManagementStudent,
    EnrollmentPaymentSummary,
    EnrollmentResponse,
    EnrollmentReadinessResponse,
    EnrollmentStatusUpdateRequest,
)
from app.services.enrollment_activation import activate_if_eligible, enrollment_readiness

router = APIRouter(prefix="/enrollments", tags=["enrollments"])


@router.get("/management", response_model=List[EnrollmentManagementResponse])
def list_enrollment_management(
    enrollment_status: Optional[EnrollmentStatus] = Query(default=None, alias="status"),
    search: Optional[str] = None,
    product_id: Optional[UUID] = None,
    cohort_id: Optional[UUID] = None,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[EnrollmentManagementResponse]:
    query = (
        select(Enrollment, Student, Product, Cohort)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Product, Product.id == Enrollment.product_id)
        .join(Cohort, Cohort.id == Enrollment.cohort_id, isouter=True)
    )
    if enrollment_status is not None:
        query = query.where(Enrollment.status == enrollment_status)
    if search and (term := search.strip()):
        pattern = f"%{term}%"
        query = query.where(or_(
            Student.full_name.ilike(pattern),
            Student.email.ilike(pattern),
            Student.phone.ilike(pattern),
        ))
    if product_id is not None:
        query = query.where(Enrollment.product_id == product_id)
    if cohort_id is not None:
        query = query.where(Enrollment.cohort_id == cohort_id)

    rows = list(session.exec(query.order_by(Enrollment.enrolled_at.desc())).all())
    enrollment_ids = [enrollment.id for enrollment, _student, _product, _cohort in rows]
    if not enrollment_ids:
        return []

    consent_counts = dict(session.exec(
        select(LegalConsent.enrollment_id, func.count(LegalConsent.id))
        .join(Enrollment, Enrollment.id == LegalConsent.enrollment_id)
        .join(Product, Product.id == Enrollment.product_id)
        .where(
            LegalConsent.enrollment_id.in_(enrollment_ids),
            (
                (Product.type == ProductType.LAB)
                & LegalConsent.document_type.in_(LAB_REQUIRED_CONSENT_TYPES)
                & (LegalConsent.status == ConsentStatus.VERIFIED)
            ) | (
                (Product.type == ProductType.ACADEMY)
                & LegalConsent.document_type.in_(REQUIRED_CONSENT_TYPES)
                & (
                    (LegalConsent.status == ConsentStatus.VERIFIED)
                    | (LegalConsent.is_legacy_accepted.is_(True))
                    | (LegalConsent.template_version_id.is_(None))
                )
            ),
        )
        .group_by(LegalConsent.enrollment_id)
    ).all())
    payment_rows = session.exec(
        select(
            Payment.enrollment_id,
            func.sum(case((Payment.status == PaymentStatus.PAID, 1), else_=0)),
            func.sum(case((Payment.status == PaymentStatus.PENDING, 1), else_=0)),
            func.sum(case((Payment.status == PaymentStatus.FAILED, 1), else_=0)),
            func.sum(case((Payment.status == PaymentStatus.REFUNDED, 1), else_=0)),
            func.sum(case((Payment.status == PaymentStatus.PAID, Payment.amount), else_=0)),
        )
        .where(Payment.enrollment_id.in_(enrollment_ids))
        .group_by(Payment.enrollment_id)
    ).all()
    payments = {}
    priority = [PaymentStatus.PAID, PaymentStatus.PENDING, PaymentStatus.FAILED, PaymentStatus.REFUNDED]
    for enrollment_id, *values in payment_rows:
        counts, paid_amount = values[:4], values[4]
        payment_status = next((item for item, count in zip(priority, counts) if count), None)
        payments[enrollment_id] = (payment_status, Decimal(paid_amount or 0))

    return [
        EnrollmentManagementResponse(
            id=enrollment.id,
            status=enrollment.status,
            fee_amount=enrollment.fee_amount,
            enrolled_at=enrollment.enrolled_at,
            student=EnrollmentManagementStudent(
                id=student.id, full_name=student.full_name, email=student.email, phone=student.phone,
            ),
            product=EnrollmentManagementProduct(
                id=product.id, name=product.name, type=product.type, is_active=product.is_active,
            ),
            cohort=(EnrollmentManagementCohort(id=cohort.id, name=cohort.name, city=cohort.city) if cohort else None),
            consent_progress=EnrollmentConsentProgress(
                required_count=(len(LAB_REQUIRED_CONSENT_TYPES) if product.type == ProductType.LAB else len(REQUIRED_CONSENT_TYPES)),
                recorded_count=int(consent_counts.get(enrollment.id, 0)),
                complete=int(consent_counts.get(enrollment.id, 0)) == (len(LAB_REQUIRED_CONSENT_TYPES) if product.type == ProductType.LAB else len(REQUIRED_CONSENT_TYPES)),
            ),
            payment_summary=EnrollmentPaymentSummary(
                status=payments.get(enrollment.id, (None, Decimal("0")))[0],
                paid_amount=payments.get(enrollment.id, (None, Decimal("0")))[1],
            ),
        )
        for enrollment, student, product, cohort in rows
    ]


@router.post("", response_model=EnrollmentResponse, status_code=status.HTTP_201_CREATED)
def create_enrollment(
    payload: EnrollmentCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Enrollment:
    student = session.get(Student, payload.student_id)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    product = session.get(Product, payload.product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found.",
        )

    if product.type == ProductType.ACADEMY and (product.billing_cycle != BillingCycle.ONE_TIME or not product.duration_months):
        raise HTTPException(409, "This legacy Academy configuration is unsupported for new enrollment.")

    if product.type == ProductType.LAB:
        if product.billing_cycle != BillingCycle.MONTHLY or product.price != LAB_LAUNCH_PRICE or product.duration_months is not None:
            raise HTTPException(409, "This WOLVS Lab product does not match the supported INR 4,999 monthly launch configuration.")
        if payload.cohort_id is not None:
            raise HTTPException(422, "WOLVS Lab enrollment must not include a cohort.")
        eligibility = evaluate_lab_eligibility(session, payload.student_id, lock_student=True)
        if not eligibility.may_create_enrollment:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"message": eligibility.message, "reason_code": eligibility.reason_code.value},
            )

    if not product.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product is not active.",
        )

    if payload.cohort_id is not None:
        cohort = session.get(Cohort, payload.cohort_id)
        if cohort is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cohort not found.",
            )

    if product.type != ProductType.LAB:
        existing = session.exec(
            select(Enrollment).where(
                Enrollment.student_id == payload.student_id,
                Enrollment.product_id == payload.product_id,
                Enrollment.cohort_id == payload.cohort_id,
            )
        ).first()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This student is already enrolled in this product/cohort.",
            )

    enrollment = Enrollment(
        student_id=payload.student_id,
        product_id=payload.product_id,
        cohort_id=payload.cohort_id,
        fee_amount=product.price,
        status=EnrollmentStatus.PENDING,
    )

    session.add(enrollment)
    session.commit()
    session.refresh(enrollment)

    return enrollment


@router.get("", response_model=List[EnrollmentResponse])
def list_enrollments(
    student_id: Optional[UUID] = None,
    cohort_id: Optional[UUID] = None,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[Enrollment]:
    query = select(Enrollment)

    if student_id:
        query = query.where(Enrollment.student_id == student_id)

    if cohort_id:
        query = query.where(Enrollment.cohort_id == cohort_id)

    query = query.order_by(Enrollment.enrolled_at.desc())

    return list(session.exec(query))


@router.get("/{enrollment_id}", response_model=EnrollmentResponse)
def get_enrollment(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Enrollment:
    enrollment = session.get(Enrollment, enrollment_id)

    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found.",
        )

    return enrollment


@router.get("/{enrollment_id}/readiness", response_model=EnrollmentReadinessResponse)
def get_enrollment_readiness(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
):
    try:
        return enrollment_readiness(session, enrollment_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Enrollment not found.") from exc


@router.patch(
    "/{enrollment_id}/status",
    response_model=EnrollmentResponse,
)
def update_enrollment_status(
    enrollment_id: UUID,
    payload: EnrollmentStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Enrollment:
    enrollment = session.get(Enrollment, enrollment_id)

    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found.",
        )

    enrollment = lock_enrollment(session, enrollment_id)
    product = session.get(Product, enrollment.product_id)
    if product.type == ProductType.LAB:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=LAB_BILLING_UNAVAILABLE)
    if payload.status == EnrollmentStatus.ACTIVE:
        readiness = activate_if_eligible(session, enrollment_id)
        if readiness.enrollment_status != EnrollmentStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": "Enrollment cannot be activated until payment and consent requirements are complete.",
                    "activation_state": readiness.activation_state,
                    "missing_consent_types": [item.value for item in readiness.missing_types],
                },
            )
        session.commit()
        enrollment = session.get(Enrollment, enrollment_id)
        return enrollment
    if product.type == ProductType.ACADEMY:
        if payload.status == EnrollmentStatus.COMPLETED:
            raise HTTPException(409, "Use the guarded Academy completion action.")
        if enrollment.status == EnrollmentStatus.COMPLETED:
            raise HTTPException(409, "Completed Academy enrollments cannot be reopened or changed.")
    enrollment.status = payload.status

    session.add(enrollment)
    session.commit()
    session.refresh(enrollment)

    return enrollment
