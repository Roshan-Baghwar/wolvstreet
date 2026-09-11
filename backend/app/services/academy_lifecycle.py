import calendar
import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.time import utc_now_naive
from app.models import (
    AcademyEnrollmentTerm,
    AcademyLifecycleEvent,
    Cohort,
    Enrollment,
    Payment,
    Product,
)
from app.models.enums import (
    AcademyLifecycleEventType,
    AcademyTermSource,
    EnrollmentStatus,
    PaymentStatus,
    ProductType,
)
from app.services.enrollment_guards import lock_enrollment


ACADEMY_DURATION_MONTHS = 3


def add_calendar_months(value: datetime, months: int) -> datetime:
    absolute = value.year * 12 + value.month - 1 + months
    year, zero_month = divmod(absolute, 12)
    month = zero_month + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


def _at_utc_midnight(value: date) -> datetime:
    return datetime.combine(value, time.min)


def _as_utc_naive(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


def _event(session: Session, enrollment: Enrollment, term: AcademyEnrollmentTerm | None,
           event_type: AcademyLifecycleEventType, *, actor_admin_id: UUID | None = None,
           previous: EnrollmentStatus | None = None, new: EnrollmentStatus | None = None,
           metadata: dict | None = None, now: datetime | None = None) -> None:
    session.add(AcademyLifecycleEvent(
        enrollment_id=enrollment.id,
        term_id=term.id if term else None,
        event_type=event_type,
        actor_admin_id=actor_admin_id,
        occurred_at=now or utc_now_naive(),
        previous_status=previous,
        new_status=new,
        metadata_json=json.dumps(metadata, sort_keys=True) if metadata else None,
        system_generated=actor_admin_id is None,
    ))


def get_term(session: Session, enrollment_id: UUID, *, lock: bool = False) -> AcademyEnrollmentTerm | None:
    query = select(AcademyEnrollmentTerm).where(AcademyEnrollmentTerm.enrollment_id == enrollment_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return session.exec(query).first()


def _academy_context(session: Session, enrollment: Enrollment) -> tuple[Product, Cohort | None]:
    product = session.get(Product, enrollment.product_id)
    if product is None or product.type != ProductType.ACADEMY:
        raise HTTPException(409, {"reason_code": "academy_invalid_transition", "message": "This operation requires an Academy enrollment."})
    cohort = session.get(Cohort, enrollment.cohort_id) if enrollment.cohort_id else None
    return product, cohort


def activation_term_dates(product: Product, cohort: Cohort | None, activated_at: datetime) -> tuple[datetime, datetime, AcademyTermSource]:
    if product.duration_months != ACADEMY_DURATION_MONTHS:
        raise HTTPException(409, {"reason_code": "academy_invalid_duration", "message": "Academy activation requires the configured three-month programme."})
    if cohort is not None:
        start, end = _at_utc_midnight(cohort.start_date), _at_utc_midnight(cohort.end_date)
        if end <= start:
            raise HTTPException(409, {"reason_code": "academy_invalid_cohort_term", "message": "The cohort course dates are invalid."})
        return start, end, AcademyTermSource.COHORT
    return activated_at, add_calendar_months(activated_at, ACADEMY_DURATION_MONTHS), AcademyTermSource.ACTIVATION


def activate_academy(session: Session, enrollment_id: UUID, *, actor_admin_id: UUID | None = None,
                     now: datetime | None = None) -> tuple[Enrollment, AcademyEnrollmentTerm | None, str]:
    now = now or utc_now_naive()
    enrollment = lock_enrollment(session, enrollment_id)
    product, cohort = _academy_context(session, enrollment)
    existing = get_term(session, enrollment_id, lock=True)
    if enrollment.status == EnrollmentStatus.ACTIVE:
        if existing is None:
            return enrollment, None, "legacy_academy_term_reconciliation_required"
        return enrollment, existing, "already_active"
    if enrollment.status == EnrollmentStatus.COMPLETED:
        return enrollment, existing, "academy_already_completed"
    if enrollment.status == EnrollmentStatus.WITHDRAWN:
        return enrollment, existing, "academy_enrollment_withdrawn"
    start, end, source = activation_term_dates(product, cohort, now)
    if cohort is not None and now >= end:
        return enrollment, None, "academy_cohort_term_expired"
    if existing is None:
        existing = AcademyEnrollmentTerm(
            enrollment_id=enrollment.id,
            source_cohort_id=cohort.id if cohort else None,
            source=source,
            scheduled_start=start,
            scheduled_end=end,
            activated_at=now,
        )
        session.add(existing)
        session.flush()
        _event(session, enrollment, existing, AcademyLifecycleEventType.TERM_CREATED,
               actor_admin_id=actor_admin_id, metadata={"source": source.value}, now=now)
    previous = enrollment.status
    enrollment.status = EnrollmentStatus.ACTIVE
    session.add(enrollment)
    _event(session, enrollment, existing, AcademyLifecycleEventType.ACTIVATED,
           actor_admin_id=actor_admin_id, previous=previous, new=enrollment.status, now=now)
    session.flush()
    return enrollment, existing, "activated"


def complete_academy(session: Session, enrollment_id: UUID, *, actor_admin_id: UUID | None = None,
                     now: datetime | None = None) -> tuple[Enrollment, AcademyEnrollmentTerm]:
    now = now or utc_now_naive()
    enrollment = lock_enrollment(session, enrollment_id)
    _academy_context(session, enrollment)
    term = get_term(session, enrollment_id, lock=True)
    if enrollment.status == EnrollmentStatus.COMPLETED:
        if term is None:
            raise HTTPException(409, {"reason_code": "legacy_academy_term_reconciliation_required", "message": "Historical completion has no reliable Academy term."})
        return enrollment, term
    if enrollment.status == EnrollmentStatus.WITHDRAWN:
        raise HTTPException(409, {"reason_code": "academy_enrollment_withdrawn", "message": "A withdrawn Academy enrollment cannot be completed."})
    if enrollment.status != EnrollmentStatus.ACTIVE:
        raise HTTPException(409, {"reason_code": "academy_invalid_transition", "message": "Only an active Academy enrollment can be completed."})
    if term is None:
        raise HTTPException(409, {"reason_code": "academy_term_missing", "message": "Academy term reconciliation is required before completion."})
    if now < term.scheduled_end:
        raise HTTPException(409, {"reason_code": "academy_completion_not_due", "message": "Academy completion is not due before the snapshotted course end."})
    previous = enrollment.status
    enrollment.status = EnrollmentStatus.COMPLETED
    term.completed_at = now
    term.completion_reason = "scheduled_course_term_ended"
    term.updated_at = now
    session.add(enrollment)
    session.add(term)
    _event(session, enrollment, term, AcademyLifecycleEventType.COMPLETED,
           actor_admin_id=actor_admin_id, previous=previous, new=enrollment.status, now=now)
    session.flush()
    return enrollment, term


def withdraw_academy(session: Session, enrollment_id: UUID, reason: str, *, actor_admin_id: UUID | None,
                     now: datetime | None = None) -> tuple[Enrollment, AcademyEnrollmentTerm | None]:
    reason = reason.strip()
    if not reason or len(reason) > 500:
        raise HTTPException(422, {"reason_code": "academy_withdrawal_reason_invalid", "message": "A withdrawal reason between 1 and 500 characters is required."})
    now = now or utc_now_naive()
    enrollment = lock_enrollment(session, enrollment_id)
    _academy_context(session, enrollment)
    term = get_term(session, enrollment_id, lock=True)
    if enrollment.status == EnrollmentStatus.WITHDRAWN:
        return enrollment, term
    if enrollment.status == EnrollmentStatus.COMPLETED:
        raise HTTPException(409, {"reason_code": "academy_invalid_transition", "message": "A completed Academy enrollment cannot be withdrawn."})
    if enrollment.status not in (EnrollmentStatus.PENDING, EnrollmentStatus.ACTIVE):
        raise HTTPException(409, {"reason_code": "academy_invalid_transition", "message": "This Academy enrollment cannot be withdrawn."})
    previous = enrollment.status
    enrollment.status = EnrollmentStatus.WITHDRAWN
    if term:
        term.withdrawn_at = now
        term.withdrawal_reason = reason
        term.withdrawal_admin_id = actor_admin_id
        term.updated_at = now
        session.add(term)
    session.add(enrollment)
    _event(session, enrollment, term, AcademyLifecycleEventType.WITHDRAWN,
           actor_admin_id=actor_admin_id, previous=previous, new=enrollment.status,
           metadata={"reason": reason}, now=now)
    session.flush()
    return enrollment, term


def reconcile_legacy_academy_term(session: Session, enrollment_id: UUID, *, scheduled_start: datetime,
                                  scheduled_end: datetime, reason: str, actor_admin_id: UUID | None,
                                  now: datetime | None = None) -> AcademyEnrollmentTerm:
    reason = reason.strip()
    if not reason or len(reason) > 1000:
        raise HTTPException(422, {"reason_code": "academy_reconciliation_reason_invalid", "message": "A reconciliation reason between 1 and 1000 characters is required."})
    scheduled_start, scheduled_end = _as_utc_naive(scheduled_start), _as_utc_naive(scheduled_end)
    if scheduled_end != add_calendar_months(scheduled_start, ACADEMY_DURATION_MONTHS):
        raise HTTPException(422, {"reason_code": "academy_reconciliation_term_invalid", "message": "A cohortless Academy reconciliation term must span exactly three calendar months."})
    now = now or utc_now_naive()
    enrollment = lock_enrollment(session, enrollment_id)
    _academy_context(session, enrollment)
    if enrollment.status not in (EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED):
        raise HTTPException(409, {"reason_code": "academy_invalid_transition", "message": "Explicit legacy dates apply only to active or completed Academy enrollments."})
    existing = get_term(session, enrollment_id, lock=True)
    if existing is not None:
        if existing.scheduled_start == scheduled_start and existing.scheduled_end == scheduled_end:
            return existing
        raise HTTPException(409, {"reason_code": "academy_term_already_exists", "message": "This enrollment already has an authoritative Academy term."})
    term = AcademyEnrollmentTerm(
        enrollment_id=enrollment.id,
        source=AcademyTermSource.LEGACY_ADMIN,
        scheduled_start=scheduled_start,
        scheduled_end=scheduled_end,
        reconciled_by_admin_id=actor_admin_id,
        reconciliation_notes=reason,
    )
    session.add(term)
    session.flush()
    _event(session, enrollment, term, AcademyLifecycleEventType.LEGACY_TERM_RECONCILED,
           actor_admin_id=actor_admin_id, metadata={"reason": reason, "source": AcademyTermSource.LEGACY_ADMIN.value}, now=now)
    session.flush()
    return term


@dataclass
class AcademyReconciliationReport:
    checked: int = 0
    due_completed: list[UUID] = field(default_factory=list)
    terms_created: list[UUID] = field(default_factory=list)
    already_completed: list[UUID] = field(default_factory=list)
    withdrawn: list[UUID] = field(default_factory=list)
    pending: list[UUID] = field(default_factory=list)
    ambiguous: list[UUID] = field(default_factory=list)
    failed: list[dict] = field(default_factory=list)


def reconcile_academy_terms(session: Session, *, apply: bool = False, enrollment_id: UUID | None = None,
                            cohort_id: UUID | None = None, due_before: datetime | None = None,
                            limit: int = 200, actor_admin_id: UUID | None = None,
                            now: datetime | None = None) -> AcademyReconciliationReport:
    now = now or utc_now_naive()
    query = select(Enrollment).join(Product, Product.id == Enrollment.product_id).where(Product.type == ProductType.ACADEMY)
    if enrollment_id:
        query = query.where(Enrollment.id == enrollment_id)
    if cohort_id:
        query = query.where(Enrollment.cohort_id == cohort_id)
    rows = list(session.exec(query.order_by(Enrollment.enrolled_at, Enrollment.id).limit(limit)))
    report = AcademyReconciliationReport(checked=len(rows))
    for row in rows:
        try:
            if apply:
                # Lock the parent even when no term exists yet. This closes the
                # absent-row race between concurrent reconciliation operators.
                row = lock_enrollment(session, row.id)
            term = get_term(session, row.id, lock=apply)
            if row.status == EnrollmentStatus.PENDING:
                report.pending.append(row.id); continue
            if row.status == EnrollmentStatus.WITHDRAWN:
                report.withdrawn.append(row.id); continue
            if row.status == EnrollmentStatus.COMPLETED:
                report.already_completed.append(row.id)
                if term is None and row.cohort_id:
                    cohort = session.get(Cohort, row.cohort_id)
                    product = session.get(Product, row.product_id)
                    if cohort and product and cohort.end_date > cohort.start_date:
                        if apply:
                            term = AcademyEnrollmentTerm(enrollment_id=row.id, source_cohort_id=cohort.id,
                                source=AcademyTermSource.LEGACY_COHORT, scheduled_start=_at_utc_midnight(cohort.start_date),
                                scheduled_end=_at_utc_midnight(cohort.end_date), activated_at=None,
                                completed_at=None, completion_reason="legacy_historical_completion",
                                reconciled_by_admin_id=actor_admin_id, reconciliation_notes="Deterministic cohort date snapshot.")
                            session.add(term); session.flush(); _event(session, row, term, AcademyLifecycleEventType.LEGACY_TERM_RECONCILED, actor_admin_id=actor_admin_id, now=now)
                        report.terms_created.append(row.id)
                continue
            if term is None:
                product = session.get(Product, row.product_id)
                cohort = session.get(Cohort, row.cohort_id) if row.cohort_id else None
                paid = session.exec(select(Payment).where(Payment.enrollment_id == row.id, Payment.status == PaymentStatus.PAID).order_by(Payment.paid_at, Payment.id)).first()
                if cohort and cohort.end_date > cohort.start_date:
                    start, end, source, activated = _at_utc_midnight(cohort.start_date), _at_utc_midnight(cohort.end_date), AcademyTermSource.LEGACY_COHORT, (paid.paid_at.replace(tzinfo=None) if paid and paid.paid_at else None)
                elif paid and paid.paid_at and product and product.duration_months == ACADEMY_DURATION_MONTHS:
                    start, activated, source = paid.paid_at.replace(tzinfo=None), paid.paid_at.replace(tzinfo=None), AcademyTermSource.LEGACY_PAYMENT
                    end = add_calendar_months(start, ACADEMY_DURATION_MONTHS)
                else:
                    report.ambiguous.append(row.id); continue
                if apply:
                    term = AcademyEnrollmentTerm(enrollment_id=row.id, source_cohort_id=cohort.id if cohort else None,
                        source=source, scheduled_start=start, scheduled_end=end, activated_at=activated,
                        reconciled_by_admin_id=actor_admin_id, reconciliation_notes="Deterministic legacy lifecycle reconciliation.")
                    session.add(term); session.flush(); _event(session, row, term, AcademyLifecycleEventType.LEGACY_TERM_RECONCILED, actor_admin_id=actor_admin_id, now=now)
                report.terms_created.append(row.id)
            end = term.scheduled_end if term else end
            boundary = min(now, due_before) if due_before else now
            if end <= boundary:
                report.due_completed.append(row.id)
                if apply:
                    complete_academy(session, row.id, actor_admin_id=actor_admin_id, now=now)
        except (HTTPException, IntegrityError) as exc:
            report.failed.append({"enrollment_id": str(row.id), "reason": str(getattr(exc, "detail", exc))})
    if apply:
        session.commit()
    else:
        session.rollback()
    return report


def lifecycle_projection(session: Session, enrollment_id: UUID, *, now: datetime | None = None) -> dict:
    now = now or utc_now_naive()
    enrollment = session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(404, "Enrollment not found.")
    _academy_context(session, enrollment)
    term = get_term(session, enrollment_id)
    if enrollment.status == EnrollmentStatus.PENDING:
        state = "pending"
    elif enrollment.status == EnrollmentStatus.WITHDRAWN:
        state = "withdrawn"
    elif enrollment.status == EnrollmentStatus.COMPLETED:
        state = "completed"
    elif term is None:
        state = "reconciliation_required"
    elif now < term.scheduled_start:
        state = "scheduled"
    elif now >= term.scheduled_end:
        state = "completion_due"
    else:
        state = "active"
    # Keep the lifecycle response authoritative for the admin UI. Imports stay
    # local because Academy activation delegates back into this module.
    from app.services.enrollment_activation import enrollment_readiness
    from app.services.lab_eligibility import evaluate_lab_eligibility

    readiness = enrollment_readiness(session, enrollment_id)
    blockers = []
    if enrollment.status == EnrollmentStatus.PENDING:
        blockers.extend(f"consent_required:{item.value}" for item in readiness.missing_types)
        if not readiness.payment_paid:
            blockers.append("academy_payment_required")
        if readiness.activation_state == "eligible":
            product, cohort = _academy_context(session, enrollment)
            try:
                _start, end, _source = activation_term_dates(product, cohort, now)
                if cohort is not None and now >= end:
                    blockers.append("academy_cohort_term_expired")
            except HTTPException as exc:
                detail = exc.detail if isinstance(exc.detail, dict) else {}
                blockers.append(detail.get("reason_code", "academy_activation_blocked"))
    if enrollment.status == EnrollmentStatus.ACTIVE and term is None:
        blockers.append("legacy_academy_term_reconciliation_required")
    completion_due = bool(term and enrollment.status == EnrollmentStatus.ACTIVE and now >= term.scheduled_end)
    remaining_seconds = max(0, int((term.scheduled_end - now).total_seconds())) if term and enrollment.status == EnrollmentStatus.ACTIVE else None
    events = list(session.exec(select(AcademyLifecycleEvent).where(AcademyLifecycleEvent.enrollment_id == enrollment_id).order_by(AcademyLifecycleEvent.occurred_at, AcademyLifecycleEvent.id)))
    lab_eligibility = evaluate_lab_eligibility(session, enrollment.student_id)
    legacy_reconciliation_state = (
        "required" if enrollment.status != EnrollmentStatus.PENDING and term is None
        else "reconciled" if term and term.source in (AcademyTermSource.LEGACY_COHORT, AcademyTermSource.LEGACY_PAYMENT, AcademyTermSource.LEGACY_ADMIN)
        else "not_applicable"
    )
    return {"enrollment_status": enrollment.status, "state": state, "term": term,
            "activation_state": readiness.activation_state,
            "legacy_reconciliation_state": legacy_reconciliation_state,
            "lab_eligibility_satisfied": lab_eligibility.eligible,
            "completion_due": completion_due, "remaining_seconds": remaining_seconds,
            "blockers": blockers, "events": events}
