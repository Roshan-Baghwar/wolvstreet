from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, EvaluationAttempt, Reward
from app.models.enums import EvaluationPhase, EvaluationStatus
from app.schemas.reward import RewardCreateRequest, RewardDisburseRequest, RewardResponse

router = APIRouter(tags=["rewards"])


@router.post(
    "/evaluations/{attempt_id}/reward",
    response_model=RewardResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reward(
    attempt_id: UUID,
    payload: RewardCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Reward:
    attempt = session.get(EvaluationAttempt, attempt_id)
    if attempt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation attempt not found.")

    if attempt.phase != EvaluationPhase.WOLVS_FINAL_EVALUATION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A WOLVS Reward can only be created against a WOLVS Final-Evaluation attempt.",
        )
    if attempt.status != EvaluationStatus.PASSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This Final-Evaluation attempt hasn't been marked PASSED yet.",
        )

    existing = session.exec(select(Reward).where(Reward.evaluation_attempt_id == attempt_id)).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="A reward already exists for this evaluation attempt."
        )

    reward = Reward(
        evaluation_attempt_id=attempt_id,
        amount_retained_by_wolvstreet=payload.amount_retained_by_wolvstreet,
    )
    if payload.amount_to_student is not None:
        reward.amount_to_student = payload.amount_to_student

    session.add(reward)
    session.commit()
    session.refresh(reward)
    return reward


@router.get("/evaluations/{attempt_id}/reward", response_model=RewardResponse)
def get_reward(
    attempt_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Reward:
    reward = session.exec(select(Reward).where(Reward.evaluation_attempt_id == attempt_id)).first()
    if reward is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No reward for this evaluation attempt.")
    return reward


@router.patch("/rewards/{reward_id}/disburse", response_model=RewardResponse)
def disburse_reward(
    reward_id: UUID,
    payload: RewardDisburseRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Reward:
    reward = session.get(Reward, reward_id)
    if reward is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reward not found.")

    reward.received_at = payload.received_at or datetime.utcnow()
    reward.paid_to_student_at = datetime.utcnow()

    session.add(reward)
    session.commit()
    session.refresh(reward)
    return reward