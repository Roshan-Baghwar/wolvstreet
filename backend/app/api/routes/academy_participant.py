"""Participant Academy API ("My Academy"): any authenticated ACTIVE user
(Academy spec §16, §19).

Registering needs no existing participant record — the first registration
creates it (BR-4). Every other endpoint reads only the caller's own records,
resolved through app/core/academy_access.py; anyone else's registration,
attendance or session join details are reported as not found (BR-6). Platform
roles, Lab and Floor play no part.
"""
import uuid

from fastapi import APIRouter, Body, Depends, Response, status
from sqlmodel import Session

from app.api.academy_support import (
    academy_errors,
    academy_transaction,
    public_event,
    public_event_summary,
    registration_acknowledgement,
)
from app.core import academy_access
from app.core.deps import get_current_user, get_session
from app.core.time import utc_now_naive
from app.models import (
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyRegistration,
    AcademyRegistrationStatus,
    AcademySessionAttendance,
    UserAccount,
)
from app.schemas.academy import (
    MyAttendance,
    MyRegistration,
    MyRegistrationDetail,
    MyRegistrations,
    OwnRegistrationCancel,
    RegistrationCreate,
    ResourceView,
    SessionJoinDetails,
)
from app.services import academy_attendance, academy_registrations

router = APIRouter(prefix="/academy/me", tags=["academy"])

_REGISTRATION_FIELDS = tuple(f for f in MyRegistration.model_fields if f not in ("event", "acknowledgement"))


def _registration_values(db: Session, registration: AcademyRegistration) -> dict:
    return {**{f: getattr(registration, f) for f in _REGISTRATION_FIELDS},
            "acknowledgement": registration_acknowledgement(db, registration)}


def _my_registration(db: Session, registration: AcademyRegistration) -> MyRegistration:
    event = db.get(AcademyEvent, registration.event_id)
    return MyRegistration(**_registration_values(db, registration), event=public_event_summary(db, event))


def _my_attendance(db: Session, record: AcademySessionAttendance) -> MyAttendance:
    event = db.get(AcademyEvent, record.event_id)
    event_session = db.get(AcademyEventSession, record.session_id)
    return MyAttendance(
        id=record.id, event_id=record.event_id, session_id=record.session_id, registration_id=record.registration_id,
        status=record.status, recorded_at=record.recorded_at, updated_at=record.updated_at,
        event_slug=event.slug, event_title=event.title,
        session_title=event_session.title, session_starts_at=event_session.starts_at,
    )


def _own_registrations(db: Session, user: UserAccount) -> list[AcademyRegistration]:
    participant = academy_access.find_caller_participant(db, user)
    if participant is None:
        return []
    return academy_registrations.list_participant_registrations(db, participant.id)


@router.post("/registrations", response_model=MyRegistration, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegistrationCreate,
    response: Response,
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> MyRegistration:
    """Register for an event, acknowledging the published participation
    policy (§9.4–§9.6, §9.9.4). 201 when a registration row is created; 200
    when an active one is returned unchanged (no new acknowledgement) or a
    cancelled one is re-activated (a fresh acknowledgement). 503
    ``academy_registration_unavailable`` while no policy version is
    published; 409 ``academy_event_not_registrable`` for an uncovered or
    non-online event; 409 ``academy_policy_version_mismatch`` when the
    acknowledged version is not the published one; 409 ``academy_event_full``
    for a full event without a waitlist."""
    with academy_errors():
        academy_registrations.require_published_policy_version()
        event = academy_access.get_public_event(session, payload.event_id)
    with academy_transaction(session):
        registration = academy_registrations.register(
            session, event.id, user_id=user.id, participation_policy_version=payload.participation_policy_version,
        )
        created = registration in session.new
    if not created:
        response.status_code = status.HTTP_200_OK
    session.refresh(registration)
    return _my_registration(session, registration)


@router.get("/registrations", response_model=MyRegistrations)
def list_my_registrations(
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> MyRegistrations:
    """The caller's registrations, grouped for "My events" (§16).

    ``cancelled``: the registration or its event is cancelled. ``past``: the
    event is completed or its last session has ended. ``upcoming``: the rest."""
    now = utc_now_naive()
    groups: dict[str, list[MyRegistration]] = {"upcoming": [], "past": [], "cancelled": []}
    for registration in _own_registrations(session, user):
        item = _my_registration(session, registration)
        if item.status == AcademyRegistrationStatus.CANCELLED or item.event.status == AcademyEventStatus.CANCELLED:
            groups["cancelled"].append(item)
        elif item.event.status == AcademyEventStatus.COMPLETED or (item.event.ends_at and item.event.ends_at <= now):
            groups["past"].append(item)
        else:
            groups["upcoming"].append(item)
    groups["upcoming"].sort(key=lambda r: (r.event.starts_at is None, r.event.starts_at or now))
    groups["past"].sort(key=lambda r: r.event.starts_at or now, reverse=True)
    return MyRegistrations(**groups)


@router.get("/registrations/{registration_id}", response_model=MyRegistrationDetail)
def read_my_registration(
    registration_id: uuid.UUID,
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> MyRegistrationDetail:
    """The caller's view of one registered event: schedule and own attendance."""
    with academy_errors():
        registration = academy_access.get_owned_registration(session, user, registration_id)
    event = session.get(AcademyEvent, registration.event_id)
    return MyRegistrationDetail(
        **_registration_values(session, registration),
        event=public_event(session, event),
        attendance=[_my_attendance(session, a)
                    for a in academy_attendance.list_registrations_attendance(session, [registration.id])],
    )


@router.post("/registrations/{registration_id}/cancel", response_model=MyRegistration)
def cancel_my_registration(
    registration_id: uuid.UUID,
    payload: OwnRegistrationCancel | None = Body(default=None),
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> MyRegistration:
    """Cancel the caller's own registration (§9.7); the reason is optional.
    Someone else's registration is not found."""
    with academy_transaction(session):
        registration = academy_registrations.cancel_own_registration(
            session, registration_id, user_id=user.id, reason=payload.reason if payload else None,
        )
    session.refresh(registration)
    return _my_registration(session, registration)


@router.get("/attendance", response_model=list[MyAttendance])
def list_my_attendance(
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[MyAttendance]:
    """The caller's attendance history across their registrations (§16)."""
    registration_ids = [r.id for r in _own_registrations(session, user)]
    records = academy_attendance.list_registrations_attendance(session, registration_ids)
    return sorted((_my_attendance(session, a) for a in records), key=lambda a: a.session_starts_at, reverse=True)


@router.get("/events/{event_id}/resources", response_model=list[ResourceView])
def list_my_event_resources(
    event_id: uuid.UUID,
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[ResourceView]:
    """The event's PUBLIC resources, plus its REGISTRANTS resources when the
    caller may see them (§11.4, OQ-12)."""
    with academy_errors():
        event = academy_access.get_public_event(session, event_id)
    registrant_access = academy_access.can_access_registrant_resources(session, user, event)
    return [ResourceView.model_validate(r)
            for r in academy_access.visible_resources(session, event, registrant_access=registrant_access)]


@router.get("/sessions/{session_id}/join", response_model=SessionJoinDetails)
def read_session_join_details(
    session_id: uuid.UUID,
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> SessionJoinDetails:
    """Join URL and instructions, for CONFIRMED registrants only (BR-9)."""
    with academy_errors():
        return SessionJoinDetails.model_validate(academy_access.get_join_details_session(session, user, session_id))
