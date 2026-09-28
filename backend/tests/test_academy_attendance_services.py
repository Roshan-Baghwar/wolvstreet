"""Academy session attendance services (Academy spec §8.3, §10; BR-28–BR-30).

Each test drives a service, commits as a caller would, and checks the persisted
rows. The database constraints themselves are covered by test_academy_domain.py.
"""
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import event as sa_event
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.time import utc_now_naive
from app.models import (
    AcademyAttendanceMethod,
    AcademyAttendanceStatus,
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipant,
    AcademyRegistration,
    AcademyRegistrationSource,
    AcademyRegistrationStatus,
    AcademySessionAttendance,
    AcademySessionStatus,
    UserAccount,
)
from app.services import academy_attendance as attendance
from app.services import academy_events, academy_registrations
from app.services.academy_attendance import (
    AttendanceBeforeSessionStart,
    AttendanceEventMismatch,
    AttendanceNotFound,
    InvalidAttendanceRequest,
    RegistrationNotAttendable,
    SessionNotAttendable,
)
from app.services.academy_events import SessionNotFound
from app.services.academy_registrations import RegistrationNotFound

ATTENDED = AcademyAttendanceStatus.ATTENDED
PARTIAL = AcademyAttendanceStatus.PARTIAL
ABSENT = AcademyAttendanceStatus.ABSENT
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


def make_event(db: Session, creator: UserAccount) -> AcademyEvent:
    return add(db, AcademyEvent(
        slug=f"event-{uuid.uuid4().hex[:8]}", title="Understanding Market Structure",
        event_type=AcademyEventType.OPEN_SESSION, delivery_mode=AcademyDeliveryMode.ONLINE,
        timezone="Asia/Kolkata", status=AcademyEventStatus.PUBLISHED, published_at=utc_now_naive() - timedelta(days=2),
        created_by_id=creator.id, updated_by_id=creator.id,
    ))


def make_session(db: Session, event: AcademyEvent, creator: UserAccount, *, starts_in=timedelta(hours=-1),
                 **fields) -> AcademyEventSession:
    """A session of ``event``; by default it started an hour ago."""
    starts_at = utc_now_naive() + starts_in
    values = dict(
        event_id=event.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=2),
        delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=creator.id, updated_by_id=creator.id,
    )
    return add(db, AcademyEventSession(**(values | fields)))


def make_registration(db: Session, event: AcademyEvent,
                      status=AcademyRegistrationStatus.CONFIRMED) -> AcademyRegistration:
    participant = add(db, AcademyParticipant(user_id=make_user(db).id))
    now = utc_now_naive()
    fields = {
        AcademyRegistrationStatus.CONFIRMED: dict(confirmed_at=now),
        AcademyRegistrationStatus.WAITLISTED: dict(waitlisted_at=now),
        AcademyRegistrationStatus.CANCELLED: dict(confirmed_at=now, cancelled_at=now, cancelled_by="participant"),
    }[status]
    return add(db, AcademyRegistration(event_id=event.id, participant_id=participant.id, status=status,
                                       source=AcademyRegistrationSource.ADMIN, **fields))


@pytest.fixture()
def event(db, creator) -> AcademyEvent:
    return make_event(db, creator)


@pytest.fixture()
def started(db, event, creator) -> AcademyEventSession:
    return make_session(db, event, creator)


@pytest.fixture()
def confirmed(db, event) -> AcademyRegistration:
    return make_registration(db, event)


def record(db: Session, event_session, registration, operator, status=ATTENDED, **kwargs):
    row = attendance.record_attendance(db, event_session.id, registration.id, status=status, actor_id=operator.id,
                                       **kwargs)
    db.commit()
    return reload(db, row)


def attendance_rows(db: Session) -> list[AcademySessionAttendance]:
    db.expire_all()
    return list(db.exec(select(AcademySessionAttendance)))


# --- Recording ------------------------------------------------------------------------------------

@pytest.mark.parametrize("status", [ATTENDED, PARTIAL, ABSENT])
def test_attendance_is_recorded_for_a_confirmed_registration(db, event, started, confirmed, operator, status):
    before = utc_now_naive()
    row = record(db, started, confirmed, operator, status)

    assert row.status == status
    assert (row.event_id, row.session_id, row.registration_id) == (event.id, started.id, confirmed.id)
    assert row.method == AcademyAttendanceMethod.MANUAL
    assert row.recorded_by_id == operator.id
    assert before <= row.recorded_at <= utc_now_naive()
    assert row.notes is None


def test_status_given_as_its_value_is_accepted(db, started, confirmed, operator):
    assert record(db, started, confirmed, operator, "partial").status == PARTIAL


@pytest.mark.parametrize("status", ["present", "excused", "late", None])
def test_unknown_attendance_status_is_rejected(db, started, confirmed, operator, status):
    with pytest.raises(InvalidAttendanceRequest):
        attendance.record_attendance(db, started.id, confirmed.id, status=status, actor_id=operator.id)
    assert attendance_rows(db) == []


def test_attendance_can_be_recorded_for_a_completed_session(db, started, confirmed, operator):
    academy_events.complete_session(db, started.id, actor_id=operator.id)
    db.commit()
    assert record(db, started, confirmed, operator).status == ATTENDED


# --- Registration eligibility ---------------------------------------------------------------------

@pytest.mark.parametrize("status", [AcademyRegistrationStatus.WAITLISTED, AcademyRegistrationStatus.CANCELLED])
def test_only_confirmed_registrations_receive_attendance(db, event, started, operator, status):
    registration = make_registration(db, event, status)
    with pytest.raises(RegistrationNotAttendable):
        attendance.record_attendance(db, started.id, registration.id, status=ATTENDED, actor_id=operator.id)
    assert attendance_rows(db) == []


def test_unknown_registration_is_reported_without_creating_anything(db, started, operator):
    with pytest.raises(RegistrationNotFound):
        attendance.record_attendance(db, started.id, MISSING, status=ATTENDED, actor_id=operator.id)
    db.expire_all()
    assert attendance_rows(db) == []
    assert db.exec(select(AcademyRegistration)).all() == []
    assert db.exec(select(AcademyParticipant)).all() == []


# --- Session eligibility --------------------------------------------------------------------------

def test_unknown_session_is_reported(db, confirmed, operator):
    with pytest.raises(SessionNotFound):
        attendance.record_attendance(db, MISSING, confirmed.id, status=ATTENDED, actor_id=operator.id)
    assert attendance_rows(db) == []


def test_cancelled_session_refuses_attendance(db, started, confirmed, operator):
    academy_events.cancel_session(db, started.id, actor_id=operator.id, reason="Host unavailable")
    db.commit()
    with pytest.raises(SessionNotAttendable):
        attendance.record_attendance(db, started.id, confirmed.id, status=ATTENDED, actor_id=operator.id)
    assert attendance_rows(db) == []


def test_attendance_before_the_session_starts_is_refused(db, event, creator, confirmed, operator):
    upcoming = make_session(db, event, creator, starts_in=timedelta(minutes=5))
    with pytest.raises(AttendanceBeforeSessionStart):
        attendance.record_attendance(db, upcoming.id, confirmed.id, status=ATTENDED, actor_id=operator.id)
    assert attendance_rows(db) == []


def test_attendance_is_accepted_once_the_session_has_started(db, event, creator, confirmed, operator):
    just_started = make_session(db, event, creator, starts_in=timedelta(seconds=-1))
    assert record(db, just_started, confirmed, operator).session_id == just_started.id


# --- Event ownership ------------------------------------------------------------------------------

def test_registration_of_another_event_is_refused_before_persistence(db, creator, started, operator):
    other_event = make_event(db, creator)
    foreign = make_registration(db, other_event)
    statements: list[str] = []
    sa_event.listen(db.get_bind(), "before_cursor_execute",
                    lambda _c, _cur, sql, *_args: statements.append(sql))

    with pytest.raises(AttendanceEventMismatch):
        attendance.record_attendance(db, started.id, foreign.id, status=ATTENDED, actor_id=operator.id)
    assert not any(sql.lstrip().upper().startswith("INSERT") for sql in statements)
    assert attendance_rows(db) == []


# --- Corrections ----------------------------------------------------------------------------------

def test_recording_again_updates_the_same_row(db, started, confirmed, operator, creator):
    first = record(db, started, confirmed, operator, ATTENDED)
    corrected = record(db, started, confirmed, creator, PARTIAL)
    again = record(db, started, confirmed, operator, ABSENT)

    assert corrected.id == first.id == again.id
    assert again.status == ABSENT
    assert [row.id for row in attendance_rows(db)] == [first.id]


def test_correction_keeps_the_original_recording_and_moves_updated_at(db, started, confirmed, operator, creator):
    first = record(db, started, confirmed, operator, ATTENDED)
    earlier = utc_now_naive() - timedelta(hours=1)
    first.recorded_at = first.updated_at = earlier
    db.add(first)
    db.commit()

    corrected = record(db, started, confirmed, creator, PARTIAL)

    assert corrected.recorded_at == earlier
    assert corrected.recorded_by_id == operator.id
    assert corrected.updated_at > earlier
    assert corrected.method == AcademyAttendanceMethod.MANUAL


def test_each_session_of_a_registration_has_its_own_row(db, event, creator, started, confirmed, operator):
    second = make_session(db, event, creator, starts_in=timedelta(minutes=-10))
    record(db, started, confirmed, operator, ATTENDED)
    record(db, second, confirmed, operator, ABSENT)

    rows = {row.session_id: row.status for row in attendance_rows(db)}
    assert rows == {started.id: ATTENDED, second.id: ABSENT}


def test_existing_row_is_corrected_when_a_concurrent_insert_wins(db, started, confirmed, operator, monkeypatch):
    """The lookup misses (a competing transaction had not committed yet); the
    unique constraint then rejects the insert and the winner's row is updated."""
    winner = record(db, started, confirmed, operator, ATTENDED)
    real_find = attendance.find_attendance
    calls = []

    def stale_first_lookup(*args):
        calls.append(args)
        return None if len(calls) == 1 else real_find(*args)

    monkeypatch.setattr(attendance, "find_attendance", stale_first_lookup)

    row = attendance.record_attendance(db, started.id, confirmed.id, status=ABSENT, actor_id=operator.id)
    db.commit()

    assert len(calls) == 2
    assert row.id == winner.id
    assert [(r.id, r.status) for r in attendance_rows(db)] == [(winner.id, ABSENT)]


# --- Notes ----------------------------------------------------------------------------------------

def test_notes_are_stored_trimmed_and_kept_when_omitted(db, started, confirmed, operator):
    assert record(db, started, confirmed, operator, PARTIAL, notes="  Joined 30 min late  ").notes \
        == "Joined 30 min late"
    assert record(db, started, confirmed, operator, ATTENDED).notes == "Joined 30 min late"


@pytest.mark.parametrize("notes", [None, "", "   "])
def test_notes_can_be_cleared(db, started, confirmed, operator, notes):
    record(db, started, confirmed, operator, notes="Left early")
    assert record(db, started, confirmed, operator, notes=notes).notes is None


def test_notes_longer_than_500_characters_are_rejected(db, started, confirmed, operator):
    assert record(db, started, confirmed, operator, notes="x" * 500).notes == "x" * 500
    with pytest.raises(InvalidAttendanceRequest):
        attendance.record_attendance(db, started.id, confirmed.id, status=ATTENDED, actor_id=operator.id,
                                     notes="x" * 501)


# --- Lookups and history --------------------------------------------------------------------------

def test_attendance_is_found_by_pair_and_by_id(db, started, confirmed, operator):
    assert attendance.find_attendance(db, started.id, confirmed.id) is None  # "not recorded", not ABSENT
    row = record(db, started, confirmed, operator)

    assert attendance.find_attendance(db, started.id, confirmed.id).id == row.id
    assert attendance.get_attendance(db, row.id).id == row.id
    with pytest.raises(AttendanceNotFound):
        attendance.get_attendance(db, MISSING)


def test_cancelling_the_registration_keeps_its_attendance(db, started, confirmed, operator):
    row = record(db, started, confirmed, operator, PARTIAL, notes="Left at the break")
    academy_registrations.admin_cancel_registration(db, confirmed.id, actor_id=operator.id, reason="Withdrew")
    db.commit()

    kept = reload(db, row)
    assert (kept.status, kept.notes, kept.recorded_by_id) == (PARTIAL, "Left at the break", operator.id)
    assert reload(db, confirmed).status == AcademyRegistrationStatus.CANCELLED
    # ... and, no longer CONFIRMED, it takes no new attendance.
    with pytest.raises(RegistrationNotAttendable):
        attendance.record_attendance(db, started.id, confirmed.id, status=ATTENDED, actor_id=operator.id)


def test_cancelled_session_keeps_attendance_recorded_before(db, started, confirmed, operator):
    row = record(db, started, confirmed, operator)
    academy_events.cancel_session(db, started.id, actor_id=operator.id, reason="Stopped early")
    db.commit()
    assert reload(db, row).status == ATTENDED
    assert reload(db, started).status == AcademySessionStatus.CANCELLED
