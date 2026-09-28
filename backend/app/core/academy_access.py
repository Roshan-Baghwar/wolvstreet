"""WOLVS Academy access: which Academy records may this caller see?

The domain-access step of the request pipeline (docs/authorization-boundaries.md,
Academy spec §19), layered after ``get_current_user`` / ``get_current_admin``
in app/core/deps.py. It answers Academy questions only, over the V2
``AcademyParticipant`` record:

    public event / session / resource   visible to anyone (BR-8, BR-10)
    caller's participant, registrations  ownership by participant.user_id (BR-6)
    REGISTRANTS resources, join details  CONFIRMED registrants (BR-9, OQ-12)

Records the caller may not see raise the services' *NotFound errors, so the API
answers 404 without disclosing that they exist (BR-6). Administrators do not go
through this module; admin routes read everything. Platform roles, Lab and
Floor are never consulted, and nothing here creates or changes any row.
"""
import uuid

from sqlmodel import Session, select

from app.models import (
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyParticipant,
    AcademyRegistration,
    AcademyRegistrationStatus,
    AcademyResource,
    AcademyResourceStatus,
    AcademyResourceVisibility,
    AcademySessionStatus,
    UserAccount,
)
from app.services import academy_attendance, academy_events, academy_participants, academy_resources
from app.services.academy_events import EventNotFound, SessionNotFound
from app.services.academy_registrations import RegistrationNotFound

# §7.3: DRAFT is hidden; CANCELLED stays visible with its reason; COMPLETED is a past event.
PUBLIC_EVENT_STATUSES = (AcademyEventStatus.PUBLISHED, AcademyEventStatus.CANCELLED, AcademyEventStatus.COMPLETED)


# --- Public visibility ----------------------------------------------------------------------------

def is_public_event(event: AcademyEvent) -> bool:
    return event.status in PUBLIC_EVENT_STATUSES


def get_public_event(db: Session, event_id: uuid.UUID) -> AcademyEvent:
    event = db.get(AcademyEvent, event_id)
    if event is None or not is_public_event(event):
        raise EventNotFound("Academy event does not exist.")
    return event


def get_public_event_by_slug(db: Session, slug: str) -> AcademyEvent:
    event = academy_events.get_event_by_slug(db, slug)
    if not is_public_event(event):
        raise EventNotFound("Academy event does not exist.")
    return event


def get_public_session(db: Session, event: AcademyEvent, session_id: uuid.UUID) -> AcademyEventSession:
    """A session of this (already public) event; another event's session is not found."""
    event_session = db.get(AcademyEventSession, session_id)
    if event_session is None or event_session.event_id != event.id:
        raise SessionNotFound("Academy session does not exist.")
    return event_session


def visible_resources(db: Session, event: AcademyEvent, *, registrant_access: bool = False) -> list[AcademyResource]:
    """PUBLISHED resources of a public event: PUBLIC ones for everyone, plus
    REGISTRANTS ones when ``registrant_access`` (§11.4). DRAFT and ARCHIVED
    resources are admin-only."""
    if not is_public_event(event):
        return []
    allowed = {AcademyResourceVisibility.PUBLIC}
    if registrant_access:
        allowed.add(AcademyResourceVisibility.REGISTRANTS)
    return [
        resource for resource in academy_resources.list_event_resources(db, event.id)
        if resource.status == AcademyResourceStatus.PUBLISHED and resource.visibility in allowed
    ]


# --- The caller's own Academy records -------------------------------------------------------------

def find_caller_participant(db: Session, user: UserAccount) -> AcademyParticipant | None:
    """The caller's participant record, or None before their first registration."""
    return academy_participants.find_participant(db, user.id)


def caller_registration_for_event(db: Session, user: UserAccount, event_id: uuid.UUID) -> AcademyRegistration | None:
    participant = find_caller_participant(db, user)
    if participant is None:
        return None
    return db.exec(select(AcademyRegistration).where(
        AcademyRegistration.event_id == event_id, AcademyRegistration.participant_id == participant.id,
    )).first()


def get_owned_registration(db: Session, user: UserAccount, registration_id: uuid.UUID) -> AcademyRegistration:
    """The caller's registration; anyone else's is reported as not found (BR-6)."""
    registration = db.get(AcademyRegistration, registration_id)
    participant = find_caller_participant(db, user)
    if registration is None or participant is None or registration.participant_id != participant.id:
        raise RegistrationNotFound("Academy registration does not exist.")
    return registration


def can_access_registrant_resources(db: Session, user: UserAccount, event: AcademyEvent) -> bool:
    """CONFIRMED registrants of the event (BR-9). A registrant who attended
    (ATTENDED or PARTIAL) keeps access after cancelling — the recommended
    default of OQ-12. WAITLISTED and other CANCELLED registrants do not."""
    registration = caller_registration_for_event(db, user, event.id)
    if registration is None or not is_public_event(event):
        return False
    if registration.status == AcademyRegistrationStatus.CONFIRMED:
        return True
    return academy_attendance.has_attended(db, registration.id)


def get_join_details_session(db: Session, user: UserAccount, session_id: uuid.UUID) -> AcademyEventSession:
    """A session whose join details the caller may see: they hold a CONFIRMED
    registration for its event and the session is not CANCELLED (BR-9).
    Otherwise it is reported as not found."""
    event_session = db.get(AcademyEventSession, session_id)
    if event_session is None or event_session.status == AcademySessionStatus.CANCELLED:
        raise SessionNotFound("Academy session does not exist.")
    registration = caller_registration_for_event(db, user, event_session.event_id)
    if registration is None or registration.status != AcademyRegistrationStatus.CONFIRMED:
        raise SessionNotFound("Academy session does not exist.")
    return event_session
