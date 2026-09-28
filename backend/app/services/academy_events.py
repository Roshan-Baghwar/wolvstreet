"""WOLVS Academy event and session lifecycle.

Implements the transitions of docs/WOLVS_Academy_Product_Specification.md
§7.3 and §8.3, the event ↔ session consistency rules of §8.5 (BR-11, BR-14,
BR-15) and the event-level settings the service checks before persistence.

    Event:   DRAFT ──publish──▶ PUBLISHED ──complete──▶ COMPLETED
                                    └──────cancel─────▶ CANCELLED
    Session: SCHEDULED ──complete──▶ COMPLETED
                 └───────cancel────▶ CANCELLED

A DRAFT event is deleted, not cancelled (§7.3). Unpublish, deletion, editing,
registration, capacity allocation and attendance are out of scope here.

Every function stages its changes on the caller's ``Session``; the caller
commits (or rolls back). Actor and time are derived here, never supplied as
field values (§14).
"""
import uuid
from datetime import datetime

from sqlmodel import Session, select

from app.core.time import utc_now_naive
from app.models import AcademyEvent, AcademyEventSession, AcademyEventStatus, AcademySessionStatus

CANCELLATION_REASON_MAX_LENGTH = 500


class AcademyServiceError(Exception):
    """Base class for Academy domain-service errors."""


class EventNotFound(AcademyServiceError):
    pass


class SessionNotFound(AcademyServiceError):
    pass


class InvalidEventTransition(AcademyServiceError):
    pass


class InvalidSessionTransition(AcademyServiceError):
    pass


class InvalidEventSettings(AcademyServiceError):
    """Capacity or registration window outside what §7.2 allows."""


class EventPublicationError(AcademyServiceError):
    pass


class InvalidCancellationRequest(AcademyServiceError):
    pass


# --- Validation -----------------------------------------------------------------------------------

def validate_event_settings(
    *,
    capacity: int | None,
    registration_opens_at: datetime | None,
    registration_closes_at: datetime | None,
) -> None:
    """Capacity is NULL (unlimited) or positive; a registration window, when
    both ends are given, closes after it opens. Raises InvalidEventSettings.

    For callers creating or editing an event, so they get a domain error
    before the database check constraints would reject the row."""
    if capacity is not None and (isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0):
        raise InvalidEventSettings("Capacity must be a positive integer, or omitted for unlimited.")
    if (
        registration_opens_at is not None
        and registration_closes_at is not None
        and registration_closes_at <= registration_opens_at
    ):
        raise InvalidEventSettings("Registration must close after it opens.")


def _cancellation_reason(reason: str | None) -> str:
    cleaned = (reason or "").strip()
    if not cleaned:
        raise InvalidCancellationRequest("A cancellation reason is required.")
    if len(cleaned) > CANCELLATION_REASON_MAX_LENGTH:
        raise InvalidCancellationRequest(
            f"A cancellation reason must be at most {CANCELLATION_REASON_MAX_LENGTH} characters."
        )
    return cleaned


# --- Lookups --------------------------------------------------------------------------------------

def get_event(db: Session, event_id: uuid.UUID) -> AcademyEvent:
    event = db.get(AcademyEvent, event_id)
    if event is None:
        raise EventNotFound(f"Academy event {event_id} does not exist.")
    return event


def get_event_session(db: Session, session_id: uuid.UUID) -> AcademyEventSession:
    event_session = db.get(AcademyEventSession, session_id)
    if event_session is None:
        raise SessionNotFound(f"Academy session {session_id} does not exist.")
    return event_session


def _scheduled_sessions(db: Session, event: AcademyEvent) -> list[AcademyEventSession]:
    return list(db.exec(select(AcademyEventSession).where(
        AcademyEventSession.event_id == event.id,
        AcademyEventSession.status == AcademySessionStatus.SCHEDULED,
    )))


def _require_event_status(event: AcademyEvent, allowed: AcademyEventStatus, action: str) -> None:
    # Terminal timestamps are never overwritten, even on an inconsistent row.
    if event.status != allowed or event.cancelled_at is not None or event.completed_at is not None:
        raise InvalidEventTransition(f"Cannot {action} an event that is {event.status.value}.")


def _require_scheduled_session(event_session: AcademyEventSession, action: str) -> None:
    if event_session.status != AcademySessionStatus.SCHEDULED:
        raise InvalidSessionTransition(f"Cannot {action} a session that is {event_session.status.value}.")


# --- Event lifecycle ------------------------------------------------------------------------------

def publish_event(db: Session, event_id: uuid.UUID, *, actor_id: uuid.UUID) -> AcademyEvent:
    """DRAFT → PUBLISHED. Requires at least one SCHEDULED session (BR-11).

    Capacity and registration window are not re-checked: a persisted event
    already satisfies them (database check constraints)."""
    event = get_event(db, event_id)
    _require_event_status(event, AcademyEventStatus.DRAFT, "publish")
    if not _scheduled_sessions(db, event):
        raise EventPublicationError("An event cannot be published without at least one scheduled session.")

    event.status = AcademyEventStatus.PUBLISHED
    event.published_at = utc_now_naive()
    event.updated_by_id = actor_id
    db.add(event)
    return event


def cancel_event(db: Session, event_id: uuid.UUID, *, actor_id: uuid.UUID, reason: str | None) -> AcademyEvent:
    """PUBLISHED → CANCELLED, cancelling its SCHEDULED sessions in the same
    transaction; COMPLETED sessions keep their status (BR-14)."""
    event = get_event(db, event_id)
    _require_event_status(event, AcademyEventStatus.PUBLISHED, "cancel")
    cleaned = _cancellation_reason(reason)

    for event_session in _scheduled_sessions(db, event):
        event_session.status = AcademySessionStatus.CANCELLED
        event_session.cancellation_reason = cleaned
        event_session.updated_by_id = actor_id
        db.add(event_session)
    event.status = AcademyEventStatus.CANCELLED
    event.cancelled_at = utc_now_naive()
    event.cancellation_reason = cleaned
    event.updated_by_id = actor_id
    db.add(event)
    return event


def complete_event(db: Session, event_id: uuid.UUID, *, actor_id: uuid.UUID) -> AcademyEvent:
    """PUBLISHED → COMPLETED, only once none of its sessions is SCHEDULED (BR-15)."""
    event = get_event(db, event_id)
    _require_event_status(event, AcademyEventStatus.PUBLISHED, "complete")
    if _scheduled_sessions(db, event):
        raise InvalidEventTransition("An event cannot be completed while a session is still scheduled.")

    event.status = AcademyEventStatus.COMPLETED
    event.completed_at = utc_now_naive()
    event.updated_by_id = actor_id
    db.add(event)
    return event


# --- Session lifecycle ----------------------------------------------------------------------------

def complete_session(db: Session, session_id: uuid.UUID, *, actor_id: uuid.UUID) -> AcademyEventSession:
    """SCHEDULED → COMPLETED. Sessions are completed by staff, not by time (§8.3)."""
    event_session = get_event_session(db, session_id)
    _require_scheduled_session(event_session, "complete")

    event_session.status = AcademySessionStatus.COMPLETED
    event_session.updated_by_id = actor_id
    db.add(event_session)
    return event_session


def cancel_session(
    db: Session, session_id: uuid.UUID, *, actor_id: uuid.UUID, reason: str | None
) -> AcademyEventSession:
    """SCHEDULED → CANCELLED. Never cascades to the event (§8.5)."""
    event_session = get_event_session(db, session_id)
    _require_scheduled_session(event_session, "cancel")
    cleaned = _cancellation_reason(reason)

    event_session.status = AcademySessionStatus.CANCELLED
    event_session.cancellation_reason = cleaned
    event_session.updated_by_id = actor_id
    db.add(event_session)
    return event_session
