from datetime import datetime, timezone
from sqlalchemy.exc import IntegrityError
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import (
    UserAccount,
    Enrollment,
    EvaluationAttempt,
    EvaluationCycle,
    EvaluationRetryPayment,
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

from app.core.evaluation_policy import EVALUATION_FEE, EVALUATION_CURRENCY
from app.services.evaluation_lifecycle import available_opportunity, evaluation_lifecycle
from app.services.enrollment_guards import require_active_academy
from app.schemas.evaluation_lifecycle import EvaluationLifecycle
from app.core.legacy_retirement import LegacyRetirementCode, retired

router = APIRouter(tags=["evaluations"])


def _commit(session):
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Evaluation record conflicts with an existing record.")


@router.get("/enrollments/{enrollment_id}/evaluation-lifecycle", response_model=EvaluationLifecycle, deprecated=True)
def read_evaluation_lifecycle(enrollment_id: UUID, session: Session = Depends(get_session),
                              _admin: UserAccount = Depends(get_current_admin)):
    return evaluation_lifecycle(session, enrollment_id)


@router.post("/enrollments/{enrollment_id}/evaluation-opportunities/{opportunity_number}/payment",
             response_model=EvaluationRetryPaymentResponse, status_code=201)
def create_opportunity_payment(enrollment_id: UUID, opportunity_number: int,
                               session: Session = Depends(get_session),
                               _admin: UserAccount = Depends(get_current_admin)):
    return _create_payment(enrollment_id, opportunity_number, session)


def _create_payment(enrollment_id, number, session, retry_of_cycle_id=None):
    retired(LegacyRetirementCode.PAYMENT)
    _, opportunity = available_opportunity(session, enrollment_id, number)
    if opportunity.payment is not None:
        raise HTTPException(409, "An evaluation payment already exists for this opportunity.")
    payment = EvaluationRetryPayment(enrollment_id=enrollment_id, opportunity_number=number,
        retry_of_cycle_id=retry_of_cycle_id, amount=EVALUATION_FEE, currency=EVALUATION_CURRENCY)
    session.add(payment)
    _commit(session)
    session.refresh(payment)
    return payment


@router.post("/enrollments/{enrollment_id}/evaluation-opportunities/{opportunity_number}/cycle",
             response_model=EvaluationCycleResponse, status_code=201)
def create_opportunity_cycle(enrollment_id: UUID, opportunity_number: int,
                             session: Session = Depends(get_session),
                             _admin: UserAccount = Depends(get_current_admin)):
    return _create_cycle(enrollment_id, opportunity_number, session)


def _create_cycle(enrollment_id, number, session, retry_of_cycle_id=None):
    retired(LegacyRetirementCode.EVALUATION)
    lifecycle, opportunity = available_opportunity(session, enrollment_id, number)
    if opportunity.payment is None or opportunity.payment.status != EvaluationRetryPaymentStatus.PAID:
        raise HTTPException(402, "The evaluation fee must be paid before starting this opportunity.")
    cycle = EvaluationCycle(enrollment_id=enrollment_id, opportunity_number=number,
        cycle_number=max((c.cycle_number for c in lifecycle.cycles), default=0) + 1,
        retry_of_cycle_id=retry_of_cycle_id)
    session.add(cycle)
    _commit(session)
    session.refresh(cycle)
    return cycle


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
    attempt = session.exec(select(EvaluationAttempt).where(EvaluationAttempt.id == attempt_id).with_for_update()).first()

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
    deprecated=True,
    response_model=EvaluationCycleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_evaluation_cycle(
    enrollment_id: UUID,
    payload: EvaluationCycleCreateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> EvaluationCycle:
    retired(LegacyRetirementCode.EVALUATION)
    _get_enrollment_or_404(enrollment_id, session)
    if payload.enrollment_id != enrollment_id:
        raise HTTPException(400, "Enrollment ID in request body does not match URL.")
    number = payload.opportunity_number
    if payload.retry_of_cycle_id is not None:
        source = _get_cycle_or_404(payload.retry_of_cycle_id, session)
        if source.enrollment_id != enrollment_id:
            raise HTTPException(400, "Retry source cycle does not belong to this enrollment.")
        if not _cycle_has_failed(_get_cycle_attempts(source.id, session)):
            raise HTTPException(400, "The previous evaluation cycle must have failed.")
        if number is None and source.opportunity_number is not None:
            number = source.opportunity_number + 1
        if source.opportunity_number is not None and number <= source.opportunity_number:
            raise HTTPException(400, "Select a later evaluation milestone.")
    if number is None:
        raise HTTPException(400, "Specify opportunity_number; historical cycle sequence does not identify a milestone.")
    return _create_cycle(enrollment_id, number, session, payload.retry_of_cycle_id)


@router.get(
    "/enrollments/{enrollment_id}/evaluation-cycles",
    deprecated=True,
    response_model=List[EvaluationCycleResponse],
)
def list_evaluation_cycles(
    enrollment_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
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
    _admin: UserAccount = Depends(get_current_admin),
) -> EvaluationAttempt:
    retired(LegacyRetirementCode.EVALUATION)
    cycle = _get_cycle_or_404(
        cycle_id,
        session,
    )

    require_active_academy(session, cycle.enrollment_id, cycle.opportunity_number)
    session.exec(select(EvaluationCycle).where(EvaluationCycle.id == cycle.id).with_for_update()).first()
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
                "cycle. Use a later paid evaluation opportunity."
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
    _commit(session)
    session.refresh(attempt)

    return attempt


@router.get(
    "/evaluation-cycles/{cycle_id}/evaluations",
    deprecated=True,
    response_model=List[EvaluationAttemptResponse],
)
def list_evaluation_attempts(
    cycle_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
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
    _admin: UserAccount = Depends(get_current_admin),
) -> EvaluationAttempt:
    retired(LegacyRetirementCode.EVALUATION)
    existing = session.get(EvaluationAttempt, attempt_id)
    if existing is None:
        raise HTTPException(404, "Evaluation attempt not found.")
    cycle = session.get(EvaluationCycle, existing.evaluation_cycle_id)
    require_active_academy(session, existing.enrollment_id, cycle.opportunity_number)
    attempt = _get_attempt_or_404(attempt_id, session)
    session.refresh(attempt)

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
    _commit(session)
    session.refresh(attempt)

    return attempt


# ============================================================
# EVALUATION RETRY PAYMENT
# ============================================================


@router.post(
    "/evaluation-cycles/{cycle_id}/retry-payment",
    deprecated=True,
    response_model=EvaluationRetryPaymentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_evaluation_retry_payment(
    cycle_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> EvaluationRetryPayment:
    retired(LegacyRetirementCode.PAYMENT)
    """Deprecated wrapper: next milestone after a known failed milestone."""
    cycle = _get_cycle_or_404(cycle_id, session)
    if not _cycle_has_failed(_get_cycle_attempts(cycle.id, session)):
        raise HTTPException(400, "An evaluation payment can only follow a failed cycle through this legacy route.")
    if cycle.opportunity_number is None:
        raise HTTPException(409, "Legacy milestone unknown; use the explicit opportunity payment endpoint.")
    return _create_payment(cycle.enrollment_id, cycle.opportunity_number + 1, session, cycle.id)


@router.patch("/evaluation-payments/{payment_id}/status", response_model=EvaluationRetryPaymentResponse)
@router.patch(
    "/evaluation-retry-payments/{payment_id}/status",
    deprecated=True,
    response_model=EvaluationRetryPaymentResponse,
)
def update_evaluation_retry_payment_status(
    payment_id: UUID,
    payload: EvaluationRetryPaymentStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> EvaluationRetryPayment:
    retired(LegacyRetirementCode.PAYMENT)
    existing = session.get(EvaluationRetryPayment, payment_id)
    if existing is None:
        raise HTTPException(404, "Evaluation payment not found.")
    require_active_academy(session, existing.enrollment_id, existing.opportunity_number)
    payment = session.exec(select(EvaluationRetryPayment).where(EvaluationRetryPayment.id == payment_id).with_for_update().execution_options(populate_existing=True)).first()

    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation payment not found.",
        )

    # A paid evaluation payment cannot be reversed.
    if (
        payment.status == EvaluationRetryPaymentStatus.PAID
        and payload.status != EvaluationRetryPaymentStatus.PAID
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A paid evaluation fee cannot be changed.",
        )

    if payload.status == EvaluationRetryPaymentStatus.PAID:
        if payment.paid_at is None:
            payment.paid_at = datetime.now(timezone.utc)

    if payload.gateway_ref is not None:
        payment.gateway_ref = payload.gateway_ref

    payment.status = payload.status

    session.add(payment)
    _commit(session)
    session.refresh(payment)

    return payment
