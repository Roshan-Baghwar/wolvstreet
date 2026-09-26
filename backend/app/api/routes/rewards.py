from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from sqlalchemy import func, update

from app.core.deps import get_current_admin, get_session
from app.models import (
    UserAccount,
    EvaluationAttempt,
    EvaluationCycle,
    Reward,
)
from app.models.enums import EvaluationPhase, EvaluationStatus
from app.services.enrollment_guards import require_active_academy
from app.schemas.reward import (
    RewardCreateRequest,
    RewardDisburseRequest,
    RewardResponse,
)
from app.core.legacy_retirement import LegacyRetirementCode, retired

router = APIRouter(tags=["rewards"])


@router.post(
    "/evaluation-cycles/{cycle_id}/reward",
    response_model=RewardResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reward(
    cycle_id: UUID,
    payload: RewardCreateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Reward:
    retired(LegacyRetirementCode.REWARD)
    cycle = session.get(EvaluationCycle, cycle_id)

    if cycle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation cycle not found.",
        )

    require_active_academy(session, cycle.enrollment_id, cycle.opportunity_number)

    pre_attempt = session.exec(
        select(EvaluationAttempt).where(
            EvaluationAttempt.evaluation_cycle_id == cycle_id,
            EvaluationAttempt.phase == EvaluationPhase.WOLVS_PRE_EVALUATION,
        )
    ).first()

    if pre_attempt is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This evaluation cycle has no WOLVS Pre-Evaluation attempt.",
        )

    if pre_attempt.status != EvaluationStatus.PASSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "WOLVS Pre-Evaluation must be PASSED "
                "before a reward can be created."
            ),
        )

    final_attempt = session.exec(
        select(EvaluationAttempt).where(
            EvaluationAttempt.evaluation_cycle_id == cycle_id,
            EvaluationAttempt.phase == EvaluationPhase.WOLVS_FINAL_EVALUATION,
        )
    ).first()

    if final_attempt is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This evaluation cycle has no WOLVS Final-Evaluation attempt.",
        )

    if final_attempt.status != EvaluationStatus.PASSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "WOLVS Final-Evaluation must be PASSED "
                "before a reward can be created."
            ),
        )

    existing = session.exec(
        select(Reward).where(
            Reward.evaluation_cycle_id == cycle_id
        )
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A reward already exists for this evaluation cycle.",
        )

    reward = Reward(
        evaluation_cycle_id=cycle_id,
        amount_retained_by_wolvstreet=payload.amount_retained_by_wolvstreet,
    )

    if payload.amount_to_student is not None:
        reward.amount_to_student = payload.amount_to_student

    session.add(reward)
    session.commit()
    session.refresh(reward)

    return reward


@router.get(
    "/evaluation-cycles/{cycle_id}/reward",
    deprecated=True,
    response_model=RewardResponse,
)
def get_reward(
    cycle_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Reward:
    reward = session.exec(
        select(Reward).where(
            Reward.evaluation_cycle_id == cycle_id
        )
    ).first()

    if reward is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No reward for this evaluation cycle.",
        )

    return reward


@router.patch(
    "/rewards/{reward_id}/disburse",
    response_model=RewardResponse,
)
def disburse_reward(
    reward_id: UUID,
    payload: RewardDisburseRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Reward:
    retired(LegacyRetirementCode.REWARD)
    existing = session.get(Reward, reward_id)
    if existing is None:
        raise HTTPException(404, "Reward not found.")
    cycle = session.get(EvaluationCycle, existing.evaluation_cycle_id)
    require_active_academy(session, cycle.enrollment_id, cycle.opportunity_number)
    reward = session.exec(select(Reward).where(Reward.id == reward_id).with_for_update().execution_options(populate_existing=True)).first()

    if reward is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reward not found.",
        )

    if reward.paid_to_student_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This reward has already been disbursed.",
        )

    now = datetime.now(timezone.utc)
    result = session.execute(
        update(Reward).where(Reward.id == reward_id, Reward.paid_to_student_at.is_(None))
        .values(received_at=func.coalesce(Reward.received_at, payload.received_at or now),
                paid_to_student_at=now)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        session.rollback()
        raise HTTPException(409, "This reward has already been disbursed.")
    session.commit()
    session.refresh(reward)

    return reward
