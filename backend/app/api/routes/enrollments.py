from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Cohort, Enrollment, Product, Student
from app.models.enums import ProductType
from app.schemas.enrollment import (
    EnrollmentCreateRequest,
    EnrollmentResponse,
    EnrollmentStatusUpdateRequest,
)

router = APIRouter(prefix="/enrollments", tags=["enrollments"])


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
        fee_amount=(
            payload.fee_amount
            if payload.fee_amount is not None
            else product.price
        ),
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

    enrollment.status = payload.status

    session.add(enrollment)
    session.commit()
    session.refresh(enrollment)

    return enrollment