from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import UserAccount, Enrollment, EvaluationAttempt, EvaluationCycle, EvaluationRetryPayment, Reward, Student
from app.models.enums import EvaluationRetryPaymentStatus
from app.schemas.legacy_archive import (
    LegacyAttemptArchive, LegacyCycleList, LegacyEvaluationCycleArchive,
    LegacyEvaluationPaymentArchive, LegacyPaymentList, LegacyRewardArchive, LegacyRewardList,
)

router = APIRouter(prefix="/admin/legacy", tags=["legacy archive"])


def _cycle_status(attempts: list[EvaluationAttempt]) -> str:
    if not attempts:
        return "not_started"
    if any(row.status.value == "failed" for row in attempts):
        return "failed"
    if len({row.phase for row in attempts if row.status.value == "passed"}) == 2:
        return "passed"
    return "in_progress"


def _cycle_row(session: Session, cycle: EvaluationCycle) -> LegacyEvaluationCycleArchive:
    enrollment = session.get(Enrollment, cycle.enrollment_id)
    student = session.get(Student, enrollment.student_id)
    attempts = list(session.exec(select(EvaluationAttempt).where(
        EvaluationAttempt.evaluation_cycle_id == cycle.id
    ).order_by(EvaluationAttempt.phase, EvaluationAttempt.id)))
    return LegacyEvaluationCycleArchive(
        **cycle.model_dump(), student_id=student.id, student_name=student.full_name,
        historical_status=_cycle_status(attempts),
        attempts=[LegacyAttemptArchive(**row.model_dump()) for row in attempts],
    )


@router.get("/evaluation-cycles", response_model=LegacyCycleList, deprecated=True)
def list_legacy_cycles(
    student_id: UUID | None = None, enrollment_id: UUID | None = None,
    historical_status: str | None = None, created_from: datetime | None = None,
    created_to: datetime | None = None, limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0), session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
):
    query = select(EvaluationCycle).join(Enrollment, Enrollment.id == EvaluationCycle.enrollment_id)
    if student_id: query = query.where(Enrollment.student_id == student_id)
    if enrollment_id: query = query.where(EvaluationCycle.enrollment_id == enrollment_id)
    if created_from: query = query.where(EvaluationCycle.created_at >= created_from)
    if created_to: query = query.where(EvaluationCycle.created_at <= created_to)
    rows = [_cycle_row(session, row) for row in session.exec(query.order_by(EvaluationCycle.created_at.desc(), EvaluationCycle.id))]
    if historical_status: rows = [row for row in rows if row.historical_status == historical_status]
    return LegacyCycleList(items=rows[offset:offset + limit], total=len(rows), limit=limit, offset=offset)


@router.get("/evaluation-cycles/{cycle_id}", response_model=LegacyEvaluationCycleArchive, deprecated=True)
def get_legacy_cycle(cycle_id: UUID, session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin)):
    cycle = session.get(EvaluationCycle, cycle_id)
    if cycle is None: raise HTTPException(404, "Legacy evaluation cycle not found.")
    return _cycle_row(session, cycle)


def _reward_row(session: Session, reward: Reward) -> LegacyRewardArchive:
    cycle = session.get(EvaluationCycle, reward.evaluation_cycle_id)
    enrollment = session.get(Enrollment, cycle.enrollment_id)
    student = session.get(Student, enrollment.student_id)
    state = "disbursed" if reward.paid_to_student_at else "received" if reward.received_at else "recorded"
    return LegacyRewardArchive(**reward.model_dump(), enrollment_id=enrollment.id, student_id=student.id,
        student_name=student.full_name, cycle_number=cycle.cycle_number, historical_status=state)


@router.get("/rewards", response_model=LegacyRewardList, deprecated=True)
def list_legacy_rewards(
    student_id: UUID | None = None, enrollment_id: UUID | None = None, historical_status: str | None = None,
    received_from: datetime | None = None, received_to: datetime | None = None,
    limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0),
    session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin),
):
    query = select(Reward).join(EvaluationCycle, EvaluationCycle.id == Reward.evaluation_cycle_id).join(Enrollment, Enrollment.id == EvaluationCycle.enrollment_id)
    if student_id: query = query.where(Enrollment.student_id == student_id)
    if enrollment_id: query = query.where(Enrollment.id == enrollment_id)
    if received_from: query = query.where(Reward.received_at >= received_from)
    if received_to: query = query.where(Reward.received_at <= received_to)
    rows = [_reward_row(session, row) for row in session.exec(query.order_by(Reward.paid_to_student_at.desc(), Reward.received_at.desc(), Reward.id))]
    if historical_status: rows = [row for row in rows if row.historical_status == historical_status]
    return LegacyRewardList(items=rows[offset:offset + limit], total=len(rows), limit=limit, offset=offset)


@router.get("/rewards/{reward_id}", response_model=LegacyRewardArchive, deprecated=True)
def get_legacy_reward(reward_id: UUID, session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin)):
    reward = session.get(Reward, reward_id)
    if reward is None: raise HTTPException(404, "Legacy reward not found.")
    return _reward_row(session, reward)


def _payment_row(session: Session, payment: EvaluationRetryPayment) -> LegacyEvaluationPaymentArchive:
    enrollment = session.get(Enrollment, payment.enrollment_id); student = session.get(Student, enrollment.student_id)
    return LegacyEvaluationPaymentArchive(**payment.model_dump(), student_id=student.id, student_name=student.full_name,
        reconciliation_code="legacy_reconciliation_required" if payment.status == EvaluationRetryPaymentStatus.PAID else None)


@router.get("/evaluation-payments", response_model=LegacyPaymentList, deprecated=True)
def list_legacy_payments(
    student_id: UUID | None = None, enrollment_id: UUID | None = None,
    payment_status: EvaluationRetryPaymentStatus | None = Query(None, alias="status"),
    paid_from: datetime | None = None, paid_to: datetime | None = None,
    limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0),
    session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin),
):
    query = select(EvaluationRetryPayment).join(Enrollment, Enrollment.id == EvaluationRetryPayment.enrollment_id)
    if student_id: query = query.where(Enrollment.student_id == student_id)
    if enrollment_id: query = query.where(Enrollment.id == enrollment_id)
    if payment_status: query = query.where(EvaluationRetryPayment.status == payment_status)
    if paid_from: query = query.where(EvaluationRetryPayment.paid_at >= paid_from)
    if paid_to: query = query.where(EvaluationRetryPayment.paid_at <= paid_to)
    rows = [_payment_row(session, row) for row in session.exec(query.order_by(EvaluationRetryPayment.paid_at.desc(), EvaluationRetryPayment.id))]
    return LegacyPaymentList(items=rows[offset:offset + limit], total=len(rows), limit=limit, offset=offset)


@router.get("/evaluation-payments/{payment_id}", response_model=LegacyEvaluationPaymentArchive, deprecated=True)
def get_legacy_payment(payment_id: UUID, session: Session = Depends(get_session), _admin: UserAccount = Depends(get_current_admin)):
    payment = session.get(EvaluationRetryPayment, payment_id)
    if payment is None: raise HTTPException(404, "Legacy evaluation payment not found.")
    return _payment_row(session, payment)
