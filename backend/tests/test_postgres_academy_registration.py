"""Academy registration with acknowledgement evidence against real PostgreSQL
(OQ-4 Slice C, Issue #106; Academy spec §9.9.4–§9.9.7). Opt-in, like the
other test_postgres_*.py modules, which CI runs in its PostgreSQL job.

``register`` locks the event row (FOR UPDATE) before deciding anything, so
concurrent requests for the same event serialise and cannot overbook it; a
created or re-activated registration and its one acknowledgement row commit or
roll back together.
SQLite cannot reproduce the row lock, and pysqlite commits a released
savepoint (the participant row), so the rollback of all three rows is
asserted here.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os
import threading
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import event as sa_event
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.models import (
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipant,
    AcademyParticipationPolicy,
    AcademyRegistration,
    AcademyRegistrationAcknowledgement,
    AcademyRegistrationStatus,
    UserAccount,
)
from app.services import academy_registrations as registrations
from app.services.academy_registrations import EventFull
from tests.identity_helpers import user_account
from tests.test_postgres_auth_cutover import WAIT, engine  # noqa: F401 -- fixture


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL,
                                reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL Academy registration tests.")

POLICY = get_settings().ACADEMY_PARTICIPATION_POLICY_VERSION  # tests/conftest.py


def make_user(engine) -> uuid.UUID:
    with Session(engine) as db:
        user = user_account(email=f"{uuid.uuid4().hex[:12]}@example.com", hashed_password="hash",
                            full_name="Asha Rao")
        db.add(user)
        db.commit()
        return user.id


def covered_event(engine, **fields) -> uuid.UUID:
    """A PUBLISHED, covered, online event whose default window is open now."""
    creator, now = make_user(engine), utc_now_naive()
    with Session(engine) as db:
        values = dict(slug=f"event-{uuid.uuid4().hex[:8]}", title="Understanding Market Structure",
                      event_type=AcademyEventType.OPEN_SESSION, delivery_mode=AcademyDeliveryMode.ONLINE,
                      timezone="Asia/Kolkata", status=AcademyEventStatus.PUBLISHED,
                      published_at=now - timedelta(days=1),
                      participation_policy=AcademyParticipationPolicy.ACADEMY_PARTICIPATION,
                      created_by_id=creator, updated_by_id=creator)
        event = AcademyEvent(**(values | fields))
        db.add(event)
        db.flush()
        starts_at = now + timedelta(days=7)
        db.add(AcademyEventSession(event_id=event.id, starts_at=starts_at, ends_at=starts_at + timedelta(hours=2),
                                   delivery_mode=AcademyDeliveryMode.ONLINE, created_by_id=creator,
                                   updated_by_id=creator))
        db.commit()
        return event.id


def counts(engine, event_id, user_id) -> tuple[int, int, int]:
    """(registrations of the event, the user's participant rows, the event's acknowledgements)."""
    with Session(engine) as db:
        registration_ids = db.exec(select(AcademyRegistration.id).where(AcademyRegistration.event_id == event_id)).all()
        participants = db.exec(select(AcademyParticipant).where(AcademyParticipant.user_id == user_id)).all()
        evidence = db.exec(select(AcademyRegistrationAcknowledgement).where(
            AcademyRegistrationAcknowledgement.registration_id.in_(registration_ids))).all() if registration_ids else []
        return len(registration_ids), len(participants), len(evidence)


def test_concurrent_duplicate_registrations_yield_one_registration_and_one_acknowledgement(engine):
    event_id, user_id = covered_event(engine), make_user(engine)
    contenders = 6
    start = threading.Barrier(contenders)
    results: list[uuid.UUID] = []
    errors: list[BaseException] = []
    lock = threading.Lock()

    def attempt():
        try:
            with Session(engine) as db:
                start.wait(timeout=WAIT)
                registration = registrations.register(db, event_id, user_id=user_id,
                                                      participation_policy_version=POLICY)
                registration_id = registration.id
                db.commit()
            with lock:
                results.append(registration_id)
        except BaseException as exc:  # surfaced below
            with lock:
                errors.append(exc)

    threads = [threading.Thread(target=attempt) for _ in range(contenders)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=WAIT * 2)

    assert errors == [] and len(results) == contenders
    assert len(set(results)) == 1  # every request saw the same registration
    assert counts(engine, event_id, user_id) == (1, 1, 1)


def test_concurrent_registrations_of_different_people_each_record_exactly_one_acknowledgement(engine):
    capacity, contenders = 2, 6
    event_id = covered_event(engine, capacity=capacity, waitlist_enabled=True)
    user_ids = [make_user(engine) for _ in range(contenders)]
    start = threading.Barrier(contenders)
    errors: list[BaseException] = []
    lock = threading.Lock()

    def attempt(user_id):
        try:
            with Session(engine) as db:
                start.wait(timeout=WAIT)
                registrations.register(db, event_id, user_id=user_id, participation_policy_version=POLICY)
                db.commit()
        except BaseException as exc:
            with lock:
                errors.append(exc)

    threads = [threading.Thread(target=attempt, args=(user_id,)) for user_id in user_ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=WAIT * 2)

    assert errors == []
    with Session(engine) as db:
        rows = db.exec(select(AcademyRegistration).where(AcademyRegistration.event_id == event_id)).all()
        assert sorted(r.status for r in rows) == sorted(
            [AcademyRegistrationStatus.CONFIRMED] * capacity + [AcademyRegistrationStatus.WAITLISTED]
            * (contenders - capacity))
        for row in rows:
            (evidence,) = db.exec(select(AcademyRegistrationAcknowledgement).where(
                AcademyRegistrationAcknowledgement.registration_id == row.id)).all()
            assert evidence.policy_version == POLICY


def test_a_failed_evidence_insert_rolls_back_registration_participant_and_evidence(engine):
    event_id, user_id = covered_event(engine), make_user(engine)

    def refuse(*_args):
        raise RuntimeError("evidence insert failed")

    sa_event.listen(AcademyRegistrationAcknowledgement, "before_insert", refuse)
    try:
        with Session(engine) as db:
            registrations.register(db, event_id, user_id=user_id, participation_policy_version=POLICY)
            with pytest.raises(RuntimeError, match="evidence insert failed"):
                db.commit()
            db.rollback()
    finally:
        sa_event.remove(AcademyRegistrationAcknowledgement, "before_insert", refuse)
    assert counts(engine, event_id, user_id) == (0, 0, 0)

    # The same request then succeeds and leaves exactly one of each.
    with Session(engine) as db:
        registrations.register(db, event_id, user_id=user_id, participation_policy_version=POLICY)
        db.commit()
    assert counts(engine, event_id, user_id) == (1, 1, 1)


def test_reactivation_appends_evidence_in_postgresql(engine, monkeypatch):
    event_id, user_id = covered_event(engine), make_user(engine)
    with Session(engine) as db:
        registration_id = registrations.register(db, event_id, user_id=user_id,
                                                 participation_policy_version=POLICY).id
        db.commit()
    with Session(engine) as db:
        registrations.cancel_own_registration(db, registration_id, user_id=user_id)
        db.commit()
    monkeypatch.setattr(get_settings(), "ACADEMY_PARTICIPATION_POLICY_VERSION", "policy-test-2")
    with Session(engine) as db:
        assert registrations.register(db, event_id, user_id=user_id,
                                      participation_policy_version="policy-test-2").id == registration_id
        db.commit()
    with Session(engine) as db:
        versions = db.exec(select(AcademyRegistrationAcknowledgement.policy_version).where(
            AcademyRegistrationAcknowledgement.registration_id == registration_id).order_by(
            AcademyRegistrationAcknowledgement.acknowledged_at)).all()
        assert versions == [POLICY, "policy-test-2"]
        assert db.get(UserAccount, user_id) is not None


def test_a_competing_registration_waits_for_the_event_lock(engine):
    event_id = covered_event(engine, capacity=1, waitlist_enabled=True)
    first, second = make_user(engine), make_user(engine)
    outcome = {}

    with Session(engine) as holder:
        registrations.register(holder, event_id, user_id=first, participation_policy_version=POLICY)
        holder.flush()  # first holds the event lock with its registration uncommitted

        def compete():
            with Session(engine) as db:
                outcome["status"] = registrations.register(db, event_id, user_id=second,
                                                           participation_policy_version=POLICY).status
                db.commit()

        competitor = threading.Thread(target=compete)
        competitor.start()
        competitor.join(timeout=1.0)
        assert competitor.is_alive(), "the competing registration must block on the event row lock"
        holder.commit()
    competitor.join(timeout=WAIT)

    assert outcome["status"] == AcademyRegistrationStatus.WAITLISTED  # it saw the committed confirmation
    with Session(engine) as db:
        assert registrations.confirmed_count(db, event_id) == 1


def test_simultaneous_registrations_never_overbook(engine):
    capacity, contenders = 3, 10
    event_id = covered_event(engine, capacity=capacity)
    user_ids = [make_user(engine) for _ in range(contenders)]
    start = threading.Barrier(contenders)
    results: list[str] = []
    lock = threading.Lock()

    def attempt(user_id):
        with Session(engine) as db:
            start.wait(timeout=WAIT)
            try:
                status = registrations.register(db, event_id, user_id=user_id,
                                                participation_policy_version=POLICY).status.value
                db.commit()
            except EventFull:
                status = "full"
            with lock:
                results.append(status)

    threads = [threading.Thread(target=attempt, args=(user_id,)) for user_id in user_ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=WAIT * 2)

    assert sorted(results) == ["confirmed"] * capacity + ["full"] * (contenders - capacity)
    with Session(engine) as db:
        assert registrations.confirmed_count(db, event_id) == capacity
        assert len(db.exec(select(AcademyRegistration).where(AcademyRegistration.event_id == event_id)).all())             == capacity
