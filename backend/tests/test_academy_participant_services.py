"""Academy participant services (Academy spec §12; BR-4, BR-5).

A participant is Academy's own record of an ACTIVE identity taking part in
Academy. Registration-driven creation is covered in
test_academy_registration_services.py.
"""
import uuid

import pytest
from sqlalchemy import event as sa_event
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import AcademyParticipant, AcademyParticipantStatus, AccountStatus, IdentityRole, UserAccount
from app.services import academy_participants as participants
from app.services.academy_participants import InactiveUser, ParticipantNotFound, UserNotFound
from tests.identity_helpers import user_account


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


def make_user(db: Session, *roles: IdentityRole, **fields) -> UserAccount:
    values = dict(email=f"{uuid.uuid4().hex[:8]}@example.com", hashed_password="hash", full_name="Asha Rao")
    return add(db, user_account(*roles, **(values | fields)))


def participant_rows(db: Session, user: UserAccount) -> list[AcademyParticipant]:
    return list(db.exec(select(AcademyParticipant).where(AcademyParticipant.user_id == user.id)))


def test_existing_participant_is_returned(db):
    user = make_user(db)
    stored = add(db, AcademyParticipant(user_id=user.id))
    assert participants.get_participant(db, user.id).id == stored.id


def test_identity_without_academy_participation_is_not_a_participant(db):
    """Holding an account or a platform role does not make someone a participant (BR-4)."""
    user = make_user(db, IdentityRole.STAFF, IdentityRole.ADMIN)
    assert participants.find_participant(db, user.id) is None
    with pytest.raises(ParticipantNotFound):
        participants.get_participant(db, user.id)


def test_get_or_create_stages_one_active_participant(db):
    user = make_user(db)

    created = participants.get_or_create_participant(db, user.id)
    again = participants.get_or_create_participant(db, user.id)
    db.commit()

    assert again.id == created.id
    [stored] = participant_rows(db, user)
    assert stored.status == AcademyParticipantStatus.ACTIVE
    assert stored.suspended_at is None and stored.created_at is not None


def test_get_or_create_returns_an_existing_participant_unchanged(db):
    user = make_user(db)
    existing = add(db, AcademyParticipant(user_id=user.id))
    assert participants.get_or_create_participant(db, user.id).id == existing.id
    db.commit()
    assert len(participant_rows(db, user)) == 1


def test_losing_a_concurrent_create_returns_the_winner_and_keeps_the_callers_work(db, monkeypatch):
    """Another transaction created the participant between our lookup and our
    insert: the unique user_id rejects ours inside a savepoint, the winner is
    returned and the caller's other staged changes survive."""
    user = make_user(db)
    winner = add(db, AcademyParticipant(user_id=user.id))
    real_find = participants.find_participant
    calls = []

    def stale_first_lookup(session, user_id):
        calls.append(user_id)
        return None if len(calls) == 1 else real_find(session, user_id)

    monkeypatch.setattr(participants, "find_participant", stale_first_lookup)
    other = UserAccount(email="staged@example.com", hashed_password="hash", full_name="Staged")
    db.add(other)

    returned = participants.get_or_create_participant(db, user.id)
    db.commit()

    assert returned.id == winner.id
    assert len(participant_rows(db, user)) == 1
    assert db.exec(select(UserAccount).where(UserAccount.email == "staged@example.com")).one()


@pytest.mark.parametrize("fields", [
    {"status": AccountStatus.DEACTIVATED},
    {"status": AccountStatus.SUSPENDED},
    # Architecture C-12: an unverified registrant is PENDING_VERIFICATION, not ACTIVE,
    # so an administrator cannot register it on its behalf either.
    {"email_verified_at": None},
])
def test_non_active_identity_cannot_become_a_participant(db, fields):
    user = make_user(db, **fields)
    assert user.status != AccountStatus.ACTIVE
    with pytest.raises(InactiveUser):
        participants.get_or_create_participant(db, user.id)
    db.commit()
    assert participant_rows(db, user) == []


def test_unknown_user_cannot_become_a_participant(db):
    with pytest.raises(UserNotFound):
        participants.get_or_create_participant(db, uuid.UUID(int=1))
