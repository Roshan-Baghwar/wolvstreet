"""Academy V2 persistence foundation: the structural invariants the database
itself enforces (Academy spec §7–§12, BR-5, BR-16, BR-19, BR-30, BR-33).

Workflow rules (capacity, registration windows, lifecycle transitions,
attendance only for CONFIRMED registrations) belong to the Academy services and
are not tested here. PostgreSQL enforcement of the same constraints is covered
by tests/test_postgres_migrations.py.
"""
import ast
from datetime import datetime, timedelta
from pathlib import Path
import uuid

import pytest
from sqlalchemy import event as sa_event, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import (
    AcademyAttendanceAuditAction,
    AcademyAttendanceMethod,
    AcademyAttendanceStatus,
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipant,
    AcademyParticipantStatus,
    AcademyParticipationPolicy,
    AcademyRegistration,
    AcademyRegistrationActor,
    AcademyRegistrationSource,
    AcademyRegistrationStatus,
    AcademyResource,
    AcademyResourceStatus,
    AcademyResourceType,
    AcademyResourceVisibility,
    AcademySessionAttendance,
    AcademySessionStatus,
    UserAccount,
)


BACKEND = Path(__file__).resolve().parents[1]
START = datetime(2026, 10, 3, 4, 30)  # naive UTC (10:00 Asia/Kolkata)
MISSING = uuid.UUID(int=1)  # an id no row carries


@pytest.fixture()
def session():
    engine = create_engine("sqlite://")

    @sa_event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


def add(db: Session, *rows):
    db.add_all(rows)
    db.commit()
    for row in rows:
        db.refresh(row)
    return rows[0] if len(rows) == 1 else rows


def rejected(db: Session, *rows):
    db.add_all(rows)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def make_user(db: Session, email: str = "person@example.com") -> UserAccount:
    return add(db, UserAccount(email=email, hashed_password="hash", full_name=email.split("@")[0]))


def make_event(operator: UserAccount, slug: str = "risk-management-weekend", **fields) -> AcademyEvent:
    values = dict(
        slug=slug, title="Risk Management Weekend", event_type=AcademyEventType.WEEKEND_BOOTCAMP,
        delivery_mode=AcademyDeliveryMode.ONLINE, timezone="Asia/Kolkata",
        created_by_id=operator.id, updated_by_id=operator.id,
    )
    return AcademyEvent(**(values | fields))


def make_session(event: AcademyEvent, operator: UserAccount, starts_at: datetime = START, **fields) -> AcademyEventSession:
    values = dict(
        event_id=event.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=3),
        delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=operator.id, updated_by_id=operator.id,
    )
    return AcademyEventSession(**(values | fields))


def confirmed(event: AcademyEvent, participant: AcademyParticipant, **fields) -> AcademyRegistration:
    values = dict(
        event_id=event.id, participant_id=participant.id, status=AcademyRegistrationStatus.CONFIRMED,
        source=AcademyRegistrationSource.SELF_SERVICE, confirmed_at=START - timedelta(days=1),
    )
    return AcademyRegistration(**(values | fields))


@pytest.fixture()
def world(session):
    """An operator, a published event with two sessions, and a confirmed participant."""
    operator = make_user(session, "admin@example.com")
    member = make_user(session, "member@example.com")
    event = add(session, make_event(operator, status=AcademyEventStatus.PUBLISHED,
                                    published_at=START - timedelta(days=7), capacity=30))
    first, second = add(session, make_session(event, operator), make_session(event, operator, START + timedelta(days=1)))
    participant = add(session, AcademyParticipant(user_id=member.id))
    registration = add(session, confirmed(event, participant))
    return dict(operator=operator, member=member, event=event, sessions=(first, second),
                participant=participant, registration=registration)


# --- Vocabulary -----------------------------------------------------------------------------------

def test_academy_enums_carry_exactly_the_specified_states():
    names = lambda enum: [member.name for member in enum]  # noqa: E731
    assert names(AcademyEventType) == ["OPEN_SESSION", "WORKSHOP", "WEEKEND_BOOTCAMP", "INTENSIVE_BOOTCAMP",
                                       "OTHER_PROGRAMME"]
    assert names(AcademyEventStatus) == ["DRAFT", "PUBLISHED", "CANCELLED", "COMPLETED"]
    assert names(AcademyDeliveryMode) == ["ONLINE", "PHYSICAL", "HYBRID"]
    assert names(AcademySessionStatus) == ["SCHEDULED", "COMPLETED", "CANCELLED"]
    # No PENDING/approval state (spec §9.4); no EXCUSED/LATE carried over from legacy attendance (§10.3).
    assert names(AcademyRegistrationStatus) == ["CONFIRMED", "WAITLISTED", "CANCELLED"]
    assert names(AcademyRegistrationSource) == ["SELF_SERVICE", "ADMIN"]
    assert names(AcademyRegistrationActor) == ["PARTICIPANT", "ADMIN"]
    assert names(AcademyAttendanceStatus) == ["ATTENDED", "PARTIAL", "ABSENT"]
    assert names(AcademyAttendanceMethod) == ["MANUAL"]  # IMPORTED / CHECK_IN are reserved, not built
    assert names(AcademyAttendanceAuditAction) == ["CORRECTED"]  # the first recording is not audited (BR-30)
    assert names(AcademyParticipantStatus) == ["ACTIVE", "SUSPENDED"]
    assert names(AcademyResourceVisibility) == ["PUBLIC", "REGISTRANTS"]
    assert names(AcademyResourceStatus) == ["DRAFT", "PUBLISHED", "ARCHIVED"]
    assert names(AcademyResourceType) == ["DOCUMENT", "PRESENTATION", "RECORDING", "WORKSHEET", "EXERCISE",
                                          "REFERENCE", "LINK"]
    assert names(AcademyParticipationPolicy) == ["ACADEMY_PARTICIPATION"]  # the V1 shared policy (§9.9.2)


# --- Participants ---------------------------------------------------------------------------------

def test_participant_is_an_academy_record_over_the_canonical_identity(session):
    user = make_user(session)
    participant = add(session, AcademyParticipant(user_id=user.id))
    assert participant.status == AcademyParticipantStatus.ACTIVE
    columns = set(AcademyParticipant.__table__.columns.keys())
    assert not columns & {"email", "full_name", "hashed_password", "password", "role", "phone"}


def test_one_participant_per_user_account(session):
    user = make_user(session)
    add(session, AcademyParticipant(user_id=user.id))
    rejected(session, AcademyParticipant(user_id=user.id))


def test_participant_requires_an_existing_user_account(session):
    rejected(session, AcademyParticipant(user_id=MISSING))


def test_suspension_records_when_why_and_by_whom(session):
    operator, member = make_user(session, "admin@example.com"), make_user(session)
    rejected(session, AcademyParticipant(user_id=member.id, status=AcademyParticipantStatus.SUSPENDED))
    add(session, AcademyParticipant(user_id=member.id, status=AcademyParticipantStatus.SUSPENDED,
                                    suspended_at=START, suspended_reason="Conduct", suspended_by_id=operator.id))


# --- Events and sessions --------------------------------------------------------------------------

def test_valid_event_defaults_to_an_unlimited_draft_without_waitlist(session):
    operator = make_user(session)
    event = add(session, make_event(operator))
    assert event.status == AcademyEventStatus.DRAFT
    assert event.capacity is None and event.waitlist_enabled is False
    for event_type in AcademyEventType:
        add(session, make_event(operator, slug=f"event-{event_type.name.lower()}", event_type=event_type))


def test_event_slugs_are_unique(session):
    operator = make_user(session)
    add(session, make_event(operator))
    rejected(session, make_event(operator))


@pytest.mark.parametrize("fields", [
    {"capacity": 0},
    {"registration_opens_at": START, "registration_closes_at": START},
    {"status": AcademyEventStatus.PUBLISHED},
    {"status": AcademyEventStatus.CANCELLED, "published_at": START, "cancelled_at": START},
    {"status": AcademyEventStatus.COMPLETED, "published_at": START},
])
def test_event_rejects_inconsistent_state(session, fields):
    rejected(session, make_event(make_user(session), **fields))


def test_event_coverage_is_nullable_and_online_only(session):
    """§9.9.2: an event is uncovered by default; the database refuses a covered
    physical or hybrid event, behind the service rule."""
    operator = make_user(session)
    assert add(session, make_event(operator)).participation_policy is None
    covered = AcademyParticipationPolicy.ACADEMY_PARTICIPATION
    add(session, make_event(operator, slug="covered-online", participation_policy=covered))
    for mode in (AcademyDeliveryMode.PHYSICAL, AcademyDeliveryMode.HYBRID):
        add(session, make_event(operator, slug=f"uncovered-{mode.value}", delivery_mode=mode))
        rejected(session, make_event(operator, slug=f"covered-{mode.value}", delivery_mode=mode,
                                     participation_policy=covered))


def test_event_requires_an_existing_operator(session):
    operator = make_user(session)
    rejected(session, make_event(operator, created_by_id=MISSING))


def test_event_owns_its_sessions_in_schedule_order(world, session):
    event = world["event"]
    session.refresh(event)
    assert [s.id for s in event.sessions] == [s.id for s in world["sessions"]]
    assert all(s.event.id == event.id and s.status == AcademySessionStatus.SCHEDULED for s in event.sessions)


def test_session_requires_an_existing_event(session):
    operator = make_user(session)
    orphan = make_event(operator)  # never persisted
    rejected(session, make_session(orphan, operator))


def test_session_must_end_after_it_starts(session):
    operator = make_user(session)
    event = add(session, make_event(operator))
    rejected(session, make_session(event, operator, ends_at=START))


def test_cancelled_session_requires_a_reason(session):
    operator = make_user(session)
    event = add(session, make_event(operator))
    rejected(session, make_session(event, operator, status=AcademySessionStatus.CANCELLED))
    add(session, make_session(event, operator, status=AcademySessionStatus.CANCELLED, cancellation_reason="Host unwell"))


def test_deleting_a_never_registered_event_removes_its_sessions_and_resources(session):
    operator = make_user(session)
    event = add(session, make_event(operator))
    scheduled = add(session, make_session(event, operator))
    add(session, AcademyResource(event_id=event.id, session_id=scheduled.id, title="Slides", url="https://example.com/s",
                                 resource_type=AcademyResourceType.PRESENTATION,
                                 visibility=AcademyResourceVisibility.PUBLIC, created_by_id=operator.id))
    session.delete(event)
    session.commit()
    assert session.exec(select(AcademyEventSession)).all() == []
    assert session.exec(select(AcademyResource)).all() == []


def test_an_event_with_registrations_cannot_be_deleted(world, session):
    session.delete(world["event"])
    with pytest.raises(IntegrityError):
        session.commit()


# --- Registrations --------------------------------------------------------------------------------

def test_one_registration_per_participant_per_event(world, session):
    rejected(session, confirmed(world["event"], world["participant"]))
    waitlisted = AcademyRegistration(event_id=world["event"].id, participant_id=world["participant"].id,
                                     status=AcademyRegistrationStatus.WAITLISTED, waitlisted_at=START,
                                     source=AcademyRegistrationSource.ADMIN)
    rejected(session, waitlisted)


def test_a_participant_may_register_for_many_events_and_an_event_has_many_participants(world, session):
    operator = world["operator"]
    other_event = add(session, make_event(operator, slug="market-structure", status=AcademyEventStatus.PUBLISHED,
                                          published_at=START, event_type=AcademyEventType.OPEN_SESSION))
    other_participant = add(session, AcademyParticipant(user_id=make_user(session, "second@example.com").id))
    add(session, confirmed(other_event, world["participant"]), confirmed(world["event"], other_participant))


def test_registration_requires_existing_event_and_participant(world, session):
    rejected(session, confirmed(world["event"], world["participant"], event_id=MISSING))
    rejected(session, confirmed(world["event"], world["participant"], participant_id=MISSING))


@pytest.mark.parametrize("fields", [
    {"status": AcademyRegistrationStatus.CONFIRMED, "confirmed_at": None},
    {"status": AcademyRegistrationStatus.WAITLISTED, "confirmed_at": None},
    {"status": AcademyRegistrationStatus.CANCELLED, "cancelled_at": START},
    {"status": AcademyRegistrationStatus.CANCELLED, "cancelled_at": START, "cancelled_by": AcademyRegistrationActor.ADMIN},
])
def test_registration_status_requires_its_timestamp_and_actor(session, fields):
    user = make_user(session)
    event = add(session, make_event(user))
    participant = add(session, AcademyParticipant(user_id=user.id))
    rejected(session, confirmed(event, participant, **fields))


def test_cancelled_registration_is_reactivated_in_place(world, session):
    registration = world["registration"]
    registration.status = AcademyRegistrationStatus.CANCELLED
    registration.cancelled_at = START
    registration.cancelled_by = AcademyRegistrationActor.PARTICIPANT
    session.commit()

    registration.status = AcademyRegistrationStatus.CONFIRMED
    registration.confirmed_at = START + timedelta(hours=1)
    session.commit()
    assert session.exec(select(AcademyRegistration)).all() == [registration]
    assert registration.cancelled_at == START  # "when it last became CANCELLED" is retained


def test_admin_cancellation_names_the_administrator_and_a_reason(world, session):
    registration, operator_id = world["registration"], world["operator"].id

    def cancel_by_admin(**fields):
        registration.status = AcademyRegistrationStatus.CANCELLED
        registration.cancelled_at = START
        registration.cancelled_by = AcademyRegistrationActor.ADMIN
        for name, value in fields.items():
            setattr(registration, name, value)
        session.commit()

    with pytest.raises(IntegrityError):
        cancel_by_admin()
    session.rollback()
    with pytest.raises(IntegrityError):
        cancel_by_admin(cancelled_by_id=operator_id)
    session.rollback()
    cancel_by_admin(cancelled_by_id=operator_id, cancellation_reason="Duplicate identity")
    assert registration.status == AcademyRegistrationStatus.CANCELLED


# --- Attendance -----------------------------------------------------------------------------------

def attendance(world, session_row=None, registration=None, **fields) -> AcademySessionAttendance:
    session_row = session_row or world["sessions"][0]
    registration = registration or world["registration"]
    values = dict(event_id=session_row.event_id, session_id=session_row.id, registration_id=registration.id,
                  status=AcademyAttendanceStatus.ATTENDED, recorded_by_id=world["operator"].id)
    return AcademySessionAttendance(**(values | fields))


def test_attendance_is_recorded_per_session_per_registration(world, session):
    first, second = world["sessions"]
    add(session, attendance(world, first), attendance(world, second, status=AcademyAttendanceStatus.PARTIAL))
    rejected(session, attendance(world, first, status=AcademyAttendanceStatus.ABSENT))


def test_attendance_capture_method_is_manual_in_v1(world, session):
    defaulted = add(session, attendance(world))
    explicit = add(session, attendance(world, world["sessions"][1], method=AcademyAttendanceMethod.MANUAL))
    assert defaulted.method == explicit.method == AcademyAttendanceMethod.MANUAL
    stored = session.exec(text("SELECT DISTINCT method FROM academy_session_attendance")).all()
    assert stored == [("MANUAL",)]


def test_attendance_session_and_registration_must_share_an_event(world, session):
    operator = world["operator"]
    other_event = add(session, make_event(operator, slug="other", status=AcademyEventStatus.PUBLISHED,
                                          published_at=START))
    other_session = add(session, make_session(other_event, operator))
    other_registration = add(session, confirmed(other_event, world["participant"]))

    # The registration belongs to another event than the session.
    rejected(session, attendance(world, other_session, world["registration"]))
    rejected(session, attendance(world, world["sessions"][0], other_registration, event_id=other_event.id))
    # A consistent pair in the other event is fine.
    add(session, attendance(world, other_session, other_registration))


def test_attendance_requires_a_recording_operator(world, session):
    rejected(session, attendance(world, recorded_by_id=MISSING))


def test_recorded_attendance_protects_its_session_and_registration(world, session):
    add(session, attendance(world))
    session.delete(world["sessions"][0])
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
    session.delete(world["registration"])
    with pytest.raises(IntegrityError):
        session.commit()


# --- Resources ------------------------------------------------------------------------------------

def resource(world, **fields) -> AcademyResource:
    values = dict(event_id=world["event"].id, title="Position sizing worksheet", url="https://example.com/sheet",
                  resource_type=AcademyResourceType.WORKSHEET, visibility=AcademyResourceVisibility.REGISTRANTS,
                  created_by_id=world["operator"].id)
    return AcademyResource(**(values | fields))


def test_resources_belong_to_an_event_and_optionally_one_of_its_sessions(world, session):
    event_level = add(session, resource(world))
    session_level = add(session, resource(world, session_id=world["sessions"][1].id))
    assert event_level.session_id is None and event_level.status == AcademyResourceStatus.DRAFT
    assert session_level.session_id == world["sessions"][1].id


def test_session_resource_cannot_point_at_another_events_session(world, session):
    operator = world["operator"]
    other_event = add(session, make_event(operator, slug="other"))
    other_session = add(session, make_session(other_event, operator))
    rejected(session, resource(world, session_id=other_session.id))


@pytest.mark.parametrize("url", ["javascript:alert(1)", "ftp://example.com/file", "/internal/path", "example.com"])
def test_resources_are_external_web_links(world, session, url):
    rejected(session, resource(world, url=url))


# --- Boundaries -----------------------------------------------------------------------------------

def test_academy_models_depend_only_on_identity_foundation():
    tree = ast.parse((BACKEND / "app" / "models" / "academy.py").read_text(encoding="utf-8"))
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    assert {name for name in imported if name.startswith("app.")} == {"app.core.time"}
    references = {fk.column.table.name for table in SQLModel.metadata.tables.values()
                  if table.name.startswith("academy_") for fk in table.foreign_keys}
    assert references == {"useraccount", "academy_event", "academy_event_session", "academy_participant",
                          "academy_registration", "academy_session_attendance"}


def test_no_retired_legacy_academy_tables_are_declared():
    retired = {"student", "cohort", "enrollment", "product", "academyenrollmentterm", "academylifecycleevent",
               "academysession", "attendance", "billingorder", "payment", "legalconsent", "lead",
               "admissionappointment"}
    assert not retired & set(SQLModel.metadata.tables)
    academy_columns = {column.name for table in SQLModel.metadata.tables.values()
                       if table.name.startswith("academy_") for column in table.columns}
    assert not {name for name in academy_columns
                if any(term in name for term in ("price", "fee", "payment", "certificate", "score", "badge", "lab"))}


def test_every_schema_identifier_fits_postgresql():
    """PostgreSQL refuses identifiers longer than 63 bytes (SQLAlchemy raises
    IdentifierError when it emits the DDL), which SQLite never reports. Every
    named table, column, constraint and index must fit, so the limit is caught
    here and not only by the PostgreSQL migration job."""
    too_long = []
    for table in SQLModel.metadata.tables.values():
        names = [table.name, *(column.name for column in table.columns)]
        names += [constraint.name for constraint in table.constraints if isinstance(constraint.name, str)]
        names += [index.name for index in table.indexes if isinstance(index.name, str)]
        too_long += [name for name in names if len(name.encode()) > 63]
    assert too_long == []
