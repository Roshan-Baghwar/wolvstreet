from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import and_
from sqlmodel import select

from app.models import AcademySession, Attendance, Enrollment
from app.models.enums import AcademySessionStatus, EnrollmentStatus


ACADEMY_TIMEZONE = ZoneInfo("Asia/Kolkata")


def academy_local_now(now: datetime | None = None) -> datetime:
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(ACADEMY_TIMEZONE)


def session_timing_state(academy_session: AcademySession, local_now: datetime) -> str:
    today = local_now.date()
    current_time = local_now.time().replace(tzinfo=None)
    if academy_session.session_date > today:
        return "upcoming"
    if academy_session.session_date < today:
        return "ended"
    if current_time < academy_session.start_time:
        return "upcoming"
    if current_time < academy_session.end_time:
        return "in_progress"
    return "ended"


def missing_active_attendance_exists():
    attendance_exists = (
        select(Attendance.id)
        .where(
            Attendance.academy_session_id == AcademySession.id,
            Attendance.enrollment_id == Enrollment.id,
        )
        .correlate(AcademySession, Enrollment)
        .exists()
    )
    return (
        select(Enrollment.id)
        .where(
            Enrollment.cohort_id == AcademySession.cohort_id,
            Enrollment.status == EnrollmentStatus.ACTIVE,
            ~attendance_exists,
        )
        .correlate(AcademySession)
        .exists()
    )


def attendance_due_condition(local_now: datetime):
    today = local_now.date()
    current_time = local_now.time().replace(tzinfo=None)
    return and_(
        AcademySession.status != AcademySessionStatus.CANCELLED,
        missing_active_attendance_exists(),
        (
            (AcademySession.session_date < today)
            | (
                (AcademySession.session_date == today)
                & (AcademySession.end_time <= current_time)
            )
        ),
    )
