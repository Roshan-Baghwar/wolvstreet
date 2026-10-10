"""WOLVS Academy event registrations.

Implements docs/WOLVS_Academy_Product_Specification.md §9 (BR-13, BR-19–BR-27):

    (register) ──capacity available──▶ CONFIRMED ◀──promote (admin)──┐
        └──────full + waitlist────────▶ WAITLISTED ──────────────────┘
    CONFIRMED / WAITLISTED ──cancel──▶ CANCELLED ──re-register (same row)──▶ CONFIRMED / WAITLISTED

Registration is event-level: one row per (event, participant), never deleted.
Registering again while CONFIRMED or WAITLISTED returns the existing row
unchanged (§9.6). Cancelling frees a place but promotes nobody: waitlist
promotion is an explicit admin action in V1 (BR-24).

Registration requires the OQ-4 participation policy (§9.9): a published
policy version, an event covered by it (``participation_policy``) and ONLINE,
and the participant's own acknowledgement of exactly the published version.
A created or re-activated registration stages one append-only
``AcademyRegistrationAcknowledgement`` in the same transaction; a duplicate
adds none. ``is_registration_open`` applies the same event-level rule, so
the public flag and ``register`` cannot drift. Administrators cannot
acknowledge for a participant, so ``register`` refuses source ADMIN.

Capacity is a shared resource, so every operation that decides or changes a
registration's status first locks the event row (``SELECT … FOR UPDATE``,
§9.5) and only then reads the registrations. Concurrent decisions for the same
event are serialised by that lock; the confirmed count is never read from
unlocked state.

Every function stages its changes on the caller's ``Session``; the caller
commits (or rolls back), which also releases the event lock. Actor and time
are derived here, never supplied as field values (§14).
"""
import uuid
from datetime import datetime

from sqlalchemy import func
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.models import (
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyParticipant,
    AcademyParticipationPolicy,
    AcademyRegistration,
    AcademyRegistrationAcknowledgement,
    AcademyRegistrationActor,
    AcademyRegistrationSource,
    AcademyRegistrationStatus,
    AcademySessionStatus,
)
from app.services.academy_events import AcademyServiceError, EventNotFound, InvalidCancellationRequest, get_event
from app.services.academy_participants import (
    find_participant,
    get_active_user,
    get_or_create_participant,
    require_active_participant,
)

CANCELLATION_REASON_MAX_LENGTH = 500
ACTIVE_STATUSES = (AcademyRegistrationStatus.CONFIRMED, AcademyRegistrationStatus.WAITLISTED)


class RegistrationNotFound(AcademyServiceError):
    pass


class InvalidRegistrationTransition(AcademyServiceError):
    pass


class EventNotRegistrable(AcademyServiceError):
    """The event is DRAFT, CANCELLED or COMPLETED (BR-13, BR-20), or not
    covered by the participation policy, or not ONLINE (§9.9.2)."""


class RegistrationUnavailable(AcademyServiceError):
    """No participation-policy version is published (§9.9.3), so no
    registration can be accepted."""


class PolicyVersionMismatch(AcademyServiceError):
    """The acknowledged version is not exactly the published one (§9.9.4)."""


class ParticipantAcknowledgementRequired(AcademyServiceError):
    """Only the participant can acknowledge the participation policy, so an
    administrator cannot register someone on their behalf (§9.9.6)."""


class RegistrationNotOpen(AcademyServiceError):
    pass


class RegistrationClosed(AcademyServiceError):
    pass


class EventFull(AcademyServiceError):
    """No confirmed place is available and the event has no waitlist
    (reason code ``academy_event_full``, §9.5)."""

    code = "academy_event_full"


# --- Locking and lookups --------------------------------------------------------------------------

def _lock_event(db: Session, event_id: uuid.UUID) -> AcademyEvent:
    """Load the event with its row locked until the caller's transaction ends,
    refreshing any stale copy already in the session."""
    statement = (
        select(AcademyEvent)
        .where(AcademyEvent.id == event_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    event = db.exec(statement).first()
    if event is None:
        raise EventNotFound(f"Academy event {event_id} does not exist.")
    return event


def _find_registration(db: Session, event_id: uuid.UUID, participant_id: uuid.UUID) -> AcademyRegistration | None:
    return db.exec(
        select(AcademyRegistration)
        .where(AcademyRegistration.event_id == event_id, AcademyRegistration.participant_id == participant_id)
        .execution_options(populate_existing=True)
    ).first()


def get_registration(db: Session, registration_id: uuid.UUID) -> AcademyRegistration:
    registration = db.get(AcademyRegistration, registration_id)
    if registration is None:
        raise RegistrationNotFound(f"Academy registration {registration_id} does not exist.")
    return registration


def _lock_registration(db: Session, registration_id: uuid.UUID) -> tuple[AcademyEvent, AcademyRegistration]:
    """Lock the registration's event, then re-read the registration under that lock."""
    event = _lock_event(db, get_registration(db, registration_id).event_id)
    registration = db.exec(
        select(AcademyRegistration)
        .where(AcademyRegistration.id == registration_id)
        .execution_options(populate_existing=True)
    ).one()
    return event, registration


def confirmed_count(db: Session, event_id: uuid.UUID) -> int:
    return db.exec(
        select(func.count()).select_from(AcademyRegistration).where(
            AcademyRegistration.event_id == event_id,
            AcademyRegistration.status == AcademyRegistrationStatus.CONFIRMED,
        )
    ).one()


def list_event_registrations(
    db: Session, event_id: uuid.UUID, *, status: AcademyRegistrationStatus | None = None
) -> list[AcademyRegistration]:
    """The event's registrations in registration order, optionally one status.
    Waitlisted rows are in FIFO promotion order (§9.5.3) when filtered."""
    event = get_event(db, event_id)
    statement = select(AcademyRegistration).where(AcademyRegistration.event_id == event.id)
    if status is not None:
        statement = statement.where(AcademyRegistration.status == status)
    order = (AcademyRegistration.waitlisted_at if status == AcademyRegistrationStatus.WAITLISTED
             else AcademyRegistration.registered_at)
    return list(db.exec(statement.order_by(order, AcademyRegistration.id)))


def list_participant_registrations(db: Session, participant_id: uuid.UUID) -> list[AcademyRegistration]:
    return list(db.exec(
        select(AcademyRegistration)
        .where(AcademyRegistration.participant_id == participant_id)
        .order_by(AcademyRegistration.registered_at, AcademyRegistration.id)
    ))


# --- Read-only registration state -----------------------------------------------------------------

CAPACITY_UNLIMITED = "unlimited"
CAPACITY_AVAILABLE = "available"
CAPACITY_WAITLIST = "waitlist"
CAPACITY_FULL = "full"


def capacity_state(db: Session, event: AcademyEvent) -> str:
    """What a new registration would get by capacity alone, without counts
    (§17): ``unlimited``, ``available``, ``waitlist`` or ``full``. Read
    without a lock; ``register`` makes the binding decision."""
    if event.capacity is None:
        return CAPACITY_UNLIMITED
    if confirmed_count(db, event.id) < event.capacity:
        return CAPACITY_AVAILABLE
    return CAPACITY_WAITLIST if event.waitlist_enabled else CAPACITY_FULL


def is_registration_open(db: Session, event: AcademyEvent) -> bool:
    """Whether a registration for the event could be accepted now, by the same
    event-level rule ``register`` applies: a policy version is published, the
    event is PUBLISHED, covered and ONLINE, and inside its registration window
    (BR-13, BR-20, §9.9.2). Whether a request acknowledges the right version
    is decided per request, so it is not part of this flag."""
    try:
        _require_open_registration(db, event, utc_now_naive())
    except (RegistrationUnavailable, EventNotRegistrable, RegistrationNotOpen, RegistrationClosed):
        return False
    return True


def published_policy_version() -> str:
    """The published participation-policy version, exactly as configured;
    empty while none is published (§9.9.3)."""
    return get_settings().ACADEMY_PARTICIPATION_POLICY_VERSION


def require_published_policy_version() -> str:
    version = published_policy_version()
    if not version:
        raise RegistrationUnavailable("Academy registration is not available yet.")
    return version


def latest_acknowledgement(db: Session, registration_id: uuid.UUID) -> AcademyRegistrationAcknowledgement | None:
    """The registration's current acknowledgement: its latest evidence row."""
    return db.exec(
        select(AcademyRegistrationAcknowledgement)
        .where(AcademyRegistrationAcknowledgement.registration_id == registration_id)
        .order_by(AcademyRegistrationAcknowledgement.acknowledged_at.desc(),
                  AcademyRegistrationAcknowledgement.id.desc())
    ).first()


# --- Rules ----------------------------------------------------------------------------------------

def _first_session_start(db: Session, event: AcademyEvent) -> datetime | None:
    return db.exec(select(func.min(AcademyEventSession.starts_at)).where(
        AcademyEventSession.event_id == event.id,
        AcademyEventSession.status != AcademySessionStatus.CANCELLED,
    )).one()


def _require_registrable_event(event: AcademyEvent) -> None:
    """PUBLISHED (BR-13), covered by the participation policy and ONLINE
    (§9.9.2: the V1 shared policy covers online-only events)."""
    if event.status != AcademyEventStatus.PUBLISHED:
        raise EventNotRegistrable(f"Registration is not possible for an event that is {event.status.value}.")
    if (event.participation_policy != AcademyParticipationPolicy.ACADEMY_PARTICIPATION
            or event.delivery_mode != AcademyDeliveryMode.ONLINE):
        raise EventNotRegistrable("This event is not open for registration.")


def _require_registration_window(db: Session, event: AcademyEvent, now: datetime) -> None:
    """Inside the window (BR-20). An unset opening is the publication instant;
    an unset closing is the start of the event's first non-cancelled session,
    and without one registration is closed."""
    opens_at = event.registration_opens_at or event.published_at
    closes_at = event.registration_closes_at or _first_session_start(db, event)
    if opens_at is not None and now < opens_at:
        raise RegistrationNotOpen("Registration for this event has not opened yet.")
    if closes_at is None or now >= closes_at:
        raise RegistrationClosed("Registration for this event has closed.")


def _require_open_registration(db: Session, event: AcademyEvent, now: datetime) -> None:
    """The event-level registration rule shared by ``register`` and
    ``is_registration_open``: a published policy version, a registrable event
    and an open window."""
    require_published_policy_version()
    _require_registrable_event(event)
    _require_registration_window(db, event, now)


def _allocate(db: Session, event: AcademyEvent) -> AcademyRegistrationStatus:
    """CONFIRMED while a place remains, else WAITLISTED if the event has a
    waitlist, else EventFull (BR-21, BR-23). Call with the event row locked."""
    if event.capacity is None or confirmed_count(db, event.id) < event.capacity:
        return AcademyRegistrationStatus.CONFIRMED
    if event.waitlist_enabled:
        return AcademyRegistrationStatus.WAITLISTED
    raise EventFull("This event is full.")


def _set_status(registration: AcademyRegistration, status: AcademyRegistrationStatus, now: datetime) -> None:
    registration.status = status
    if status == AcademyRegistrationStatus.CONFIRMED:
        registration.confirmed_at = now
    else:
        registration.waitlisted_at = now


def _cancellation_reason(reason: str | None, *, required: bool) -> str | None:
    cleaned = (reason or "").strip()
    if required and not cleaned:
        raise InvalidCancellationRequest("A cancellation reason is required.")
    if len(cleaned) > CANCELLATION_REASON_MAX_LENGTH:
        raise InvalidCancellationRequest(
            f"A cancellation reason must be at most {CANCELLATION_REASON_MAX_LENGTH} characters."
        )
    return cleaned or None


# --- Registration ---------------------------------------------------------------------------------

def register(
    db: Session,
    event_id: uuid.UUID,
    *,
    user_id: uuid.UUID,
    participation_policy_version: str | None = None,
    source: AcademyRegistrationSource = AcademyRegistrationSource.SELF_SERVICE,
) -> AcademyRegistration:
    """Register ``user_id`` for the event, acknowledging
    ``participation_policy_version`` (§9.4–§9.6, §9.9.4–§9.9.6).

    The whole request is validated first, in this order: source ADMIN is
    refused (only the participant can acknowledge); a policy version must be
    published; the event must exist and be registrable (PUBLISHED, covered,
    ONLINE); the acknowledged version must equal the published one exactly;
    the window must be open. A duplicate is validated like any request.

    Then: returns the existing row unchanged, with no new acknowledgement,
    when already CONFIRMED or WAITLISTED; re-activates a CANCELLED row by
    current capacity; otherwise creates one. A created or re-activated row
    stages one acknowledgement of the published version in the same
    transaction; earlier acknowledgements are kept. The participant record is
    created only once a registration is certain to be staged, so a refused
    request leaves nothing behind (BR-4)."""
    if source != AcademyRegistrationSource.SELF_SERVICE:
        raise ParticipantAcknowledgementRequired(
            "Only the participant can acknowledge the participation policy, so an administrator cannot "
            "register them."
        )
    published = require_published_policy_version()
    event = _lock_event(db, event_id)
    now = utc_now_naive()
    _require_registrable_event(event)
    if participation_policy_version != published:
        raise PolicyVersionMismatch("The participation policy has changed. Please review it again.")
    _require_registration_window(db, event, now)
    get_active_user(db, user_id)

    participant = find_participant(db, user_id)
    registration = _find_registration(db, event.id, participant.id) if participant else None
    if registration is not None and registration.status in ACTIVE_STATUSES:
        return registration
    if participant is not None:
        require_active_participant(participant)

    status = _allocate(db, event)
    if registration is None:
        participant = participant or get_or_create_participant(db, user_id)
        registration = AcademyRegistration(
            event_id=event.id, participant_id=participant.id, status=status, source=source, registered_at=now,
        )
    _set_status(registration, status, now)
    db.add(registration)
    db.add(AcademyRegistrationAcknowledgement(
        registration=registration, registration_id=registration.id, policy=event.participation_policy,
        policy_version=published, acknowledged_at=now,
    ))
    return registration


# --- Cancellation ---------------------------------------------------------------------------------

def _cancel(
    db: Session,
    registration_id: uuid.UUID,
    *,
    by: AcademyRegistrationActor,
    by_id: uuid.UUID | None,
    reason: str | None,
    owner_id: uuid.UUID | None = None,
) -> AcademyRegistration:
    cleaned = _cancellation_reason(reason, required=by == AcademyRegistrationActor.ADMIN)
    event, registration = _lock_registration(db, registration_id)
    if owner_id is not None:
        participant = db.get(AcademyParticipant, registration.participant_id)
        if participant.user_id != owner_id:
            # Other participants' registrations are not disclosed (BR-6).
            raise RegistrationNotFound(f"Academy registration {registration_id} does not exist.")
    if registration.status not in ACTIVE_STATUSES:
        raise InvalidRegistrationTransition(f"Cannot cancel a registration that is {registration.status.value}.")
    if event.status in (AcademyEventStatus.CANCELLED, AcademyEventStatus.COMPLETED):
        raise InvalidRegistrationTransition(
            f"Cannot cancel a registration for an event that is {event.status.value}."
        )

    registration.status = AcademyRegistrationStatus.CANCELLED
    registration.cancelled_at = utc_now_naive()
    registration.cancelled_by = by
    registration.cancelled_by_id = by_id
    registration.cancellation_reason = cleaned
    db.add(registration)
    return registration


def cancel_own_registration(
    db: Session, registration_id: uuid.UUID, *, user_id: uuid.UUID, reason: str | None = None
) -> AcademyRegistration:
    """A participant cancels their own CONFIRMED or WAITLISTED registration
    while the event is neither CANCELLED nor COMPLETED (§9.7). The reason is
    optional. The freed place is not re-allocated (BR-24)."""
    get_active_user(db, user_id)
    return _cancel(db, registration_id, by=AcademyRegistrationActor.PARTICIPANT, by_id=None, reason=reason,
                   owner_id=user_id)


def admin_cancel_registration(
    db: Session, registration_id: uuid.UUID, *, actor_id: uuid.UUID, reason: str | None
) -> AcademyRegistration:
    """An administrator removes a registration; a reason is required (§9.7)."""
    return _cancel(db, registration_id, by=AcademyRegistrationActor.ADMIN, by_id=actor_id, reason=reason)


# --- Waitlist -------------------------------------------------------------------------------------

def promote_waitlisted_registration(db: Session, registration_id: uuid.UUID) -> AcademyRegistration:
    """WAITLISTED → CONFIRMED, an explicit admin action (BR-24), only while the
    event is PUBLISHED and a confirmed place is free (BR-21). Which waitlisted
    registration to promote is the administrator's choice; FIFO by
    ``waitlisted_at`` is the recommended order (§9.5.3). A suspended
    participant or disabled account is not promoted."""
    event, registration = _lock_registration(db, registration_id)
    if registration.status != AcademyRegistrationStatus.WAITLISTED:
        raise InvalidRegistrationTransition(f"Cannot promote a registration that is {registration.status.value}.")
    if event.status != AcademyEventStatus.PUBLISHED:
        raise EventNotRegistrable(f"Cannot promote a registration for an event that is {event.status.value}.")
    participant = db.get(AcademyParticipant, registration.participant_id)
    require_active_participant(participant)
    get_active_user(db, participant.user_id)
    if event.capacity is not None and confirmed_count(db, event.id) >= event.capacity:
        raise EventFull("This event has no free place to promote into.")

    _set_status(registration, AcademyRegistrationStatus.CONFIRMED, utc_now_naive())
    db.add(registration)
    return registration
