"""WOLVS Academy event and session lifecycle.

Implements the transitions of docs/WOLVS_Academy_Product_Specification.md
§7.3 and §8.3, the event ↔ session consistency rules of §8.5 (BR-11, BR-14,
BR-15) and the event-level settings the service checks before persistence.

    Event:   DRAFT ──publish──▶ PUBLISHED ──complete──▶ COMPLETED
                                    └──────cancel─────▶ CANCELLED
    Session: SCHEDULED ──complete──▶ COMPLETED
                 └───────cancel────▶ CANCELLED

A DRAFT event is deleted, not cancelled (§7.3). Creation and editing follow
§7.4 (events) and §8.2–§8.4 (sessions, including BR-17: no reschedule once
attendance exists). Unpublish, deletion, registration, capacity allocation and
attendance are out of scope here.

Every function stages its changes on the caller's ``Session``; the caller
commits (or rolls back). Actor and time are derived here, never supplied as
field values (§14).
"""
import uuid
from datetime import datetime

from sqlalchemy import func
from sqlmodel import Session, select

from app.core.time import utc_now_naive
from app.models import (
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipationPolicy,
    AcademyRegistration,
    AcademyRegistrationStatus,
    AcademySessionAttendance,
    AcademySessionStatus,
)

CANCELLATION_REASON_MAX_LENGTH = 500
EDITABLE_EVENT_STATUSES = (AcademyEventStatus.DRAFT, AcademyEventStatus.PUBLISHED)

EVENT_FIELDS = frozenset({
    "slug", "title", "summary", "description", "event_type", "delivery_mode", "timezone",
    "capacity", "waitlist_enabled", "registration_opens_at", "registration_closes_at", "participation_policy",
})
# §7.4: a PUBLISHED event keeps its slug and display timezone; its type and
# delivery mode change only while no registration exists.
PUBLISHED_IMMUTABLE_EVENT_FIELDS = frozenset({"slug", "timezone"})
REGISTRATION_LOCKED_EVENT_FIELDS = frozenset({"event_type", "delivery_mode"})

SESSION_FIELDS = frozenset({
    "title", "description", "sequence", "starts_at", "ends_at", "timezone", "delivery_mode",
    "venue_name", "venue_address", "join_url", "join_instructions",
})
SESSION_TIME_FIELDS = frozenset({"starts_at", "ends_at"})
VENUE_DELIVERY_MODES = (AcademyDeliveryMode.PHYSICAL, AcademyDeliveryMode.HYBRID)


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


class EventNotEditable(AcademyServiceError):
    """The event, or this field of it, is read-only in its current state (§7.4)."""


class DuplicateEventSlug(AcademyServiceError):
    pass


class InvalidSessionSettings(AcademyServiceError):
    """Times, delivery mode or venue outside what §8.2 allows."""


class SessionNotEditable(AcademyServiceError):
    """A cancelled session, or a reschedule §8.3/§8.4 forbids (BR-17)."""


# --- Validation -----------------------------------------------------------------------------------

def validate_event_settings(
    *,
    capacity: int | None,
    registration_opens_at: datetime | None,
    registration_closes_at: datetime | None,
    delivery_mode: AcademyDeliveryMode | None = None,
    participation_policy: AcademyParticipationPolicy | None = None,
) -> None:
    """Capacity is NULL (unlimited) or positive; a registration window, when
    both ends are given, closes after it opens; participation-policy coverage
    only on an ONLINE event, because the V1 shared policy covers online-only
    events (OQ-4, §9.9.2). Physical and hybrid events stay valid, uncovered.
    Raises InvalidEventSettings.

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
    if participation_policy is not None and delivery_mode != AcademyDeliveryMode.ONLINE:
        raise InvalidEventSettings("Participation-policy coverage is available for online events only.")


def _cancellation_reason(reason: str | None) -> str:
    cleaned = (reason or "").strip()
    if not cleaned:
        raise InvalidCancellationRequest("A cancellation reason is required.")
    if len(cleaned) > CANCELLATION_REASON_MAX_LENGTH:
        raise InvalidCancellationRequest(
            f"A cancellation reason must be at most {CANCELLATION_REASON_MAX_LENGTH} characters."
        )
    return cleaned


def _validate_session(
    event: AcademyEvent,
    *,
    starts_at: datetime,
    ends_at: datetime,
    delivery_mode: AcademyDeliveryMode,
    venue_name: str | None,
    venue_address: str | None,
) -> None:
    """``ends_at > starts_at`` (BR-16); the session's delivery mode fits the
    event's (only a HYBRID event mixes modes); PHYSICAL and HYBRID sessions
    name a venue (§8.2)."""
    if ends_at <= starts_at:
        raise InvalidSessionSettings("A session must end after it starts.")
    _require_compatible_delivery(event.delivery_mode, delivery_mode)
    if delivery_mode in VENUE_DELIVERY_MODES and not ((venue_name or "").strip() and (venue_address or "").strip()):
        raise InvalidSessionSettings("A physical or hybrid session needs a venue name and address.")


def _require_compatible_delivery(event_mode: AcademyDeliveryMode, session_mode: AcademyDeliveryMode) -> None:
    if event_mode != AcademyDeliveryMode.HYBRID and session_mode != event_mode:
        raise InvalidSessionSettings(
            f"A {session_mode.value} session does not fit a {event_mode.value} event."
        )


def _require_unique_slug(db: Session, slug: str) -> None:
    if db.exec(select(AcademyEvent.id).where(AcademyEvent.slug == slug)).first() is not None:
        raise DuplicateEventSlug("Another Academy event already uses this slug.")


def _changed(row, changes: dict, allowed: frozenset) -> dict:
    unknown = set(changes) - allowed
    if unknown:
        raise TypeError(f"Unknown fields: {', '.join(sorted(unknown))}")
    return {field: value for field, value in changes.items() if getattr(row, field) != value}


# --- Lookups --------------------------------------------------------------------------------------

def get_event(db: Session, event_id: uuid.UUID) -> AcademyEvent:
    event = db.get(AcademyEvent, event_id)
    if event is None:
        raise EventNotFound(f"Academy event {event_id} does not exist.")
    return event


def get_event_by_slug(db: Session, slug: str) -> AcademyEvent:
    event = db.exec(select(AcademyEvent).where(AcademyEvent.slug == slug)).first()
    if event is None:
        raise EventNotFound("Academy event does not exist.")
    return event


def list_events(db: Session, *, statuses: tuple[AcademyEventStatus, ...] | None = None) -> list[AcademyEvent]:
    """Events, newest first, optionally limited to ``statuses``."""
    statement = select(AcademyEvent).order_by(AcademyEvent.created_at.desc(), AcademyEvent.id)
    if statuses is not None:
        statement = statement.where(AcademyEvent.status.in_(statuses))
    return list(db.exec(statement))


def list_event_sessions(db: Session, event_id: uuid.UUID) -> list[AcademyEventSession]:
    """Every session of the event in display order: start time, then the
    explicit ``sequence`` for ties (§8.2)."""
    event = get_event(db, event_id)
    return list(db.exec(
        select(AcademyEventSession)
        .where(AcademyEventSession.event_id == event.id)
        .order_by(AcademyEventSession.starts_at, AcademyEventSession.sequence, AcademyEventSession.created_at)
    ))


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


def _lock_event(db: Session, event_id: uuid.UUID) -> AcademyEvent:
    """The event row locked until the caller's transaction ends (capacity is
    shared with concurrent registrations, §9.5)."""
    event = db.exec(
        select(AcademyEvent)
        .where(AcademyEvent.id == event_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if event is None:
        raise EventNotFound(f"Academy event {event_id} does not exist.")
    return event


def _require_editable_event(event: AcademyEvent) -> None:
    if event.status not in EDITABLE_EVENT_STATUSES:
        raise EventNotEditable(f"An event that is {event.status.value} is read-only.")


def _has_registrations(db: Session, event: AcademyEvent) -> bool:
    return db.exec(select(AcademyRegistration.id).where(AcademyRegistration.event_id == event.id)).first() is not None


def _confirmed_count(db: Session, event: AcademyEvent) -> int:
    return db.exec(
        select(func.count()).select_from(AcademyRegistration).where(
            AcademyRegistration.event_id == event.id,
            AcademyRegistration.status == AcademyRegistrationStatus.CONFIRMED,
        )
    ).one()


def _has_attendance(db: Session, event_session: AcademyEventSession) -> bool:
    return db.exec(
        select(AcademySessionAttendance.id).where(AcademySessionAttendance.session_id == event_session.id)
    ).first() is not None


# --- Event creation and editing -------------------------------------------------------------------

def create_event(
    db: Session,
    *,
    actor_id: uuid.UUID,
    slug: str,
    title: str,
    event_type: AcademyEventType,
    delivery_mode: AcademyDeliveryMode,
    timezone: str,
    summary: str | None = None,
    description: str | None = None,
    capacity: int | None = None,
    waitlist_enabled: bool = False,
    registration_opens_at: datetime | None = None,
    registration_closes_at: datetime | None = None,
    participation_policy: AcademyParticipationPolicy | None = None,
) -> AcademyEvent:
    """Stage a new DRAFT event (§7.3), uncovered unless ``participation_policy``
    is given (§9.9.2). Sessions are added separately."""
    validate_event_settings(
        capacity=capacity, registration_opens_at=registration_opens_at, registration_closes_at=registration_closes_at,
        delivery_mode=delivery_mode, participation_policy=participation_policy,
    )
    _require_unique_slug(db, slug)
    event = AcademyEvent(
        slug=slug, title=title, summary=summary, description=description, event_type=event_type,
        delivery_mode=delivery_mode, timezone=timezone, capacity=capacity, waitlist_enabled=waitlist_enabled,
        registration_opens_at=registration_opens_at, registration_closes_at=registration_closes_at,
        participation_policy=participation_policy,
        status=AcademyEventStatus.DRAFT, created_by_id=actor_id, updated_by_id=actor_id,
    )
    db.add(event)
    return event


def update_event(db: Session, event_id: uuid.UUID, *, actor_id: uuid.UUID, **changes) -> AcademyEvent:
    """Edit an event per §7.4; only the given fields change.

    DRAFT: every field. PUBLISHED: not the slug or timezone; the type and
    delivery mode only while no registration exists; capacity never below the
    confirmed count (BR-25). CANCELLED / COMPLETED: read-only. Status changes
    only through publish / cancel / complete. The event row is locked so a
    capacity change and a concurrent registration are serialised.

    Participation-policy coverage (§9.9.2) may be set or cleared (None) on a
    DRAFT or PUBLISHED event, with or without registrations; clearing it
    leaves existing registrations untouched. The resulting event must be
    ONLINE while covered, so a covered event leaves ONLINE only in an edit
    that also clears its coverage."""
    event = _lock_event(db, event_id)
    _require_editable_event(event)
    changes = _changed(event, changes, EVENT_FIELDS)

    if event.status == AcademyEventStatus.PUBLISHED:
        if PUBLISHED_IMMUTABLE_EVENT_FIELDS & changes.keys():
            raise EventNotEditable("The slug and timezone of a published event cannot change.")
        if REGISTRATION_LOCKED_EVENT_FIELDS & changes.keys() and _has_registrations(db, event):
            raise EventNotEditable("The event type and delivery mode cannot change once the event has registrations.")

    def value(field: str):
        return changes.get(field, getattr(event, field))

    validate_event_settings(
        capacity=value("capacity"),
        registration_opens_at=value("registration_opens_at"),
        registration_closes_at=value("registration_closes_at"),
        delivery_mode=value("delivery_mode"),
        participation_policy=value("participation_policy"),
    )
    if changes.get("capacity") is not None and changes["capacity"] < _confirmed_count(db, event):
        raise InvalidEventSettings("Capacity cannot be reduced below the number of confirmed registrations.")
    if "slug" in changes:
        _require_unique_slug(db, changes["slug"])
    if "delivery_mode" in changes:
        for event_session in list_event_sessions(db, event.id):
            if event_session.status != AcademySessionStatus.CANCELLED:
                _require_compatible_delivery(changes["delivery_mode"], event_session.delivery_mode)

    if changes:
        for field, new_value in changes.items():
            setattr(event, field, new_value)
        event.updated_by_id = actor_id
        db.add(event)
    return event


# --- Session creation and editing -----------------------------------------------------------------

def create_session(
    db: Session,
    event_id: uuid.UUID,
    *,
    actor_id: uuid.UUID,
    starts_at: datetime,
    ends_at: datetime,
    delivery_mode: AcademyDeliveryMode,
    title: str | None = None,
    description: str | None = None,
    sequence: int | None = None,
    timezone: str | None = None,
    venue_name: str | None = None,
    venue_address: str | None = None,
    join_url: str | None = None,
    join_instructions: str | None = None,
) -> AcademyEventSession:
    """Stage a SCHEDULED session on a DRAFT or PUBLISHED event (§8.5 allows
    follow-up sessions on a published event)."""
    event = get_event(db, event_id)
    _require_editable_event(event)
    _validate_session(event, starts_at=starts_at, ends_at=ends_at, delivery_mode=delivery_mode,
                      venue_name=venue_name, venue_address=venue_address)
    event_session = AcademyEventSession(
        event_id=event.id, title=title, description=description, sequence=sequence, starts_at=starts_at,
        ends_at=ends_at, timezone=timezone, delivery_mode=delivery_mode, venue_name=venue_name,
        venue_address=venue_address, join_url=join_url, join_instructions=join_instructions,
        status=AcademySessionStatus.SCHEDULED, created_by_id=actor_id, updated_by_id=actor_id,
    )
    db.add(event_session)
    return event_session


def update_session(db: Session, session_id: uuid.UUID, *, actor_id: uuid.UUID, **changes) -> AcademyEventSession:
    """Edit a session in place; only the given fields change. The event must
    be DRAFT or PUBLISHED and the session not CANCELLED. Changing the times is
    a reschedule: only while SCHEDULED and before any attendance is recorded
    (§8.3, §8.4, BR-17). The session never moves to another event."""
    event_session = get_event_session(db, session_id)
    event = get_event(db, event_session.event_id)
    _require_editable_event(event)
    if event_session.status == AcademySessionStatus.CANCELLED:
        raise SessionNotEditable("A cancelled session cannot be edited.")
    changes = _changed(event_session, changes, SESSION_FIELDS)

    if SESSION_TIME_FIELDS & changes.keys():
        if event_session.status != AcademySessionStatus.SCHEDULED:
            raise SessionNotEditable(f"A session that is {event_session.status.value} cannot be rescheduled.")
        if _has_attendance(db, event_session):
            raise SessionNotEditable("A session with recorded attendance cannot be rescheduled.")

    def value(field: str):
        return changes.get(field, getattr(event_session, field))

    _validate_session(event, starts_at=value("starts_at"), ends_at=value("ends_at"),
                      delivery_mode=value("delivery_mode"), venue_name=value("venue_name"),
                      venue_address=value("venue_address"))
    if changes:
        for field, new_value in changes.items():
            setattr(event_session, field, new_value)
        event_session.updated_by_id = actor_id
        db.add(event_session)
    return event_session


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
