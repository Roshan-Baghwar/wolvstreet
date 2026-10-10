"""Shared plumbing for the Academy routers: service-error → HTTP mapping, the
commit/rollback boundary, and response builders that need derived values.

Academy services stage changes on the request's ``Session``; handlers wrap a
mutation in ``academy_transaction`` (commit on success, roll back on any
failure) and a read in ``academy_errors`` (no commit). Error bodies are
``{"detail": {"code": ..., "message": ...}}`` with stable codes; not-found
messages are generic so they never echo or confirm identifiers.
"""
from contextlib import contextmanager
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import (
    AcademyEvent,
    AcademyEventSession,
    AcademyParticipant,
    AcademyRegistration,
    AcademySessionStatus,
    UserAccount,
)
from app.schemas.academy import (
    AdminRegistration,
    PublicEvent,
    PublicEventSummary,
    PublicSession,
    RegistrationAcknowledgement,
)
from app.services import academy_attendance as attendance
from app.services import academy_events as events
from app.services import academy_participants as participants
from app.services import academy_registrations as registrations
from app.services import academy_resources as resources
from app.services.academy_events import AcademyServiceError

_404, _409, _422 = status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT, status.HTTP_422_UNPROCESSABLE_CONTENT
_503 = status.HTTP_503_SERVICE_UNAVAILABLE

# (service error, HTTP status, stable code, fixed message or None to use the service's own)
_ERRORS: tuple[tuple[type[AcademyServiceError], int, str, str | None], ...] = (
    (events.EventNotFound, _404, "academy_event_not_found", "Academy event not found."),
    (events.SessionNotFound, _404, "academy_session_not_found", "Academy session not found."),
    (registrations.RegistrationNotFound, _404, "academy_registration_not_found", "Academy registration not found."),
    (attendance.AttendanceNotFound, _404, "academy_attendance_not_found", "Academy attendance record not found."),
    (resources.ResourceNotFound, _404, "academy_resource_not_found", "Academy resource not found."),
    (participants.UserNotFound, _404, "academy_user_not_found", "User not found."),
    (participants.ParticipantNotFound, _404, "academy_participant_not_found", "Academy participant not found."),
    (registrations.EventFull, _409, registrations.EventFull.code, None),
    (registrations.EventNotRegistrable, _409, "academy_event_not_registrable", None),
    (registrations.RegistrationNotOpen, _409, "academy_registration_not_open", None),
    (registrations.RegistrationClosed, _409, "academy_registration_closed", None),
    (registrations.PolicyVersionMismatch, _409, "academy_policy_version_mismatch", None),
    (registrations.ParticipantAcknowledgementRequired, _409, "academy_participant_acknowledgement_required", None),
    (registrations.RegistrationUnavailable, _503, "academy_registration_unavailable",
     "Academy registration is not available yet."),
    (registrations.InvalidRegistrationTransition, _409, "academy_invalid_registration_transition", None),
    (participants.InactiveUser, _409, "academy_inactive_user", None),
    (participants.ParticipantSuspended, _409, "academy_participant_suspended", None),
    (events.InvalidEventTransition, _409, "academy_invalid_event_transition", None),
    (events.EventPublicationError, _409, "academy_event_not_publishable", None),
    (events.EventNotEditable, _409, "academy_event_not_editable", None),
    (events.DuplicateEventSlug, _409, "academy_duplicate_slug", None),
    (events.InvalidSessionTransition, _409, "academy_invalid_session_transition", None),
    (events.SessionNotEditable, _409, "academy_session_not_editable", None),
    (attendance.SessionNotAttendable, _409, "academy_session_not_attendable", None),
    (attendance.AttendanceBeforeSessionStart, _409, "academy_session_not_started", None),
    (attendance.RegistrationNotAttendable, _409, "academy_registration_not_attendable", None),
    (resources.InvalidResourceTransition, _409, "academy_invalid_resource_transition", None),
    (resources.EventResourcesReadOnly, _409, "academy_event_resources_read_only", None),
    (events.InvalidEventSettings, _422, "academy_invalid_event_settings", None),
    (events.InvalidSessionSettings, _422, "academy_invalid_session_settings", None),
    (events.InvalidCancellationRequest, _422, "academy_invalid_cancellation", None),
    (attendance.InvalidAttendanceRequest, _422, "academy_invalid_attendance", None),
    (attendance.AttendanceEventMismatch, _422, "academy_attendance_event_mismatch", None),
    (resources.InvalidResourceRequest, _422, "academy_invalid_resource", None),
    (resources.ResourceEventMismatch, _422, "academy_resource_event_mismatch", None),
)


def _http_error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def academy_http_error(exc: AcademyServiceError) -> HTTPException:
    for error_type, status_code, code, message in _ERRORS:
        if isinstance(exc, error_type):
            return _http_error(status_code, code, message or str(exc))
    return _http_error(_409, "academy_conflict", "The request conflicts with the current Academy state.")


@contextmanager
def academy_errors():
    """Map Academy service errors raised by a read to HTTP errors."""
    try:
        yield
    except AcademyServiceError as exc:
        raise academy_http_error(exc) from None


@contextmanager
def academy_transaction(db: Session):
    """Commit the staged mutation on success; roll back on any failure."""
    try:
        yield
        db.commit()
    except AcademyServiceError as exc:
        db.rollback()
        raise academy_http_error(exc) from None
    except IntegrityError:
        # A concurrent write won a unique/foreign-key race the service could not see.
        db.rollback()
        raise _http_error(_409, "academy_conflict", "The request conflicts with the current Academy state.") from None
    except BaseException:
        db.rollback()
        raise


# --- Response builders ----------------------------------------------------------------------------

def event_date_range(sessions: list[AcademyEventSession]) -> tuple[datetime | None, datetime | None]:
    """First start and last end of the non-cancelled sessions (§8.5); a
    cancelled event, whose sessions are all cancelled, falls back to all."""
    shown = [s for s in sessions if s.status != AcademySessionStatus.CANCELLED] or sessions
    if not shown:
        return None, None
    return min(s.starts_at for s in shown), max(s.ends_at for s in shown)


def _public_event_values(db: Session, event: AcademyEvent, sessions: list[AcademyEventSession]) -> dict:
    starts_at, ends_at = event_date_range(sessions)
    return {
        **{field: getattr(event, field) for field in PublicEventSummary.model_fields
           if field not in ("starts_at", "ends_at", "registration_open", "capacity_state")},
        "starts_at": starts_at,
        "ends_at": ends_at,
        "registration_open": registrations.is_registration_open(db, event),
        "capacity_state": registrations.capacity_state(db, event),
    }


def public_event_summary(db: Session, event: AcademyEvent) -> PublicEventSummary:
    return PublicEventSummary(**_public_event_values(db, event, events.list_event_sessions(db, event.id)))


def public_event(db: Session, event: AcademyEvent) -> PublicEvent:
    sessions = events.list_event_sessions(db, event.id)
    return PublicEvent(
        **_public_event_values(db, event, sessions),
        description=event.description,
        sessions=[PublicSession.model_validate(s) for s in sessions],
    )


def admin_registration(db: Session, registration: AcademyRegistration) -> AdminRegistration:
    participant = db.get(AcademyParticipant, registration.participant_id)
    user = db.get(UserAccount, participant.user_id)
    return AdminRegistration(
        **{field: getattr(registration, field) for field in AdminRegistration.model_fields
           if hasattr(AcademyRegistration, field)},
        user_id=user.id,
        user_email=user.email,
        user_full_name=user.full_name,
        participant_status=participant.status,
        acknowledgement=registration_acknowledgement(db, registration),
    )


def registration_acknowledgement(db: Session, registration: AcademyRegistration) -> RegistrationAcknowledgement | None:
    """The registration's current acknowledgement (§9.9.4), or None."""
    latest = registrations.latest_acknowledgement(db, registration.id)
    return RegistrationAcknowledgement.model_validate(latest) if latest else None

