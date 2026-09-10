from collections import defaultdict
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Cohort, Enrollment, EvaluationAttempt, EvaluationCycle, EvaluationRetryPayment, Product, Reward, Student
from app.models.enums import EnrollmentStatus, EvaluationStatus, ProductType
from app.schemas.evaluation_lifecycle import AcademyCompletionResponse, EvaluationRegistryResponse, EvaluationRegistryRow
from app.services.evaluation_lifecycle import academy_today, add_months, build_lifecycle, evaluation_lifecycle

router = APIRouter(tags=["evaluations"])


@router.post("/enrollments/{enrollment_id}/complete", response_model=AcademyCompletionResponse)
def complete_academy(enrollment_id: UUID, session: Session = Depends(get_session),
                     _admin: AdminUser = Depends(get_current_admin)):
    enrollment = session.exec(select(Enrollment).where(Enrollment.id == enrollment_id).with_for_update()).first()
    if enrollment is None:
        raise HTTPException(404, "Enrollment not found.")
    product = session.get(Product, enrollment.product_id)
    if product is None or product.type != ProductType.ACADEMY:
        raise HTTPException(400, "Completion through this action applies only to Academy enrollments.")
    if enrollment.status == EnrollmentStatus.COMPLETED:
        raise HTTPException(409, "Academy enrollment is already completed.")
    if enrollment.status != EnrollmentStatus.ACTIVE:
        raise HTTPException(409, "Only an Active Academy enrollment can be completed through this action.")
    cohort = session.get(Cohort, enrollment.cohort_id) if enrollment.cohort_id else None
    end_date = cohort.end_date if cohort else None
    if end_date is None and cohort is not None and product.duration_months and product.duration_months > 0:
        end_date = add_months(cohort.start_date, product.duration_months)
    if end_date is None:
        raise HTTPException(409, "Academy course timing is unavailable; normal completion cannot be verified.")
    if academy_today() < end_date:
        raise HTTPException(409, "Academy enrollment is not yet eligible for normal course completion.")
    enrollment.status = EnrollmentStatus.COMPLETED
    session.add(enrollment)
    session.commit()
    return AcademyCompletionResponse(mode="normal", lifecycle=evaluation_lifecycle(session, enrollment_id))


@router.get("/admin/evaluations", response_model=EvaluationRegistryResponse, deprecated=True)
def evaluation_registry(
    search: str | None = None, enrollment_status: EnrollmentStatus | None = None,
    state: Literal["not_started", "in_progress", "passed", "failed", "reward_pending"] | None = None,
    payment_state: Literal["none", "pending", "paid", "failed", "refunded"] | None = None,
    available: bool | None = None, early_completion_eligible: bool | None = None,
    product_id: UUID | None = None, cohort_id: UUID | None = None,
    limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0),
    session: Session = Depends(get_session), _admin: AdminUser = Depends(get_current_admin),
):
    query = (select(Enrollment, Student, Product, Cohort)
             .join(Student, Student.id == Enrollment.student_id)
             .join(Product, Product.id == Enrollment.product_id)
             .outerjoin(Cohort, Cohort.id == Enrollment.cohort_id)
             .where(Product.type == ProductType.ACADEMY))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(or_(Student.full_name.ilike(term), Student.email.ilike(term), Student.phone.ilike(term)))
    if enrollment_status:
        query = query.where(Enrollment.status == enrollment_status)
    if product_id:
        query = query.where(Product.id == product_id)
    if cohort_id:
        query = query.where(Cohort.id == cohort_id)
    contexts = session.exec(query.order_by(Enrollment.enrolled_at.desc(), Enrollment.id)).all()
    if not contexts:
        return EvaluationRegistryResponse(items=[], total=0, limit=limit, offset=offset)
    ids = [e.id for e, _, _, _ in contexts]
    # Five grouped queries, not detail requests per enrollment. Derived filters
    # are applied before pagination so total/page membership stay correct.
    cycles, attempts, rewards, payments = (defaultdict(list) for _ in range(4))
    for row in session.exec(select(EvaluationCycle).where(EvaluationCycle.enrollment_id.in_(ids)).order_by(EvaluationCycle.cycle_number, EvaluationCycle.created_at)):
        cycles[row.enrollment_id].append(row)
    for row, eid in session.exec(select(EvaluationAttempt, EvaluationCycle.enrollment_id).join(EvaluationCycle, EvaluationCycle.id == EvaluationAttempt.evaluation_cycle_id).where(EvaluationCycle.enrollment_id.in_(ids))):
        attempts[eid].append(row)
    for row, eid in session.exec(select(Reward, EvaluationCycle.enrollment_id).join(EvaluationCycle, EvaluationCycle.id == Reward.evaluation_cycle_id).where(EvaluationCycle.enrollment_id.in_(ids))):
        rewards[eid].append(row)
    for row in session.exec(select(EvaluationRetryPayment).where(EvaluationRetryPayment.enrollment_id.in_(ids))):
        payments[row.enrollment_id].append(row)
    items = []
    today = academy_today()
    for enrollment, student, product, cohort in contexts:
        eid = enrollment.id
        data = build_lifecycle(enrollment, product, cohort, student, cycles[eid], attempts[eid], rewards[eid], payments[eid], today)
        latest = data.cycles[-1] if data.cycles else None
        active = next((c for c in data.cycles if c.result == "in_progress"), None)
        active_attempt = next((a for a in (active.attempts if active else []) if a.status in (EvaluationStatus.NOT_STARTED, EvaluationStatus.IN_PROGRESS)), None)
        stage = active_attempt.phase.value if active_attempt else ("final_required" if active and active.attempts else "pre_required" if active else None)
        available_number = next((o.opportunity_number for o in data.opportunities if o.is_available), None)
        next_op = next((o for o in data.opportunities if not o.is_used and o.available_from is not None and o.available_from > today), None)
        payment_states = {p.status.value for p in payments[eid]}
        payment_summary = next((s for s in ["pending", "failed", "paid", "refunded"] if s in payment_states), "none")
        reward_summary = next((s for s in ["ready_to_disburse", "awaiting_receipt"] if any(c.reward_state == s for c in data.cycles)), "none")
        if reward_summary == "none":
            reward_summary = "record_required" if any(c.result == "passed" and not c.reward for c in data.cycles) else "disbursed" if any(c.reward for c in data.cycles) else "none"
        latest_result = latest.result if latest else "not_started"
        if state and (state == "reward_pending" and reward_summary not in ("record_required", "awaiting_receipt", "ready_to_disburse") or state != "reward_pending" and latest_result != state):
            continue
        if payment_state and payment_summary != payment_state:
            continue
        if available is not None and (available_number is not None) != available:
            continue
        if early_completion_eligible is not None and data.early_completion_eligible != early_completion_eligible:
            continue
        items.append(EvaluationRegistryRow(enrollment_id=eid, status=enrollment.status,
            enrolled_at=enrollment.enrolled_at, fee_amount=enrollment.fee_amount, student=data.student,
            product=data.product, cohort=data.cohort, opportunity_count=len(data.opportunities),
            used_opportunity_count=sum(o.is_used for o in data.opportunities), available_opportunity=available_number,
            next_opportunity=next_op.opportunity_number if next_op else None,
            next_available_from=next_op.available_from if next_op else None, active_stage=stage,
            latest_result=latest_result, payment_state=payment_summary, reward_state=reward_summary,
            early_completion_eligible=data.early_completion_eligible, normal_completion_eligible=data.normal_completion_eligible,
            completed=data.completed))
    return EvaluationRegistryResponse(items=items[offset:offset + limit], total=len(items), limit=limit, offset=offset)
