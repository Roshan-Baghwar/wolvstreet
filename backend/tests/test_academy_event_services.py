"""Academy event and session lifecycle services (Academy spec §7.3, §8.3,
§8.5; BR-11, BR-14, BR-15).

Each test drives a service, commits as a caller would, and checks the persisted
row. The database constraints themselves are covered by test_academy_domain.py.
"""
from datetime import datetime, timedelta
import uuid

import pytest
from sqlalchemy import event as sa_event
from sqlmodel import Session, SQLModel, create_engine

from app.core.time import utc_now_naive
from app.models import (
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademySessionStatus,
    UserAccount,
)
from app.services import academy_events as academy
from app.services.academy_events import (
    EventNotFound,
    EventPublicationError,
    InvalidCancellationRequest,
    InvalidEventSettings,
    InvalidEventTransition,
    InvalidSessionTransition,
    SessionNotFound,
)


START = datetime(2026, 10, 3, 4, 30)  # naive UTC (10:00 Asia/Kolkata)
MISSING = uuid.UUID(int=1)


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


def add(db: Session, *rows):
    db.add_all(rows)
    db.commit()
    for row in rows:
        db.refresh(row)
    return rows[0] if len(rows) == 1 else rows


@pytest.fixture()
def creator(db) -> UserAccount:
    return add(db, UserAccount(email="creator@example.com", hashed_password="hash", full_name="Creator"))


@pytest.fixture()
def operator(db) -> UserAccount:
    return add(db, UserAccount(email="operator@example.com", hashed_password="hash", full_name="Operator"))


def make_event(db: Session, creator: UserAccount, **fields) -> AcademyEvent:
    values = dict(
        slug=f"event-{uuid.uuid4().hex[:8]}", title="Risk Management Weekend",
        event_type=AcademyEventType.WEEKEND_BOOTCAMP, delivery_mode=AcademyDeliveryMode.ONLINE,
        timezone="Asia/Kolkata", created_by_id=creator.id, updated_by_id=creator.id,
    )
    return add(db, AcademyEvent(**(values | fields)))


def make_session(db: Session, event: AcademyEvent, creator: UserAccount, starts_at: datetime = START,
                 **fields) -> AcademyEventSession:
    values = dict(
        event_id=event.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=3),
        delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=creator.id, updated_by_id=creator.id,
    )
    return add(db, AcademyEventSession(**(values | fields)))


def published(db: Session, creator: UserAccount, **fields) -> AcademyEvent:
    values = dict(status=AcademyEventStatus.PUBLISHED, published_at=START - timedelta(days=7))
    return make_event(db, creator, **(values | fields))


def reload(db: Session, row):
    db.expire_all()
    return db.get(type(row), row.id)


# --- Validation -----------------------------------------------------------------------------------

@pytest.mark.parametrize("capacity", [None, 1, 30])
def test_unlimited_or_positive_capacity_is_accepted(capacity):
    academy.validate_event_settings(capacity=capacity, registration_opens_at=None, registration_closes_at=None)


@pytest.mark.parametrize("capacity", [0, -1, -30, True])
def test_zero_or_negative_capacity_is_rejected(capacity):
    with pytest.raises(InvalidEventSettings):
        academy.validate_event_settings(capacity=capacity, registration_opens_at=None, registration_closes_at=None)


@pytest.mark.parametrize("opens_at, closes_at", [
    (START - timedelta(days=7), START),
    (None, START),
    (START, None),
    (None, None),
])
def test_valid_registration_window_is_accepted(opens_at, closes_at):
    academy.validate_event_settings(capacity=None, registration_opens_at=opens_at, registration_closes_at=closes_at)


@pytest.mark.parametrize("closes_at", [START, START - timedelta(seconds=1)])
def test_registration_window_must_close_after_it_opens(closes_at):
    with pytest.raises(InvalidEventSettings):
        academy.validate_event_settings(capacity=None, registration_opens_at=START, registration_closes_at=closes_at)


# --- Event publication ----------------------------------------------------------------------------

def test_draft_event_with_a_scheduled_session_is_published(db, creator, operator):
    event = make_event(db, creator)
    make_session(db, event, creator)
    before = utc_now_naive()

    returned = academy.publish_event(db, event.id, actor_id=operator.id)
    db.commit()

    assert returned.status == AcademyEventStatus.PUBLISHED
    stored = reload(db, event)
    assert stored.status == AcademyEventStatus.PUBLISHED
    assert stored.published_at is not None and stored.published_at >= before - timedelta(seconds=1)
    assert stored.cancelled_at is None and stored.completed_at is None
    assert stored.updated_by_id == operator.id and stored.created_by_id == creator.id


def test_publishing_without_any_session_fails(db, creator, operator):
    event = make_event(db, creator)
    with pytest.raises(EventPublicationError):
        academy.publish_event(db, event.id, actor_id=operator.id)
    assert reload(db, event).status == AcademyEventStatus.DRAFT


@pytest.mark.parametrize("status", [AcademySessionStatus.CANCELLED, AcademySessionStatus.COMPLETED])
def test_publishing_without_a_scheduled_session_fails(db, creator, operator, status):
    event = make_event(db, creator)
    make_session(db, event, creator, status=status, cancellation_reason="Moved")
    with pytest.raises(EventPublicationError):
        academy.publish_event(db, event.id, actor_id=operator.id)
    stored = reload(db, event)
    assert stored.status == AcademyEventStatus.DRAFT and stored.published_at is None


def test_unknown_event_is_reported(db, operator):
    with pytest.raises(EventNotFound):
        academy.publish_event(db, MISSING, actor_id=operator.id)
    with pytest.raises(EventNotFound):
        academy.cancel_event(db, MISSING, actor_id=operator.id, reason="Host unavailable")
    with pytest.raises(EventNotFound):
        academy.complete_event(db, MISSING, actor_id=operator.id)


# --- Event completion -----------------------------------------------------------------------------

def test_published_event_is_completed_once_no_session_is_scheduled(db, creator, operator):
    event = published(db, creator)
    make_session(db, event, creator, status=AcademySessionStatus.COMPLETED)
    make_session(db, event, creator, START + timedelta(days=1), status=AcademySessionStatus.CANCELLED,
                 cancellation_reason="Host unavailable")
    published_at = event.published_at

    returned = academy.complete_event(db, event.id, actor_id=operator.id)
    db.commit()

    assert returned.status == AcademyEventStatus.COMPLETED
    stored = reload(db, event)
    assert stored.status == AcademyEventStatus.COMPLETED
    assert stored.completed_at is not None
    assert stored.published_at == published_at
    assert stored.updated_by_id == operator.id


def test_event_with_a_scheduled_session_cannot_be_completed(db, creator, operator):
    event = published(db, creator)
    make_session(db, event, creator, status=AcademySessionStatus.COMPLETED)
    make_session(db, event, creator, START + timedelta(days=1))
    with pytest.raises(InvalidEventTransition):
        academy.complete_event(db, event.id, actor_id=operator.id)
    stored = reload(db, event)
    assert stored.status == AcademyEventStatus.PUBLISHED and stored.completed_at is None


# --- Event cancellation ---------------------------------------------------------------------------

def test_published_event_is_cancelled_with_timestamp_and_reason(db, creator, operator):
    event = published(db, creator)
    make_session(db, event, creator)
    published_at = event.published_at

    returned = academy.cancel_event(db, event.id, actor_id=operator.id, reason="  Host unavailable  ")
    db.commit()

    assert returned.status == AcademyEventStatus.CANCELLED
    stored = reload(db, event)
    assert stored.status == AcademyEventStatus.CANCELLED
    assert stored.cancelled_at is not None
    assert stored.cancellation_reason == "Host unavailable"
    assert stored.published_at == published_at and stored.completed_at is None
    assert stored.updated_by_id == operator.id


def test_cancelling_an_event_cancels_only_its_scheduled_sessions(db, creator, operator):
    event = published(db, creator)
    done = make_session(db, event, creator, status=AcademySessionStatus.COMPLETED)
    pending = make_session(db, event, creator, START + timedelta(days=1))
    other_event = published(db, creator)
    unrelated = make_session(db, other_event, creator)

    academy.cancel_event(db, event.id, actor_id=operator.id, reason="Host unavailable")
    db.commit()

    assert reload(db, done).status == AcademySessionStatus.COMPLETED
    cancelled = reload(db, pending)
    assert cancelled.status == AcademySessionStatus.CANCELLED
    assert cancelled.cancellation_reason == "Host unavailable" and cancelled.updated_by_id == operator.id
    assert reload(db, unrelated).status == AcademySessionStatus.SCHEDULED


def test_draft_event_cannot_be_cancelled(db, creator, operator):
    """A DRAFT is deleted, not cancelled (spec §7.3); the database also requires
    a cancelled event to have been published."""
    event = make_event(db, creator)
    make_session(db, event, creator)
    with pytest.raises(InvalidEventTransition):
        academy.cancel_event(db, event.id, actor_id=operator.id, reason="No longer running")
    assert reload(db, event).status == AcademyEventStatus.DRAFT


@pytest.mark.parametrize("reason", [None, "", "   ", "x" * 501])
def test_event_cancellation_requires_a_reason(db, creator, operator, reason):
    event = published(db, creator)
    session = make_session(db, event, creator)
    with pytest.raises(InvalidCancellationRequest):
        academy.cancel_event(db, event.id, actor_id=operator.id, reason=reason)
    stored = reload(db, event)
    assert stored.status == AcademyEventStatus.PUBLISHED and stored.cancelled_at is None
    assert reload(db, session).status == AcademySessionStatus.SCHEDULED


# --- Invalid event transitions --------------------------------------------------------------------

def terminal_event(db: Session, creator: UserAccount, status: AcademyEventStatus) -> AcademyEvent:
    if status == AcademyEventStatus.CANCELLED:
        return published(db, creator, status=status, cancelled_at=START, cancellation_reason="Host unavailable")
    return published(db, creator, status=status, completed_at=START)


@pytest.mark.parametrize("status", [AcademyEventStatus.CANCELLED, AcademyEventStatus.COMPLETED])
@pytest.mark.parametrize("action", ["publish", "cancel", "complete"])
def test_terminal_events_cannot_transition_again(db, creator, operator, status, action):
    event = terminal_event(db, creator, status)
    make_session(db, event, creator)
    snapshot = (event.status, event.published_at, event.cancelled_at, event.completed_at, event.cancellation_reason)

    with pytest.raises(InvalidEventTransition):
        if action == "cancel":
            academy.cancel_event(db, event.id, actor_id=operator.id, reason="Again")
        else:
            getattr(academy, f"{action}_event")(db, event.id, actor_id=operator.id)
    db.commit()

    stored = reload(db, event)
    assert (stored.status, stored.published_at, stored.cancelled_at, stored.completed_at,
            stored.cancellation_reason) == snapshot
    assert stored.updated_by_id == creator.id


def test_published_event_cannot_be_published_again(db, creator, operator):
    event = published(db, creator)
    make_session(db, event, creator)
    with pytest.raises(InvalidEventTransition):
        academy.publish_event(db, event.id, actor_id=operator.id)
    assert reload(db, event).published_at == START - timedelta(days=7)


def test_draft_event_cannot_be_completed(db, creator, operator):
    event = make_event(db, creator)
    make_session(db, event, creator, status=AcademySessionStatus.COMPLETED)
    with pytest.raises(InvalidEventTransition):
        academy.complete_event(db, event.id, actor_id=operator.id)
    assert reload(db, event).status == AcademyEventStatus.DRAFT


# --- Session lifecycle ----------------------------------------------------------------------------

def test_scheduled_session_is_completed(db, creator, operator):
    event = published(db, creator)
    session = make_session(db, event, creator)

    returned = academy.complete_session(db, session.id, actor_id=operator.id)
    db.commit()

    assert returned.status == AcademySessionStatus.COMPLETED
    stored = reload(db, session)
    assert stored.status == AcademySessionStatus.COMPLETED and stored.cancellation_reason is None
    assert stored.updated_by_id == operator.id and stored.created_by_id == creator.id
    assert reload(db, event).status == AcademyEventStatus.PUBLISHED  # the event is completed separately


def test_scheduled_session_is_cancelled_with_reason(db, creator, operator):
    event = published(db, creator)
    session = make_session(db, event, creator)

    returned = academy.cancel_session(db, session.id, actor_id=operator.id, reason=" Venue closed ")
    db.commit()

    assert returned.status == AcademySessionStatus.CANCELLED
    stored = reload(db, session)
    assert stored.status == AcademySessionStatus.CANCELLED
    assert stored.cancellation_reason == "Venue closed" and stored.updated_by_id == operator.id
    # Cancelling the last scheduled session does not cancel the event (§8.5).
    assert reload(db, event).status == AcademyEventStatus.PUBLISHED


@pytest.mark.parametrize("reason", [None, "", "   ", "x" * 501])
def test_session_cancellation_requires_a_reason(db, creator, operator, reason):
    session = make_session(db, published(db, creator), creator)
    with pytest.raises(InvalidCancellationRequest):
        academy.cancel_session(db, session.id, actor_id=operator.id, reason=reason)
    stored = reload(db, session)
    assert stored.status == AcademySessionStatus.SCHEDULED and stored.cancellation_reason is None


@pytest.mark.parametrize("status", [AcademySessionStatus.COMPLETED, AcademySessionStatus.CANCELLED])
@pytest.mark.parametrize("action", ["complete", "cancel"])
def test_terminal_sessions_cannot_transition_again(db, creator, operator, status, action):
    session = make_session(db, published(db, creator), creator, status=status, cancellation_reason=(
        "Venue closed" if status == AcademySessionStatus.CANCELLED else None))

    with pytest.raises(InvalidSessionTransition):
        if action == "cancel":
            academy.cancel_session(db, session.id, actor_id=operator.id, reason="Again")
        else:
            academy.complete_session(db, session.id, actor_id=operator.id)
    db.commit()

    stored = reload(db, session)
    assert stored.status == status and stored.updated_by_id == creator.id


def test_unknown_session_is_reported(db, operator):
    with pytest.raises(SessionNotFound):
        academy.complete_session(db, MISSING, actor_id=operator.id)
    with pytest.raises(SessionNotFound):
        academy.cancel_session(db, MISSING, actor_id=operator.id, reason="Venue closed")
