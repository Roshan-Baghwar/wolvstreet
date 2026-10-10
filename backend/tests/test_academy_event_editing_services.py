"""Academy event and session creation/editing services (Academy spec §7.4,
§8.2–§8.5; BR-16, BR-17, BR-25) and the read helpers the API uses.

Each test drives a service, commits as a caller would, and checks the persisted
rows.
"""
import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event as sa_event
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.models import (
    AcademyAttendanceStatus,
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipationPolicy,
    AcademyRegistrationStatus,
    AcademySessionStatus,
    UserAccount,
)
from app.services import academy_attendance, academy_events, academy_registrations
from tests.identity_helpers import user_account
from app.services.academy_events import (
    DuplicateEventSlug,
    EventNotEditable,
    EventNotFound,
    InvalidEventSettings,
    InvalidSessionSettings,
    SessionNotEditable,
)

ONLINE, PHYSICAL, HYBRID = AcademyDeliveryMode.ONLINE, AcademyDeliveryMode.PHYSICAL, AcademyDeliveryMode.HYBRID
POLICY = get_settings().ACADEMY_PARTICIPATION_POLICY_VERSION  # tests/conftest.py


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")

    @sa_event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def make_user(db: Session, **fields) -> UserAccount:
    user = user_account(**({"email": f"{uuid.uuid4().hex[:8]}@example.com", "hashed_password": "hash",
                           "full_name": "Asha Rao"} | fields))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def admin(db) -> UserAccount:
    return make_user(db, full_name="Admin")


def new_event(db: Session, admin: UserAccount, **fields) -> AcademyEvent:
    values = dict(slug=f"event-{uuid.uuid4().hex[:8]}", title="Understanding Market Structure",
                  event_type=AcademyEventType.OPEN_SESSION, delivery_mode=ONLINE, timezone="Asia/Kolkata")
    event = academy_events.create_event(db, actor_id=admin.id, **(values | fields))
    db.commit()
    db.refresh(event)
    return event


def new_session(db: Session, event: AcademyEvent, admin: UserAccount, starts_in=timedelta(days=7), **fields):
    starts_at = utc_now_naive() + starts_in
    values = dict(starts_at=starts_at, ends_at=starts_at + timedelta(hours=2), delivery_mode=ONLINE)
    event_session = academy_events.create_session(db, event.id, actor_id=admin.id, **(values | fields))
    db.commit()
    db.refresh(event_session)
    return event_session


def published_event(db: Session, admin: UserAccount, **fields) -> AcademyEvent:
    """A PUBLISHED event; an online one is covered by the participation policy
    (§9.9.2), so it can take registrations."""
    if fields.get("delivery_mode", ONLINE) == ONLINE:
        fields.setdefault("participation_policy", AcademyParticipationPolicy.ACADEMY_PARTICIPATION)
    event = new_event(db, admin, **fields)
    new_session(db, event, admin)
    academy_events.publish_event(db, event.id, actor_id=admin.id)
    db.commit()
    db.refresh(event)
    return event


# --- Event creation -------------------------------------------------------------------------------

def test_create_event_stages_a_draft_with_the_actor(db, admin):
    event = new_event(db, admin, capacity=20, waitlist_enabled=True)
    assert event.status == AcademyEventStatus.DRAFT and event.published_at is None
    assert event.created_by_id == event.updated_by_id == admin.id
    assert (event.capacity, event.waitlist_enabled) == (20, True)


def test_create_event_rejects_invalid_settings_and_duplicate_slugs(db, admin):
    now = utc_now_naive()
    with pytest.raises(InvalidEventSettings):
        new_event(db, admin, capacity=0)
    with pytest.raises(InvalidEventSettings):
        new_event(db, admin, registration_opens_at=now, registration_closes_at=now)
    new_event(db, admin, slug="risk-weekend")
    with pytest.raises(DuplicateEventSlug):
        new_event(db, admin, slug="risk-weekend")


# --- Event editing --------------------------------------------------------------------------------

def test_draft_event_is_fully_editable(db, admin):
    event = new_event(db, admin)
    editor = make_user(db)
    academy_events.update_event(db, event.id, actor_id=editor.id, slug="renamed", timezone="Europe/London",
                                event_type=AcademyEventType.WORKSHOP, delivery_mode=HYBRID, capacity=5)
    db.commit()
    db.refresh(event)
    assert (event.slug, event.timezone, event.event_type, event.delivery_mode, event.capacity) == (
        "renamed", "Europe/London", AcademyEventType.WORKSHOP, HYBRID, 5)
    assert event.updated_by_id == editor.id and event.created_by_id == admin.id


def test_published_event_keeps_slug_and_timezone(db, admin):
    event = published_event(db, admin)
    for change in ({"slug": "new-slug"}, {"timezone": "UTC"}):
        with pytest.raises(EventNotEditable):
            academy_events.update_event(db, event.id, actor_id=admin.id, **change)
    # Re-sending the current value is not a change.
    academy_events.update_event(db, event.id, actor_id=admin.id, slug=event.slug, title="New title")
    db.commit()
    assert db.get(AcademyEvent, event.id).title == "New title"


def test_published_event_type_and_delivery_lock_once_registered(db, admin):
    event = published_event(db, admin)
    academy_events.update_event(db, event.id, actor_id=admin.id, event_type=AcademyEventType.WORKSHOP)
    db.commit()
    academy_registrations.register(db, event.id, user_id=make_user(db).id, participation_policy_version=POLICY)
    db.commit()
    for change in ({"event_type": AcademyEventType.OPEN_SESSION}, {"delivery_mode": HYBRID}):
        with pytest.raises(EventNotEditable):
            academy_events.update_event(db, event.id, actor_id=admin.id, **change)


def test_capacity_cannot_drop_below_confirmed_count(db, admin):
    event = published_event(db, admin, capacity=3)
    for _ in range(2):
        academy_registrations.register(db, event.id, user_id=make_user(db).id, participation_policy_version=POLICY)
        db.commit()
    with pytest.raises(InvalidEventSettings):
        academy_events.update_event(db, event.id, actor_id=admin.id, capacity=1)
    db.rollback()
    academy_events.update_event(db, event.id, actor_id=admin.id, capacity=2)
    db.commit()
    academy_events.update_event(db, event.id, actor_id=admin.id, capacity=None)  # unlimited
    db.commit()
    assert db.get(AcademyEvent, event.id).capacity is None


@pytest.mark.parametrize("action", ["cancel", "complete"])
def test_terminal_events_are_read_only(db, admin, action):
    event = published_event(db, admin)
    if action == "cancel":
        academy_events.cancel_event(db, event.id, actor_id=admin.id, reason="Host unavailable")
    else:
        for event_session in academy_events.list_event_sessions(db, event.id):
            academy_events.complete_session(db, event_session.id, actor_id=admin.id)
        academy_events.complete_event(db, event.id, actor_id=admin.id)
    db.commit()
    with pytest.raises(EventNotEditable):
        academy_events.update_event(db, event.id, actor_id=admin.id, title="Late edit")
    with pytest.raises(EventNotEditable):
        new_session(db, event, admin)


def test_event_delivery_mode_must_fit_its_sessions(db, admin):
    event = new_event(db, admin, delivery_mode=HYBRID)
    new_session(db, event, admin, delivery_mode=PHYSICAL, venue_name="Hall", venue_address="Mumbai")
    with pytest.raises(InvalidSessionSettings):
        academy_events.update_event(db, event.id, actor_id=admin.id, delivery_mode=ONLINE)


def test_update_event_rejects_unknown_fields_and_events(db, admin):
    event = new_event(db, admin)
    with pytest.raises(TypeError):
        academy_events.update_event(db, event.id, actor_id=admin.id, status=AcademyEventStatus.PUBLISHED)
    with pytest.raises(EventNotFound):
        academy_events.update_event(db, uuid.uuid4(), actor_id=admin.id, title="x")


# --- Sessions -------------------------------------------------------------------------------------

def test_create_session_validates_times_delivery_and_venue(db, admin):
    online = new_event(db, admin)
    with pytest.raises(InvalidSessionSettings):
        new_session(db, online, admin, ends_at=utc_now_naive())
    with pytest.raises(InvalidSessionSettings):
        new_session(db, online, admin, delivery_mode=PHYSICAL, venue_name="Hall", venue_address="Mumbai")
    hybrid = new_event(db, admin, delivery_mode=HYBRID)
    with pytest.raises(InvalidSessionSettings):
        new_session(db, hybrid, admin, delivery_mode=PHYSICAL, venue_name="Hall")
    created = new_session(db, hybrid, admin, delivery_mode=PHYSICAL, venue_name="Hall", venue_address="Mumbai")
    assert created.status == AcademySessionStatus.SCHEDULED and created.created_by_id == admin.id


def test_published_event_accepts_follow_up_sessions(db, admin):
    event = published_event(db, admin)
    new_session(db, event, admin, starts_in=timedelta(days=14), title="Follow-up")
    assert [s.title for s in academy_events.list_event_sessions(db, event.id)] == [None, "Follow-up"]


def test_session_reschedule_rules(db, admin):
    event = published_event(db, admin)
    event_session = academy_events.list_event_sessions(db, event.id)[0]
    later = event_session.starts_at + timedelta(days=1)
    academy_events.update_session(db, event_session.id, actor_id=admin.id, starts_at=later,
                                  ends_at=later + timedelta(hours=1))
    db.commit()
    assert event_session.starts_at == later

    with pytest.raises(InvalidSessionSettings):
        academy_events.update_session(db, event_session.id, actor_id=admin.id, ends_at=later)

    registration = academy_registrations.register(db, event.id, user_id=make_user(db).id, participation_policy_version=POLICY)
    db.commit()
    event_session.starts_at = utc_now_naive() - timedelta(minutes=5)
    db.add(event_session)
    db.commit()
    academy_attendance.record_attendance(db, event_session.id, registration.id,
                                         status=AcademyAttendanceStatus.ATTENDED, actor_id=admin.id)
    db.commit()
    with pytest.raises(SessionNotEditable):  # BR-17
        academy_events.update_session(db, event_session.id, actor_id=admin.id,
                                      ends_at=utc_now_naive() + timedelta(hours=3))
    academy_events.update_session(db, event_session.id, actor_id=admin.id, join_instructions="Use the side door")
    db.commit()


def test_completed_session_times_are_immutable_and_cancelled_sessions_read_only(db, admin):
    event = published_event(db, admin)
    completed = academy_events.list_event_sessions(db, event.id)[0]
    academy_events.complete_session(db, completed.id, actor_id=admin.id)
    db.commit()
    with pytest.raises(SessionNotEditable):
        academy_events.update_session(db, completed.id, actor_id=admin.id,
                                      ends_at=completed.ends_at + timedelta(hours=1))
    academy_events.update_session(db, completed.id, actor_id=admin.id, title="Recorded")
    db.commit()

    cancelled = new_session(db, event, admin, starts_in=timedelta(days=9))
    academy_events.cancel_session(db, cancelled.id, actor_id=admin.id, reason="Merged")
    db.commit()
    with pytest.raises(SessionNotEditable):
        academy_events.update_session(db, cancelled.id, actor_id=admin.id, title="x")


# --- Read helpers ---------------------------------------------------------------------------------

def test_list_events_filters_by_status(db, admin):
    draft = new_event(db, admin)
    published = published_event(db, admin)
    assert {e.id for e in academy_events.list_events(db)} == {draft.id, published.id}
    assert [e.id for e in academy_events.list_events(db, statuses=(AcademyEventStatus.PUBLISHED,))] == [published.id]
    assert academy_events.get_event_by_slug(db, published.slug).id == published.id
    with pytest.raises(EventNotFound):
        academy_events.get_event_by_slug(db, "missing")


def test_capacity_state_and_registration_window(db, admin):
    unlimited = published_event(db, admin)
    assert academy_registrations.capacity_state(db, unlimited) == "unlimited"
    assert academy_registrations.is_registration_open(db, unlimited)

    event = published_event(db, admin, capacity=1)
    assert academy_registrations.capacity_state(db, event) == "available"
    academy_registrations.register(db, event.id, user_id=make_user(db).id, participation_policy_version=POLICY)
    db.commit()
    assert academy_registrations.capacity_state(db, event) == "full"
    event.waitlist_enabled = True
    assert academy_registrations.capacity_state(db, event) == "waitlist"

    assert not academy_registrations.is_registration_open(db, new_event(db, admin))  # draft
    later = published_event(db, admin, registration_opens_at=utc_now_naive() + timedelta(days=1))
    assert not academy_registrations.is_registration_open(db, later)


def test_waitlisted_registrations_list_in_fifo_order(db, admin):
    event = published_event(db, admin, capacity=1, waitlist_enabled=True)
    users = [make_user(db) for _ in range(3)]
    registrations = []
    for user in users:
        registrations.append(academy_registrations.register(db, event.id, user_id=user.id, participation_policy_version=POLICY))
        db.commit()
    first_waitlisted, second_waitlisted = registrations[1], registrations[2]
    second_waitlisted.waitlisted_at = datetime(2000, 1, 1)  # joined the waitlist first
    db.add(second_waitlisted)
    db.commit()

    listed = academy_registrations.list_event_registrations(db, event.id, status=AcademyRegistrationStatus.WAITLISTED)
    assert [r.id for r in listed] == [second_waitlisted.id, first_waitlisted.id]
    assert len(academy_registrations.list_event_registrations(db, event.id)) == 3
    with pytest.raises(EventNotFound):
        academy_registrations.list_event_registrations(db, uuid.uuid4())
