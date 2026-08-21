from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import (
    AcademySession,
    AdminUser,
    Attendance,
    Cohort,
    Enrollment,
    EnrollmentStatus,
    Student,
)
from app.models.enums import AttendanceStatus
from app.schemas.academy_operations import (
    AcademySessionCreateRequest,
    AcademySessionResponse,
    AcademySessionStatusUpdateRequest,
    AttendanceCreateRequest,
    AttendanceResponse,
    AttendanceUpdateRequest,
    SessionRosterRowResponse,
)

router = APIRouter(tags=["academy-operations"])


def _get_academy_session(session: Session, session_id: UUID) -> AcademySession:
    academy_session = session.get(AcademySession, session_id)
    if academy_session is None:
        raise HTTPException(status_code=404, detail="Academy session not found.")
    return academy_session


def _validate_check_in(attendance_status: AttendanceStatus, checked_in_at) -> None:
    if attendance_status in (AttendanceStatus.ABSENT, AttendanceStatus.EXCUSED) and checked_in_at is not None:
        raise HTTPException(
            status_code=400,
            detail="checked_in_at must be null for absent or excused attendance.",
        )


@router.post("/cohorts/{cohort_id}/sessions", response_model=AcademySessionResponse, status_code=201)
def create_academy_session(
    cohort_id: UUID,
    payload: AcademySessionCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> AcademySession:
    cohort = session.get(Cohort, cohort_id)
    if cohort is None:
        raise HTTPException(status_code=404, detail="Cohort not found.")
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=400, detail="end_time must be later than start_time.")
    if not cohort.start_date <= payload.session_date <= cohort.end_date:
        raise HTTPException(status_code=400, detail="session_date must fall within the cohort date range.")
    academy_session = AcademySession(cohort_id=cohort_id, **payload.model_dump())
    session.add(academy_session)
    session.commit()
    session.refresh(academy_session)
    return academy_session


@router.get("/cohorts/{cohort_id}/sessions", response_model=List[AcademySessionResponse])
def list_cohort_sessions(
    cohort_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[AcademySession]:
    if session.get(Cohort, cohort_id) is None:
        raise HTTPException(status_code=404, detail="Cohort not found.")
    statement = select(AcademySession).where(AcademySession.cohort_id == cohort_id).order_by(
        AcademySession.session_date, AcademySession.start_time
    )
    return list(session.exec(statement))


@router.get("/academy/sessions/{session_id}", response_model=AcademySessionResponse)
def get_academy_session(
    session_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> AcademySession:
    return _get_academy_session(session, session_id)


@router.patch("/academy/sessions/{session_id}/status", response_model=AcademySessionResponse)
def update_academy_session_status(
    session_id: UUID,
    payload: AcademySessionStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> AcademySession:
    academy_session = _get_academy_session(session, session_id)
    academy_session.status = payload.status
    session.add(academy_session)
    session.commit()
    session.refresh(academy_session)
    return academy_session


@router.get("/academy/sessions/{session_id}/roster", response_model=List[SessionRosterRowResponse])
def get_session_roster(
    session_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[SessionRosterRowResponse]:
    academy_session = _get_academy_session(session, session_id)
    statement = (
        select(Enrollment, Student, Attendance)
        .join(Student, Student.id == Enrollment.student_id)
        .outerjoin(
            Attendance,
            (Attendance.enrollment_id == Enrollment.id)
            & (Attendance.academy_session_id == session_id),
        )
        .where(
            Enrollment.cohort_id == academy_session.cohort_id,
            or_(
                Enrollment.status == EnrollmentStatus.ACTIVE,
                Attendance.id.is_not(None),
            ),
        )
        .order_by(Student.full_name, Enrollment.enrolled_at)
    )
    return [
        SessionRosterRowResponse(
            enrollment_id=enrollment.id,
            student_id=student.id,
            student_full_name=student.full_name,
            student_email=student.email,
            student_phone=student.phone,
            enrollment_status=enrollment.status,
            attendance=attendance,
        )
        for enrollment, student, attendance in session.exec(statement).all()
    ]


@router.post("/academy/sessions/{session_id}/attendance", response_model=AttendanceResponse, status_code=201)
def record_attendance(
    session_id: UUID,
    payload: AttendanceCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Attendance:
    academy_session = _get_academy_session(session, session_id)
    enrollment = session.get(Enrollment, payload.enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=404, detail="Enrollment not found.")
    if enrollment.cohort_id != academy_session.cohort_id:
        raise HTTPException(status_code=400, detail="Enrollment does not belong to the session cohort.")
    if enrollment.status != EnrollmentStatus.ACTIVE:
        raise HTTPException(status_code=400, detail="Attendance can only be recorded for active enrollments.")
    _validate_check_in(payload.status, payload.checked_in_at)
    existing = session.exec(select(Attendance).where(
        Attendance.academy_session_id == session_id,
        Attendance.enrollment_id == payload.enrollment_id,
    )).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Attendance has already been recorded for this enrollment and session.")
    attendance = Attendance(academy_session_id=session_id, **payload.model_dump())
    session.add(attendance)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="Attendance has already been recorded for this enrollment and session.")
    session.refresh(attendance)
    return attendance


@router.patch("/attendance/{attendance_id}", response_model=AttendanceResponse)
def update_attendance(
    attendance_id: UUID,
    payload: AttendanceUpdateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Attendance:
    attendance = session.get(Attendance, attendance_id)
    if attendance is None:
        raise HTTPException(status_code=404, detail="Attendance not found.")
    changes = payload.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] is None:
        raise HTTPException(status_code=400, detail="Attendance status cannot be null.")
    new_status = changes.get("status", attendance.status)
    new_checked_in_at = changes.get("checked_in_at", attendance.checked_in_at)
    _validate_check_in(new_status, new_checked_in_at)
    for field, value in changes.items():
        setattr(attendance, field, value)
    session.add(attendance)
    session.commit()
    session.refresh(attendance)
    return attendance
