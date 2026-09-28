"""WOLVS Academy session attendance.

Implements docs/WOLVS_Academy_Product_Specification.md §10 (BR-28–BR-30):
attendance is recorded per (session, registration), only for a CONFIRMED
registration of the session's own event, for a session that is not CANCELLED
and has started (``now >= starts_at``, both naive UTC). ``status`` is ATTENDED,
PARTIAL or ABSENT; V1 captures it MANUALly.

Recording again for the same pair corrects the one existing row instead of
adding another. The row keeps its original ``recorded_by_id`` and
``recorded_at`` (the first recording); ``updated_at`` moves with each change.
The absence of a row means "not recorded", not "absent" (§10.1), and
cancelling the registration later leaves its attendance untouched (§10.4).

Each correction that changes the row's status, method or notes also stages one
append-only ``AcademySessionAttendanceAudit`` row (BR-30): who corrected it,
when, and the values before and after. The first recording is not audited —
the row's own ``recorded_by_id``/``recorded_at`` already record it, and the
first audit row's previous values preserve what was first recorded — and
re-recording the same values changes nothing, so it adds no audit row.

Every function stages its changes on the caller's ``Session``; the caller
commits (or rolls back). Actor and time are derived here, never supplied as
field values (§14).
"""
import uuid

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.time import utc_now_naive
from app.models import (
    AcademyAttendanceAuditAction,
    AcademyAttendanceMethod,
    AcademyAttendanceStatus,
    AcademyRegistrationStatus,
    AcademySessionAttendance,
    AcademySessionAttendanceAudit,
    AcademySessionStatus,
)
from app.services.academy_events import AcademyServiceError, get_event, get_event_session
from app.services.academy_registrations import get_registration

NOTES_MAX_LENGTH = 500
_UNCHANGED = object()


class AttendanceNotFound(AcademyServiceError):
    pass


class InvalidAttendanceRequest(AcademyServiceError):
    """Unknown attendance status or notes outside what §10.2 allows."""


class AttendanceEventMismatch(AcademyServiceError):
    """The registration and the session belong to different events (§10.2)."""


class SessionNotAttendable(AcademyServiceError):
    """Attendance cannot be recorded for a CANCELLED session (§8.3)."""


class AttendanceBeforeSessionStart(AcademyServiceError):
    pass


class RegistrationNotAttendable(AcademyServiceError):
    """Only CONFIRMED registrations can have attendance recorded (BR-29)."""


# --- Validation -----------------------------------------------------------------------------------

def _attendance_status(status) -> AcademyAttendanceStatus:
    try:
        return AcademyAttendanceStatus(status)
    except ValueError:
        raise InvalidAttendanceRequest(f"Unknown attendance status {status!r}.") from None


def _notes(notes: str | None) -> str | None:
    cleaned = (notes or "").strip()
    if len(cleaned) > NOTES_MAX_LENGTH:
        raise InvalidAttendanceRequest(f"Attendance notes must be at most {NOTES_MAX_LENGTH} characters.")
    return cleaned or None


# --- Lookups --------------------------------------------------------------------------------------

def get_attendance(db: Session, attendance_id: uuid.UUID) -> AcademySessionAttendance:
    attendance = db.get(AcademySessionAttendance, attendance_id)
    if attendance is None:
        raise AttendanceNotFound(f"Academy attendance record {attendance_id} does not exist.")
    return attendance


def find_attendance(
    db: Session, session_id: uuid.UUID, registration_id: uuid.UUID
) -> AcademySessionAttendance | None:
    """The attendance recorded for this pair, or None when nothing is recorded."""
    return db.exec(select(AcademySessionAttendance).where(
        AcademySessionAttendance.session_id == session_id,
        AcademySessionAttendance.registration_id == registration_id,
    )).first()


def list_session_attendance(db: Session, session_id: uuid.UUID) -> list[AcademySessionAttendance]:
    event_session = get_event_session(db, session_id)
    return list(db.exec(
        select(AcademySessionAttendance)
        .where(AcademySessionAttendance.session_id == event_session.id)
        .order_by(AcademySessionAttendance.recorded_at, AcademySessionAttendance.id)
    ))


def list_event_attendance(db: Session, event_id: uuid.UUID) -> list[AcademySessionAttendance]:
    event = get_event(db, event_id)
    return list(db.exec(
        select(AcademySessionAttendance)
        .where(AcademySessionAttendance.event_id == event.id)
        .order_by(AcademySessionAttendance.recorded_at, AcademySessionAttendance.id)
    ))


def list_registrations_attendance(
    db: Session, registration_ids: list[uuid.UUID]
) -> list[AcademySessionAttendance]:
    if not registration_ids:
        return []
    return list(db.exec(
        select(AcademySessionAttendance)
        .where(AcademySessionAttendance.registration_id.in_(registration_ids))
        .order_by(AcademySessionAttendance.recorded_at, AcademySessionAttendance.id)
    ))


def list_attendance_audit(db: Session, attendance_id: uuid.UUID) -> list[AcademySessionAttendanceAudit]:
    """The corrections of one attendance record, oldest first."""
    attendance = get_attendance(db, attendance_id)
    return list(db.exec(
        select(AcademySessionAttendanceAudit)
        .where(AcademySessionAttendanceAudit.attendance_id == attendance.id)
        .order_by(AcademySessionAttendanceAudit.changed_at, AcademySessionAttendanceAudit.id)
    ))


def has_attended(db: Session, registration_id: uuid.UUID) -> bool:
    """At least one ATTENDED or PARTIAL session (§10.5 "attended an event")."""
    return db.exec(select(AcademySessionAttendance.id).where(
        AcademySessionAttendance.registration_id == registration_id,
        AcademySessionAttendance.status.in_((AcademyAttendanceStatus.ATTENDED, AcademyAttendanceStatus.PARTIAL)),
    )).first() is not None


# --- Recording ------------------------------------------------------------------------------------

def record_attendance(
    db: Session,
    session_id: uuid.UUID,
    registration_id: uuid.UUID,
    *,
    status: AcademyAttendanceStatus,
    actor_id: uuid.UUID,
    notes=_UNCHANGED,
) -> AcademySessionAttendance:
    """Record (or correct) a registration's attendance of one session (§10.4).

    Creates the pair's attendance row, or updates the existing one: ``status``
    is replaced, ``notes`` is replaced when given (``None`` clears it) and kept
    when omitted. A concurrent first recording of the same pair is resolved by
    the unique (session, registration) constraint: the insert runs in a
    savepoint and, if it loses, the winner's row is corrected instead; the
    caller's transaction is left intact. A correction that changes anything
    stages its audit row alongside the update (BR-30)."""
    attendance_status = _attendance_status(status)
    cleaned_notes = _UNCHANGED if notes is _UNCHANGED else _notes(notes)

    event_session = get_event_session(db, session_id)
    registration = get_registration(db, registration_id)
    if registration.event_id != event_session.event_id:
        raise AttendanceEventMismatch("The registration does not belong to this session's event.")
    if event_session.status == AcademySessionStatus.CANCELLED:
        raise SessionNotAttendable("Attendance cannot be recorded for a cancelled session.")
    now = utc_now_naive()
    if now < event_session.starts_at:
        raise AttendanceBeforeSessionStart("Attendance cannot be recorded before the session starts.")
    if registration.status != AcademyRegistrationStatus.CONFIRMED:
        raise RegistrationNotAttendable(
            f"Attendance cannot be recorded for a registration that is {registration.status.value}."
        )

    attendance = find_attendance(db, event_session.id, registration.id)
    if attendance is None:
        attendance = AcademySessionAttendance(
            event_id=event_session.event_id, session_id=event_session.id, registration_id=registration.id,
            status=attendance_status, method=AcademyAttendanceMethod.MANUAL,
            notes=None if cleaned_notes is _UNCHANGED else cleaned_notes, recorded_by_id=actor_id,
        )
        try:
            with db.begin_nested():
                db.add(attendance)
            return attendance
        except IntegrityError:
            attendance = find_attendance(db, event_session.id, registration.id)
            if attendance is None:
                raise

    previous = (attendance.status, attendance.method, attendance.notes)
    attendance.status = attendance_status
    attendance.method = AcademyAttendanceMethod.MANUAL
    if cleaned_notes is not _UNCHANGED:
        attendance.notes = cleaned_notes
    db.add(attendance)
    if (attendance.status, attendance.method, attendance.notes) != previous:
        db.add(AcademySessionAttendanceAudit(
            attendance_id=attendance.id, action=AcademyAttendanceAuditAction.CORRECTED,
            changed_by_id=actor_id, changed_at=now,
            previous_status=previous[0], new_status=attendance.status,
            previous_method=previous[1], new_method=attendance.method,
            previous_notes=previous[2], new_notes=attendance.notes,
        ))
    return attendance
