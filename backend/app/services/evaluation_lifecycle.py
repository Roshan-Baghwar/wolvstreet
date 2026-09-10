"""Derived Academy milestones. Never changes enrollment or course finances."""
from calendar import monthrange
from datetime import date
from uuid import UUID

from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Cohort, Enrollment, EvaluationAttempt, EvaluationCycle, EvaluationRetryPayment, Product, Reward, Student
from app.models.enums import EnrollmentStatus, EvaluationPhase, EvaluationStatus, ProductType
from app.schemas.evaluation_lifecycle import EvaluationLifecycle
from app.core.evaluation_policy import EVALUATION_FEE
from app.services.academy_operations import academy_local_now
from app.core.legacy_retirement import LegacyRetirementCode, retired


def academy_today() -> date:
    return academy_local_now().date()


def add_months(start: date, months: int) -> date:
    # Always anchored to original start: Jan 31 -> Feb 28/29 -> Mar 31.
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    month += 1
    return date(year, month, min(start.day, monthrange(year, month)[1]))


def cycle_result(attempts) -> str:
    if any(a.status == EvaluationStatus.FAILED for a in attempts):
        return "failed"
    passed = {a.phase for a in attempts if a.status == EvaluationStatus.PASSED}
    if passed == {EvaluationPhase.WOLVS_PRE_EVALUATION, EvaluationPhase.WOLVS_FINAL_EVALUATION}:
        return "passed"
    return "in_progress"


def evaluation_lifecycle(session: Session, enrollment_id: UUID, today: date | None = None) -> EvaluationLifecycle:
    today = today or academy_today()
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(404, "Enrollment not found.")
    product = session.get(Product, enrollment.product_id)
    cohort = session.get(Cohort, enrollment.cohort_id) if enrollment.cohort_id else None
    cycles = session.exec(select(EvaluationCycle).where(EvaluationCycle.enrollment_id == enrollment_id).order_by(EvaluationCycle.cycle_number, EvaluationCycle.created_at)).all()
    attempts = session.exec(select(EvaluationAttempt).join(EvaluationCycle, EvaluationCycle.id == EvaluationAttempt.evaluation_cycle_id).where(EvaluationCycle.enrollment_id == enrollment_id)).all()
    rewards = session.exec(select(Reward).join(EvaluationCycle, EvaluationCycle.id == Reward.evaluation_cycle_id).where(EvaluationCycle.enrollment_id == enrollment_id)).all()
    payments = session.exec(select(EvaluationRetryPayment).where(EvaluationRetryPayment.enrollment_id == enrollment_id)).all()
    return build_lifecycle(enrollment, product, cohort, session.get(Student, enrollment.student_id), cycles, attempts, rewards, payments, today)


def build_lifecycle(enrollment, product, cohort, student, cycles, attempts, rewards, payments, today):
    """Shared derivation for detail and batched registry reads; no DB queries."""
    by_cycle = {}
    for attempt in attempts:
        by_cycle.setdefault(attempt.evaluation_cycle_id, []).append(attempt)
    reward_by_cycle = {r.evaluation_cycle_id: r for r in rewards}
    cycle_rows = []
    for cycle in cycles:
        reward = reward_by_cycle.get(cycle.id)
        cycle_rows.append(dict(**cycle.model_dump(), is_legacy=cycle.opportunity_number is None,
            attempts=[a.model_dump() for a in by_cycle.get(cycle.id, [])],
            result=cycle_result(by_cycle.get(cycle.id, [])),
            reward=reward.model_dump() if reward else None,
            reward_state=("disbursed" if reward.paid_to_student_at else "ready_to_disburse" if reward.received_at else "awaiting_receipt") if reward else "none"))
    academy = product.type == ProductType.ACADEMY
    early = False  # Retired outcomes are historical evidence only.
    # Historical summary only: success never closes later paid milestones.
    evaluation_complete = any(c["result"] == "passed" for c in cycle_rows)
    busy = any(c["result"] == "in_progress" for c in cycle_rows)
    months = product.duration_months
    reason = "not_academy" if not academy else "missing_cohort" if not cohort else "unknown_duration" if not months or months < 1 else None
    end = cohort.end_date if cohort else None
    if end is None and reason is None:
        end = add_months(cohort.start_date, months)
    normal = today >= end if academy and end else None
    cycle_by_number = {c["opportunity_number"]: c for c in cycle_rows if c["opportunity_number"] is not None}
    payment_by_number = {p.opportunity_number: p for p in payments if p.opportunity_number is not None}
    highest = max(cycle_by_number, default=0)
    opportunities = []
    if reason is None:
        for number in range(1, months + 1):
            available_from = add_months(cohort.start_date, number)
            cycle = cycle_by_number.get(number)
            state = ("used" if cycle else
                     "inactive" if enrollment.status != EnrollmentStatus.ACTIVE else
                     "earlier_milestone" if number < highest else
                     "not_yet_available" if today < available_from else
                     "cycle_in_progress" if busy else "available")
            payment = payment_by_number.get(number)
            opportunities.append(dict(opportunity_number=number, available_from=available_from,
                is_available=state == "available", is_used=cycle is not None, state=state,
                payment=payment.model_dump() if payment else None, cycle=cycle))
    scheduled = {o["opportunity_number"] for o in opportunities}
    for number in sorted((set(cycle_by_number) | set(payment_by_number)) - scheduled):
        payment = payment_by_number.get(number)
        opportunities.append(dict(opportunity_number=number, available_from=None,
            is_available=False, is_used=number in cycle_by_number, state="historical",
            payment=payment.model_dump() if payment else None, cycle=cycle_by_number.get(number)))
    opportunities.sort(key=lambda o: o["opportunity_number"])
    return EvaluationLifecycle.model_validate(dict(enrollment_id=enrollment.id, status=enrollment.status,
        student=student.model_dump(), fee_amount=enrollment.fee_amount,
        evaluation_fee_amount=EVALUATION_FEE, product=product.model_dump(), cohort=cohort.model_dump() if cohort else None,
        start_date=cohort.start_date if cohort else None, end_date=end, timing_unknown_reason=reason,
        early_completion_eligible=early, normal_completion_eligible=normal,
        completed=enrollment.status == EnrollmentStatus.COMPLETED, evaluation_complete=evaluation_complete,
        opportunities=opportunities, cycles=cycle_rows,
        legacy_payments=[p.model_dump() for p in payments if p.opportunity_number is None]))


def is_eligible_for_early_completion(session: Session, enrollment_id: UUID) -> bool:
    return False


def available_opportunity(session: Session, enrollment_id: UUID, number: int):
    retired(LegacyRetirementCode.EVALUATION)
    # Serialize enrollment-scoped writes on PostgreSQL. SQLite also has unique
    # milestone constraints; its write transaction serialization is database-wide.
    enrollment = session.exec(select(Enrollment).where(Enrollment.id == enrollment_id).with_for_update()).first()
    if enrollment is None:
        raise HTTPException(404, "Enrollment not found.")
    if enrollment.status != EnrollmentStatus.ACTIVE:
        raise HTTPException(400, "Evaluation participation requires an ACTIVE enrollment.")
    lifecycle = evaluation_lifecycle(session, enrollment_id)
    if lifecycle.timing_unknown_reason:
        raise HTTPException(400, f"Cannot schedule evaluation: {lifecycle.timing_unknown_reason}.")
    opportunity = next((o for o in lifecycle.opportunities if o.opportunity_number == number), None)
    if opportunity is None:
        raise HTTPException(400, "Opportunity number is outside the course duration.")
    if not opportunity.is_available:
        raise HTTPException(409, f"Evaluation opportunity unavailable: {opportunity.state}.")
    return lifecycle, opportunity
