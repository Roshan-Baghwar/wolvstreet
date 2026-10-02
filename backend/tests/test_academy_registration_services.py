"""Academy registration services (Academy spec §9; BR-4, BR-13, BR-19–BR-27).

Each test drives a service, commits as a caller would, and checks the persisted
rows. SQLite cannot lock rows, so the event-row lock is verified by the SQL the
service issues; the PostgreSQL tests at the end (opt-in, WOLVS_TEST_POSTGRES_URL)
prove that competing registrations are serialised and cannot overbook.
"""
import os
import threading
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import create_engine as sa_create_engine
from sqlalchemy import event as sa_event
from sqlalchemy.dialects import postgresql
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.time import utc_now_naive
from app.models import (
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipant,
    AcademyParticipantStatus,
    AcademyRegistration,
    AcademyRegistrationActor,
    AcademyRegistrationSource,
    AcademyRegistrationStatus,
    AcademySessionStatus,
    AccountStatus,
    UserAccount,
)
from app.services import academy_events
from app.services import academy_registrations as registrations
from app.services.academy_events import EventNotFound, InvalidCancellationRequest
from app.services.academy_participants import InactiveUser, ParticipantSuspended
from app.services.academy_registrations import (
    EventFull,
    EventNotRegistrable,
    InvalidRegistrationTransition,
    RegistrationClosed,
    RegistrationNotFound,
    RegistrationNotOpen,
)
from tests.identity_helpers import user_account

CONFIRMED = AcademyRegistrationStatus.CONFIRMED
WAITLISTED = AcademyRegistrationStatus.WAITLISTED
CANCELLED = AcademyRegistrationStatus.CANCELLED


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


def make_user(db: Session, **fields) -> UserAccount:
    values = dict(email=f"{uuid.uuid4().hex[:8]}@example.com", hashed_password="hash", full_name="Asha Rao")
    return add(db, user_account(**(values | fields)))


@pytest.fixture()
def creator(db) -> UserAccount:
    return make_user(db, full_name="Creator")


@pytest.fixture()
def operator(db) -> UserAccount:
    return make_user(db, full_name="Operator")


@pytest.fixture()
def user(db) -> UserAccount:
    return make_user(db)


def open_event(db: Session, creator: UserAccount, *, first_session_in=timedelta(days=7),
               **fields) -> AcademyEvent:
    """A PUBLISHED event whose default registration window is open now."""
    now = utc_now_naive()
    values = dict(
        slug=f"event-{uuid.uuid4().hex[:8]}", title="Understanding Market Structure",
        event_type=AcademyEventType.OPEN_SESSION, delivery_mode=AcademyDeliveryMode.ONLINE,
        timezone="Asia/Kolkata", status=AcademyEventStatus.PUBLISHED, published_at=now - timedelta(days=1),
        created_by_id=creator.id, updated_by_id=creator.id,
    )
    event = add(db, AcademyEvent(**(values | fields)))
    starts_at = now + first_session_in
    add(db, AcademyEventSession(
        event_id=event.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=2),
        delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=creator.id, updated_by_id=creator.id,
    ))
    return event


def rows(db: Session, event: AcademyEvent) -> list[AcademyRegistration]:
    db.expire_all()
    return list(db.exec(select(AcademyRegistration).where(AcademyRegistration.event_id == event.id)))


def reload(db: Session, row):
    db.expire_all()
    return db.get(type(row), row.id)


def participants_of(db: Session, user: UserAccount) -> list[AcademyParticipant]:
    return list(db.exec(select(AcademyParticipant).where(AcademyParticipant.user_id == user.id)))


def register(db: Session, event: AcademyEvent, user: UserAccount, **kwargs) -> AcademyRegistration:
    registration = registrations.register(db, event.id, user_id=user.id, **kwargs)
    db.commit()
    return reload(db, registration)


def fill(db: Session, event: AcademyEvent, count: int) -> list[AcademyRegistration]:
    return [register(db, event, make_user(db)) for _ in range(count)]


# --- Registration and participant creation ---------------------------------------------------------

def test_first_registration_creates_the_participant_and_a_confirmed_registration(db, creator, user):
    event = open_event(db, creator)
    before = utc_now_naive()

    registration = register(db, event, user)

    [participant] = participants_of(db, user)
    assert participant.status == AcademyParticipantStatus.ACTIVE
    assert registration.participant_id == participant.id and registration.event_id == event.id
    assert registration.status == CONFIRMED and registration.source == AcademyRegistrationSource.SELF_SERVICE
    assert registration.registered_at >= before - timedelta(seconds=1)
    assert registration.confirmed_at == registration.registered_at
    assert registration.waitlisted_at is None and registration.cancelled_at is None
    assert reload(db, event).updated_by_id == creator.id  # registering never touches the event


def test_second_event_reuses_the_participant(db, creator, user):
    first = register(db, open_event(db, creator), user)
    second = register(db, open_event(db, creator), user)
    assert first.participant_id == second.participant_id
    assert len(participants_of(db, user)) == 1


def test_admin_registration_records_its_source(db, creator, user):
    registration = register(db, open_event(db, creator), user, source=AcademyRegistrationSource.ADMIN)
    assert registration.status == CONFIRMED and registration.source == AcademyRegistrationSource.ADMIN


def test_disabled_account_cannot_register_or_become_a_participant(db, creator):
    user = make_user(db, status=AccountStatus.DEACTIVATED)
    event = open_event(db, creator)
    with pytest.raises(InactiveUser):
        registrations.register(db, event.id, user_id=user.id)
    db.commit()
    assert rows(db, event) == [] and participants_of(db, user) == []


def test_suspended_participant_cannot_register(db, creator, operator, user):
    add(db, AcademyParticipant(user_id=user.id, status=AcademyParticipantStatus.SUSPENDED,
                               suspended_at=utc_now_naive(), suspended_reason="Conduct",
                               suspended_by_id=operator.id))
    event = open_event(db, creator)
    with pytest.raises(ParticipantSuspended):
        registrations.register(db, event.id, user_id=user.id)
    assert rows(db, event) == []


def test_unknown_event_is_reported(db, user):
    with pytest.raises(EventNotFound):
        registrations.register(db, uuid.UUID(int=1), user_id=user.id)


# --- Eligibility: event status and registration window ---------------------------------------------

@pytest.mark.parametrize("fields", [
    dict(status=AcademyEventStatus.DRAFT, published_at=None),
    dict(status=AcademyEventStatus.CANCELLED, cancelled_at=utc_now_naive(), cancellation_reason="Host unavailable"),
    dict(status=AcademyEventStatus.COMPLETED, completed_at=utc_now_naive()),
], ids=["draft", "cancelled", "completed"])
def test_unpublished_or_terminal_event_refuses_registration(db, creator, user, fields):
    event = open_event(db, creator, **fields)
    with pytest.raises(EventNotRegistrable):
        registrations.register(db, event.id, user_id=user.id)
    db.commit()
    assert rows(db, event) == [] and participants_of(db, user) == []


def test_registration_before_the_window_opens_is_refused(db, creator, user):
    event = open_event(db, creator, registration_opens_at=utc_now_naive() + timedelta(days=1))
    with pytest.raises(RegistrationNotOpen):
        registrations.register(db, event.id, user_id=user.id)
    assert rows(db, event) == []


def test_registration_after_the_window_closes_is_refused(db, creator, user):
    now = utc_now_naive()
    event = open_event(db, creator, registration_opens_at=now - timedelta(days=2),
                       registration_closes_at=now - timedelta(days=1))
    with pytest.raises(RegistrationClosed):
        registrations.register(db, event.id, user_id=user.id)
    assert rows(db, event) == []


def test_explicit_window_is_honoured(db, creator, user):
    now = utc_now_naive()
    event = open_event(db, creator, registration_opens_at=now - timedelta(hours=1),
                       registration_closes_at=now + timedelta(hours=1))
    assert register(db, event, user).status == CONFIRMED


def test_default_window_closes_when_the_first_session_starts(db, creator, user):
    event = open_event(db, creator, first_session_in=-timedelta(minutes=5))
    with pytest.raises(RegistrationClosed):
        registrations.register(db, event.id, user_id=user.id)


def test_default_window_is_closed_without_a_live_session(db, creator, operator, user):
    event = open_event(db, creator)
    [session] = db.exec(select(AcademyEventSession).where(AcademyEventSession.event_id == event.id))
    academy_events.cancel_session(db, session.id, actor_id=operator.id, reason="Host unavailable")
    db.commit()
    with pytest.raises(RegistrationClosed):
        registrations.register(db, event.id, user_id=user.id)


# --- Capacity and waitlist -------------------------------------------------------------------------

def test_unlimited_capacity_confirms_everyone(db, creator):
    event = open_event(db, creator, capacity=None)
    assert {r.status for r in fill(db, event, 5)} == {CONFIRMED}


def test_capacity_confirms_until_full_then_refuses_without_a_waitlist(db, creator, user):
    event = open_event(db, creator, capacity=2)
    assert {r.status for r in fill(db, event, 2)} == {CONFIRMED}

    with pytest.raises(EventFull) as refused:
        registrations.register(db, event.id, user_id=user.id)
    db.commit()

    assert refused.value.code == "academy_event_full"
    assert len(rows(db, event)) == 2
    assert participants_of(db, user) == []  # a refused first registration creates no participant (BR-4)


def test_full_event_with_a_waitlist_waitlists(db, creator, user):
    event = open_event(db, creator, capacity=1, waitlist_enabled=True)
    fill(db, event, 1)

    registration = register(db, event, user)

    assert registration.status == WAITLISTED
    assert registration.waitlisted_at is not None and registration.confirmed_at is None
    assert registrations.confirmed_count(db, event.id) == 1


def test_waitlisted_and_cancelled_registrations_do_not_consume_capacity(db, creator, user):
    event = open_event(db, creator, capacity=2, waitlist_enabled=True)
    first, second = fill(db, event, 2)
    waitlisted = register(db, event, make_user(db))
    registrations.cancel_own_registration(db, first.id, user_id=participant_user(db, first))
    db.commit()

    assert registrations.confirmed_count(db, event.id) == 1
    assert waitlisted.status == WAITLISTED
    assert register(db, event, user).status == CONFIRMED  # the freed place is open (no auto-promotion)


# --- Duplicate registration (§9.6) -----------------------------------------------------------------

@pytest.mark.parametrize("capacity, expected", [(None, CONFIRMED), (1, WAITLISTED)])
def test_repeat_registration_returns_the_existing_row_unchanged(db, creator, user, capacity, expected):
    event = open_event(db, creator, capacity=capacity, waitlist_enabled=True)
    if capacity:
        fill(db, event, capacity)
    original = register(db, event, user)
    snapshot = (original.status, original.registered_at, original.confirmed_at, original.waitlisted_at,
                original.updated_at)

    again = register(db, event, user)

    assert again.id == original.id and again.status == expected
    assert (again.status, again.registered_at, again.confirmed_at, again.waitlisted_at,
            again.updated_at) == snapshot
    assert len([r for r in rows(db, event) if r.participant_id == original.participant_id]) == 1


def test_repeat_registration_is_idempotent_even_when_the_event_is_now_full(db, creator, user):
    event = open_event(db, creator, capacity=1)
    original = register(db, event, user)
    assert register(db, event, user).id == original.id


def test_re_registration_after_cancellation_reactivates_the_same_row(db, creator, user):
    event = open_event(db, creator)
    original = register(db, event, user)
    original_id, registered_at, first_confirmed_at = original.id, original.registered_at, original.confirmed_at
    registrations.cancel_own_registration(db, original.id, user_id=user.id, reason="Clash")
    db.commit()
    cancelled_at = reload(db, original).cancelled_at

    again = register(db, event, user)

    assert again.id == original_id and again.status == CONFIRMED
    assert again.registered_at == registered_at  # first registration instant is kept
    assert again.confirmed_at >= cancelled_at > first_confirmed_at
    assert again.cancelled_at == cancelled_at  # "when it last became CANCELLED"
    assert len(rows(db, event)) == 1


def test_re_registration_into_a_full_event_is_waitlisted_or_refused(db, creator, user):
    event = open_event(db, creator, capacity=1, waitlist_enabled=True)
    original = register(db, event, user)
    registrations.cancel_own_registration(db, original.id, user_id=user.id)
    db.commit()
    fill(db, event, 1)

    assert register(db, event, user).status == WAITLISTED

    no_waitlist = open_event(db, creator, capacity=1)
    mine = register(db, no_waitlist, user)
    registrations.cancel_own_registration(db, mine.id, user_id=user.id)
    db.commit()
    fill(db, no_waitlist, 1)
    with pytest.raises(EventFull):
        registrations.register(db, no_waitlist.id, user_id=user.id)
    assert reload(db, mine).status == CANCELLED


def test_cancelled_registration_is_not_reactivated_once_the_event_is_cancelled(db, creator, operator, user):
    event = open_event(db, creator)
    original = register(db, event, user)
    registrations.cancel_own_registration(db, original.id, user_id=user.id)
    academy_events.cancel_event(db, event.id, actor_id=operator.id, reason="Host unavailable")
    db.commit()
    with pytest.raises(EventNotRegistrable):
        registrations.register(db, event.id, user_id=user.id)
    assert reload(db, original).status == CANCELLED


# --- Cancellation ----------------------------------------------------------------------------------

def participant_user(db: Session, registration: AcademyRegistration) -> uuid.UUID:
    return db.get(AcademyParticipant, registration.participant_id).user_id


@pytest.mark.parametrize("capacity, status", [(None, CONFIRMED), (1, WAITLISTED)])
def test_participant_cancels_own_registration(db, creator, user, capacity, status):
    event = open_event(db, creator, capacity=capacity, waitlist_enabled=True)
    if capacity:
        fill(db, event, capacity)
    registration = register(db, event, user)
    assert registration.status == status
    before = utc_now_naive()

    registrations.cancel_own_registration(db, registration.id, user_id=user.id, reason="  Timing clash  ")
    db.commit()

    stored = reload(db, registration)
    assert stored.status == CANCELLED
    assert stored.cancelled_at >= before - timedelta(seconds=1)
    assert stored.cancelled_by == AcademyRegistrationActor.PARTICIPANT and stored.cancelled_by_id is None
    assert stored.cancellation_reason == "Timing clash"
    assert stored.registered_at == registration.registered_at  # history retained, row kept
    event_after = reload(db, event)
    assert event_after.status == AcademyEventStatus.PUBLISHED and event_after.updated_by_id == creator.id


def test_participant_cancellation_reason_is_optional(db, creator, user):
    registration = register(db, open_event(db, creator), user)
    registrations.cancel_own_registration(db, registration.id, user_id=user.id)
    db.commit()
    assert reload(db, registration).cancellation_reason is None


def test_admin_cancellation_records_the_administrator_and_requires_a_reason(db, creator, operator, user):
    registration = register(db, open_event(db, creator), user)
    for reason in (None, "  ", "x" * 501):
        with pytest.raises(InvalidCancellationRequest):
            registrations.admin_cancel_registration(db, registration.id, actor_id=operator.id, reason=reason)

    registrations.admin_cancel_registration(db, registration.id, actor_id=operator.id, reason="Conduct")
    db.commit()

    stored = reload(db, registration)
    assert stored.status == CANCELLED and stored.cancelled_by == AcademyRegistrationActor.ADMIN
    assert stored.cancelled_by_id == operator.id and stored.cancellation_reason == "Conduct"


def test_cancelled_registration_cannot_be_cancelled_again(db, creator, operator, user):
    registration = register(db, open_event(db, creator), user)
    registrations.cancel_own_registration(db, registration.id, user_id=user.id, reason="First")
    db.commit()
    first = reload(db, registration)

    with pytest.raises(InvalidRegistrationTransition):
        registrations.cancel_own_registration(db, registration.id, user_id=user.id)
    with pytest.raises(InvalidRegistrationTransition):
        registrations.admin_cancel_registration(db, registration.id, actor_id=operator.id, reason="Again")
    db.commit()

    stored = reload(db, registration)
    assert (stored.cancelled_at, stored.cancelled_by, stored.cancellation_reason) == (
        first.cancelled_at, AcademyRegistrationActor.PARTICIPANT, "First")


@pytest.mark.parametrize("terminal", ["cancel", "complete"])
def test_registration_of_a_finished_event_cannot_be_cancelled(db, creator, operator, user, terminal):
    event = open_event(db, creator)
    registration = register(db, event, user)
    if terminal == "cancel":
        academy_events.cancel_event(db, event.id, actor_id=operator.id, reason="Host unavailable")
    else:
        [session] = db.exec(select(AcademyEventSession).where(AcademyEventSession.event_id == event.id))
        session.status = AcademySessionStatus.COMPLETED
        db.add(session)
        academy_events.complete_event(db, event.id, actor_id=operator.id)
    db.commit()

    with pytest.raises(InvalidRegistrationTransition):
        registrations.cancel_own_registration(db, registration.id, user_id=user.id)
    assert reload(db, registration).status == CONFIRMED  # event cancellation never rewrites registrations


def test_participant_cannot_cancel_someone_elses_registration(db, creator, user):
    registration = register(db, open_event(db, creator), user)
    with pytest.raises(RegistrationNotFound):
        registrations.cancel_own_registration(db, registration.id, user_id=make_user(db).id)
    assert reload(db, registration).status == CONFIRMED


def test_unknown_registration_is_reported(db, operator, user):
    with pytest.raises(RegistrationNotFound):
        registrations.cancel_own_registration(db, uuid.UUID(int=1), user_id=user.id)
    with pytest.raises(RegistrationNotFound):
        registrations.promote_waitlisted_registration(db, uuid.UUID(int=1))


# --- Waitlist promotion ----------------------------------------------------------------------------

def test_cancellation_frees_a_place_but_promotes_nobody_until_an_admin_does(db, creator, user):
    event = open_event(db, creator, capacity=1, waitlist_enabled=True)
    [holder] = fill(db, event, 1)
    waitlisted = register(db, event, user)

    registrations.cancel_own_registration(db, holder.id, user_id=participant_user(db, holder))
    db.commit()
    assert reload(db, waitlisted).status == WAITLISTED  # BR-24: never automatic

    promoted = registrations.promote_waitlisted_registration(db, waitlisted.id)
    db.commit()

    stored = reload(db, promoted)
    assert stored.id == waitlisted.id and stored.status == CONFIRMED
    assert stored.confirmed_at is not None and stored.waitlisted_at == waitlisted.waitlisted_at
    assert registrations.confirmed_count(db, event.id) == 1
    assert len(rows(db, event)) == 2  # transitioned in place, no new row


def test_promotion_is_refused_while_the_event_is_full(db, creator, user):
    event = open_event(db, creator, capacity=1, waitlist_enabled=True)
    fill(db, event, 1)
    waitlisted = register(db, event, user)
    with pytest.raises(EventFull):
        registrations.promote_waitlisted_registration(db, waitlisted.id)
    assert reload(db, waitlisted).status == WAITLISTED


def test_promotion_after_a_capacity_increase(db, creator, user):
    event = open_event(db, creator, capacity=1, waitlist_enabled=True)
    fill(db, event, 1)
    waitlisted = register(db, event, user)
    event = reload(db, event)
    event.capacity = 2
    add(db, event)

    registrations.promote_waitlisted_registration(db, waitlisted.id)
    db.commit()
    assert reload(db, waitlisted).status == CONFIRMED


def test_only_waitlisted_registrations_are_promoted(db, creator, user):
    event = open_event(db, creator)
    registration = register(db, event, user)
    with pytest.raises(InvalidRegistrationTransition):
        registrations.promote_waitlisted_registration(db, registration.id)
    registrations.cancel_own_registration(db, registration.id, user_id=user.id)
    db.commit()
    with pytest.raises(InvalidRegistrationTransition):
        registrations.promote_waitlisted_registration(db, registration.id)
    assert reload(db, registration).status == CANCELLED


def test_waitlisted_registration_of_a_cancelled_event_is_not_promoted(db, creator, operator, user):
    event = open_event(db, creator, capacity=1, waitlist_enabled=True)
    [holder] = fill(db, event, 1)
    waitlisted = register(db, event, user)
    registrations.cancel_own_registration(db, holder.id, user_id=participant_user(db, holder))
    academy_events.cancel_event(db, event.id, actor_id=operator.id, reason="Host unavailable")
    db.commit()
    with pytest.raises(EventNotRegistrable):
        registrations.promote_waitlisted_registration(db, waitlisted.id)
    assert reload(db, waitlisted).status == WAITLISTED


def test_suspended_participant_is_not_promoted(db, creator, operator, user):
    event = open_event(db, creator, capacity=1, waitlist_enabled=True)
    [holder] = fill(db, event, 1)
    waitlisted = register(db, event, user)
    registrations.cancel_own_registration(db, holder.id, user_id=participant_user(db, holder))
    operator_id = operator.id
    participant = db.get(AcademyParticipant, waitlisted.participant_id)
    participant.status = AcademyParticipantStatus.SUSPENDED
    participant.suspended_at, participant.suspended_reason = utc_now_naive(), "Conduct"
    participant.suspended_by_id = operator_id
    add(db, participant)

    with pytest.raises(ParticipantSuspended):
        registrations.promote_waitlisted_registration(db, waitlisted.id)
    assert reload(db, waitlisted).status == WAITLISTED


# --- Event-row lock --------------------------------------------------------------------------------

@pytest.fixture()
def statements(db):
    """The SQL each ORM statement would issue on PostgreSQL, in order."""
    issued: list[str] = []

    @sa_event.listens_for(db, "do_orm_execute")
    def record(state):
        issued.append(str(state.statement.compile(dialect=postgresql.dialect())))

    return issued


@pytest.mark.parametrize("action", ["register", "re-register", "cancel", "promote"])
def test_every_status_decision_locks_the_event_row_before_reading_registrations(
        db, creator, user, statements, action):
    event = open_event(db, creator, capacity=1, waitlist_enabled=True)
    [holder] = fill(db, event, 1)
    waitlisted = register(db, event, user)
    holder_id = participant_user(db, holder)
    if action in ("promote", "re-register"):
        registrations.cancel_own_registration(db, holder.id, user_id=holder_id)
        db.commit()
    newcomer = make_user(db)
    db.expire_all()
    statements.clear()

    if action == "register":
        registrations.register(db, event.id, user_id=newcomer.id)
    elif action == "re-register":
        registrations.register(db, event.id, user_id=holder_id)
    elif action == "cancel":
        registrations.cancel_own_registration(db, holder.id, user_id=holder_id)
    else:
        registrations.promote_waitlisted_registration(db, waitlisted.id)

    locks = [i for i, sql in enumerate(statements) if sql.rstrip().endswith("FOR UPDATE")]
    assert len(locks) == 1 and "FROM academy_event " in statements[locks[0]]
    # Capacity is counted, and the registration re-read, only under the lock.
    assert all(i > locks[0] for i, sql in enumerate(statements) if "count(*)" in sql)
    assert any("FROM academy_registration" in sql for sql in statements[locks[0] + 1:])


# --- PostgreSQL concurrency (opt-in) ---------------------------------------------------------------

POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
postgres_only = pytest.mark.skipif(
    not POSTGRES_URL, reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL concurrency tests.")


@pytest.fixture()
def pg_engine():
    from tests.test_postgres_migrations import temporary_database

    with temporary_database() as url:
        engine = sa_create_engine(url, pool_size=12)
        SQLModel.metadata.create_all(engine)
        try:
            yield engine
        finally:
            engine.dispose()


def pg_setup(engine, *, capacity: int, users: int, waitlist: bool = False):
    with Session(engine) as db:
        creator = make_user(db, full_name="Creator")
        event = open_event(db, creator, capacity=capacity, waitlist_enabled=waitlist)
        user_ids = [make_user(db).id for _ in range(users)]
        return event.id, user_ids


@postgres_only
def test_postgres_a_competing_registration_waits_for_the_event_lock(pg_engine):
    event_id, (first, second) = pg_setup(pg_engine, capacity=1, users=2, waitlist=True)
    outcome = {}

    with Session(pg_engine) as holder:
        registrations.register(holder, event_id, user_id=first)
        holder.flush()  # first holds the event lock with its registration uncommitted

        def compete():
            with Session(pg_engine) as db:
                outcome["status"] = registrations.register(db, event_id, user_id=second).status
                db.commit()

        competitor = threading.Thread(target=compete)
        competitor.start()
        competitor.join(timeout=1.0)
        assert competitor.is_alive(), "the competing registration must block on the event row lock"
        holder.commit()
    competitor.join(timeout=10)

    assert outcome["status"] == WAITLISTED  # it saw the committed confirmation, not the stale count
    with Session(pg_engine) as db:
        assert registrations.confirmed_count(db, event_id) == 1


@postgres_only
def test_postgres_simultaneous_registrations_never_overbook(pg_engine):
    capacity, contenders = 3, 10
    event_id, user_ids = pg_setup(pg_engine, capacity=capacity, users=contenders)
    start = threading.Barrier(contenders)
    results: list[str] = []
    lock = threading.Lock()

    def attempt(user_id):
        with Session(pg_engine) as db:
            start.wait()
            try:
                status = registrations.register(db, event_id, user_id=user_id).status.value
                db.commit()
            except EventFull:
                status = "full"
            with lock:
                results.append(status)

    threads = [threading.Thread(target=attempt, args=(user_id,)) for user_id in user_ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(results) == ["confirmed"] * capacity + ["full"] * (contenders - capacity)
    with Session(pg_engine) as db:
        assert registrations.confirmed_count(db, event_id) == capacity
        assert len(db.exec(select(AcademyRegistration).where(AcademyRegistration.event_id == event_id)).all()) \
            == capacity
