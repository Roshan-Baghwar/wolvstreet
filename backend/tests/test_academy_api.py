"""Academy HTTP API (Academy spec §16–§19; BR-3, BR-4, BR-6, BR-8–BR-10, BR-13,
BR-19–BR-30, BR-33).

Drives the mounted application through its routes: authentication and
authorisation, request validation, service delegation, commit/rollback, error
mapping and — above all — what each audience's responses may contain. The
business rules themselves are covered by the test_academy_*_services.py files.
"""
import ast
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import event as sa_event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.deps import get_session
from app.core.time import utc_now_naive
from app.main import app
from app.models import (
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipant,
    AcademyParticipationPolicy,
    AcademyRegistration,
    AcademyResource,
    AcademyResourceStatus,
    AcademyResourceType,
    AcademyResourceVisibility,
    AcademySessionStatus,
    AccountStatus,
    IdentityRole,
    UserAccount,
)
from app.schemas import academy as schemas
from tests.auth_helpers import app_client, cookie, session_for
from tests.identity_helpers import user_account
from app.core.config import get_settings

BACKEND = Path(__file__).resolve().parents[1]
API = "/api/v1/academy"
SECRET_JOIN_URL = "https://meet.example.com/secret-room"
SECRET_INSTRUCTIONS = "Passcode 918273"
POLICY = get_settings().ACADEMY_PARTICIPATION_POLICY_VERSION  # tests/conftest.py
PRIVATE_FIELDS = {"join_url", "join_instructions", "notes", "created_by_id", "updated_by_id", "recorded_by_id",
                  "cancelled_by_id", "participant_id", "user_id", "capacity", "waitlist_enabled"}

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@sa_event.listens_for(engine, "connect")
def _enforce_foreign_keys(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return app_client()


# --- Factories ------------------------------------------------------------------------------------

def make_user(email: str, *roles: IdentityRole, status=AccountStatus.ACTIVE) -> uuid.UUID:
    with Session(engine) as session:
        user = user_account(*roles, email=email, hashed_password="x", full_name=email.split("@")[0].title())
        user.status = status
        session.add(user)
        session.commit()
        return user.id


def auth(user_id: uuid.UUID) -> dict:
    return session_for(engine, user_id)


@pytest.fixture
def admin() -> dict:
    return auth(make_user("admin@example.com", IdentityRole.ADMIN))


@pytest.fixture
def asha() -> dict:
    return auth(make_user("asha@example.com"))


@pytest.fixture
def ravi() -> dict:
    return auth(make_user("ravi@example.com"))


def creator_id() -> uuid.UUID:
    with Session(engine) as session:
        existing = session.exec(select(UserAccount.id).where(UserAccount.email == "creator@example.com")).first()
    return existing or make_user("creator@example.com")


def seed_event(*, status=AcademyEventStatus.PUBLISHED, starts_in=timedelta(days=7), join_url=SECRET_JOIN_URL,
               **fields) -> tuple[uuid.UUID, uuid.UUID]:
    """An event with one session; PUBLISHED events have an open default window."""
    creator, now = creator_id(), utc_now_naive()
    values = dict(
        slug=f"event-{uuid.uuid4().hex[:8]}", title="Understanding Market Structure", summary="Open session",
        event_type=AcademyEventType.OPEN_SESSION, delivery_mode=AcademyDeliveryMode.ONLINE, timezone="Asia/Kolkata",
        status=status, created_by_id=creator, updated_by_id=creator,
        participation_policy=AcademyParticipationPolicy.ACADEMY_PARTICIPATION,  # §9.9.2: registrable
    )
    if status != AcademyEventStatus.DRAFT:
        values["published_at"] = now - timedelta(days=1)
    if status == AcademyEventStatus.CANCELLED:
        values.update(cancelled_at=now, cancellation_reason="Host unavailable")
    if status == AcademyEventStatus.COMPLETED:
        values["completed_at"] = now
    with Session(engine) as session:
        event = AcademyEvent(**(values | fields))
        session.add(event)
        session.flush()
        starts_at = now + starts_in
        event_session = AcademyEventSession(
            event_id=event.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=2),
            delivery_mode=AcademyDeliveryMode.ONLINE, join_url=join_url, join_instructions=SECRET_INSTRUCTIONS,
            status=(AcademySessionStatus.CANCELLED if status == AcademyEventStatus.CANCELLED
                    else AcademySessionStatus.COMPLETED if status == AcademyEventStatus.COMPLETED
                    else AcademySessionStatus.SCHEDULED),
            cancellation_reason="Host unavailable" if status == AcademyEventStatus.CANCELLED else None,
            created_by_id=creator, updated_by_id=creator,
        )
        session.add(event_session)
        session.commit()
        return event.id, event_session.id


def slug_of(event_id: uuid.UUID) -> str:
    with Session(engine) as session:
        return session.get(AcademyEvent, event_id).slug


def seed_resource(event_id: uuid.UUID, *, visibility=AcademyResourceVisibility.PUBLIC,
                  status=AcademyResourceStatus.PUBLISHED, title="Slides", url="https://files.example.com/slides",
                  session_id=None) -> uuid.UUID:
    with Session(engine) as session:
        resource = AcademyResource(
            event_id=event_id, session_id=session_id, title=title, resource_type=AcademyResourceType.PRESENTATION,
            visibility=visibility, url=url, status=status, created_by_id=creator_id(),
        )
        session.add(resource)
        session.commit()
        return resource.id


def start_session_now(session_id: uuid.UUID) -> None:
    """Move a session's start into the past so attendance can be recorded."""
    with Session(engine) as session:
        event_session = session.get(AcademyEventSession, session_id)
        event_session.starts_at = utc_now_naive() - timedelta(minutes=30)
        event_session.ends_at = utc_now_naive() + timedelta(minutes=30)
        session.add(event_session)
        session.commit()


def set_event(event_id: uuid.UUID, **fields) -> None:
    with Session(engine) as session:
        event = session.get(AcademyEvent, event_id)
        for field, value in fields.items():
            setattr(event, field, value)
        session.add(event)
        session.commit()


def registration_body(event_id, version=POLICY) -> dict:
    return {"event_id": str(event_id), "participation_policy_version": version}


def register(client, headers, event_id) -> dict:
    response = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=headers)
    assert response.status_code in (200, 201), response.text
    return response.json()


def participant_count() -> int:
    with Session(engine) as session:
        return len(session.exec(select(AcademyParticipant)).all())


def keys_in(payload) -> set[str]:
    """Every key anywhere in a JSON document."""
    if isinstance(payload, dict):
        return set(payload) | {k for v in payload.values() for k in keys_in(v)}
    if isinstance(payload, list):
        return {k for item in payload for k in keys_in(item)}
    return set()


def assert_public_safe(response) -> None:
    assert response.status_code == 200, response.text
    assert SECRET_JOIN_URL not in response.text and SECRET_INSTRUCTIONS not in response.text
    leaked = keys_in(response.json()) & PRIVATE_FIELDS
    assert not leaked, leaked


# --- Public ---------------------------------------------------------------------------------------

def test_public_listing_shows_published_events_and_hides_drafts(client):
    published, _ = seed_event(title="Published")
    draft, _ = seed_event(status=AcademyEventStatus.DRAFT, title="Draft")
    cancelled, _ = seed_event(status=AcademyEventStatus.CANCELLED, title="Cancelled")
    completed, _ = seed_event(status=AcademyEventStatus.COMPLETED, starts_in=-timedelta(days=3), title="Completed")

    listed = client.get(f"{API}/events")
    assert_public_safe(listed)
    assert [e["id"] for e in listed.json()] == [str(published)]
    assert listed.json()[0]["registration_open"] is True and listed.json()[0]["capacity_state"] == "unlimited"

    assert [e["id"] for e in client.get(f"{API}/events", params={"status": "cancelled"}).json()] == [str(cancelled)]
    assert [e["id"] for e in client.get(f"{API}/events", params={"status": "completed"}).json()] == [str(completed)]
    assert client.get(f"{API}/events", params={"status": "draft"}).status_code == 422
    assert str(draft) not in client.get(f"{API}/events", params={"status": "published"}).text


def test_public_event_detail_hides_drafts_and_shows_cancellation(client):
    draft, _ = seed_event(status=AcademyEventStatus.DRAFT)
    cancelled, _ = seed_event(status=AcademyEventStatus.CANCELLED)
    published, session_id = seed_event()

    assert client.get(f"{API}/events/{slug_of(draft)}").status_code == 404
    assert client.get(f"{API}/events/no-such-event").json()["detail"]["code"] == "academy_event_not_found"

    detail = client.get(f"{API}/events/{slug_of(cancelled)}")
    assert_public_safe(detail)
    assert detail.json()["status"] == "cancelled"
    assert detail.json()["cancellation_reason"] == "Host unavailable"
    assert detail.json()["registration_open"] is False
    assert detail.json()["sessions"][0]["status"] == "cancelled"

    detail = client.get(f"{API}/events/{slug_of(published)}")
    assert_public_safe(detail)
    assert [s["id"] for s in detail.json()["sessions"]] == [str(session_id)]
    assert detail.json()["starts_at"] == detail.json()["sessions"][0]["starts_at"]


def test_public_responses_never_expose_join_details_or_registrations(client, asha):
    event_id, session_id = seed_event(capacity=1, waitlist_enabled=True)
    register(client, asha, event_id)  # public views show a capacity state, never the registrations
    slug = slug_of(event_id)

    for path in (f"{API}/events", f"{API}/events/{slug}", f"{API}/events/{slug}/sessions/{session_id}",
                 f"{API}/events/{slug}/resources"):
        assert_public_safe(client.get(path))
    assert client.get(f"{API}/events/{slug}").json()["capacity_state"] == "waitlist"


def test_public_session_belongs_to_the_named_event(client):
    event_a, session_a = seed_event()
    event_b, session_b = seed_event()
    draft, draft_session = seed_event(status=AcademyEventStatus.DRAFT)

    assert client.get(f"{API}/events/{slug_of(event_a)}/sessions/{session_a}").status_code == 200
    assert client.get(f"{API}/events/{slug_of(event_a)}/sessions/{session_b}").status_code == 404
    assert client.get(f"{API}/events/{slug_of(draft)}/sessions/{draft_session}").status_code == 404
    assert client.get(f"{API}/events/{slug_of(event_a)}/sessions/{uuid.uuid4()}").status_code == 404
    assert client.get(f"{API}/events/{slug_of(event_a)}/sessions/not-a-uuid").status_code == 422


def test_public_resources_are_only_published_public_ones(client):
    event_id, _ = seed_event()
    visible = seed_resource(event_id, title="Visible")
    seed_resource(event_id, status=AcademyResourceStatus.DRAFT, title="Draft")
    seed_resource(event_id, status=AcademyResourceStatus.ARCHIVED, title="Archived")
    seed_resource(event_id, visibility=AcademyResourceVisibility.REGISTRANTS, title="Registrants",
                  url="https://files.example.com/private-workbook")
    other_event, _ = seed_event()
    seed_resource(other_event, title="Other event")
    draft_event, _ = seed_event(status=AcademyEventStatus.DRAFT)
    seed_resource(draft_event, title="Draft event resource")

    response = client.get(f"{API}/events/{slug_of(event_id)}/resources")
    assert_public_safe(response)
    assert [r["id"] for r in response.json()] == [str(visible)]
    assert "private-workbook" not in response.text
    assert client.get(f"{API}/events/{slug_of(draft_event)}/resources").status_code == 404


def test_public_and_participant_schemas_declare_no_private_fields():
    for model in (schemas.PublicSession, schemas.PublicEventSummary, schemas.PublicEvent, schemas.ResourceView,
                  schemas.MyRegistration, schemas.MyAttendance, schemas.MyRegistrationDetail):
        leaked = set(model.model_fields) & PRIVATE_FIELDS
        assert not leaked, (model.__name__, leaked)
    assert {"join_url", "join_instructions"} <= set(schemas.SessionJoinDetails.model_fields)


# --- Authentication and authorisation -------------------------------------------------------------

PARTICIPANT_REQUESTS = [
    ("get", "/me/registrations"), ("post", "/me/registrations"), ("get", f"/me/registrations/{uuid.uuid4()}"),
    ("post", f"/me/registrations/{uuid.uuid4()}/cancel"), ("get", "/me/attendance"),
    ("get", f"/me/events/{uuid.uuid4()}/resources"), ("get", f"/me/sessions/{uuid.uuid4()}/join"),
]
ADMIN_REQUESTS = [
    ("get", "/admin/events"), ("post", "/admin/events"), ("get", f"/admin/events/{uuid.uuid4()}/registrations"),
    ("post", f"/admin/registrations/{uuid.uuid4()}/promote"),
    ("put", f"/admin/sessions/{uuid.uuid4()}/attendance/{uuid.uuid4()}"),
    ("post", f"/admin/resources/{uuid.uuid4()}/publish"),
    ("get", f"/admin/events/{uuid.uuid4()}/operational-summary"),
    ("get", f"/admin/events/{uuid.uuid4()}/registration-summary"),
    ("get", f"/admin/sessions/{uuid.uuid4()}/attendance-summary"),
]


@pytest.mark.parametrize("method,path", PARTICIPANT_REQUESTS + ADMIN_REQUESTS)
def test_unauthenticated_and_disabled_callers_are_401(client, method, path):
    disabled_id = make_user("disabled@example.com", IdentityRole.ADMIN)
    disabled = auth(disabled_id)  # issued while ACTIVE; deactivated below without revoking it
    with Session(engine) as session:
        session.get(UserAccount, disabled_id).status = AccountStatus.DEACTIVATED
        session.commit()
    for headers in ({}, cookie("not-a-session-token"), {"Authorization": "Bearer not-a-session"}, disabled):
        response = client.request(method, f"{API}{path}", headers=headers, json={})
        assert response.status_code == 401, (path, response.status_code)


@pytest.mark.parametrize("method,path", ADMIN_REQUESTS)
def test_non_admins_are_403_on_admin_endpoints(client, asha, ravi, method, path):
    staff = auth(make_user("staff@example.com", IdentityRole.STAFF, IdentityRole.MENTOR))
    for headers in (asha, ravi, staff):
        assert client.request(method, f"{API}{path}", headers=headers, json={}).status_code == 403, path


def test_admin_is_allowed_and_academy_participation_grants_no_admin_access(client, admin, asha):
    event_id, _ = seed_event()
    register(client, asha, event_id)
    assert client.get(f"{API}/admin/events", headers=admin).status_code == 200
    assert client.get(f"{API}/admin/events", headers=asha).status_code == 403


# --- Registration ---------------------------------------------------------------------------------

def test_first_registration_creates_the_participant(client, asha):
    event_id, _ = seed_event()
    assert participant_count() == 0
    assert client.get(f"{API}/me/registrations", headers=asha).json() == {"upcoming": [], "past": [], "cancelled": []}

    response = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=asha)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "confirmed" and body["source"] == "self_service"
    assert body["event"]["id"] == str(event_id)
    assert participant_count() == 1


def test_duplicate_registration_is_idempotent(client, asha):
    event_id, _ = seed_event()
    first = register(client, asha, event_id)
    again = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=asha)
    assert again.status_code == 200
    assert again.json()["id"] == first["id"] and again.json()["status"] == "confirmed"
    with Session(engine) as session:
        assert len(session.exec(select(AcademyRegistration)).all()) == 1
    assert participant_count() == 1


def test_cancelled_registration_reactivates_the_same_row(client, asha):
    event_id, _ = seed_event()
    first = register(client, asha, event_id)
    cancelled = client.post(f"{API}/me/registrations/{first['id']}/cancel", json={"reason": "Clash"}, headers=asha)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancelled_by"] == "participant"

    again = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=asha)
    assert again.status_code == 200
    assert again.json()["id"] == first["id"] and again.json()["status"] == "confirmed"


def test_cancelling_without_a_body_is_allowed(client, asha):
    registration = register(client, asha, seed_event()[0])
    response = client.post(f"{API}/me/registrations/{registration['id']}/cancel", headers=asha)
    assert response.status_code == 200 and response.json()["status"] == "cancelled"


def test_full_event_without_waitlist_is_409_event_full_and_stages_nothing(client, asha, ravi):
    event_id, _ = seed_event(capacity=1)
    register(client, asha, event_id)
    response = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=ravi)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "academy_event_full"
    assert participant_count() == 1  # the refused request left no participant behind (rolled back)


def test_full_event_with_waitlist_waitlists(client, asha, ravi):
    event_id, _ = seed_event(capacity=1, waitlist_enabled=True)
    register(client, asha, event_id)
    response = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=ravi)
    assert response.status_code == 201 and response.json()["status"] == "waitlisted"


@pytest.mark.parametrize("setup,expected_status,code", [
    (dict(status=AcademyEventStatus.DRAFT), 404, "academy_event_not_found"),
    (dict(status=AcademyEventStatus.CANCELLED), 409, "academy_event_not_registrable"),
    (dict(status=AcademyEventStatus.COMPLETED, starts_in=-timedelta(days=2)), 409, "academy_event_not_registrable"),
    (dict(registration_opens_at="future"), 409, "academy_registration_not_open"),
    (dict(starts_in=-timedelta(hours=1)), 409, "academy_registration_closed"),
])
def test_registration_refused_for_invalid_event_state_or_window(client, asha, setup, expected_status, code):
    if setup.get("registration_opens_at") == "future":
        setup = dict(registration_opens_at=utc_now_naive() + timedelta(days=1))
    event_id, _ = seed_event(**setup)
    response = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=asha)
    assert response.status_code == expected_status
    assert response.json()["detail"]["code"] == code
    assert participant_count() == 0


def test_registration_request_shape_is_validated(client, asha):
    event_id = str(uuid.uuid4())
    for payload in ({}, {"event_id": "not-a-uuid", "participation_policy_version": POLICY},
                    {"event_id": event_id},  # the acknowledged version is required (§9.9.4)
                    {"event_id": event_id, "participation_policy_version": ""},
                    {"event_id": event_id, "participation_policy_version": "   "},
                    {"event_id": event_id, "participation_policy_version": "x" * 65},
                    {"event_id": event_id, "participation_policy_version": POLICY, "status": "confirmed"}):
        assert client.post(f"{API}/me/registrations", json=payload, headers=asha).status_code == 422, payload
    assert client.post(f"{API}/me/registrations", json=registration_body(event_id),
                       headers=asha).status_code == 404


def test_my_registrations_are_grouped_and_only_my_own(client, asha, ravi):
    upcoming, _ = seed_event(title="Upcoming")
    to_cancel, _ = seed_event(title="I cancel")
    event_cancelled, _ = seed_event(title="Event cancelled")
    completed, _ = seed_event(title="Completed")
    register(client, asha, upcoming)
    mine = register(client, asha, to_cancel)
    client.post(f"{API}/me/registrations/{mine['id']}/cancel", headers=asha)
    register(client, asha, event_cancelled)
    set_event(event_cancelled, status=AcademyEventStatus.CANCELLED, cancelled_at=utc_now_naive(),
              cancellation_reason="Venue closed")
    register(client, asha, completed)
    set_event(completed, status=AcademyEventStatus.COMPLETED, completed_at=utc_now_naive())
    others = register(client, ravi, upcoming)

    groups = client.get(f"{API}/me/registrations", headers=asha).json()
    assert [r["event"]["title"] for r in groups["upcoming"]] == ["Upcoming"]
    assert [r["event"]["title"] for r in groups["past"]] == ["Completed"]
    assert sorted(r["event"]["title"] for r in groups["cancelled"]) == ["Event cancelled", "I cancel"]
    assert others["id"] not in str(groups)
    assert not keys_in(groups) & PRIVATE_FIELDS


# --- Ownership ------------------------------------------------------------------------------------

def test_participant_sees_own_registration_but_not_anothers(client, asha, ravi):
    event_id, _ = seed_event()
    mine = register(client, asha, event_id)

    detail = client.get(f"{API}/me/registrations/{mine['id']}", headers=asha)
    assert detail.status_code == 200
    assert detail.json()["event"]["id"] == str(event_id) and detail.json()["attendance"] == []
    assert SECRET_JOIN_URL not in detail.text

    for headers in (ravi, auth(make_user("never-registered@example.com"))):
        response = client.get(f"{API}/me/registrations/{mine['id']}", headers=headers)
        assert response.status_code == 404
        assert response.json()["detail"] == {"code": "academy_registration_not_found",
                                             "message": "Academy registration not found."}


def test_participant_cannot_cancel_anothers_registration(client, asha, ravi):
    event_id, _ = seed_event()
    mine = register(client, asha, event_id)
    register(client, ravi, event_id)  # ravi is a participant too

    response = client.post(f"{API}/me/registrations/{mine['id']}/cancel", headers=ravi)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "academy_registration_not_found"
    with Session(engine) as session:
        assert session.get(AcademyRegistration, uuid.UUID(mine["id"])).status.value == "confirmed"


def test_participant_sees_only_own_attendance_without_admin_notes(client, admin, asha, ravi):
    event_id, session_id = seed_event()
    asha_reg = register(client, asha, event_id)
    ravi_reg = register(client, ravi, event_id)
    start_session_now(session_id)
    for registration, state in ((asha_reg, "attended"), (ravi_reg, "absent")):
        response = client.put(f"{API}/admin/sessions/{session_id}/attendance/{registration['id']}",
                              json={"status": state, "notes": "Internal: joined from office"}, headers=admin)
        assert response.status_code == 200, response.text

    mine = client.get(f"{API}/me/attendance", headers=asha)
    assert mine.status_code == 200
    assert [(a["registration_id"], a["status"]) for a in mine.json()] == [(asha_reg["id"], "attended")]
    assert "Internal" not in mine.text and not keys_in(mine.json()) & PRIVATE_FIELDS
    assert client.get(f"{API}/me/registrations/{asha_reg['id']}", headers=asha).json()["attendance"][0]["status"] \
        == "attended"
    assert client.get(f"{API}/me/attendance", headers=auth(make_user("new@example.com"))).json() == []


def test_join_details_only_for_confirmed_registrants(client, asha, ravi):
    event_id, session_id = seed_event(capacity=1, waitlist_enabled=True)
    register(client, asha, event_id)
    assert register(client, ravi, event_id)["status"] == "waitlisted"
    outsider = auth(make_user("outsider@example.com"))

    join = client.get(f"{API}/me/sessions/{session_id}/join", headers=asha)
    assert join.status_code == 200
    assert join.json()["join_url"] == SECRET_JOIN_URL and join.json()["join_instructions"] == SECRET_INSTRUCTIONS

    for headers in (ravi, outsider):
        response = client.get(f"{API}/me/sessions/{session_id}/join", headers=headers)
        assert response.status_code == 404 and SECRET_JOIN_URL not in response.text
    assert client.get(f"{API}/me/sessions/{session_id}/join").status_code == 401


def test_join_details_withdrawn_on_cancellation(client, asha):
    event_id, session_id = seed_event()
    registration = register(client, asha, event_id)
    client.post(f"{API}/me/registrations/{registration['id']}/cancel", headers=asha)
    assert client.get(f"{API}/me/sessions/{session_id}/join", headers=asha).status_code == 404


def test_registrant_resources_follow_access_rules(client, admin, asha, ravi):
    event_id, session_id = seed_event(capacity=1, waitlist_enabled=True)
    public = seed_resource(event_id, title="Public")
    private = seed_resource(event_id, visibility=AcademyResourceVisibility.REGISTRANTS, title="Workbook",
                            url="https://files.example.com/private-workbook")
    seed_resource(event_id, visibility=AcademyResourceVisibility.REGISTRANTS, status=AcademyResourceStatus.DRAFT,
                  title="Unpublished")
    asha_reg = register(client, asha, event_id)
    register(client, ravi, event_id)  # waitlisted
    outsider = auth(make_user("outsider@example.com"))

    def ids(headers):
        response = client.get(f"{API}/me/events/{event_id}/resources", headers=headers)
        assert response.status_code == 200
        return {r["id"] for r in response.json()}

    assert ids(asha) == {str(public), str(private)}
    assert ids(ravi) == {str(public)}
    assert ids(outsider) == {str(public)}

    # OQ-12 (recommended default): a registrant who attended keeps access after cancelling.
    start_session_now(session_id)
    client.put(f"{API}/admin/sessions/{session_id}/attendance/{asha_reg['id']}", json={"status": "partial"},
               headers=admin)
    client.post(f"{API}/me/registrations/{asha_reg['id']}/cancel", headers=asha)
    assert ids(asha) == {str(public), str(private)}


def test_cancelled_registrant_without_attendance_loses_registrant_resources(client, asha):
    event_id, _ = seed_event()
    public = seed_resource(event_id, title="Public")
    seed_resource(event_id, visibility=AcademyResourceVisibility.REGISTRANTS, title="Workbook")
    registration = register(client, asha, event_id)
    client.post(f"{API}/me/registrations/{registration['id']}/cancel", headers=asha)
    response = client.get(f"{API}/me/events/{event_id}/resources", headers=asha)
    assert [r["id"] for r in response.json()] == [str(public)]


def test_registrant_resources_of_a_draft_event_are_not_found(client, asha):
    draft, _ = seed_event(status=AcademyEventStatus.DRAFT)
    seed_resource(draft, title="Draft event resource")
    assert client.get(f"{API}/me/events/{draft}/resources", headers=asha).status_code == 404


# --- Admin: events and sessions -------------------------------------------------------------------

def event_payload(**fields) -> dict:
    return {"slug": "risk-weekend", "title": "Risk Management Weekend", "event_type": "weekend_bootcamp",
            "delivery_mode": "online", "timezone": "Asia/Kolkata"} | fields


def session_payload(days=7, **fields) -> dict:
    starts_at = utc_now_naive() + timedelta(days=days)
    return {"starts_at": starts_at.isoformat(), "ends_at": (starts_at + timedelta(hours=3)).isoformat(),
            "delivery_mode": "online", "join_url": SECRET_JOIN_URL} | fields


def test_admin_event_lifecycle(client, admin):
    created = client.post(f"{API}/admin/events", json=event_payload(capacity=30), headers=admin)
    assert created.status_code == 201
    event = created.json()
    assert event["status"] == "draft" and event["capacity"] == 30 and event["created_by_id"]
    event_id = event["id"]
    assert client.get(f"{API}/events/risk-weekend").status_code == 404  # draft is not public

    assert client.post(f"{API}/admin/events", json=event_payload(), headers=admin).json()["detail"]["code"] \
        == "academy_duplicate_slug"
    publish = client.post(f"{API}/admin/events/{event_id}/publish", headers=admin)
    assert publish.status_code == 409 and publish.json()["detail"]["code"] == "academy_event_not_publishable"

    session = client.post(f"{API}/admin/events/{event_id}/sessions", json=session_payload(), headers=admin)
    assert session.status_code == 201 and session.json()["join_url"] == SECRET_JOIN_URL
    published = client.post(f"{API}/admin/events/{event_id}/publish", headers=admin)
    assert published.status_code == 200 and published.json()["status"] == "published"
    assert client.get(f"{API}/events/risk-weekend").status_code == 200

    renamed = client.patch(f"{API}/admin/events/{event_id}", json={"title": "Risk Weekend"}, headers=admin)
    assert renamed.status_code == 200 and renamed.json()["title"] == "Risk Weekend"
    slug_change = client.patch(f"{API}/admin/events/{event_id}", json={"slug": "new-slug"}, headers=admin)
    assert slug_change.status_code == 409 and slug_change.json()["detail"]["code"] == "academy_event_not_editable"

    complete = client.post(f"{API}/admin/events/{event_id}/complete", headers=admin)
    assert complete.status_code == 409 and complete.json()["detail"]["code"] == "academy_invalid_event_transition"
    assert client.post(f"{API}/admin/sessions/{session.json()['id']}/complete", headers=admin).status_code == 200
    completed = client.post(f"{API}/admin/events/{event_id}/complete", headers=admin)
    assert completed.status_code == 200 and completed.json()["status"] == "completed"
    assert client.patch(f"{API}/admin/events/{event_id}", json={"title": "Late edit"},
                        headers=admin).status_code == 409
    assert client.get(f"{API}/admin/events/{event_id}", headers=admin).json()["title"] == "Risk Weekend"
    assert [e["id"] for e in client.get(f"{API}/admin/events", params={"status": "completed"},
                                        headers=admin).json()] == [event_id]


def test_admin_event_cancellation_cascades_to_scheduled_sessions(client, admin):
    event_id, session_id = seed_event()
    assert client.post(f"{API}/admin/events/{event_id}/cancel", json={}, headers=admin).status_code == 422
    assert client.post(f"{API}/admin/events/{event_id}/cancel", json={"reason": "  "},
                       headers=admin).status_code == 422
    cancelled = client.post(f"{API}/admin/events/{event_id}/cancel", json={"reason": "Host unwell"}, headers=admin)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled" and cancelled.json()["cancellation_reason"] == "Host unwell"
    session = client.get(f"{API}/admin/sessions/{session_id}", headers=admin).json()
    assert session["status"] == "cancelled"
    again = client.post(f"{API}/admin/events/{event_id}/cancel", json={"reason": "Again"}, headers=admin)
    assert again.status_code == 409


def test_admin_event_payload_validation(client, admin):
    now = utc_now_naive()
    bad_payloads = [
        event_payload(capacity=0), event_payload(slug="Not A Slug"), event_payload(event_type="webinar"),
        event_payload(title=""), event_payload(status="published"), {"title": "Missing fields"},
    ]
    for payload in bad_payloads:
        assert client.post(f"{API}/admin/events", json=payload, headers=admin).status_code == 422, payload
    window = event_payload(registration_opens_at=now.isoformat(),
                           registration_closes_at=(now - timedelta(days=1)).isoformat())
    response = client.post(f"{API}/admin/events", json=window, headers=admin)
    assert response.status_code == 422 and response.json()["detail"]["code"] == "academy_invalid_event_settings"
    event_id = client.post(f"{API}/admin/events", json=event_payload(), headers=admin).json()["id"]
    for patch in ({"title": None}, {"status": "published"}, {"created_by_id": str(uuid.uuid4())}):
        assert client.patch(f"{API}/admin/events/{event_id}", json=patch, headers=admin).status_code == 422, patch


def test_aware_datetimes_are_stored_as_naive_utc(client, admin):
    event_id = client.post(f"{API}/admin/events", json=event_payload(), headers=admin).json()["id"]
    session = client.post(f"{API}/admin/events/{event_id}/sessions", headers=admin, json=session_payload(
        starts_at="2030-10-03T10:00:00+05:30", ends_at="2030-10-03T13:00:00+05:30"))
    assert session.status_code == 201
    assert session.json()["starts_at"] == "2030-10-03T04:30:00"


def test_admin_session_lifecycle(client, admin, asha):
    event_id, session_id = seed_event()
    extra = client.post(f"{API}/admin/events/{event_id}/sessions", json=session_payload(days=8, title="Follow-up"),
                        headers=admin)
    assert extra.status_code == 201
    assert [s["id"] for s in client.get(f"{API}/admin/events/{event_id}/sessions", headers=admin).json()] \
        == [str(session_id), extra.json()["id"]]

    backwards = session_payload()
    backwards["ends_at"] = backwards["starts_at"]
    response = client.post(f"{API}/admin/events/{event_id}/sessions", json=backwards, headers=admin)
    assert response.status_code == 422 and response.json()["detail"]["code"] == "academy_invalid_session_settings"
    physical = session_payload(delivery_mode="physical", venue_name="Hall", venue_address="Mumbai")
    assert client.post(f"{API}/admin/events/{event_id}/sessions", json=physical, headers=admin).status_code == 422
    bad_url = session_payload(join_url="javascript:alert(1)")
    assert client.post(f"{API}/admin/events/{event_id}/sessions", json=bad_url, headers=admin).status_code == 422

    new_start = utc_now_naive() + timedelta(days=9)
    rescheduled = client.patch(f"{API}/admin/sessions/{extra.json()['id']}", headers=admin, json={
        "starts_at": new_start.isoformat(), "ends_at": (new_start + timedelta(hours=1)).isoformat()})
    assert rescheduled.status_code == 200 and rescheduled.json()["starts_at"] == new_start.isoformat()

    cancelled = client.post(f"{API}/admin/sessions/{extra.json()['id']}/cancel", json={"reason": "Merged"},
                            headers=admin)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert client.post(f"{API}/admin/sessions/{extra.json()['id']}/complete", headers=admin).status_code == 409
    assert client.patch(f"{API}/admin/sessions/{extra.json()['id']}", json={"title": "x"},
                        headers=admin).status_code == 409

    # BR-17: no reschedule once attendance exists.
    registration = register(client, asha, event_id)
    start_session_now(session_id)
    client.put(f"{API}/admin/sessions/{session_id}/attendance/{registration['id']}", json={"status": "attended"},
               headers=admin)
    later = utc_now_naive() + timedelta(days=1)
    blocked = client.patch(f"{API}/admin/sessions/{session_id}", headers=admin, json={
        "starts_at": later.isoformat(), "ends_at": (later + timedelta(hours=1)).isoformat()})
    assert blocked.status_code == 409 and blocked.json()["detail"]["code"] == "academy_session_not_editable"
    assert client.post(f"{API}/admin/sessions/{session_id}/complete", headers=admin).json()["status"] == "completed"
    assert client.get(f"{API}/admin/sessions/{uuid.uuid4()}", headers=admin).status_code == 404


# --- Admin: registrations -------------------------------------------------------------------------

def test_admin_cannot_register_a_user_on_their_behalf(client, admin):
    """§9.9.6: only the participant can acknowledge the participation policy,
    so admin-assisted registration is refused by the service and writes
    nothing, whoever the user is."""
    event_id, _ = seed_event()
    for user_id in (make_user("walkin@example.com"), uuid.uuid4(),
                    make_user("disabled@example.com", status=AccountStatus.DEACTIVATED)):
        response = client.post(f"{API}/admin/events/{event_id}/registrations", json={"user_id": str(user_id)},
                               headers=admin)
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "academy_participant_acknowledgement_required"
    assert participant_count() == 0
    with Session(engine) as session:
        assert session.exec(select(AcademyRegistration)).all() == []


def test_admin_lists_inspects_and_cancels_registrations(client, admin, asha, ravi):
    event_id, _ = seed_event()
    first = register(client, asha, event_id)
    register(client, ravi, event_id)

    listed = client.get(f"{API}/admin/events/{event_id}/registrations", headers=admin)
    assert listed.status_code == 200 and len(listed.json()) == 2
    detail = client.get(f"{API}/admin/registrations/{first['id']}", headers=admin)
    assert detail.status_code == 200 and detail.json()["user_email"] == "asha@example.com"

    assert client.post(f"{API}/admin/registrations/{first['id']}/cancel", json={},
                       headers=admin).status_code == 422
    cancelled = client.post(f"{API}/admin/registrations/{first['id']}/cancel", json={"reason": "Duplicate account"},
                            headers=admin)
    assert cancelled.status_code == 200
    assert cancelled.json()["cancelled_by"] == "admin"
    assert cancelled.json()["cancellation_reason"] == "Duplicate account"
    assert cancelled.json()["cancelled_by_id"]
    assert [r["user_email"] for r in client.get(f"{API}/admin/events/{event_id}/registrations",
                                                params={"status": "cancelled"}, headers=admin).json()] \
        == ["asha@example.com"]
    again = client.post(f"{API}/admin/registrations/{first['id']}/cancel", json={"reason": "Again"}, headers=admin)
    assert again.status_code == 409 and again.json()["detail"]["code"] == "academy_invalid_registration_transition"


def test_admin_promotes_waitlisted_registrations_explicitly(client, admin, asha, ravi):
    event_id, _ = seed_event(capacity=1, waitlist_enabled=True)
    confirmed = register(client, asha, event_id)
    waitlisted = register(client, ravi, event_id)
    assert waitlisted["status"] == "waitlisted"

    full = client.post(f"{API}/admin/registrations/{waitlisted['id']}/promote", headers=admin)
    assert full.status_code == 409 and full.json()["detail"]["code"] == "academy_event_full"

    client.post(f"{API}/me/registrations/{confirmed['id']}/cancel", headers=asha)
    # BR-24: cancelling frees a place but promotes nobody.
    assert client.get(f"{API}/admin/registrations/{waitlisted['id']}", headers=admin).json()["status"] \
        == "waitlisted"
    promoted = client.post(f"{API}/admin/registrations/{waitlisted['id']}/promote", headers=admin)
    assert promoted.status_code == 200 and promoted.json()["status"] == "confirmed"
    assert client.post(f"{API}/admin/registrations/{waitlisted['id']}/promote", headers=admin).status_code == 409


# --- Admin: attendance ----------------------------------------------------------------------------

def test_admin_records_and_corrects_attendance(client, admin, asha):
    event_id, session_id = seed_event()
    registration = register(client, asha, event_id)
    url = f"{API}/admin/sessions/{session_id}/attendance/{registration['id']}"

    early = client.put(url, json={"status": "attended"}, headers=admin)
    assert early.status_code == 409 and early.json()["detail"]["code"] == "academy_session_not_started"

    start_session_now(session_id)
    recorded = client.put(url, json={"status": "attended", "notes": "On time"}, headers=admin)
    assert recorded.status_code == 200
    first = recorded.json()
    assert first["status"] == "attended" and first["method"] == "manual" and first["notes"] == "On time"

    corrected = client.put(url, json={"status": "partial"}, headers=admin).json()
    assert corrected["id"] == first["id"] and corrected["recorded_at"] == first["recorded_at"]
    assert corrected["status"] == "partial" and corrected["notes"] == "On time"  # omitted notes are kept
    assert client.put(url, json={"status": "partial", "notes": None}, headers=admin).json()["notes"] is None
    assert client.put(url, json={"status": "excused"}, headers=admin).status_code == 422

    assert [a["id"] for a in client.get(f"{API}/admin/sessions/{session_id}/attendance", headers=admin).json()] \
        == [first["id"]]
    assert [a["id"] for a in client.get(f"{API}/admin/events/{event_id}/attendance", headers=admin).json()] \
        == [first["id"]]
    assert client.get(f"{API}/admin/attendance/{first['id']}", headers=admin).json()["status"] == "partial"
    assert client.get(f"{API}/admin/attendance/{uuid.uuid4()}", headers=admin).status_code == 404


def test_attendance_refused_for_waitlisted_or_other_event_registrations(client, admin, asha, ravi):
    event_id, session_id = seed_event(capacity=1, waitlist_enabled=True)
    register(client, asha, event_id)
    waitlisted = register(client, ravi, event_id)
    other_event, _ = seed_event()
    elsewhere = register(client, asha, other_event)
    start_session_now(session_id)

    response = client.put(f"{API}/admin/sessions/{session_id}/attendance/{waitlisted['id']}",
                          json={"status": "attended"}, headers=admin)
    assert response.status_code == 409 and response.json()["detail"]["code"] == "academy_registration_not_attendable"
    response = client.put(f"{API}/admin/sessions/{session_id}/attendance/{elsewhere['id']}",
                          json={"status": "attended"}, headers=admin)
    assert response.status_code == 422 and response.json()["detail"]["code"] == "academy_attendance_event_mismatch"


# --- Admin: reports -------------------------------------------------------------------------------

def test_admin_event_reports_derive_from_registrations_and_attendance(client, admin, asha, ravi):
    event_id, session_id = seed_event(capacity=2, waitlist_enabled=True)
    walkin = auth(make_user("walkin@example.com"))
    first, second = register(client, asha, event_id), register(client, ravi, event_id)
    waitlisted = register(client, walkin, event_id)
    assert waitlisted["status"] == "waitlisted"
    start_session_now(session_id)
    client.put(f"{API}/admin/sessions/{session_id}/attendance/{first['id']}", json={"status": "attended"},
               headers=admin)
    client.put(f"{API}/admin/sessions/{session_id}/attendance/{second['id']}", json={"status": "partial"},
               headers=admin)
    # A cancelled registration keeps its attendance (§10.4) but leaves the active population.
    client.post(f"{API}/admin/registrations/{second['id']}/cancel", json={"reason": "Left early"}, headers=admin)

    registrations = client.get(f"{API}/admin/events/{event_id}/registration-summary", headers=admin)
    assert registrations.status_code == 200
    assert registrations.json() == {
        "event_id": str(event_id), "capacity": 2, "waitlist_enabled": True, "total": 3, "confirmed": 1,
        "waitlisted": 1, "cancelled": 1, "remaining_capacity": 1, "is_full": False,
    }

    attendance = client.get(f"{API}/admin/sessions/{session_id}/attendance-summary", headers=admin)
    assert attendance.status_code == 200
    body = attendance.json()
    assert {k: body[k] for k in ("session_id", "event_id", "status")} == {
        "session_id": str(session_id), "event_id": str(event_id), "status": "scheduled"}
    assert {k: body[k] for k in ("confirmed_registrations", "recorded", "attended", "partial", "absent",
                                 "not_recorded")} == {
        "confirmed_registrations": 1, "recorded": 1, "attended": 1, "partial": 0, "absent": 0, "not_recorded": 0}

    summary = client.get(f"{API}/admin/events/{event_id}/operational-summary", headers=admin)
    assert summary.status_code == 200
    report = summary.json()
    assert set(report) == {"event_id", "slug", "title", "event_type", "status", "delivery_mode", "registrations",
                           "session_count", "sessions"}
    assert (report["event_id"], report["status"], report["session_count"]) == (str(event_id), "published", 1)
    assert report["registrations"] == registrations.json()
    assert report["sessions"] == [body]


def test_admin_reports_show_unlimited_capacity_and_empty_events(client, admin):
    event_id, session_id = seed_event()
    registrations = client.get(f"{API}/admin/events/{event_id}/registration-summary", headers=admin).json()
    assert (registrations["capacity"], registrations["remaining_capacity"], registrations["is_full"]) == (
        None, None, False)
    assert registrations["total"] == 0
    session_report = client.get(f"{API}/admin/sessions/{session_id}/attendance-summary", headers=admin).json()
    assert (session_report["confirmed_registrations"], session_report["not_recorded"]) == (0, 0)

    draft = client.post(f"{API}/admin/events", headers=admin, json={
        "slug": "no-sessions-yet", "title": "No sessions yet", "event_type": "workshop",
        "delivery_mode": "online", "timezone": "Asia/Kolkata",
    })
    assert draft.status_code == 201, draft.text
    empty = client.get(f"{API}/admin/events/{draft.json()['id']}/operational-summary", headers=admin).json()
    assert (empty["status"], empty["session_count"], empty["sessions"]) == ("draft", 0, [])


def test_admin_reports_404_for_missing_records(client, admin):
    for path, code in ((f"/admin/events/{uuid.uuid4()}/operational-summary", "academy_event_not_found"),
                       (f"/admin/events/{uuid.uuid4()}/registration-summary", "academy_event_not_found"),
                       (f"/admin/sessions/{uuid.uuid4()}/attendance-summary", "academy_session_not_found")):
        response = client.get(f"{API}{path}", headers=admin)
        assert response.status_code == 404 and response.json()["detail"]["code"] == code, path


def test_admin_reports_expose_no_attendee_or_actor_data(client, admin, asha):
    event_id, session_id = seed_event()
    registration = register(client, asha, event_id)
    start_session_now(session_id)
    client.put(f"{API}/admin/sessions/{session_id}/attendance/{registration['id']}",
               json={"status": "attended", "notes": "Private note"}, headers=admin)
    for path in (f"/admin/events/{event_id}/operational-summary", f"/admin/events/{event_id}/registration-summary",
                 f"/admin/sessions/{session_id}/attendance-summary"):
        response = client.get(f"{API}{path}", headers=admin)
        assert response.status_code == 200
        assert not keys_in(response.json()) & (PRIVATE_FIELDS - {"capacity", "waitlist_enabled"}), path
        for secret in ("asha@example.com", registration["id"], "Private note", SECRET_JOIN_URL):
            assert secret not in response.text, (path, secret)


def test_admin_reports_have_no_public_or_participant_equivalent(client, asha):
    event_id, session_id = seed_event()
    slug = slug_of(event_id)
    for path in (f"/events/{slug}/operational-summary", f"/events/{slug}/registration-summary",
                 f"/me/events/{event_id}/operational-summary", f"/me/sessions/{session_id}/attendance-summary"):
        assert client.get(f"{API}{path}", headers=asha).status_code in (404, 405), path


# --- Admin: resources -----------------------------------------------------------------------------

def test_admin_resource_lifecycle(client, admin):
    event_id, session_id = seed_event()
    slug = slug_of(event_id)
    payload = {"title": "Slides", "resource_type": "presentation", "visibility": "public",
               "url": "https://files.example.com/slides", "session_id": str(session_id)}
    for bad in ({**payload, "url": "ftp://files.example.com/x"}, {**payload, "resource_type": "video"},
                {**payload, "status": "published"}, {**payload, "storage_key": "uploads/x.pdf"}):
        assert client.post(f"{API}/admin/events/{event_id}/resources", json=bad, headers=admin).status_code == 422

    created = client.post(f"{API}/admin/events/{event_id}/resources", json=payload, headers=admin)
    assert created.status_code == 201 and created.json()["status"] == "draft"
    resource_id = created.json()["id"]
    assert client.get(f"{API}/events/{slug}/resources").json() == []

    assert client.post(f"{API}/admin/resources/{resource_id}/publish", headers=admin).json()["status"] == "published"
    assert [r["id"] for r in client.get(f"{API}/events/{slug}/resources").json()] == [resource_id]

    updated = client.patch(f"{API}/admin/resources/{resource_id}", json={"title": "Deck", "sort_order": 3},
                           headers=admin)
    assert updated.status_code == 200 and updated.json()["title"] == "Deck" and updated.json()["sort_order"] == 3
    assert client.patch(f"{API}/admin/resources/{resource_id}", json={"url": None}, headers=admin).status_code == 422

    assert client.post(f"{API}/admin/resources/{resource_id}/archive", headers=admin).json()["status"] == "archived"
    assert client.get(f"{API}/events/{slug}/resources").json() == []
    assert client.post(f"{API}/admin/resources/{resource_id}/publish", headers=admin).status_code == 409
    assert client.post(f"{API}/admin/resources/{resource_id}/restore", headers=admin).json()["status"] == "draft"
    assert [r["id"] for r in client.get(f"{API}/admin/events/{event_id}/resources", headers=admin).json()] \
        == [resource_id]
    assert client.get(f"{API}/admin/resources/{resource_id}", headers=admin).json()["title"] == "Deck"

    other_event, other_session = seed_event()
    mismatch = client.post(f"{API}/admin/events/{event_id}/resources", headers=admin,
                           json={**payload, "session_id": str(other_session)})
    assert mismatch.status_code == 422 and mismatch.json()["detail"]["code"] == "academy_resource_event_mismatch"


# --- Boundaries -----------------------------------------------------------------------------------

ACADEMY_API_MODULES = ["app/api/routes/academy_public.py", "app/api/routes/academy_participant.py",
                       "app/api/routes/academy_admin.py", "app/api/academy_support.py",
                       "app/core/academy_access.py", "app/schemas/academy.py",
                       "app/services/academy_reporting.py"]


def _imports(path: Path) -> set[str]:
    modules = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
        elif isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
    return modules


@pytest.mark.parametrize("module", ACADEMY_API_MODULES)
def test_academy_api_has_no_lab_floor_or_legacy_dependency(module):
    source = (BACKEND / module).read_text(encoding="utf-8")
    for term in ("Student", "Enrollment", "ProductMembership", "Billing", "Payment"):
        assert term not in source, (module, term)
    for name in _imports(BACKEND / module):
        assert not any(product in name.lower() for product in ("lab", "floor", "billing", "payment")), (module, name)


def test_academy_participation_changes_no_role_or_identity(client, asha):
    event_id, _ = seed_event()
    before = client.get("/api/v1/auth/me", headers=asha).json()
    register(client, asha, event_id)
    assert client.get("/api/v1/auth/me", headers=asha).json() == before


# --- Participation-policy coverage (OQ-4 Backend Slice B, Academy spec §9.9.2) ---------------------

COVERED = "academy_participation"


def test_a_new_event_is_uncovered_unless_coverage_is_given(client, admin):
    uncovered = client.post(f"{API}/admin/events", json=event_payload(), headers=admin)
    assert uncovered.status_code == 201 and uncovered.json()["participation_policy"] is None
    covered = client.post(f"{API}/admin/events", json=event_payload(slug="covered", participation_policy=COVERED),
                          headers=admin)
    assert covered.status_code == 201 and covered.json()["participation_policy"] == COVERED
    with Session(engine) as session:
        assert session.get(AcademyEvent, uuid.UUID(covered.json()["id"])).participation_policy.value == COVERED


def test_coverage_is_set_cleared_by_explicit_null_and_kept_when_omitted(client, admin):
    event_id = client.post(f"{API}/admin/events", json=event_payload(), headers=admin).json()["id"]
    url = f"{API}/admin/events/{event_id}"
    assert client.patch(url, json={"participation_policy": COVERED}, headers=admin).json()["participation_policy"] \
        == COVERED
    assert client.patch(url, json={"title": "Renamed"}, headers=admin).json()["participation_policy"] == COVERED
    assert client.patch(url, json={"participation_policy": None}, headers=admin).json()["participation_policy"] is None


@pytest.mark.parametrize("value", ["other_policy", "ACADEMY_PARTICIPATION", "", 1, True])
def test_an_unsupported_policy_value_is_rejected(client, admin, value):
    assert client.post(f"{API}/admin/events", json=event_payload(participation_policy=value),
                       headers=admin).status_code == 422
    event_id = client.post(f"{API}/admin/events", json=event_payload(slug="valid"), headers=admin).json()["id"]
    assert client.patch(f"{API}/admin/events/{event_id}", json={"participation_policy": value},
                        headers=admin).status_code == 422


@pytest.mark.parametrize("mode", ["physical", "hybrid"])
def test_coverage_is_online_only_but_physical_and_hybrid_events_stay_valid(client, admin, mode):
    refused = client.post(f"{API}/admin/events", json=event_payload(delivery_mode=mode, participation_policy=COVERED),
                          headers=admin)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "academy_invalid_event_settings"
    created = client.post(f"{API}/admin/events", json=event_payload(delivery_mode=mode), headers=admin)
    assert created.status_code == 201 and created.json()["participation_policy"] is None
    response = client.patch(f"{API}/admin/events/{created.json()['id']}", json={"participation_policy": COVERED},
                            headers=admin)
    assert response.status_code == 422 and response.json()["detail"]["code"] == "academy_invalid_event_settings"


@pytest.mark.parametrize("mode", ["physical", "hybrid"])
def test_a_covered_event_leaves_online_only_by_clearing_its_coverage(client, admin, mode):
    event_id = client.post(f"{API}/admin/events", json=event_payload(participation_policy=COVERED),
                           headers=admin).json()["id"]
    url = f"{API}/admin/events/{event_id}"
    refused = client.patch(url, json={"delivery_mode": mode}, headers=admin)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "academy_invalid_event_settings"
    assert client.get(url, headers=admin).json()["delivery_mode"] == "online"
    moved = client.patch(url, json={"delivery_mode": mode, "participation_policy": None}, headers=admin)
    assert moved.status_code == 200
    assert moved.json()["delivery_mode"] == mode and moved.json()["participation_policy"] is None


def test_coverage_changes_on_a_published_event_with_registrations_leave_them_untouched(client, admin, asha):
    event_id, _ = seed_event()
    registration = register(client, asha, event_id)
    url = f"{API}/admin/events/{event_id}"
    assert client.patch(url, json={"participation_policy": COVERED}, headers=admin).status_code == 200
    cleared = client.patch(url, json={"participation_policy": None}, headers=admin)
    assert cleared.status_code == 200 and cleared.json()["participation_policy"] is None
    mine = client.get(f"{API}/me/registrations/{registration['id']}", headers=asha).json()
    assert mine["status"] == registration["status"] == "confirmed"


@pytest.mark.parametrize("status", [AcademyEventStatus.CANCELLED, AcademyEventStatus.COMPLETED])
def test_coverage_is_read_only_on_cancelled_and_completed_events(client, admin, status):
    event_id, _ = seed_event(status=status)
    response = client.patch(f"{API}/admin/events/{event_id}", json={"participation_policy": COVERED}, headers=admin)
    assert response.status_code == 409 and response.json()["detail"]["code"] == "academy_event_not_editable"


def test_publication_does_not_require_coverage(client, admin):
    event_id = client.post(f"{API}/admin/events", json=event_payload(), headers=admin).json()["id"]
    client.post(f"{API}/admin/events/{event_id}/sessions", json=session_payload(), headers=admin)
    published = client.post(f"{API}/admin/events/{event_id}/publish", headers=admin)
    assert published.status_code == 200 and published.json()["participation_policy"] is None


def test_public_event_responses_show_the_coverage_or_null(client):
    covered, _ = seed_event()  # seeded events are covered by default
    uncovered, _ = seed_event(participation_policy=None)
    listed = {item["id"]: item for item in client.get(f"{API}/events").json()}
    assert listed[str(covered)]["participation_policy"] == COVERED
    assert listed[str(uncovered)]["participation_policy"] is None
    detail = client.get(f"{API}/events/{slug_of(covered)}").json()
    assert detail["participation_policy"] == COVERED and not keys_in(detail) & PRIVATE_FIELDS


def test_the_interim_gap_is_closed_coverage_is_enforced(client, asha):
    """Inverts the Slice B interim-gap test (Issue #106): an uncovered event
    is neither shown as open nor accepts a registration through the API."""
    event_id, _ = seed_event(participation_policy=None)
    public = client.get(f"{API}/events/{slug_of(event_id)}").json()
    assert public["participation_policy"] is None and public["registration_open"] is False
    response = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=asha)
    assert response.status_code == 409 and response.json()["detail"]["code"] == "academy_event_not_registrable"
    assert participant_count() == 0


# --- Registration enforcement and acknowledgement evidence (OQ-4 Slice C, §9.9.4–§9.9.6) -----------

def test_registration_returns_the_acknowledgement_to_the_participant_and_admin(client, admin, asha):
    event_id, _ = seed_event()
    mine = register(client, asha, event_id)
    assert mine["acknowledgement"]["policy_version"] == POLICY and mine["acknowledgement"]["acknowledged_at"]
    assert set(mine["acknowledgement"]) == {"policy_version", "acknowledged_at"}
    detail = client.get(f"{API}/me/registrations/{mine['id']}", headers=asha).json()
    assert detail["acknowledgement"] == mine["acknowledgement"]
    listed = client.get(f"{API}/me/registrations", headers=asha).json()["upcoming"]
    assert [item["acknowledgement"] for item in listed] == [mine["acknowledgement"]]
    as_admin = client.get(f"{API}/admin/registrations/{mine['id']}", headers=admin).json()
    assert as_admin["acknowledgement"] == mine["acknowledgement"]


def test_nothing_published_is_503_and_not_open(client, asha, monkeypatch):
    event_id, _ = seed_event()
    monkeypatch.setattr(get_settings(), "ACADEMY_PARTICIPATION_POLICY_VERSION", "")
    assert client.get(f"{API}/events/{slug_of(event_id)}").json()["registration_open"] is False
    for target in (event_id, uuid.uuid4()):  # unavailable is answered before the event is looked up
        response = client.post(f"{API}/me/registrations", json=registration_body(target, "anything"), headers=asha)
        assert response.status_code == 503
        assert response.json() == {"detail": {"code": "academy_registration_unavailable",
                                              "message": "Academy registration is not available yet."}}
    assert participant_count() == 0


def test_a_version_mismatch_is_a_request_time_409_not_the_public_flag(client, asha):
    event_id, _ = seed_event()
    assert client.get(f"{API}/events/{slug_of(event_id)}").json()["registration_open"] is True
    response = client.post(f"{API}/me/registrations", json=registration_body(event_id, "policy-test-0"),
                           headers=asha)
    assert response.status_code == 409 and response.json()["detail"]["code"] == "academy_policy_version_mismatch"
    assert participant_count() == 0


@pytest.mark.parametrize("mode", [AcademyDeliveryMode.PHYSICAL, AcademyDeliveryMode.HYBRID])
def test_a_non_online_event_is_not_registrable(client, asha, mode):
    event_id, _ = seed_event(participation_policy=None, delivery_mode=mode)
    assert client.get(f"{API}/events/{slug_of(event_id)}").json()["registration_open"] is False
    response = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=asha)
    assert response.status_code == 409 and response.json()["detail"]["code"] == "academy_event_not_registrable"


def test_a_duplicate_after_a_version_change_through_the_api(client, asha, monkeypatch):
    event_id, _ = seed_event()
    original = register(client, asha, event_id)
    monkeypatch.setattr(get_settings(), "ACADEMY_PARTICIPATION_POLICY_VERSION", "policy-test-2")
    stale = client.post(f"{API}/me/registrations", json=registration_body(event_id), headers=asha)
    assert stale.status_code == 409 and stale.json()["detail"]["code"] == "academy_policy_version_mismatch"
    current = client.post(f"{API}/me/registrations", json=registration_body(event_id, "policy-test-2"), headers=asha)
    assert current.status_code == 200 and current.json()["id"] == original["id"]
    assert current.json()["acknowledgement"] == original["acknowledgement"]  # no re-acknowledgement in V1


def test_no_response_carries_another_participants_evidence(client, admin, asha, ravi):
    event_id, _ = seed_event()
    mine, theirs = register(client, asha, event_id), register(client, ravi, event_id)
    assert client.get(f"{API}/me/registrations/{theirs['id']}", headers=asha).status_code == 404
    listed = client.get(f"{API}/me/registrations", headers=asha).json()
    assert [item["id"] for group in listed.values() for item in group] == [mine["id"]]
