from datetime import datetime
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Enrollment, EvaluationAttempt
from app.models.enums import EvaluationPhase, EvaluationStatus
from app.schemas.evaluation import (
    EvaluationAttemptCreateRequest,
    EvaluationAttemptResponse,
    EvaluationAttemptStatusUpdateRequest,
)

router = APIRouter(tags=["evaluations"])

OPEN_STATUSES = {EvaluationStatus.NOT_STARTED, EvaluationStatus.IN_PROGRESS}


def _get_enrollment_or_404(enrollment_id: UUID, session: Session) -> Enrollment:
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")
    return enrollment


@router.post(
    "/enrollments/{enrollment_id}/evaluations",
    response_model=EvaluationAttemptResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_evaluation_attempt(
    enrollment_id: UUID,
    payload: EvaluationAttemptCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> EvaluationAttempt:
    _get_enrollment_or_404(enrollment_id, session)

    if payload.phase == EvaluationPhase.WOLVS_FINAL_EVALUATION:
        passed_pre_eval = session.exec(
            select(EvaluationAttempt).where(
                EvaluationAttempt.enrollment_id == enrollment_id,
                EvaluationAttempt.phase == EvaluationPhase.WOLVS_PRE_EVALUATION,
                EvaluationAttempt.status == EvaluationStatus.PASSED,
            )
        ).first()
        if passed_pre_eval is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This enrollment has no passed WOLVS Pre-Evaluation yet — Final-Evaluation can't start.",
            )

    open_attempt = session.exec(
        select(EvaluationAttempt).where(
            EvaluationAttempt.enrollment_id == enrollment_id,
            EvaluationAttempt.phase == payload.phase,
            EvaluationAttempt.status.in_(OPEN_STATUSES),
        )
    ).first()
    if open_attempt is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An open {payload.phase.value} attempt already exists for this enrollment.",
        )

    attempt = EvaluationAttempt(
        enrollment_id=enrollment_id,
        phase=payload.phase,
        account_provider=payload.account_provider,
        account_size=payload.account_size,
    )
    session.add(attempt)
    session.commit()
    session.refresh(attempt)
    return attempt


@router.get("/enrollments/{enrollment_id}/evaluations", response_model=List[EvaluationAttemptResponse])
def list_evaluation_attempts(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[EvaluationAttempt]:
    _get_enrollment_or_404(enrollment_id, session)
    query = select(EvaluationAttempt).where(EvaluationAttempt.enrollment_id == enrollment_id)
    return list(session.exec(query))


@router.patch("/evaluations/{attempt_id}/status", response_model=EvaluationAttemptResponse)
def update_evaluation_attempt_status(
    attempt_id: UUID,
    payload: EvaluationAttemptStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> EvaluationAttempt:
    attempt = session.get(EvaluationAttempt, attempt_id)
    if attempt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation attempt not found.")

    if payload.status == EvaluationStatus.IN_PROGRESS and attempt.started_at is None:
        attempt.started_at = datetime.utcnow()
    if payload.status in (EvaluationStatus.PASSED, EvaluationStatus.FAILED) and attempt.ended_at is None:
        attempt.ended_at = datetime.utcnow()

    attempt.status = payload.status
    if payload.notes is not None:
        attempt.notes = payload.notes

    session.add(attempt)
    session.commit()
    session.refresh(attempt)
    return attempt