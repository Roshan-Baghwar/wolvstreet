"""Academy resource services (Academy spec §7.4, §11; BR-33, BR-34).

Each test drives a service, commits as a caller would, and checks the persisted
rows. The database constraints themselves are covered by test_academy_domain.py.
"""
import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event as sa_event
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.time import utc_now_naive
from app.models import (
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyResource,
    AcademyResourceStatus,
    AcademyResourceType,
    AcademyResourceVisibility,
    UserAccount,
)
from app.services import academy_events
from app.services import academy_resources as resources
from app.services.academy_events import EventNotFound, SessionNotFound
from app.services.academy_resources import (
    EventResourcesReadOnly,
    InvalidResourceRequest,
    InvalidResourceTransition,
    ResourceEventMismatch,
    ResourceNotFound,
)

START = datetime(2026, 10, 3, 4, 30)  # naive UTC (10:00 Asia/Kolkata)
MISSING = uuid.UUID(int=1)
DRAFT = AcademyResourceStatus.DRAFT
PUBLISHED = AcademyResourceStatus.PUBLISHED
ARCHIVED = AcademyResourceStatus.ARCHIVED
PUBLIC = AcademyResourceVisibility.PUBLIC
REGISTRANTS = AcademyResourceVisibility.REGISTRANTS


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


def add(db: Session, row):
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def reload(db: Session, row):
    db.expire_all()
    return db.get(type(row), row.id)


def make_user(db: Session, **fields) -> UserAccount:
    values = dict(email=f"{uuid.uuid4().hex[:8]}@example.com", hashed_password="hash", full_name="Asha Rao")
    return add(db, UserAccount(**(values | fields)))


@pytest.fixture()
def creator(db) -> UserAccount:
    return make_user(db, full_name="Creator")


@pytest.fixture()
def operator(db) -> UserAccount:
    return make_user(db, full_name="Operator")


def make_event(db: Session, creator: UserAccount, **fields) -> AcademyEvent:
    values = dict(
        slug=f"event-{uuid.uuid4().hex[:8]}", title="Risk Management Weekend",
        event_type=AcademyEventType.WEEKEND_BOOTCAMP, delivery_mode=AcademyDeliveryMode.ONLINE,
        timezone="Asia/Kolkata", created_by_id=creator.id, updated_by_id=creator.id,
    )
    return add(db, AcademyEvent(**(values | fields)))


def make_session(db: Session, event: AcademyEvent, creator: UserAccount) -> AcademyEventSession:
    return add(db, AcademyEventSession(
        event_id=event.id, starts_at=START, ends_at=START + timedelta(hours=3),
        delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=creator.id, updated_by_id=creator.id,
    ))


@pytest.fixture()
def event(db, creator) -> AcademyEvent:
    return make_event(db, creator)


@pytest.fixture()
def event_session(db, event, creator) -> AcademyEventSession:
    return make_session(db, event, creator)


def create(db: Session, event: AcademyEvent, operator: UserAccount, **fields) -> AcademyResource:
    values = dict(title="Programme overview", resource_type=AcademyResourceType.DOCUMENT, visibility=PUBLIC,
                  url="https://docs.example.com/overview")
    row = resources.create_resource(db, event.id, actor_id=operator.id, **(values | fields))
    db.commit()
    return reload(db, row)


def apply(db: Session, action, resource: AcademyResource, **fields) -> AcademyResource:
    row = action(db, resource.id, **fields)
    db.commit()
    return reload(db, row)


def resource_rows(db: Session) -> list[AcademyResource]:
    db.expire_all()
    return list(db.exec(select(AcademyResource)))


# --- Creation and ownership -----------------------------------------------------------------------

def test_event_level_resource_is_created_as_draft(db, event, operator):
    before = utc_now_naive()
    row = create(db, event, operator, description="  Read before day one.  ")

    assert (row.event_id, row.session_id) == (event.id, None)
    assert row.status == DRAFT
    assert row.title == "Programme overview"
    assert row.description == "Read before day one."
    assert row.url == "https://docs.example.com/overview"
    assert row.sort_order == 0
    assert row.created_by_id == operator.id
    assert before <= row.created_at <= utc_now_naive()


def test_session_level_resource_belongs_to_the_sessions_event(db, event, event_session, operator):
    row = create(db, event, operator, session_id=event_session.id, resource_type=AcademyResourceType.PRESENTATION)
    assert (row.event_id, row.session_id) == (event.id, event_session.id)


def test_unknown_event_is_reported(db, operator):
    with pytest.raises(EventNotFound):
        resources.create_resource(db, MISSING, actor_id=operator.id, title="Slides",
                                  resource_type=AcademyResourceType.PRESENTATION, visibility=PUBLIC,
                                  url="https://example.com/slides")
    assert resource_rows(db) == []


def test_unknown_session_is_reported(db, event, operator):
    with pytest.raises(SessionNotFound):
        create(db, event, operator, session_id=MISSING)
    assert resource_rows(db) == []


def test_session_of_another_event_is_refused_before_persistence(db, event, creator, operator):
    other_session = make_session(db, make_event(db, creator), creator)
    statements: list[str] = []
    sa_event.listen(db.get_bind(), "before_cursor_execute",
                    lambda _c, _cur, sql, *_args: statements.append(sql))

    with pytest.raises(ResourceEventMismatch):
        create(db, event, operator, session_id=other_session.id)
    assert not any(sql.lstrip().upper().startswith("INSERT") for sql in statements)
    assert resource_rows(db) == []


@pytest.mark.parametrize("visibility", [PUBLIC, REGISTRANTS, "registrants"])
def test_visibility_is_persisted(db, event, operator, visibility):
    assert create(db, event, operator, visibility=visibility).visibility == AcademyResourceVisibility(visibility)


@pytest.mark.parametrize("resource_type", list(AcademyResourceType))
def test_every_resource_type_is_supported(db, event, operator, resource_type):
    assert create(db, event, operator, resource_type=resource_type).resource_type == resource_type


def test_the_seven_specified_resource_types():
    assert {t.name for t in AcademyResourceType} == {
        "DOCUMENT", "PRESENTATION", "RECORDING", "WORKSHEET", "EXERCISE", "REFERENCE", "LINK"}


@pytest.mark.parametrize("field, value", [
    ("resource_type", "video"), ("resource_type", None),
    ("visibility", "members"), ("visibility", None),
])
def test_unknown_type_or_visibility_is_rejected(db, event, operator, field, value):
    with pytest.raises(InvalidResourceRequest):
        create(db, event, operator, **{field: value})


@pytest.mark.parametrize("title", [None, "", "   ", "x" * 201])
def test_title_is_required_and_bounded(db, event, operator, title):
    with pytest.raises(InvalidResourceRequest):
        create(db, event, operator, title=title)


def test_title_is_trimmed(db, event, operator):
    assert create(db, event, operator, title="  Session slides ").title == "Session slides"


# --- External URLs --------------------------------------------------------------------------------

@pytest.mark.parametrize("url", [
    "http://example.com/worksheet.pdf",
    "https://www.youtube.com/watch?v=abc123",
    "  https://example.com/padded  ",
])
def test_http_and_https_urls_are_accepted(db, event, operator, url):
    assert create(db, event, operator, url=url).url == url.strip()


def test_url_scheme_is_normalised_to_lower_case(db, event, operator):
    assert create(db, event, operator, url="HTTPS://Example.com/Slides").url == "https://Example.com/Slides"


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "ftp://example.com/file.pdf", "javascript:alert(1)", "data:text/html,hi",
    "mailto:ops@example.com", "//example.com/no-scheme", "example.com/no-scheme", "/local/path.pdf",
    "C:\\slides.pdf", "https://", "http:/example.com", "https://exa mple.com", "", None,
])
def test_non_http_or_malformed_urls_are_rejected(db, event, operator, url):
    with pytest.raises(InvalidResourceRequest):
        create(db, event, operator, url=url)
    assert resource_rows(db) == []


# --- Ordering -------------------------------------------------------------------------------------

def stamp(db: Session, row: AcademyResource, created_at: datetime) -> AcademyResource:
    """Pins created_at so ordering never depends on clock resolution."""
    row.created_at = created_at
    return add(db, row)


def test_resources_are_listed_by_sort_order_then_creation_then_id(db, event, event_session, operator, creator):
    third = create(db, event, operator, title="Recording", sort_order=5, session_id=event_session.id)
    first = create(db, event, operator, title="Overview", sort_order=-1)
    # Inserted in reverse: created_at, not insertion order, breaks the sort_order tie.
    second_b = stamp(db, create(db, event, operator, title="Worksheet B", sort_order=2), START + timedelta(minutes=1))
    second_a = stamp(db, create(db, event, operator, title="Worksheet A", sort_order=2), START)
    # An exact created_at tie falls back to id, the final deterministic key.
    tied = sorted((stamp(db, create(db, event, operator, title=f"Handout {n}", sort_order=7), START)
                   for n in range(3)), key=lambda r: r.id)
    create(db, make_event(db, creator), operator, title="Other event")

    listed = resources.list_event_resources(db, event.id)
    assert [r.id for r in listed] == [first.id, second_a.id, second_b.id, third.id, *(r.id for r in tied)]


def test_listing_an_unknown_event_is_reported(db):
    with pytest.raises(EventNotFound):
        resources.list_event_resources(db, MISSING)


@pytest.mark.parametrize("sort_order", [None, "1", 1.5, True])
def test_sort_order_must_be_an_integer(db, event, operator, sort_order):
    with pytest.raises(InvalidResourceRequest):
        create(db, event, operator, sort_order=sort_order)


def test_reordering_updates_sort_order_only(db, event, operator):
    row = create(db, event, operator, sort_order=1)
    moved = apply(db, resources.update_resource, row, sort_order=10)
    assert (moved.sort_order, moved.title, moved.url) == (10, row.title, row.url)


# --- Editing --------------------------------------------------------------------------------------

def test_update_edits_the_same_row_and_keeps_omitted_fields(db, event, operator, creator):
    row = create(db, event, operator, description="Old")
    earlier = utc_now_naive() - timedelta(hours=1)
    row.created_at = row.updated_at = earlier
    db.add(row)
    db.commit()

    edited = apply(db, resources.update_resource, row, title="Revised overview", visibility=REGISTRANTS,
                   url="http://example.com/v2", resource_type=AcademyResourceType.REFERENCE, description=None)

    assert edited.id == row.id
    assert [r.id for r in resource_rows(db)] == [row.id]
    assert (edited.title, edited.visibility, edited.url, edited.resource_type, edited.description) == (
        "Revised overview", REGISTRANTS, "http://example.com/v2", AcademyResourceType.REFERENCE, None)
    assert (edited.status, edited.sort_order, edited.session_id) == (DRAFT, 0, None)
    assert edited.created_by_id == operator.id
    assert edited.created_at == earlier
    assert edited.updated_at > earlier


def test_update_can_move_a_resource_between_event_and_session_level(db, event, event_session, operator):
    row = create(db, event, operator)
    scoped = apply(db, resources.update_resource, row, session_id=event_session.id)
    assert (scoped.event_id, scoped.session_id) == (event.id, event_session.id)
    unscoped = apply(db, resources.update_resource, row, session_id=None)
    assert (unscoped.event_id, unscoped.session_id) == (event.id, None)


def test_update_refuses_a_session_of_another_event(db, event, creator, operator):
    row = create(db, event, operator)
    other_session = make_session(db, make_event(db, creator), creator)
    with pytest.raises(ResourceEventMismatch):
        resources.update_resource(db, row.id, session_id=other_session.id)
    with pytest.raises(SessionNotFound):
        resources.update_resource(db, row.id, session_id=MISSING)
    db.rollback()
    assert reload(db, row).session_id is None


def test_update_validates_like_creation(db, event, operator):
    row = create(db, event, operator)
    with pytest.raises(InvalidResourceRequest):
        resources.update_resource(db, row.id, url="javascript:alert(1)")
    with pytest.raises(InvalidResourceRequest):
        resources.update_resource(db, row.id, title=" ")
    db.rollback()
    assert reload(db, row).url == "https://docs.example.com/overview"


def test_published_resource_can_be_edited_and_stays_published(db, event, operator):
    row = apply(db, resources.publish_resource, create(db, event, operator))
    assert apply(db, resources.update_resource, row, title="Fixed typo").status == PUBLISHED


def test_unknown_resource_is_reported(db):
    for action in (resources.get_resource, resources.update_resource, resources.publish_resource,
                   resources.archive_resource, resources.restore_resource):
        with pytest.raises(ResourceNotFound):
            action(db, MISSING)


# --- Lifecycle ------------------------------------------------------------------------------------

def test_draft_is_published_then_archived_then_restored_to_draft(db, event, operator):
    row = create(db, event, operator)
    assert row.status == DRAFT
    assert apply(db, resources.publish_resource, row).status == PUBLISHED
    assert apply(db, resources.archive_resource, row).status == ARCHIVED
    assert apply(db, resources.restore_resource, row).status == DRAFT
    assert apply(db, resources.publish_resource, row).status == PUBLISHED
    assert [r.id for r in resource_rows(db)] == [row.id]


def test_draft_can_be_archived_without_being_published(db, event, operator):
    assert apply(db, resources.archive_resource, create(db, event, operator)).status == ARCHIVED


@pytest.mark.parametrize("status, action", [
    (PUBLISHED, resources.publish_resource),
    (ARCHIVED, resources.publish_resource),
    (ARCHIVED, resources.archive_resource),
    (DRAFT, resources.restore_resource),
    (PUBLISHED, resources.restore_resource),
])
def test_invalid_lifecycle_transitions_are_rejected(db, event, operator, status, action):
    row = create(db, event, operator)
    row.status = status
    add(db, row)
    with pytest.raises(InvalidResourceTransition):
        action(db, row.id)
    db.rollback()
    assert reload(db, row).status == status


def test_archived_resource_cannot_be_edited(db, event, operator):
    row = apply(db, resources.archive_resource, create(db, event, operator))
    with pytest.raises(InvalidResourceTransition):
        resources.update_resource(db, row.id, title="Changed")
    db.rollback()
    assert reload(db, row).title == "Programme overview"


# --- Event state ----------------------------------------------------------------------------------

@pytest.mark.parametrize("status, fields", [
    (AcademyEventStatus.DRAFT, {}),
    (AcademyEventStatus.PUBLISHED, {"published_at": START}),
    (AcademyEventStatus.COMPLETED, {"published_at": START, "completed_at": START}),
])
def test_resources_are_attached_to_draft_published_and_completed_events(db, creator, operator, status, fields):
    finished = make_event(db, creator, status=status, **fields)
    row = create(db, finished, operator, resource_type=AcademyResourceType.RECORDING)
    assert apply(db, resources.publish_resource, row).status == PUBLISHED


def test_resources_of_a_cancelled_event_are_read_only(db, event, event_session, operator):
    row = create(db, event, operator)
    academy_events.publish_event(db, event.id, actor_id=operator.id)
    academy_events.cancel_event(db, event.id, actor_id=operator.id, reason="Host unavailable")
    db.commit()

    with pytest.raises(EventResourcesReadOnly):
        create(db, event, operator)
    for action in (resources.update_resource, resources.publish_resource, resources.archive_resource):
        with pytest.raises(EventResourcesReadOnly):
            action(db, row.id)
    db.rollback()
    assert [(r.id, r.status) for r in resource_rows(db)] == [(row.id, DRAFT)]
    assert resources.get_resource(db, row.id).id == row.id  # still readable
