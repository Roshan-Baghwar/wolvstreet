"""Academy operational reporting services (Academy spec §9.5, §10, §18.7; BR-19, BR-29, BR-31).

Rows are persisted directly, as the other Academy services would leave them,
so each test states exactly the domain state it reports on. The services that
create that state are covered by their own test files.
"""
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import event as sa_event
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.time import utc_now_naive
from app.models import (
    AcademyAttendanceStatus,
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipant,
    AcademyRegistration,
    AcademyRegistrationActor,
    AcademyRegistrationSource,
    AcademyRegistrationStatus,
    AcademySessionAttendance,
    AcademySessionStatus,
    UserAccount,
)
from app.services import academy_reporting as reporting
from app.services.academy_events import EventNotFound, SessionNotFound

CONFIRMED = AcademyRegistrationStatus.CONFIRMED
WAITLISTED = AcademyRegistrationStatus.WAITLISTED
CANCELLED = AcademyRegistrationStatus.CANCELLED
ATTENDED = AcademyAttendanceStatus.ATTENDED
PARTIAL = AcademyAttendanceStatus.PARTIAL
ABSENT = AcademyAttendanceStatus.ABSENT
MISSING = uuid.UUID(int=1)


@pytest.fixture()
def engine():
    engine = create_engine("sqlite://")

    @sa_event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db(engine):
    with Session(engine) as session:
        yield session


def add(db: Session, row):
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def make_user(db: Session) -> UserAccount:
    return add(db, UserAccount(email=f"{uuid.uuid4().hex[:8]}@example.com", hashed_password="hash",
                               full_name="Asha Rao"))


@pytest.fixture()
def creator(db) -> UserAccount:
    return make_user(db)


def make_event(db: Session, creator: UserAccount, *, status=AcademyEventStatus.PUBLISHED, **fields) -> AcademyEvent:
    now = utc_now_naive()
    values = dict(
        slug=f"event-{uuid.uuid4().hex[:8]}", title="Understanding Market Structure",
        event_type=AcademyEventType.OPEN_SESSION, delivery_mode=AcademyDeliveryMode.ONLINE,
        timezone="Asia/Kolkata", status=status, created_by_id=creator.id, updated_by_id=creator.id,
    )
    if status != AcademyEventStatus.DRAFT:
        values["published_at"] = now - timedelta(days=2)
    if status == AcademyEventStatus.CANCELLED:
        values.update(cancelled_at=now, cancellation_reason="Host unavailable")
    if status == AcademyEventStatus.COMPLETED:
        values["completed_at"] = now
    return add(db, AcademyEvent(**(values | fields)))


def make_session(db: Session, event: AcademyEvent, creator: UserAccount, *, starts_in=timedelta(hours=-3),
                 **fields) -> AcademyEventSession:
    starts_at = utc_now_naive() + starts_in
    values = dict(
        event_id=event.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=2),
        delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=creator.id, updated_by_id=creator.id,
    )
    return add(db, AcademyEventSession(**(values | fields)))


def make_registration(db: Session, event: AcademyEvent, status=CONFIRMED) -> AcademyRegistration:
    participant = add(db, AcademyParticipant(user_id=make_user(db).id))
    now = utc_now_naive()
    fields = {
        CONFIRMED: dict(confirmed_at=now),
        WAITLISTED: dict(waitlisted_at=now),
        CANCELLED: dict(confirmed_at=now, cancelled_at=now, cancelled_by=AcademyRegistrationActor.PARTICIPANT),
    }[status]
    return add(db, AcademyRegistration(event_id=event.id, participant_id=participant.id, status=status,
                                       source=AcademyRegistrationSource.ADMIN, **fields))


def make_registrations(db: Session, event: AcademyEvent, confirmed=0, waitlisted=0, cancelled=0):
    return ([make_registration(db, event, CONFIRMED) for _ in range(confirmed)],
            [make_registration(db, event, WAITLISTED) for _ in range(waitlisted)],
            [make_registration(db, event, CANCELLED) for _ in range(cancelled)])


def mark(db: Session, event_session: AcademyEventSession, registration: AcademyRegistration, status, creator):
    add(db, AcademySessionAttendance(event_id=event_session.event_id, session_id=event_session.id,
                                     registration_id=registration.id, status=status, recorded_by_id=creator.id))


def set_status(db: Session, registration: AcademyRegistration, status) -> None:
    """Move a registration that already has attendance to another status (§10.4 keeps its attendance)."""
    now = utc_now_naive()
    registration.status = status
    if status == CANCELLED:
        registration.cancelled_at, registration.cancelled_by = now, AcademyRegistrationActor.PARTICIPANT
    if status == WAITLISTED:
        registration.waitlisted_at = now
    add(db, registration)


def counts(summary) -> dict:
    return {field: getattr(summary, field)
            for field in ("confirmed_registrations", "recorded", "attended", "partial", "absent", "not_recorded")}


# --- Registration summary -------------------------------------------------------------------------

def test_event_with_no_registrations(db, creator):
    event = make_event(db, creator, capacity=10)
    summary = reporting.get_event_registration_summary(db, event.id)
    assert summary == reporting.EventRegistrationSummary(
        event_id=event.id, capacity=10, waitlist_enabled=False, total=0, confirmed=0, waitlisted=0, cancelled=0,
        remaining_capacity=10, is_full=False,
    )


def test_unlimited_capacity_reports_no_remaining_capacity_and_is_never_full(db, creator):
    event = make_event(db, creator)  # capacity NULL
    make_registrations(db, event, confirmed=25, cancelled=2)
    summary = reporting.get_event_registration_summary(db, event.id)
    assert summary.capacity is None and summary.remaining_capacity is None and summary.is_full is False
    assert (summary.total, summary.confirmed, summary.cancelled) == (27, 25, 2)


def test_finite_capacity_counts_each_status_and_only_confirmed_uses_capacity(db, creator):
    event = make_event(db, creator, capacity=5, waitlist_enabled=True)
    make_registrations(db, event, confirmed=3, waitlisted=4, cancelled=2)
    summary = reporting.get_event_registration_summary(db, event.id)
    assert (summary.total, summary.confirmed, summary.waitlisted, summary.cancelled) == (9, 3, 4, 2)
    # Waitlisted and cancelled registrations do not consume places (§9.5).
    assert summary.remaining_capacity == 2 and summary.is_full is False
    assert summary.waitlist_enabled is True


def test_event_at_capacity_is_full(db, creator):
    event = make_event(db, creator, capacity=2, waitlist_enabled=True)
    make_registrations(db, event, confirmed=2, waitlisted=1)
    summary = reporting.get_event_registration_summary(db, event.id)
    assert summary.remaining_capacity == 0 and summary.is_full is True


def test_remaining_capacity_never_goes_negative(db, creator):
    # Not reachable through the services (BR-21, BR-25); reported as full, not negative, and not repaired.
    event = make_event(db, creator, capacity=3)
    make_registrations(db, event, confirmed=3)
    event.capacity = 2
    add(db, event)
    summary = reporting.get_event_registration_summary(db, event.id)
    assert (summary.confirmed, summary.remaining_capacity, summary.is_full) == (3, 0, True)
    assert len(db.exec(select(AcademyRegistration).where(AcademyRegistration.status == CONFIRMED)).all()) == 3


def test_registration_summary_is_scoped_to_the_event(db, creator):
    event, other = make_event(db, creator, capacity=4), make_event(db, creator)
    make_registrations(db, event, confirmed=1)
    make_registrations(db, other, confirmed=3, waitlisted=2, cancelled=1)
    summary = reporting.get_event_registration_summary(db, event.id)
    assert (summary.total, summary.confirmed, summary.remaining_capacity) == (1, 1, 3)


def test_registration_summary_of_a_missing_event(db):
    with pytest.raises(EventNotFound):
        reporting.get_event_registration_summary(db, MISSING)


# --- Session attendance summary -------------------------------------------------------------------

def test_session_with_all_attendance_states(db, creator):
    event = make_event(db, creator)
    session = make_session(db, event, creator)
    (a, b, c, d), _, _ = make_registrations(db, event, confirmed=4)
    mark(db, session, a, ATTENDED, creator)
    mark(db, session, b, ATTENDED, creator)
    mark(db, session, c, PARTIAL, creator)
    mark(db, session, d, ABSENT, creator)
    summary = reporting.get_session_attendance_summary(db, session.id)
    assert counts(summary) == dict(confirmed_registrations=4, recorded=4, attended=2, partial=1, absent=1,
                                   not_recorded=0)
    assert (summary.session_id, summary.event_id, summary.status) == (session.id, event.id, session.status)


def test_session_with_some_attendance_recorded(db, creator):
    event = make_event(db, creator)
    session = make_session(db, event, creator)
    (a, b, _, _, _), _, _ = make_registrations(db, event, confirmed=5)
    mark(db, session, a, PARTIAL, creator)
    mark(db, session, b, ABSENT, creator)
    assert counts(reporting.get_session_attendance_summary(db, session.id)) == dict(
        confirmed_registrations=5, recorded=2, attended=0, partial=1, absent=1, not_recorded=3)


def test_session_with_no_attendance_recorded(db, creator):
    event = make_event(db, creator)
    session = make_session(db, event, creator)
    make_registrations(db, event, confirmed=3, waitlisted=1)
    assert counts(reporting.get_session_attendance_summary(db, session.id)) == dict(
        confirmed_registrations=3, recorded=0, attended=0, partial=0, absent=0, not_recorded=3)


def test_session_with_zero_confirmed_registrations(db, creator):
    event = make_event(db, creator, capacity=1, waitlist_enabled=True)
    session = make_session(db, event, creator)
    make_registrations(db, event, waitlisted=2, cancelled=1)
    assert counts(reporting.get_session_attendance_summary(db, session.id)) == dict(
        confirmed_registrations=0, recorded=0, attended=0, partial=0, absent=0, not_recorded=0)


def test_cancelled_and_waitlisted_registrations_are_excluded_with_their_attendance(db, creator):
    event = make_event(db, creator, capacity=10, waitlist_enabled=True)
    session = make_session(db, event, creator)
    (kept, later_cancelled, later_waitlisted), _, _ = make_registrations(db, event, confirmed=3)
    for registration in (kept, later_cancelled, later_waitlisted):
        mark(db, session, registration, ATTENDED, creator)
    set_status(db, later_cancelled, CANCELLED)
    set_status(db, later_waitlisted, WAITLISTED)

    summary = reporting.get_session_attendance_summary(db, session.id)
    assert counts(summary) == dict(confirmed_registrations=1, recorded=1, attended=1, partial=0, absent=0,
                                   not_recorded=0)
    # History is retained, not cleaned up (§10.4).
    assert len(db.exec(select(AcademySessionAttendance)).all()) == 3


def test_attendance_is_counted_once_per_registration_and_only_for_its_session(db, creator):
    event = make_event(db, creator)
    first = make_session(db, event, creator, starts_in=timedelta(days=-2))
    second = make_session(db, event, creator)
    (a, b), _, _ = make_registrations(db, event, confirmed=2)
    mark(db, first, a, ATTENDED, creator)
    mark(db, first, b, ABSENT, creator)
    mark(db, second, a, PARTIAL, creator)
    other = make_event(db, creator)
    other_session = make_session(db, other, creator)
    (stranger,), _, _ = make_registrations(db, other, confirmed=1)
    mark(db, other_session, stranger, ATTENDED, creator)

    assert counts(reporting.get_session_attendance_summary(db, first.id)) == dict(
        confirmed_registrations=2, recorded=2, attended=1, partial=0, absent=1, not_recorded=0)
    assert counts(reporting.get_session_attendance_summary(db, second.id)) == dict(
        confirmed_registrations=2, recorded=1, attended=0, partial=1, absent=0, not_recorded=1)


def test_session_attendance_summary_of_a_missing_session(db):
    with pytest.raises(SessionNotFound):
        reporting.get_session_attendance_summary(db, MISSING)


# --- Event operational summary --------------------------------------------------------------------

def test_event_with_multiple_sessions_in_display_order(db, creator):
    event = make_event(db, creator, capacity=4, waitlist_enabled=True)
    late = make_session(db, event, creator, starts_in=timedelta(hours=-1), title="Day 2")
    early = make_session(db, event, creator, starts_in=timedelta(days=-1), title="Day 1",
                         status=AcademySessionStatus.COMPLETED)
    (a, b, c), _, _ = make_registrations(db, event, confirmed=3, waitlisted=2, cancelled=1)
    mark(db, early, a, ATTENDED, creator)
    mark(db, early, b, PARTIAL, creator)
    mark(db, early, c, ABSENT, creator)
    mark(db, late, a, ATTENDED, creator)

    summary = reporting.get_event_operational_summary(db, event.id)
    assert (summary.event_id, summary.slug, summary.title, summary.status) == (
        event.id, event.slug, event.title, AcademyEventStatus.PUBLISHED)
    assert summary.registrations == reporting.get_event_registration_summary(db, event.id)
    assert (summary.registrations.confirmed, summary.registrations.waitlisted,
            summary.registrations.remaining_capacity) == (3, 2, 1)
    assert summary.session_count == 2
    assert [s.title for s in summary.sessions] == ["Day 1", "Day 2"]
    assert summary.sessions == [reporting.get_session_attendance_summary(db, early.id),
                                reporting.get_session_attendance_summary(db, late.id)]
    assert counts(summary.sessions[0]) == dict(confirmed_registrations=3, recorded=3, attended=1, partial=1,
                                               absent=1, not_recorded=0)
    assert counts(summary.sessions[1]) == dict(confirmed_registrations=3, recorded=1, attended=1, partial=0,
                                               absent=0, not_recorded=2)


def test_event_with_sessions_and_no_registrations(db, creator):
    event = make_event(db, creator, capacity=20)
    make_session(db, event, creator)
    summary = reporting.get_event_operational_summary(db, event.id)
    assert (summary.registrations.total, summary.registrations.remaining_capacity) == (0, 20)
    assert [counts(s) for s in summary.sessions] == [dict(confirmed_registrations=0, recorded=0, attended=0,
                                                          partial=0, absent=0, not_recorded=0)]


def test_event_with_no_sessions(db, creator):
    event = make_event(db, creator, status=AcademyEventStatus.DRAFT)  # a DRAFT may have no session yet (BR-11)
    summary = reporting.get_event_operational_summary(db, event.id)
    assert summary.status == AcademyEventStatus.DRAFT
    assert summary.session_count == 0 and summary.sessions == []
    assert summary.registrations.total == 0


def test_cancelled_event_reports_its_retained_state(db, creator):
    event = make_event(db, creator, status=AcademyEventStatus.CANCELLED, capacity=5)
    started = make_session(db, event, creator, status=AcademySessionStatus.COMPLETED)
    cancelled = make_session(db, event, creator, starts_in=timedelta(days=3), status=AcademySessionStatus.CANCELLED,
                             cancellation_reason="Host unavailable")
    (a, b), _, _ = make_registrations(db, event, confirmed=2, cancelled=1)
    mark(db, started, a, ATTENDED, creator)

    summary = reporting.get_event_operational_summary(db, event.id)
    assert summary.status == AcademyEventStatus.CANCELLED
    assert (summary.registrations.confirmed, summary.registrations.cancelled) == (2, 1)
    by_id = {s.session_id: s for s in summary.sessions}
    assert by_id[started.id].status == AcademySessionStatus.COMPLETED and by_id[started.id].recorded == 1
    # A cancelled session is reported with its status; nothing is or can be recorded for it.
    assert by_id[cancelled.id].status == AcademySessionStatus.CANCELLED
    assert counts(by_id[cancelled.id]) == dict(confirmed_registrations=2, recorded=0, attended=0, partial=0,
                                                absent=0, not_recorded=2)


def test_completed_event_reports_final_attendance(db, creator):
    event = make_event(db, creator, status=AcademyEventStatus.COMPLETED)
    session = make_session(db, event, creator, status=AcademySessionStatus.COMPLETED)
    (a, b), _, _ = make_registrations(db, event, confirmed=2)
    mark(db, session, a, ATTENDED, creator)
    mark(db, session, b, ABSENT, creator)
    summary = reporting.get_event_operational_summary(db, event.id)
    assert summary.status == AcademyEventStatus.COMPLETED
    assert counts(summary.sessions[0]) == dict(confirmed_registrations=2, recorded=2, attended=1, partial=0,
                                               absent=1, not_recorded=0)


def test_operational_summary_of_a_missing_event(db):
    with pytest.raises(EventNotFound):
        reporting.get_event_operational_summary(db, MISSING)


def test_operational_summary_uses_a_fixed_number_of_queries(engine, db, creator):
    def query_count(event_id) -> int:
        statements = []
        listener = lambda *args: statements.append(args[2])  # noqa: E731 (conn, cursor, statement, ...)
        sa_event.listen(engine, "before_cursor_execute", listener)
        try:
            with Session(engine) as fresh:
                reporting.get_event_operational_summary(fresh, event_id)
        finally:
            sa_event.remove(engine, "before_cursor_execute", listener)
        return len(statements)

    small = make_event(db, creator)
    make_session(db, small, creator)
    make_registrations(db, small, confirmed=1)

    large = make_event(db, creator)
    sessions = [make_session(db, large, creator, starts_in=timedelta(hours=-i - 1)) for i in range(5)]
    confirmed, _, _ = make_registrations(db, large, confirmed=6, waitlisted=2, cancelled=2)
    for event_session in sessions:
        for registration in confirmed:
            mark(db, event_session, registration, ATTENDED, creator)

    # event, sessions, registration counts, attendance counts — however many sessions and rows.
    assert query_count(large.id) == query_count(small.id) == 4


def test_reports_are_read_only(engine, db, creator):
    event = make_event(db, creator, capacity=3, waitlist_enabled=True)
    session = make_session(db, event, creator)
    (a,), _, _ = make_registrations(db, event, confirmed=1, waitlisted=1, cancelled=1)
    mark(db, session, a, PARTIAL, creator)

    def snapshot():
        with Session(engine) as fresh:
            return [sorted(row.model_dump_json() for row in fresh.exec(select(model)))
                    for model in (AcademyEvent, AcademyEventSession, AcademyRegistration, AcademySessionAttendance)]

    before = snapshot()
    with Session(engine) as reader:
        reporting.get_event_registration_summary(reader, event.id)
        reporting.get_session_attendance_summary(reader, session.id)
        reporting.get_event_operational_summary(reader, event.id)
        assert not (reader.new or reader.dirty or reader.deleted)
    assert snapshot() == before
