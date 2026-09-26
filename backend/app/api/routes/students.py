from typing import List

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import UserAccount, Student
from app.schemas.academy import StudentCreateRequest, StudentResponse
from app.schemas.lab import LabEligibilityReason, LabEligibilityResponse
from app.services.lab_eligibility import evaluate_lab_eligibility

router = APIRouter(prefix="/students", tags=["students"])


@router.post("", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Student:
    existing = session.exec(select(Student).where(Student.email == payload.email)).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this email already exists.",
        )
    student = Student(full_name=payload.full_name, email=payload.email, phone=payload.phone)
    session.add(student)
    session.commit()
    session.refresh(student)
    return student


@router.get("", response_model=List[StudentResponse])
def list_students(
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> List[Student]:
    return list(session.exec(select(Student).order_by(Student.created_at.desc())))


@router.get("/{student_id}", response_model=StudentResponse)
def get_student(
    student_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Student:
    student = session.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    return student


@router.get(
    "/{student_id}/lab-eligibility",
    response_model=LabEligibilityResponse,
    summary="Evaluate Academy-based WOLVS Lab eligibility",
)
def get_lab_eligibility(
    student_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> LabEligibilityResponse:
    result = evaluate_lab_eligibility(session, student_id)
    if result.reason_code == LabEligibilityReason.STUDENT_NOT_FOUND:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    return result
