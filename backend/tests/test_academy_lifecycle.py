from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import (
    AcademyEnrollmentTerm,
    AcademyLifecycleEvent,
    Cohort,
    Enrollment,
    LegalConsent,
    Payment,
    Product,
    Student,
)
from app.models.enums import (
    AcademyLifecycleEventType,
    AcademyTermSource,
    BillingCycle,
    ConsentDocumentType,
    EnrollmentStatus,
    PaymentStatus,
    ProductType,
)
from app.services.academy_lifecycle import (
    activate_academy,
    add_calendar_months,
    complete_academy,
    lifecycle_projection,
    reconcile_legacy_academy_term,
    reconcile_academy_terms,
    withdraw_academy,
)
from app.services.enrollment_activation import activate_if_eligible
from app.services.lab_eligibility import evaluate_lab_eligibility
from tests.identity_helpers import admin_account


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)


def academy(*, status=EnrollmentStatus.PENDING, cohort=True, paid=True, consent=True,
            start=date(2027, 1, 1), end=date(2027, 4, 1)):
    with Session(engine) as session:
        student = Student(full_name="Academy Student", email=f"{uuid4().hex}@example.com", phone="9999999999")
        product = Product(name="Academy", type=ProductType.ACADEMY, price=Decimal("50000"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        group = Cohort(name="Cohort", city="Ranchi", start_date=start, end_date=end) if cohort else None
        session.add(student); session.add(product)
        if group: session.add(group)
        session.commit()
        enrollment = Enrollment(student_id=student.id, product_id=product.id, cohort_id=group.id if group else None, status=status, fee_amount=product.price)
        session.add(enrollment); session.commit()
        if paid:
            session.add(Payment(enrollment_id=enrollment.id, amount=product.price, status=PaymentStatus.PAID, paid_at=datetime(2027, 1, 31, 9)))
        if consent:
            for document_type in (ConsentDocumentType.ENROLLMENT_AGREEMENT, ConsentDocumentType.RISK_DISCLOSURE, ConsentDocumentType.PROGRAMME_POLICIES):
                session.add(LegalConsent(enrollment_id=enrollment.id, document_type=document_type, is_legacy_accepted=True))
        session.commit()
        return enrollment.id, student.id


def test_calendar_three_month_clamping_and_leap_year():
    assert add_calendar_months(datetime(2027, 1, 31, 8), 3) == datetime(2027, 4, 30, 8)
    assert add_calendar_months(datetime(2023, 11, 30, 8), 3) == datetime(2024, 2, 29, 8)


def test_activation_requires_readiness_and_snapshots_cohort_dates():
    missing_id, _ = academy(paid=False)
    with Session(engine) as session:
        result = activate_if_eligible(session, missing_id)
        assert result.activation_state == "consent_complete_awaiting_payment"
        assert session.get(Enrollment, missing_id).status == EnrollmentStatus.PENDING
    enrollment_id, _ = academy()
    with Session(engine) as session:
        result = activate_if_eligible(session, enrollment_id)
        session.commit()
        term = session.exec(select(AcademyEnrollmentTerm).where(AcademyEnrollmentTerm.enrollment_id == enrollment_id)).one()
        assert result.enrollment_status == EnrollmentStatus.ACTIVE
        assert (term.scheduled_start, term.scheduled_end) == (datetime(2027, 1, 1), datetime(2027, 4, 1))
        assert len(list(session.exec(select(AcademyLifecycleEvent).where(AcademyLifecycleEvent.enrollment_id == enrollment_id)))) == 2


def test_cohort_snapshot_does_not_follow_later_edits_and_midterm_activation_is_shortened():
    enrollment_id, _ = academy(start=date(2027, 1, 1), end=date(2027, 4, 1))
    with Session(engine) as session:
        enrollment = session.get(Enrollment, enrollment_id)
        activate_academy(session, enrollment_id, now=datetime(2027, 3, 1))
        term = session.exec(select(AcademyEnrollmentTerm).where(
            AcademyEnrollmentTerm.enrollment_id == enrollment_id)).one()
        cohort = session.get(Cohort, enrollment.cohort_id)
        cohort.end_date = date(2027, 5, 1)
        session.add(cohort); session.commit(); session.refresh(term)
        assert term.activated_at == datetime(2027, 3, 1)
        assert term.scheduled_end == datetime(2027, 4, 1)


def test_cohortless_term_starts_at_activation_and_is_idempotent():
    enrollment_id, _ = academy(cohort=False)
    with Session(engine) as session:
        activate_academy(session, enrollment_id, now=datetime(2027, 1, 31, 9))
        activate_academy(session, enrollment_id, now=datetime(2027, 2, 1, 9))
        session.commit()
        terms = list(session.exec(select(AcademyEnrollmentTerm).where(AcademyEnrollmentTerm.enrollment_id == enrollment_id)))
        assert len(terms) == 1
        assert terms[0].scheduled_end == datetime(2027, 4, 30, 9)


def test_late_cohort_activation_is_blocked_but_payment_truth_remains():
    enrollment_id, _ = academy(start=date(2026, 6, 1), end=date(2026, 9, 1))
    with Session(engine) as session:
        readiness = activate_if_eligible(session, enrollment_id)
        session.commit()
        assert readiness.activation_state == "academy_cohort_term_expired"
        assert session.get(Enrollment, enrollment_id).status == EnrollmentStatus.PENDING
        assert session.exec(select(Payment).where(Payment.enrollment_id == enrollment_id)).one().status == PaymentStatus.PAID
        assert get_term_count(session, enrollment_id) == 0


def get_term_count(session, enrollment_id):
    return len(list(session.exec(select(AcademyEnrollmentTerm).where(AcademyEnrollmentTerm.enrollment_id == enrollment_id))))


def test_completion_boundary_and_repeat_are_idempotent():
    enrollment_id, _ = academy()
    with Session(engine) as session:
        activate_academy(session, enrollment_id, now=datetime(2027, 2, 1))
        with pytest.raises(HTTPException) as early:
            complete_academy(session, enrollment_id, now=datetime(2027, 3, 31, 23, 59, 59))
        assert early.value.detail["reason_code"] == "academy_completion_not_due"
        complete_academy(session, enrollment_id, now=datetime(2027, 4, 1))
        complete_academy(session, enrollment_id, now=datetime(2027, 4, 2))
        session.commit()
        events = list(session.exec(select(AcademyLifecycleEvent).where(AcademyLifecycleEvent.enrollment_id == enrollment_id, AcademyLifecycleEvent.event_type == AcademyLifecycleEventType.COMPLETED)))
        assert len(events) == 1
        assert session.get(Enrollment, enrollment_id).status == EnrollmentStatus.COMPLETED


def test_pending_cannot_complete_and_completed_cannot_withdraw():
    pending_id, _ = academy()
    completed_id, _ = academy(status=EnrollmentStatus.COMPLETED)
    with Session(engine) as session:
        with pytest.raises(HTTPException) as pending:
            complete_academy(session, pending_id, now=datetime(2028, 1, 1))
        assert pending.value.detail["reason_code"] == "academy_invalid_transition"
        with pytest.raises(HTTPException) as completed:
            withdraw_academy(session, completed_id, "Cannot withdraw", actor_admin_id=None)
        assert completed.value.detail["reason_code"] == "academy_invalid_transition"


def test_withdrawal_is_terminal_audited_and_does_not_mutate_payment():
    enrollment_id, _ = academy()
    with Session(engine) as session:
        admin = admin_account(email="admin@example.com", hashed_password="x", full_name="Admin")
        session.add(admin); session.commit()
        activate_academy(session, enrollment_id, now=datetime(2027, 2, 1))
        withdraw_academy(session, enrollment_id, "Student elected to leave.", actor_admin_id=admin.id, now=datetime(2027, 2, 2))
        withdraw_academy(session, enrollment_id, "Repeated request", actor_admin_id=admin.id, now=datetime(2027, 2, 3))
        session.commit()
        term = session.exec(select(AcademyEnrollmentTerm).where(AcademyEnrollmentTerm.enrollment_id == enrollment_id)).one()
        assert term.withdrawal_reason == "Student elected to leave."
        assert session.exec(select(Payment).where(Payment.enrollment_id == enrollment_id)).one().status == PaymentStatus.PAID
        assert len(list(session.exec(select(AcademyLifecycleEvent).where(AcademyLifecycleEvent.event_type == AcademyLifecycleEventType.WITHDRAWN)))) == 1
        with pytest.raises(HTTPException): complete_academy(session, enrollment_id, now=datetime(2027, 5, 1))


def test_reconciliation_is_report_first_and_ambiguous_records_are_unchanged():
    reliable_id, _ = academy(status=EnrollmentStatus.ACTIVE, start=date(2026, 9, 1), end=date(2026, 12, 1))
    ambiguous_id, _ = academy(status=EnrollmentStatus.ACTIVE, cohort=False, paid=False)
    with Session(engine) as session:
        dry = reconcile_academy_terms(session, now=datetime(2027, 1, 1))
        assert reliable_id in dry.terms_created and reliable_id in dry.due_completed
        assert ambiguous_id in dry.ambiguous
        assert get_term_count(session, reliable_id) == 0
    with Session(engine) as session:
        applied = reconcile_academy_terms(session, apply=True, now=datetime(2027, 1, 1))
        assert reliable_id in applied.due_completed
        assert session.get(Enrollment, reliable_id).status == EnrollmentStatus.COMPLETED
        assert session.get(Enrollment, ambiguous_id).status == EnrollmentStatus.ACTIVE


def test_explicit_legacy_term_requires_three_month_dates_and_is_audited():
    enrollment_id, _ = academy(status=EnrollmentStatus.ACTIVE, cohort=False, paid=False)
    with Session(engine) as session:
        admin = admin_account(email="reconciler@example.com", hashed_password="x", full_name="Reconciler")
        session.add(admin); session.commit()
        with pytest.raises(HTTPException) as invalid:
            reconcile_legacy_academy_term(session, enrollment_id, scheduled_start=datetime(2026, 1, 31),
                scheduled_end=datetime(2026, 5, 1), reason="Verified from paper register", actor_admin_id=admin.id)
        assert invalid.value.detail["reason_code"] == "academy_reconciliation_term_invalid"
        term = reconcile_legacy_academy_term(session, enrollment_id, scheduled_start=datetime(2026, 1, 31),
            scheduled_end=datetime(2026, 4, 30), reason="Verified from paper register", actor_admin_id=admin.id)
        same = reconcile_legacy_academy_term(session, enrollment_id, scheduled_start=datetime(2026, 1, 31),
            scheduled_end=datetime(2026, 4, 30), reason="Repeated request", actor_admin_id=admin.id)
        session.commit()
        assert same.id == term.id and term.source == AcademyTermSource.LEGACY_ADMIN
        assert term.reconciled_by_admin_id == admin.id
        events = list(session.exec(select(AcademyLifecycleEvent).where(
            AcademyLifecycleEvent.enrollment_id == enrollment_id,
            AcademyLifecycleEvent.event_type == AcademyLifecycleEventType.LEGACY_TERM_RECONCILED)))
        assert len(events) == 1


def test_lab_eligibility_requires_current_term_but_completed_history_qualifies():
    enrollment_id, student_id = academy(status=EnrollmentStatus.ACTIVE, start=date(2026, 8, 1), end=date(2026, 12, 1))
    with Session(engine) as session:
        assert not evaluate_lab_eligibility(session, student_id).eligible
        reconcile_academy_terms(session, apply=True, enrollment_id=enrollment_id, now=datetime(2026, 9, 11))
        assert evaluate_lab_eligibility(session, student_id).eligible
        complete_academy(session, enrollment_id, now=datetime(2026, 12, 1)); session.commit()
        assert evaluate_lab_eligibility(session, student_id).eligible


def test_projection_distinguishes_scheduled_due_and_reconciliation_required():
    enrollment_id, _ = academy(status=EnrollmentStatus.ACTIVE)
    with Session(engine) as session:
        unresolved = lifecycle_projection(session, enrollment_id, now=datetime(2027, 2, 1))
        assert unresolved["state"] == "reconciliation_required"
        assert unresolved["legacy_reconciliation_state"] == "required"
        assert unresolved["lab_eligibility_satisfied"] is False
        # Reconcile a reliable cohort snapshot before projecting course time.
        reconcile_academy_terms(session, apply=True, enrollment_id=enrollment_id, now=datetime(2026, 12, 1))
        scheduled = lifecycle_projection(session, enrollment_id, now=datetime(2026, 12, 15))
        assert scheduled["state"] == "scheduled"
        assert scheduled["legacy_reconciliation_state"] == "reconciled"
        assert lifecycle_projection(session, enrollment_id, now=datetime(2027, 4, 1))["state"] == "completion_due"
