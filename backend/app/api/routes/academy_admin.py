"""Admin Academy API: ADMIN-only operations (Academy spec §18, §19; OQ-16
keeps STAFF out in V1).

Handlers authenticate with ``get_current_admin``, validate the request shape,
call one Academy service, commit (or roll back) and serialise. Lifecycle,
capacity, waitlist, attendance and resource rules live in app/services; status
changes only through the dedicated action endpoints, never a generic PATCH.

[deferred] BR-30 asks for an audit entry on attendance corrections and §8.4
for reschedules. The V2 schema has no Academy audit trail yet: a correction
keeps the first ``recorded_by_id`` / ``recorded_at`` and moves ``updated_at``;
a reschedule moves ``updated_by_id`` / ``updated_at``. A dedicated Academy audit
task adds the history.
"""
import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlmodel import Session

from app.api.academy_support import academy_errors, academy_transaction, admin_registration
from app.core.deps import get_current_admin, get_session
from app.models import AcademyEventStatus, AcademyRegistrationSource, AcademyRegistrationStatus, UserAccount
from app.schemas.academy import (
    AdminAttendance,
    AdminEvent,
    AdminEventOperationalSummary,
    AdminEventRegistrationSummary,
    AdminRegistration,
    AdminRegistrationCreate,
    AdminResource,
    AdminSession,
    AdminSessionAttendanceSummary,
    AttendanceRecord,
    CancelWithReason,
    EventCreate,
    EventUpdate,
    ResourceCreate,
    ResourceUpdate,
    SessionCreate,
    SessionUpdate,
)
from app.services import (
    academy_attendance,
    academy_events,
    academy_registrations,
    academy_reporting,
    academy_resources,
)

router = APIRouter(prefix="/academy/admin", tags=["academy"])


def _event(event) -> AdminEvent:
    return AdminEvent.model_validate(event)


# --- Events ---------------------------------------------------------------------------------------

@router.get("/events", response_model=list[AdminEvent])
def list_events(
    event_status: AcademyEventStatus | None = Query(default=None, alias="status"),
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> list[AdminEvent]:
    statuses = (event_status,) if event_status else None
    return [_event(e) for e in academy_events.list_events(session, statuses=statuses)]


@router.post("/events", response_model=AdminEvent, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminEvent:
    with academy_transaction(session):
        event = academy_events.create_event(session, actor_id=admin.id, **payload.model_dump())
    session.refresh(event)
    return _event(event)


@router.get("/events/{event_id}", response_model=AdminEvent)
def read_event(
    event_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminEvent:
    with academy_errors():
        return _event(academy_events.get_event(session, event_id))


@router.patch("/events/{event_id}", response_model=AdminEvent)
def update_event(
    event_id: uuid.UUID,
    payload: EventUpdate,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminEvent:
    with academy_transaction(session):
        event = academy_events.update_event(session, event_id, actor_id=admin.id, **payload.changes())
    session.refresh(event)
    return _event(event)


@router.post("/events/{event_id}/publish", response_model=AdminEvent)
def publish_event(
    event_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminEvent:
    with academy_transaction(session):
        event = academy_events.publish_event(session, event_id, actor_id=admin.id)
    session.refresh(event)
    return _event(event)


@router.post("/events/{event_id}/cancel", response_model=AdminEvent)
def cancel_event(
    event_id: uuid.UUID,
    payload: CancelWithReason,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminEvent:
    with academy_transaction(session):
        event = academy_events.cancel_event(session, event_id, actor_id=admin.id, reason=payload.reason)
    session.refresh(event)
    return _event(event)


@router.post("/events/{event_id}/complete", response_model=AdminEvent)
def complete_event(
    event_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminEvent:
    with academy_transaction(session):
        event = academy_events.complete_event(session, event_id, actor_id=admin.id)
    session.refresh(event)
    return _event(event)


# --- Sessions -------------------------------------------------------------------------------------

@router.get("/events/{event_id}/sessions", response_model=list[AdminSession])
def list_sessions(
    event_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> list[AdminSession]:
    with academy_errors():
        return [AdminSession.model_validate(s) for s in academy_events.list_event_sessions(session, event_id)]


@router.post("/events/{event_id}/sessions", response_model=AdminSession, status_code=status.HTTP_201_CREATED)
def create_session(
    event_id: uuid.UUID,
    payload: SessionCreate,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminSession:
    with academy_transaction(session):
        event_session = academy_events.create_session(session, event_id, actor_id=admin.id, **payload.model_dump())
    session.refresh(event_session)
    return AdminSession.model_validate(event_session)


@router.get("/sessions/{session_id}", response_model=AdminSession)
def read_session(
    session_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminSession:
    with academy_errors():
        return AdminSession.model_validate(academy_events.get_event_session(session, session_id))


@router.patch("/sessions/{session_id}", response_model=AdminSession)
def update_session(
    session_id: uuid.UUID,
    payload: SessionUpdate,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminSession:
    with academy_transaction(session):
        event_session = academy_events.update_session(session, session_id, actor_id=admin.id, **payload.changes())
    session.refresh(event_session)
    return AdminSession.model_validate(event_session)


@router.post("/sessions/{session_id}/complete", response_model=AdminSession)
def complete_session(
    session_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminSession:
    with academy_transaction(session):
        event_session = academy_events.complete_session(session, session_id, actor_id=admin.id)
    session.refresh(event_session)
    return AdminSession.model_validate(event_session)


@router.post("/sessions/{session_id}/cancel", response_model=AdminSession)
def cancel_session(
    session_id: uuid.UUID,
    payload: CancelWithReason,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminSession:
    with academy_transaction(session):
        event_session = academy_events.cancel_session(session, session_id, actor_id=admin.id, reason=payload.reason)
    session.refresh(event_session)
    return AdminSession.model_validate(event_session)


# --- Registrations --------------------------------------------------------------------------------

@router.get("/events/{event_id}/registrations", response_model=list[AdminRegistration])
def list_registrations(
    event_id: uuid.UUID,
    registration_status: AcademyRegistrationStatus | None = Query(default=None, alias="status"),
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> list[AdminRegistration]:
    """Registrations of the event; with ``status=waitlisted`` in FIFO order (§9.5.3)."""
    with academy_errors():
        rows = academy_registrations.list_event_registrations(session, event_id, status=registration_status)
    return [admin_registration(session, r) for r in rows]


@router.post("/events/{event_id}/registrations", response_model=AdminRegistration,
             status_code=status.HTTP_201_CREATED)
def register_user(
    event_id: uuid.UUID,
    payload: AdminRegistrationCreate,
    response: Response,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminRegistration:
    """Register an existing user on their behalf (source ADMIN, §9.5.4).
    Refused since OQ-4 Slice C: an administrator cannot give the participant's
    acknowledgement (§9.9.6), so the service raises 409
    academy_participant_acknowledgement_required. The 201/200 handling below
    is kept for the route's shape."""
    with academy_transaction(session):
        registration = academy_registrations.register(
            session, event_id, user_id=payload.user_id, source=AcademyRegistrationSource.ADMIN,
        )
        created = registration in session.new
    if not created:
        response.status_code = status.HTTP_200_OK
    session.refresh(registration)
    return admin_registration(session, registration)


@router.get("/registrations/{registration_id}", response_model=AdminRegistration)
def read_registration(
    registration_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminRegistration:
    with academy_errors():
        registration = academy_registrations.get_registration(session, registration_id)
    return admin_registration(session, registration)


@router.post("/registrations/{registration_id}/cancel", response_model=AdminRegistration)
def cancel_registration(
    registration_id: uuid.UUID,
    payload: CancelWithReason,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminRegistration:
    with academy_transaction(session):
        registration = academy_registrations.admin_cancel_registration(
            session, registration_id, actor_id=admin.id, reason=payload.reason,
        )
    session.refresh(registration)
    return admin_registration(session, registration)


@router.post("/registrations/{registration_id}/promote", response_model=AdminRegistration)
def promote_registration(
    registration_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminRegistration:
    with academy_transaction(session):
        registration = academy_registrations.promote_waitlisted_registration(session, registration_id)
    session.refresh(registration)
    return admin_registration(session, registration)


# --- Attendance -----------------------------------------------------------------------------------

@router.put("/sessions/{session_id}/attendance/{registration_id}", response_model=AdminAttendance)
def record_attendance(
    session_id: uuid.UUID,
    registration_id: uuid.UUID,
    payload: AttendanceRecord,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminAttendance:
    """Record or correct one registration's attendance of one session (§10.4).
    Omitting ``notes`` keeps the current note; ``null`` clears it."""
    notes = {"notes": payload.notes} if "notes" in payload.model_fields_set else {}
    with academy_transaction(session):
        attendance = academy_attendance.record_attendance(
            session, session_id, registration_id, status=payload.status, actor_id=admin.id, **notes,
        )
    session.refresh(attendance)
    return AdminAttendance.model_validate(attendance)


@router.get("/sessions/{session_id}/attendance", response_model=list[AdminAttendance])
def list_session_attendance(
    session_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> list[AdminAttendance]:
    with academy_errors():
        records = academy_attendance.list_session_attendance(session, session_id)
    return [AdminAttendance.model_validate(a) for a in records]


@router.get("/events/{event_id}/attendance", response_model=list[AdminAttendance])
def list_event_attendance(
    event_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> list[AdminAttendance]:
    with academy_errors():
        records = academy_attendance.list_event_attendance(session, event_id)
    return [AdminAttendance.model_validate(a) for a in records]


@router.get("/attendance/{attendance_id}", response_model=AdminAttendance)
def read_attendance(
    attendance_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminAttendance:
    with academy_errors():
        return AdminAttendance.model_validate(academy_attendance.get_attendance(session, attendance_id))


# --- Resources ------------------------------------------------------------------------------------

@router.get("/events/{event_id}/resources", response_model=list[AdminResource])
def list_resources(
    event_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> list[AdminResource]:
    with academy_errors():
        return [AdminResource.model_validate(r) for r in academy_resources.list_event_resources(session, event_id)]


@router.post("/events/{event_id}/resources", response_model=AdminResource, status_code=status.HTTP_201_CREATED)
def create_resource(
    event_id: uuid.UUID,
    payload: ResourceCreate,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminResource:
    with academy_transaction(session):
        resource = academy_resources.create_resource(session, event_id, actor_id=admin.id, **payload.model_dump())
    session.refresh(resource)
    return AdminResource.model_validate(resource)


@router.get("/resources/{resource_id}", response_model=AdminResource)
def read_resource(
    resource_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminResource:
    with academy_errors():
        return AdminResource.model_validate(academy_resources.get_resource(session, resource_id))


@router.patch("/resources/{resource_id}", response_model=AdminResource)
def update_resource(
    resource_id: uuid.UUID,
    payload: ResourceUpdate,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminResource:
    with academy_transaction(session):
        resource = academy_resources.update_resource(session, resource_id, **payload.changes())
    session.refresh(resource)
    return AdminResource.model_validate(resource)


def _resource_action(session: Session, action, resource_id: uuid.UUID) -> AdminResource:
    with academy_transaction(session):
        resource = action(session, resource_id)
    session.refresh(resource)
    return AdminResource.model_validate(resource)


@router.post("/resources/{resource_id}/publish", response_model=AdminResource)
def publish_resource(
    resource_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminResource:
    return _resource_action(session, academy_resources.publish_resource, resource_id)


@router.post("/resources/{resource_id}/archive", response_model=AdminResource)
def archive_resource(
    resource_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminResource:
    return _resource_action(session, academy_resources.archive_resource, resource_id)


@router.post("/resources/{resource_id}/restore", response_model=AdminResource)
def restore_resource(
    resource_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminResource:
    return _resource_action(session, academy_resources.restore_resource, resource_id)


# --- Reports (§18.7) ------------------------------------------------------------------------------

@router.get("/events/{event_id}/operational-summary", response_model=AdminEventOperationalSummary)
def read_event_operational_summary(
    event_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminEventOperationalSummary:
    with academy_errors():
        return AdminEventOperationalSummary.model_validate(
            academy_reporting.get_event_operational_summary(session, event_id)
        )


@router.get("/events/{event_id}/registration-summary", response_model=AdminEventRegistrationSummary)
def read_event_registration_summary(
    event_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminEventRegistrationSummary:
    with academy_errors():
        return AdminEventRegistrationSummary.model_validate(
            academy_reporting.get_event_registration_summary(session, event_id)
        )


@router.get("/sessions/{session_id}/attendance-summary", response_model=AdminSessionAttendanceSummary)
def read_session_attendance_summary(
    session_id: uuid.UUID,
    admin: UserAccount = Depends(get_current_admin),
    session: Session = Depends(get_session),
) -> AdminSessionAttendanceSummary:
    with academy_errors():
        return AdminSessionAttendanceSummary.model_validate(
            academy_reporting.get_session_attendance_summary(session, session_id)
        )
