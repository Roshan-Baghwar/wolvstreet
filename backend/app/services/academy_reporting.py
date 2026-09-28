"""WOLVS Academy operational reporting.

Implements the per-event part of docs/WOLVS_Academy_Product_Specification.md
§18.7: registration counts against capacity, and per-session attendance of the
active registration population. Every value is derived from the current
registration and attendance rows (BR-31); nothing is stored, cached or
changed here, and no function stages anything on the caller's ``Session``.

The semantics are the Academy services' own:

- Capacity counts CONFIRMED registrations only (§9.5). ``capacity`` NULL is
  unlimited: no remaining capacity is reported and the event is never full.
  Otherwise ``remaining_capacity = max(capacity - confirmed, 0)`` and the event
  is full when nothing remains.
- The attendance population of every session of an event is the event's
  CONFIRMED registrations (registration is event-level, BR-19; attendance is
  recordable only for CONFIRMED registrations, BR-29). Attendance rows kept by
  a registration that is now WAITLISTED or CANCELLED (§10.4) are history, not
  active attendance, and are not counted.
- No attendance row means "not recorded", not "absent" (§10.1):
  ``not_recorded = confirmed - recorded``. The unique (session, registration)
  constraint means a registration is counted at most once per session.

A cancelled session is reported like any other, with its status, so a client
can tell "not recorded" from "cannot be recorded".
"""
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import (
    AcademyAttendanceStatus,
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyRegistration,
    AcademyRegistrationStatus,
    AcademySessionAttendance,
    AcademySessionStatus,
)
from app.services.academy_events import get_event, get_event_session, list_event_sessions


@dataclass(frozen=True)
class EventRegistrationSummary:
    event_id: uuid.UUID
    capacity: int | None                 # None = unlimited
    waitlist_enabled: bool
    total: int                           # every registration row, cancelled included
    confirmed: int
    waitlisted: int
    cancelled: int
    remaining_capacity: int | None       # None when capacity is unlimited
    is_full: bool                        # never True for unlimited capacity


@dataclass(frozen=True)
class SessionAttendanceSummary:
    session_id: uuid.UUID
    event_id: uuid.UUID
    title: str | None
    sequence: int | None
    starts_at: datetime
    ends_at: datetime
    status: AcademySessionStatus
    confirmed_registrations: int
    recorded: int
    attended: int
    partial: int
    absent: int
    not_recorded: int


@dataclass(frozen=True)
class EventOperationalSummary:
    event_id: uuid.UUID
    slug: str
    title: str
    event_type: AcademyEventType
    status: AcademyEventStatus
    delivery_mode: AcademyDeliveryMode
    registrations: EventRegistrationSummary
    session_count: int
    sessions: list[SessionAttendanceSummary]


# --- Queries --------------------------------------------------------------------------------------

def _registration_counts(db: Session, event_id: uuid.UUID) -> Counter:
    """Registrations of the event by status, in one grouped query."""
    return Counter(dict(db.exec(
        select(AcademyRegistration.status, func.count())
        .where(AcademyRegistration.event_id == event_id)
        .group_by(AcademyRegistration.status)
    ).all()))


def _confirmed_attendance_counts(
    db: Session, event_id: uuid.UUID, session_id: uuid.UUID | None = None
) -> dict[uuid.UUID, Counter]:
    """Attendance of the event's CONFIRMED registrations, by session then
    status, in one grouped query (optionally one session only). It filters on
    the registration side, served by ``ix_academy_registration_event_id_status``,
    then reaches attendance through ``ix_academy_session_attendance_registration_id``;
    the composite keys guarantee the attendance row is in the same event."""
    statement = (
        select(AcademySessionAttendance.session_id, AcademySessionAttendance.status, func.count())
        .join(AcademyRegistration, AcademyRegistration.id == AcademySessionAttendance.registration_id)
        .where(
            AcademyRegistration.event_id == event_id,
            AcademyRegistration.status == AcademyRegistrationStatus.CONFIRMED,
        )
        .group_by(AcademySessionAttendance.session_id, AcademySessionAttendance.status)
    )
    if session_id is not None:
        statement = statement.where(AcademySessionAttendance.session_id == session_id)
    counts: dict[uuid.UUID, Counter] = {}
    for row_session_id, status, count in db.exec(statement):
        counts.setdefault(row_session_id, Counter())[status] = count
    return counts


# --- Assembly -------------------------------------------------------------------------------------

def _registration_summary(event: AcademyEvent, counts: Counter) -> EventRegistrationSummary:
    confirmed = counts[AcademyRegistrationStatus.CONFIRMED]
    remaining = None if event.capacity is None else max(event.capacity - confirmed, 0)
    return EventRegistrationSummary(
        event_id=event.id,
        capacity=event.capacity,
        waitlist_enabled=event.waitlist_enabled,
        total=sum(counts.values()),
        confirmed=confirmed,
        waitlisted=counts[AcademyRegistrationStatus.WAITLISTED],
        cancelled=counts[AcademyRegistrationStatus.CANCELLED],
        remaining_capacity=remaining,
        is_full=remaining == 0,
    )


def _session_summary(
    event_session: AcademyEventSession, confirmed: int, counts: Counter
) -> SessionAttendanceSummary:
    recorded = sum(counts.values())
    return SessionAttendanceSummary(
        session_id=event_session.id,
        event_id=event_session.event_id,
        title=event_session.title,
        sequence=event_session.sequence,
        starts_at=event_session.starts_at,
        ends_at=event_session.ends_at,
        status=event_session.status,
        confirmed_registrations=confirmed,
        recorded=recorded,
        attended=counts[AcademyAttendanceStatus.ATTENDED],
        partial=counts[AcademyAttendanceStatus.PARTIAL],
        absent=counts[AcademyAttendanceStatus.ABSENT],
        not_recorded=confirmed - recorded,
    )


# --- Reports --------------------------------------------------------------------------------------

def get_event_registration_summary(db: Session, event_id: uuid.UUID) -> EventRegistrationSummary:
    event = get_event(db, event_id)
    return _registration_summary(event, _registration_counts(db, event.id))


def get_session_attendance_summary(db: Session, session_id: uuid.UUID) -> SessionAttendanceSummary:
    event_session = get_event_session(db, session_id)
    confirmed = _registration_counts(db, event_session.event_id)[AcademyRegistrationStatus.CONFIRMED]
    counts = _confirmed_attendance_counts(db, event_session.event_id, event_session.id)
    return _session_summary(event_session, confirmed, counts.get(event_session.id, Counter()))


def get_event_operational_summary(db: Session, event_id: uuid.UUID) -> EventOperationalSummary:
    """The event, its registration summary and every session's attendance
    summary, in session display order. A fixed number of queries whatever the
    number of sessions or registrations."""
    event = get_event(db, event_id)
    sessions = list_event_sessions(db, event.id)
    registrations = _registration_summary(event, _registration_counts(db, event.id))
    attendance = _confirmed_attendance_counts(db, event.id)
    return EventOperationalSummary(
        event_id=event.id,
        slug=event.slug,
        title=event.title,
        event_type=event.event_type,
        status=event.status,
        delivery_mode=event.delivery_mode,
        registrations=registrations,
        session_count=len(sessions),
        sessions=[_session_summary(s, registrations.confirmed, attendance.get(s.id, Counter())) for s in sessions],
    )
