"""Academy participant <-> canonical identity resolution.

``UserAccount`` (app/services/identity.py) is the WOLVSTREET identity and knows
nothing about products. ``Student`` is the legacy Academy participant record;
its optional ``user_id`` says which identity that participant is. This module
is the Academy side of that boundary: it resolves and reconciles the link and
never decides Lab, Floor or Mind participation, nor grants roles.

Automatic reconciliation uses the same deterministic rule as migration
b8d3e6f1a2c5: link only when the student's normalised email is unique among
students, equals exactly one identity email, and that identity is not already
linked to another student. Anything else is reported and left unlinked for an
explicit decision (``link_student_identity``); ambiguous records are never
guessed.
"""
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import Student, UserAccount


class StudentIdentityResolution(str, Enum):
    LINKED = "linked"
    MATCHED = "matched"
    NO_MATCHING_IDENTITY = "no_matching_identity"
    AMBIGUOUS_STUDENT_EMAIL = "ambiguous_student_email"
    IDENTITY_ALREADY_LINKED = "identity_already_linked"


class StudentIdentityLinkError(ValueError):
    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


@dataclass(frozen=True)
class StudentIdentityCandidate:
    student_id: uuid.UUID
    resolution: StudentIdentityResolution
    user_id: Optional[uuid.UUID] = None


@dataclass
class StudentIdentityReconciliation:
    checked: int = 0
    already_linked: int = 0
    linked: list[StudentIdentityCandidate] = field(default_factory=list)
    unresolved: list[StudentIdentityCandidate] = field(default_factory=list)


def _email_key(column):
    # Must match the SQL used by migration b8d3e6f1a2c5.
    return func.lower(func.trim(column))


def academy_participant_for_user(session: Session, user_id: uuid.UUID) -> Optional[Student]:
    """The Academy participant record linked to an identity, if any.

    ``None`` means this identity has no linked Academy participant record; it
    says nothing about other products.
    """
    return session.exec(select(Student).where(Student.user_id == user_id)).first()


def plan_student_identity_reconciliation(session: Session) -> list[StudentIdentityCandidate]:
    """Classify every student that has no identity link yet. Read-only."""
    student_key = _email_key(Student.email)
    duplicate_keys = set(session.exec(
        select(student_key).group_by(student_key).having(func.count() > 1)
    ))
    linked_user_ids = set(session.exec(select(Student.user_id).where(Student.user_id.is_not(None))))
    rows = session.exec(
        select(Student.id, student_key, UserAccount.id)
        .outerjoin(UserAccount, UserAccount.email == student_key)
        .where(Student.user_id.is_(None))
        .order_by(Student.created_at, Student.id)
    ).all()

    plan = []
    for student_id, key, user_id in rows:
        if key in duplicate_keys:
            resolution = StudentIdentityResolution.AMBIGUOUS_STUDENT_EMAIL
        elif user_id is None:
            resolution = StudentIdentityResolution.NO_MATCHING_IDENTITY
        elif user_id in linked_user_ids:
            resolution = StudentIdentityResolution.IDENTITY_ALREADY_LINKED
        else:
            resolution = StudentIdentityResolution.MATCHED
        plan.append(StudentIdentityCandidate(student_id=student_id, resolution=resolution, user_id=user_id))
    return plan


def reconcile_student_identities(session: Session, *, apply: bool = False) -> StudentIdentityReconciliation:
    """Report (default) or apply unambiguous email-based identity links."""
    report = StudentIdentityReconciliation()
    report.checked = session.exec(select(func.count()).select_from(Student)).one()
    report.already_linked = session.exec(
        select(func.count()).select_from(Student).where(Student.user_id.is_not(None))
    ).one()
    for candidate in plan_student_identity_reconciliation(session):
        if candidate.resolution == StudentIdentityResolution.MATCHED:
            report.linked.append(candidate)
        else:
            report.unresolved.append(candidate)
    if apply and report.linked:
        for candidate in report.linked:
            student = session.get(Student, candidate.student_id)
            student.user_id = candidate.user_id
            session.add(student)
        session.commit()
    return report


def link_student_identity(session: Session, student_id: uuid.UUID, user_id: uuid.UUID) -> Student:
    """Explicitly tie one Academy participant record to one identity.

    For operator-confirmed resolutions of records the automatic rule leaves
    unlinked. Does not change roles, status or any enrollment. The caller
    commits.
    """
    student = session.exec(
        select(Student).where(Student.id == student_id).with_for_update()
    ).first()
    if student is None:
        raise StudentIdentityLinkError("student_not_found", "Student not found.")
    if session.get(UserAccount, user_id) is None:
        raise StudentIdentityLinkError("identity_not_found", "Identity not found.")
    if student.user_id == user_id:
        return student
    if student.user_id is not None:
        raise StudentIdentityLinkError("student_already_linked", "Student is already linked to another identity.")
    other = academy_participant_for_user(session, user_id)
    if other is not None:
        raise StudentIdentityLinkError("identity_already_linked", "Identity is already linked to another student.")
    student.user_id = user_id
    session.add(student)
    session.flush()
    return student
