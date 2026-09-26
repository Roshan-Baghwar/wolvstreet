from datetime import date, datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, or_
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AcademySession, UserAccount, Attendance, Cohort, Enrollment
from app.models.enums import AcademySessionStatus, EnrollmentStatus
from app.schemas.operations import (
    AttendanceAggregateState,
    OperationsSessionPageResponse,
    OperationsSessionResponse,
    OperationsSummaryCounts,
    OperationsSummaryResponse,
)
from app.services.academy_operations import (
    academy_local_now,
    attendance_due_condition,
    session_timing_state,
)


router = APIRouter(prefix="/admin/operations", tags=["operations"])


def _aggregate_parts():
    active = (
        select(
            Enrollment.cohort_id.label("cohort_id"),
            func.count(func.distinct(Enrollment.id)).label("active_count"),
        )
        .where(Enrollment.status == EnrollmentStatus.ACTIVE)
        .group_by(Enrollment.cohort_id)
        .subquery()
    )
    attendance = (
        select(
            Attendance.academy_session_id.label("session_id"),
            func.count(func.distinct(Attendance.enrollment_id)).label("recorded_count"),
            func.count(
                func.distinct(
                    case(
                        (Enrollment.status == EnrollmentStatus.ACTIVE, Attendance.enrollment_id),
                        else_=None,
                    )
                )
            ).label("active_recorded_count"),
            func.count(
                func.distinct(
                    case(
                        (Enrollment.status != EnrollmentStatus.ACTIVE, Attendance.enrollment_id),
                        else_=None,
                    )
                )
            ).label("inactive_recorded_count"),
        )
        .join(Enrollment, Enrollment.id == Attendance.enrollment_id)
        .group_by(Attendance.academy_session_id)
        .subquery()
    )
    active_count = func.coalesce(active.c.active_count, 0)
    recorded_count = func.coalesce(attendance.c.recorded_count, 0)
    active_recorded_count = func.coalesce(attendance.c.active_recorded_count, 0)
    inactive_recorded_count = func.coalesce(attendance.c.inactive_recorded_count, 0)
    expected_count = active_count + inactive_recorded_count
    missing_count = case(
        (active_count > active_recorded_count, active_count - active_recorded_count),
        else_=0,
    )
    attendance_state = case(
        (AcademySession.status == AcademySessionStatus.CANCELLED, AttendanceAggregateState.NOT_APPLICABLE.value),
        (expected_count <= 0, AttendanceAggregateState.NO_ROSTER.value),
        (recorded_count <= 0, AttendanceAggregateState.NOT_STARTED.value),
        (recorded_count < expected_count, AttendanceAggregateState.PARTIAL.value),
        else_=AttendanceAggregateState.COMPLETE.value,
    )
    return active, attendance, expected_count, recorded_count, missing_count, attendance_state


def _aggregate_statement():
    active, attendance, expected, recorded, missing, attendance_state = _aggregate_parts()
    statement = (
        select(
            AcademySession,
            Cohort,
            expected.label("expected_roster_count"),
            recorded.label("recorded_attendance_count"),
            missing.label("missing_active_count"),
            attendance_state.label("attendance_state"),
        )
        .join(Cohort, Cohort.id == AcademySession.cohort_id)
        .outerjoin(active, active.c.cohort_id == AcademySession.cohort_id)
        .outerjoin(attendance, attendance.c.session_id == AcademySession.id)
    )
    return statement, attendance_state


def _to_response(row, local_now: datetime) -> OperationsSessionResponse:
    academy_session, cohort, expected, recorded, missing, attendance_state = row
    timing_state = session_timing_state(academy_session, local_now)
    return OperationsSessionResponse(
        id=academy_session.id,
        title=academy_session.title,
        cohort_id=cohort.id,
        cohort_name=cohort.name,
        cohort_city=cohort.city,
        session_date=academy_session.session_date,
        start_time=academy_session.start_time,
        end_time=academy_session.end_time,
        status=academy_session.status,
        notes=academy_session.notes,
        timing_state=timing_state,
        expected_roster_count=max(int(expected or 0), 0),
        recorded_attendance_count=max(int(recorded or 0), 0),
        missing_active_count=max(int(missing or 0), 0),
        attendance_state=attendance_state,
        attendance_due=(
            academy_session.status != AcademySessionStatus.CANCELLED
            and timing_state == "ended"
            and int(missing or 0) > 0
        ),
    )


def _now() -> datetime:
    return datetime.now(timezone.utc)


@router.get("/summary", response_model=OperationsSummaryResponse)
def get_operations_summary(
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> OperationsSummaryResponse:
    local_now = academy_local_now(_now())
    today = local_now.date()
    upcoming_end = today + timedelta(days=7)
    statement, _attendance_state = _aggregate_statement()
    rows = session.exec(
        statement.where(
            or_(
                AcademySession.session_date.between(today, upcoming_end),
                attendance_due_condition(local_now),
            )
        ).order_by(
            AcademySession.session_date,
            AcademySession.start_time,
            AcademySession.id,
        )
    ).all()
    items = [_to_response(row, local_now) for row in rows]
    non_cancelled_today = [
        item for item in items
        if item.session_date == today and item.status != AcademySessionStatus.CANCELLED
    ]
    in_progress = [item for item in non_cancelled_today if item.timing_state == "in_progress"]
    attendance_due = [item for item in items if item.attendance_due]
    upcoming = [
        item for item in items
        if today < item.session_date <= upcoming_end
        and item.status != AcademySessionStatus.CANCELLED
    ]
    active_cohorts = session.exec(
        select(func.count()).select_from(Cohort).where(
            Cohort.start_date <= today,
            Cohort.end_date >= today,
        )
    ).one()
    return OperationsSummaryResponse(
        as_of=local_now,
        counts=OperationsSummaryCounts(
            sessions_today=len(non_cancelled_today),
            remaining_today=sum(item.timing_state == "upcoming" for item in non_cancelled_today),
            in_progress=len(in_progress),
            attendance_due=len(attendance_due),
            attendance_complete_today=sum(
                item.attendance_state == AttendanceAggregateState.COMPLETE
                for item in non_cancelled_today
            ),
            active_cohorts_today=int(active_cohorts),
        ),
        in_progress_sessions=in_progress,
        attendance_due_sessions=attendance_due,
        today_sessions=non_cancelled_today,
        upcoming_sessions=upcoming,
    )


@router.get("/sessions", response_model=OperationsSessionPageResponse)
def list_operations_sessions(
    search: Optional[str] = None,
    cohort_id: Optional[UUID] = None,
    status: Optional[AcademySessionStatus] = None,
    attendance_state: Optional[AttendanceAggregateState] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> OperationsSessionPageResponse:
    statement, attendance_state_expression = _aggregate_statement()
    conditions = []
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(or_(AcademySession.title.ilike(pattern), Cohort.name.ilike(pattern)))
    if cohort_id is not None:
        conditions.append(AcademySession.cohort_id == cohort_id)
    if status is not None:
        conditions.append(AcademySession.status == status)
    if attendance_state is not None:
        conditions.append(attendance_state_expression == attendance_state.value)
    if date_from is not None:
        conditions.append(AcademySession.session_date >= date_from)
    if date_to is not None:
        conditions.append(AcademySession.session_date <= date_to)
    if conditions:
        statement = statement.where(*conditions)
    count_statement = select(func.count()).select_from(statement.subquery())
    total = int(session.exec(count_statement).one())
    rows = session.exec(
        statement.order_by(
            AcademySession.session_date,
            AcademySession.start_time,
            AcademySession.id,
        ).offset(offset).limit(limit)
    ).all()
    local_now = academy_local_now(_now())
    return OperationsSessionPageResponse(
        items=[_to_response(row, local_now) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
