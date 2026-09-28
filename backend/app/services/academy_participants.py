"""WOLVS Academy participants.

Implements docs/WOLVS_Academy_Product_Specification.md §12 (BR-4, BR-5,
BR-27): an ``AcademyParticipant`` is Academy's own record that an ACTIVE
``UserAccount`` participates in Academy. It is created by the first
registration (self-service or admin), never by account creation, role grants
or any other product, and it holds no identity data.

Roles, Lab and Floor relationships are irrelevant here: only the identity's
own account status and the participant's Academy status are consulted.

Every function stages its changes on the caller's ``Session``; the caller
commits (or rolls back).
"""
import uuid

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models import AcademyParticipant, AcademyParticipantStatus, UserAccount
from app.services.academy_events import AcademyServiceError


class UserNotFound(AcademyServiceError):
    pass


class InactiveUser(AcademyServiceError):
    """The UserAccount is not ACTIVE, so it cannot use Academy (§9.2, §12.4)."""


class ParticipantNotFound(AcademyServiceError):
    pass


class ParticipantSuspended(AcademyServiceError):
    """An Academy-level restriction; the UserAccount itself is untouched (BR-27)."""


def find_participant(db: Session, user_id: uuid.UUID) -> AcademyParticipant | None:
    return db.exec(select(AcademyParticipant).where(AcademyParticipant.user_id == user_id)).first()


def get_participant(db: Session, user_id: uuid.UUID) -> AcademyParticipant:
    participant = find_participant(db, user_id)
    if participant is None:
        raise ParticipantNotFound(f"User {user_id} is not an Academy participant.")
    return participant


def get_active_user(db: Session, user_id: uuid.UUID) -> UserAccount:
    user = db.get(UserAccount, user_id)
    if user is None:
        raise UserNotFound(f"User {user_id} does not exist.")
    if not user.is_active:
        raise InactiveUser("A disabled account cannot take part in Academy.")
    return user


def require_active_participant(participant: AcademyParticipant) -> None:
    if participant.status == AcademyParticipantStatus.SUSPENDED:
        raise ParticipantSuspended("This Academy participant is suspended.")


def get_or_create_participant(db: Session, user_id: uuid.UUID) -> AcademyParticipant:
    """The user's participant record, staging a new one on first use.

    For registration only (BR-4): callers stage a registration with it. The
    user must be ACTIVE. A concurrent first registration of the same user
    (e.g. for two different events) is resolved by the unique ``user_id``
    constraint: the insert runs in a savepoint and, if it loses, the winner's
    row is returned; the caller's transaction is left intact."""
    get_active_user(db, user_id)
    participant = find_participant(db, user_id)
    if participant is not None:
        return participant

    participant = AcademyParticipant(user_id=user_id)
    try:
        with db.begin_nested():
            db.add(participant)
    except IntegrityError:
        existing = find_participant(db, user_id)
        if existing is None:
            raise
        return existing
    return participant
