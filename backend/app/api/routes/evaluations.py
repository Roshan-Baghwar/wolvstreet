from datetime import datetime, timezone
from decimal import Decimal
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import (
    AdminUser,
    Enrollment,
    EvaluationAttempt,
    EvaluationCycle,
    EvaluationRetryPayment,
    Reward,
)
from app.models.enums import (
    EnrollmentStatus,
    EvaluationPhase,
    EvaluationRetryPaymentStatus,
    EvaluationStatus,
)
from app.schemas.evaluation import (
    EvaluationAttemptCreateRequest,
    EvaluationAttemptResponse,
    EvaluationAttemptStatusUpdateRequest,
    EvaluationCycleCreateRequest,
    EvaluationCycleResponse,
    EvaluationRetryPaymentResponse,
    EvaluationRetryPaymentStatusUpdateRequest,
)
from app.schemas.reward import (
    RewardCreateRequest,
    RewardResponse,
)

router = APIRouter(tags=["evaluations"])

EVALUATION_RETRY_FEE = Decimal("15000.00")


# ============================================================
# HELPERS
# ============================================================


def _get_enrollment_or_404(
    enrollment_id: UUID,
    session: Session,
) -> Enrollment:
    enrollment = session.get(Enrollment, enrollment_id)

    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found.",
        )

    return enrollment


def _get_cycle_or_404(
    cycle_id: UUID,
    session: Session,
) -> EvaluationCycle:
    cycle = session.get(EvaluationCycle, cycle_id)

    if cycle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation cycle not found.",
        )

    return cycle


def _get_attempt_or_404(
    attempt_id: UUID,
    session: Session,
) -> EvaluationAttempt:
    attempt = session.get(EvaluationAttempt, attempt_id)

    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation attempt not found.",
        )

    return attempt


def _get_cycle_attempt(
    cycle_id: UUID,
    phase: EvaluationPhase,
    session: Session,
) -> EvaluationAttempt | None:
    return session.exec(
        select(EvaluationAttempt).where(
            EvaluationAttempt.evaluation_cycle_id == cycle_id,
            EvaluationAttempt.phase == phase,
        )
    ).first()


def _get_cycle_attempts(
    cycle_id: UUID,
    session: Session,
) -> List[EvaluationAttempt]:
    return list(
        session.exec(
            select(EvaluationAttempt).where(
                EvaluationAttempt.evaluation_cycle_id == cycle_id
            )
        )
    )


def _cycle_has_failed(
    attempts: List[EvaluationAttempt],
) -> bool:
    return any(
        attempt.status == EvaluationStatus.FAILED
        for attempt in attempts
    )


def _cycle_has_fully_passed(
    attempts: List[EvaluationAttempt],
) -> bool:
    pre_attempt = next(
        (
            attempt
            for attempt in attempts
            if attempt.phase == EvaluationPhase.WOLVS_PRE_EVALUATION
        ),
        None,
    )

    final_attempt = next(
        (
            attempt
            for attempt in attempts
            if attempt.phase == EvaluationPhase.WOLVS_FINAL_EVALUATION
        ),
        None,
    )

    return (
        pre_attempt is not None
        and final_attempt is not None
        and pre_attempt.status == EvaluationStatus.PASSED
        and final_attempt.status == EvaluationStatus.PASSED
    )


# ============================================================
# EVALUATION CYCLES
# ============================================================


@router.post(
    "/enrollments/{enrollment_id}/evaluation-cycles",
    response_model=EvaluationCycleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_evaluation_cycle(
    enrollment_id: UUID,
    payload: EvaluationCycleCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> EvaluationCycle:
    enrollment = _get_enrollment_or_404(
        enrollment_id,
        session,
    )

    if payload.enrollment_id != enrollment_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enrollment ID in request body does not match URL.",
        )

    # --------------------------------------------------------
    # ENROLLMENT GATE
    # --------------------------------------------------------

    # Every evaluation cycle, including a retry cycle, requires
    # an ACTIVE enrollment.
    if enrollment.status != EnrollmentStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Evaluation cycles can only be created for "
                "ACTIVE enrollments."
            ),
        )

    existing_cycles = session.exec(
        select(EvaluationCycle)
        .where(
            EvaluationCycle.enrollment_id == enrollment_id
        )
        .order_by(
            EvaluationCycle.cycle_number.desc()
        )
    ).all()

    next_cycle_number = (
        existing_cycles[0].cycle_number + 1
        if existing_cycles
        else 1
    )

    # --------------------------------------------------------
    # FIRST EVALUATION CYCLE
    # --------------------------------------------------------

    if payload.retry_of_cycle_id is None:
        if existing_cycles:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "An evaluation cycle already exists for this "
                    "enrollment. A new cycle requires a paid "
                    "retry fee."
                ),
            )

    # --------------------------------------------------------
    # RETRY EVALUATION CYCLE
    # --------------------------------------------------------

    else:
        failed_cycle = session.get(
            EvaluationCycle,
            payload.retry_of_cycle_id,
        )

        if failed_cycle is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Retry source evaluation cycle not found.",
            )

        if failed_cycle.enrollment_id != enrollment_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Retry source cycle does not belong "
                    "to this enrollment."
                ),
            )

        failed_cycle_attempts = _get_cycle_attempts(
            failed_cycle.id,
            session,
        )

        # A retry can only originate from a genuinely failed cycle.
        if not _cycle_has_failed(failed_cycle_attempts):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "A retry cycle can only be created after "
                    "the previous evaluation cycle has failed."
                ),
            )

        # A failed cycle can only produce one immediate retry cycle.
        existing_retry = session.exec(
            select(EvaluationCycle).where(
                EvaluationCycle.retry_of_cycle_id
                == failed_cycle.id
            )
        ).first()

        if existing_retry is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "A retry cycle has already been created "
                    "for this failed evaluation cycle."
                ),
            )

        # A retry payment must exist and be PAID.
        retry_payment = session.exec(
            select(EvaluationRetryPayment).where(
                EvaluationRetryPayment.retry_of_cycle_id
                == failed_cycle.id
            )
        ).first()

        if retry_payment is None:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=(
                    "A ₹15,000 evaluation retry fee must be "
                    "paid before starting a new evaluation cycle."
                ),
            )

        if retry_payment.status != EvaluationRetryPaymentStatus.PAID:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=(
                    "The ₹15,000 evaluation retry fee has "
                    "not been paid."
                ),
            )

    cycle = EvaluationCycle(
        enrollment_id=enrollment_id,
        cycle_number=next_cycle_number,
        retry_of_cycle_id=payload.retry_of_cycle_id,
    )

    session.add(cycle)
    session.commit()
    session.refresh(cycle)

    return cycle


@router.get(
    "/enrollments/{enrollment_id}/evaluation-cycles",
    response_model=List[EvaluationCycleResponse],
)
def list_evaluation_cycles(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[EvaluationCycle]:
    _get_enrollment_or_404(
        enrollment_id,
        session,
    )

    query = (
        select(EvaluationCycle)
        .where(
            EvaluationCycle.enrollment_id == enrollment_id
        )
        .order_by(
            EvaluationCycle.cycle_number.asc()
        )
    )

    return list(session.exec(query))


# ============================================================
# REWARD
# ============================================================


@router.post(
    "/evaluation-cycles/{cycle_id}/reward",
    response_model=RewardResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reward_for_cycle(
    cycle_id: UUID,
    payload: RewardCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Reward:
    """
    Create the reward for a fully passed evaluation cycle.

    A reward can only be created when both:
    - WOLVS_PRE_EVALUATION is PASSED
    - WOLVS_FINAL_EVALUATION is PASSED

    Only one reward may exist for a cycle.
    """

    cycle = _get_cycle_or_404(
        cycle_id,
        session,
    )

    attempts = _get_cycle_attempts(
        cycle.id,
        session,
    )

    pre_attempt = next(
        (
            attempt
            for attempt in attempts
            if attempt.phase
            == EvaluationPhase.WOLVS_PRE_EVALUATION
        ),
        None,
    )

    final_attempt = next(
        (
            attempt
            for attempt in attempts
            if attempt.phase
            == EvaluationPhase.WOLVS_FINAL_EVALUATION
        ),
        None,
    )

    if (
        pre_attempt is None
        or final_attempt is None
        or pre_attempt.status != EvaluationStatus.PASSED
        or final_attempt.status != EvaluationStatus.PASSED
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "A reward can only be created when both "
                "Pre-Evaluation and Final-Evaluation exist "
                "and have PASSED."
            ),
        )

    existing_reward = session.exec(
        select(Reward).where(
            Reward.evaluation_cycle_id == cycle.id
        )
    ).first()

    if existing_reward is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A reward already exists for this evaluation cycle.",
        )

    reward = Reward(
        evaluation_cycle_id=cycle.id,
        amount_retained_by_wolvstreet=(
            payload.amount_retained_by_wolvstreet
        ),
    )

    if payload.amount_to_student is not None:
        reward.amount_to_student = payload.amount_to_student

    session.add(reward)
    session.commit()
    session.refresh(reward)

    return reward


# ============================================================
# EVALUATION ATTEMPTS
# ============================================================


@router.post(
    "/evaluation-cycles/{cycle_id}/evaluations",
    response_model=EvaluationAttemptResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_evaluation_attempt(
    cycle_id: UUID,
    payload: EvaluationAttemptCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> EvaluationAttempt:
    cycle = _get_cycle_or_404(
        cycle_id,
        session,
    )

    attempts = _get_cycle_attempts(
        cycle.id,
        session,
    )

    # --------------------------------------------------------
    # FAILED CYCLE GATE
    # --------------------------------------------------------

    # A failed cycle is permanently closed.
    #
    # Paying the retry fee does NOT reopen this cycle.
    # It allows creation of a NEW EvaluationCycle.
    if _cycle_has_failed(attempts):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "This evaluation cycle has already failed. "
                "No further attempts can be created on this "
                "cycle. Pay the retry fee to start a new cycle."
            ),
        )

    # --------------------------------------------------------
    # FULLY PASSED CYCLE GATE
    # --------------------------------------------------------

    if _cycle_has_fully_passed(attempts):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Both Pre-Evaluation and Final-Evaluation "
                "have PASSED for this cycle. No further "
                "attempts can be created."
            ),
        )

    # --------------------------------------------------------
    # PHASE UNIQUENESS
    # --------------------------------------------------------

    existing_attempt = _get_cycle_attempt(
        cycle.id,
        payload.phase,
        session,
    )

    if existing_attempt is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"A {payload.phase.value} attempt already exists "
                "for this evaluation cycle."
            ),
        )

    # --------------------------------------------------------
    # FINAL EVALUATION GATE
    # --------------------------------------------------------

    if payload.phase == EvaluationPhase.WOLVS_FINAL_EVALUATION:
        pre_attempt = _get_cycle_attempt(
            cycle.id,
            EvaluationPhase.WOLVS_PRE_EVALUATION,
            session,
        )

        if pre_attempt is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "WOLVS Pre-Evaluation must be created "
                    "before Final-Evaluation."
                ),
            )

        if pre_attempt.status != EvaluationStatus.PASSED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "WOLVS Pre-Evaluation must be PASSED "
                    "before Final-Evaluation can start."
                ),
            )

    attempt = EvaluationAttempt(
        evaluation_cycle_id=cycle.id,
        enrollment_id=cycle.enrollment_id,
        phase=payload.phase,
        account_provider=payload.account_provider,
        account_size=payload.account_size,
    )

    session.add(attempt)
    session.commit()
    session.refresh(attempt)

    return attempt


@router.get(
    "/evaluation-cycles/{cycle_id}/evaluations",
    response_model=List[EvaluationAttemptResponse],
)
def list_evaluation_attempts(
    cycle_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[EvaluationAttempt]:
    _get_cycle_or_404(
        cycle_id,
        session,
    )

    query = (
        select(EvaluationAttempt)
        .where(
            EvaluationAttempt.evaluation_cycle_id == cycle_id
        )
        .order_by(
            EvaluationAttempt.phase.asc()
        )
    )

    return list(session.exec(query))


@router.patch(
    "/evaluations/{attempt_id}/status",
    response_model=EvaluationAttemptResponse,
)
def update_evaluation_attempt_status(
    attempt_id: UUID,
    payload: EvaluationAttemptStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> EvaluationAttempt:
    attempt = _get_attempt_or_404(
        attempt_id,
        session,
    )

    # A completed attempt can never be reopened or have
    # its final result changed.
    if attempt.status in {
        EvaluationStatus.PASSED,
        EvaluationStatus.FAILED,
    }:
        if payload.status != attempt.status:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "A completed evaluation attempt cannot be "
                    "reopened or have its result changed."
                ),
            )

    if payload.status == EvaluationStatus.IN_PROGRESS:
        if attempt.started_at is None:
            attempt.started_at = datetime.now(timezone.utc)

    if payload.status in {
        EvaluationStatus.PASSED,
        EvaluationStatus.FAILED,
    }:
        if attempt.started_at is None:
            attempt.started_at = datetime.now(timezone.utc)

        if attempt.ended_at is None:
            attempt.ended_at = datetime.now(timezone.utc)

    attempt.status = payload.status

    if payload.notes is not None:
        attempt.notes = payload.notes

    session.add(attempt)
    session.commit()
    session.refresh(attempt)

    return attempt


# ============================================================
# EVALUATION RETRY PAYMENT
# ============================================================


@router.post(
    "/evaluation-cycles/{cycle_id}/retry-payment",
    response_model=EvaluationRetryPaymentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_evaluation_retry_payment(
    cycle_id: UUID,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> EvaluationRetryPayment:
    """
    Create the ₹15,000 payment required for a new
    evaluation cycle after a failed cycle.
    """

    cycle = _get_cycle_or_404(
        cycle_id,
        session,
    )

    attempts = _get_cycle_attempts(
        cycle.id,
        session,
    )

    if not _cycle_has_failed(attempts):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "An evaluation retry fee can only be created "
                "after the cycle has failed."
            ),
        )

    existing = session.exec(
        select(EvaluationRetryPayment).where(
            EvaluationRetryPayment.retry_of_cycle_id
            == cycle.id
        )
    ).first()

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "A retry payment already exists for "
                "this evaluation cycle."
            ),
        )

    retry_payment = EvaluationRetryPayment(
        enrollment_id=cycle.enrollment_id,
        retry_of_cycle_id=cycle.id,
        amount=EVALUATION_RETRY_FEE,
    )

    session.add(retry_payment)
    session.commit()
    session.refresh(retry_payment)

    return retry_payment


@router.patch(
    "/evaluation-retry-payments/{payment_id}/status",
    response_model=EvaluationRetryPaymentResponse,
)
def update_evaluation_retry_payment_status(
    payment_id: UUID,
    payload: EvaluationRetryPaymentStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> EvaluationRetryPayment:
    payment = session.get(
        EvaluationRetryPayment,
        payment_id,
    )

    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation retry payment not found.",
        )

    # A paid retry payment cannot be reversed.
    if (
        payment.status == EvaluationRetryPaymentStatus.PAID
        and payload.status != EvaluationRetryPaymentStatus.PAID
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A paid evaluation retry fee cannot be changed.",
        )

    if payload.status == EvaluationRetryPaymentStatus.PAID:
        if payment.paid_at is None:
            payment.paid_at = datetime.now(timezone.utc)

    if payload.gateway_ref is not None:
        payment.gateway_ref = payload.gateway_ref

    payment.status = payload.status

    session.add(payment)
    session.commit()
    session.refresh(payment)

    return payment
