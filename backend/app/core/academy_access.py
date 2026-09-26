"""Academy-domain access: which Academy participant record the caller is.

This is the Academy side of the authorisation boundary. It runs after
authentication (app/core/deps.py) and answers one question: "is the caller
linked to an Academy participant record, and is this record theirs?" It does
not look at platform roles, and holding the ADMIN role does not make someone
an Academy participant.

A ``student.user_id`` link records who the participant is; it is not an
Academy entitlement. Endpoints that need an active enrollment, event
registration, consent or payment state must still check that themselves, and
it says nothing about Lab, Floor or Mind. Other products get their own module
of this kind when they are built; there is deliberately no generic
product-membership dependency. See docs/authorization-boundaries.md.
"""
import uuid

from fastapi import Depends, HTTPException, status
from sqlmodel import Session

from app.core.deps import get_current_user, get_session
from app.models import Student, UserAccount
from app.services.academy_participants import academy_participant_for_user


def require_academy_participant(
    user: UserAccount = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Student:
    """The caller's own Academy participant record: 401 if unauthenticated, 403 if none is linked."""
    participant = academy_participant_for_user(session, user.id)
    if participant is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No Academy participant record is linked to this account.")
    return participant


def ensure_own_student(participant: Student, student_id: uuid.UUID) -> None:
    """404 unless ``student_id`` is the caller's own record, so other participants' records are not disclosed."""
    if participant.id != student_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
