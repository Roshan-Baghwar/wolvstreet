"""Paid Academy milestones with deterministic business dates and isolated DB."""
import os
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

os.environ["DATABASE_URL"] = "sqlite:///./test_db.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
__test__ = False  # Historical pre-retirement specification; converted coverage is in test_legacy_archive.py.
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.deps import get_current_admin, get_session
from app.main import app
from app.models import AcademySession, Cohort, Enrollment, EvaluationAttempt, EvaluationCycle, EvaluationRetryPayment, Payment, Product, Reward, Student
from app.models.enums import BillingCycle, EnrollmentStatus, EvaluationPhase, EvaluationStatus, PaymentStatus, ProductType
from app.services.evaluation_lifecycle import add_months, evaluation_lifecycle


@pytest.fixture
def setup(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    def sessions():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[get_session] = sessions
    app.dependency_overrides[get_current_admin] = lambda: None
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 2, 28))
    with Session(engine) as session:
        student = Student(full_name="Milestone Student", email="milestone@example.com", phone="1")
        product = Product(name="Academy", type=ProductType.ACADEMY, price=Decimal("100000"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        cohort = Cohort(name="January", city="Ranchi", start_date=date(2026, 1, 31), end_date=date(2026, 4, 30))
        session.add_all([student, product, cohort]); session.commit()
        enrollment = Enrollment(student_id=student.id, product_id=product.id, cohort_id=cohort.id, status=EnrollmentStatus.ACTIVE, fee_amount=product.price)
        session.add(enrollment); session.commit()
        payment = Payment(enrollment_id=enrollment.id, amount=enrollment.fee_amount, status=PaymentStatus.PAID, paid_at=datetime(2026, 1, 1))
        session.add(payment); session.commit()
        eid = enrollment.id
    yield TestClient(app), engine, eid
    app.dependency_overrides.clear()
    engine.dispose()


def path(eid, number, action):
    return f"/api/v1/enrollments/{eid}/evaluation-opportunities/{number}/{action}"


def lifecycle(client, eid):
    response = client.get(f"/api/v1/enrollments/{eid}/evaluation-lifecycle")
    assert response.status_code == 200, response.text
    return response.json()


def purchase(client, eid, number):
    response = client.post(path(eid, number, "payment"))
    assert response.status_code == 201, response.text
    payment = response.json()
    assert Decimal(payment["amount"]) == Decimal("15000.00")
    assert payment["opportunity_number"] == number
    assert client.patch(f"/api/v1/evaluation-payments/{payment['id']}/status", json={"status": "paid"}).status_code == 200
    return payment


def start(client, eid, number):
    purchase(client, eid, number)
    response = client.post(path(eid, number, "cycle"))
    assert response.status_code == 201, response.text
    return response.json()


def phase(client, cycle, phase, result):
    response = client.post(f"/api/v1/evaluation-cycles/{cycle['id']}/evaluations", json={"phase": phase.value})
    assert response.status_code == 201, response.text
    response = client.patch(f"/api/v1/evaluations/{response.json()['id']}/status", json={"status": result})
    assert response.status_code == 200, response.text


def test_every_cycle_requires_paid_payment_and_uniqueness(setup):
    client, engine, eid = setup
    assert client.post(path(eid, 1, "cycle")).status_code == 402
    payment = client.post(path(eid, 1, "payment")).json()
    assert client.post(path(eid, 1, "payment")).status_code == 409
    assert client.post(path(eid, 1, "cycle")).status_code == 402
    url = f"/api/v1/evaluation-payments/{payment['id']}/status"
    assert client.patch(url, json={"status": "failed"}).status_code == 200
    assert client.post(path(eid, 1, "cycle")).status_code == 402
    assert client.patch(url, json={"status": "paid"}).status_code == 200
    assert client.patch(url, json={"status": "refunded"}).status_code == 400
    assert client.post(path(eid, 1, "cycle")).status_code == 201
    assert client.post(path(eid, 1, "cycle")).status_code == 409
    with Session(engine) as session:
        session.add(EvaluationCycle(enrollment_id=eid, cycle_number=2, opportunity_number=1))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.add(EvaluationRetryPayment(enrollment_id=eid, opportunity_number=1))
        with pytest.raises(IntegrityError):
            session.commit()


@pytest.mark.parametrize("today,available,normal", [
    (date(2026, 2, 27), [], False), (date(2026, 2, 28), [1], False),
    (date(2026, 3, 31), [1, 2], False), (date(2026, 4, 30), [1, 2, 3], True),
    (date(2026, 6, 1), [1, 2, 3], True),
])
def test_calendar_availability(setup, monkeypatch, today, available, normal):
    client, _, eid = setup
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: today)
    data = lifecycle(client, eid)
    assert [o["opportunity_number"] for o in data["opportunities"] if o["is_available"]] == available
    assert data["normal_completion_eligible"] == normal
    assert data["early_completion_eligible"] is False
    assert data["status"] == "active"
    for number in set([1, 2, 3]) - set(available):
        assert client.post(path(eid, number, "payment")).status_code == 409
        assert client.post(path(eid, number, "cycle")).status_code == 409


def test_month_end_and_leap_year():
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 1, 31), 2) == date(2026, 3, 31)
    assert add_months(date(2026, 12, 31), 2) == date(2027, 2, 28)


def test_skip_first_milestone(setup, monkeypatch):
    client, _, eid = setup
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 3, 31))
    cycle = start(client, eid, 2)
    assert cycle["cycle_number"] == 1
    assert cycle["opportunity_number"] == 2
    data = lifecycle(client, eid)
    assert data["opportunities"][0]["payment"] is None
    assert data["opportunities"][0]["is_used"] is False
    assert data["opportunities"][1]["cycle"]["id"] == cycle["id"]


@pytest.mark.parametrize("failed_phase", ["pre", "final"])
def test_failure_closes_cycle_and_later_paid_milestone_starts_at_pre(setup, monkeypatch, failed_phase):
    client, _, eid = setup
    cycle = start(client, eid, 1)
    phase(client, cycle, EvaluationPhase.WOLVS_PRE_EVALUATION, "failed" if failed_phase == "pre" else "passed")
    if failed_phase == "final":
        phase(client, cycle, EvaluationPhase.WOLVS_FINAL_EVALUATION, "failed")
    assert client.post(f"/api/v1/evaluation-cycles/{cycle['id']}/evaluations", json={"phase": EvaluationPhase.WOLVS_FINAL_EVALUATION.value}).status_code == 400
    assert client.post(path(eid, 2, "payment")).status_code == 409
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 3, 31))
    cycle2 = start(client, eid, 2)
    assert cycle2["cycle_number"] == 2
    assert client.post(f"/api/v1/evaluation-cycles/{cycle2['id']}/evaluations", json={"phase": EvaluationPhase.WOLVS_FINAL_EVALUATION.value}).status_code == 400
    phase(client, cycle2, EvaluationPhase.WOLVS_PRE_EVALUATION, "failed")
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 4, 30))
    assert lifecycle(client, eid)["normal_completion_eligible"] is True
    start(client, eid, 3)
    assert client.post(path(eid, 4, "payment")).status_code == 400


@pytest.mark.parametrize("missing", ["cohort", "duration", "floor"])
def test_unknown_timing_and_academy_only(setup, missing):
    client, engine, eid = setup
    with Session(engine) as session:
        enrollment = session.get(Enrollment, eid)
        product = session.get(Product, enrollment.product_id)
        if missing == "cohort":
            enrollment.cohort_id = None
        elif missing == "duration":
            product.duration_months = None
        else:
            product.type = ProductType.WOLVS_FLOOR
        session.add_all([enrollment, product]); session.commit()
    data = lifecycle(client, eid)
    assert data["timing_unknown_reason"] is not None
    assert not data["opportunities"]
    assert client.post(path(eid, 1, "payment")).status_code == 400
    assert client.post(path(eid, 1, "cycle")).status_code == 400
    if missing == "cohort":
        assert data["start_date"] is None
        assert data["normal_completion_eligible"] is None


@pytest.mark.parametrize("existing_receipt", [None, datetime(2026, 2, 15, 10, 30)])
def test_success_reward_eligibility_keeps_course_payment_and_attendance(setup, existing_receipt):
    client, engine, eid = setup
    assert lifecycle(client, eid)["early_completion_eligible"] is False
    cycle = start(client, eid, 1)
    phase(client, cycle, EvaluationPhase.WOLVS_PRE_EVALUATION, "passed")
    phase(client, cycle, EvaluationPhase.WOLVS_FINAL_EVALUATION, "passed")
    assert lifecycle(client, eid)["early_completion_eligible"] is False
    response = client.post(f"/api/v1/evaluation-cycles/{cycle['id']}/reward", json={"amount_retained_by_wolvstreet": "10000"})
    assert response.status_code == 201
    rid = response.json()["id"]
    assert lifecycle(client, eid)["early_completion_eligible"] is False
    with Session(engine) as session:
        reward = session.get(Reward, UUID(rid))
        reward.received_at = existing_receipt
        session.add(reward)
        enrollment = session.get(Enrollment, eid)
        academy_session = AcademySession(cohort_id=enrollment.cohort_id, title="Continue learning", session_date=date(2026, 3, 1), start_time=time(10), end_time=time(11))
        session.add(academy_session); session.commit()
        sid = academy_session.id
    response = client.patch(f"/api/v1/rewards/{rid}/disburse", json={"received_at": "2026-02-20T12:00:00"})
    assert response.status_code == 200
    assert response.json()["received_at"] == (existing_receipt or datetime(2026, 2, 20, 12)).isoformat()
    assert client.patch(f"/api/v1/rewards/{rid}/disburse", json={}).status_code == 409
    data = lifecycle(client, eid)
    assert data["early_completion_eligible"] is True
    assert data["normal_completion_eligible"] is False
    assert data["completed"] is False
    assert data["status"] == "active"
    assert data["evaluation_complete"] is True
    assert data["opportunities"][1]["state"] == "not_yet_available"
    assert client.post(path(eid, 2, "payment")).status_code == 409
    assert client.post(path(eid, 2, "cycle")).status_code == 409
    roster = client.get(f"/api/v1/academy/sessions/{sid}/roster")
    assert roster.status_code == 200
    assert str(eid) in [r["enrollment_id"] for r in roster.json()]
    with Session(engine) as session:
        assert session.get(Enrollment, eid).fee_amount == Decimal("100000")
        payment = session.exec(select(Payment)).one()
        assert payment.status == PaymentStatus.PAID
        assert payment.amount == Decimal("100000")
        assert payment.paid_at == datetime(2026, 1, 1)
        assert len(session.exec(select(Enrollment)).all()) == 1
    assert client.post(f"/api/v1/enrollments/{eid}/complete").status_code == 200
    assert client.get(f"/api/v1/academy/sessions/{sid}/roster").json() == []


def test_legacy_rows_remain_readable_without_fabricated_milestones(setup):
    client, engine, eid = setup
    with Session(engine) as session:
        cycle = EvaluationCycle(enrollment_id=eid, cycle_number=7)
        session.add(cycle); session.commit()
        session.add(EvaluationRetryPayment(enrollment_id=eid, retry_of_cycle_id=cycle.id))
        session.add(EvaluationAttempt(enrollment_id=eid, evaluation_cycle_id=cycle.id, phase=EvaluationPhase.WOLVS_PRE_EVALUATION, status=EvaluationStatus.FAILED))
        session.commit()
        cid = cycle.id
    data = lifecycle(client, eid)
    assert data["cycles"][0]["is_legacy"] is True
    assert data["cycles"][0]["opportunity_number"] is None
    assert data["legacy_payments"][0]["retry_of_cycle_id"] == str(cid)
    assert client.post(f"/api/v1/evaluation-cycles/{cid}/retry-payment").status_code == 409
    assert client.post(f"/api/v1/enrollments/{eid}/evaluation-cycles", json={"enrollment_id": str(eid)}).status_code == 400
    assert start(client, eid, 1)["cycle_number"] == 8


def test_paid_payment_does_not_bypass_milestone_date_recheck(setup, monkeypatch):
    client, _, eid = setup
    purchase(client, eid, 1)
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 2, 27))
    assert client.post(path(eid, 1, "cycle")).status_code == 409


def test_new_payment_in_finance_and_dashboard_revenue(setup, monkeypatch):
    client, engine, eid = setup
    payment = purchase(client, eid, 1)
    bounds = lambda now: (datetime(2026, 2, 1), datetime(2026, 3, 1))
    monkeypatch.setattr("app.api.routes.finance._month_bounds", bounds)
    monkeypatch.setattr("app.api.routes.admin._current_month_bounds", bounds)
    with Session(engine) as session:
        row = session.get(EvaluationRetryPayment, UUID(payment["id"]))
        row.paid_at = datetime(2026, 2, 28)
        session.add(row); session.commit()
    finance = client.get("/api/v1/admin/finance/summary")
    dashboard = client.get("/api/v1/admin/dashboard/summary")
    assert finance.status_code == dashboard.status_code == 200
    assert Decimal(finance.json()["revenue_received_this_month"]) == Decimal("15000")
    assert Decimal(dashboard.json()["revenue_this_month"]) == Decimal("15000")


def test_new_routes_require_admin(setup):
    client, _, eid = setup
    del app.dependency_overrides[get_current_admin]
    assert client.get(f"/api/v1/enrollments/{eid}/evaluation-lifecycle").status_code == 401
    assert client.post(path(eid, 1, "payment")).status_code == 401
    assert client.post(path(eid, 1, "cycle")).status_code == 401


@pytest.mark.parametrize("second_result", ["passed", "failed"])
def test_later_paid_milestones_after_reward_keep_early_eligibility(setup, monkeypatch, second_result):
    client, engine, eid = setup
    cycle_ids, payment_ids, reward_ids = set(), set(), set()
    for number, today in enumerate([date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30)], 1):
        monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: today)
        data = lifecycle(client, eid)
        opportunity = data["opportunities"][number - 1]
        assert opportunity["is_available"] is True
        assert opportunity["is_used"] is False
        assert data["early_completion_eligible"] is (number > 1)
        assert data["status"] == "active"
        assert client.post(path(eid, number, "cycle")).status_code == 402
        payment = purchase(client, eid, number)
        payment_ids.add(payment["id"])
        response = client.post(path(eid, number, "cycle"))
        assert response.status_code == 201, response.text
        cycle = response.json()
        cycle_ids.add(cycle["id"])
        assert cycle["opportunity_number"] == cycle["cycle_number"] == number
        # A previous milestone's PRE pass cannot unlock this milestone's FINAL.
        assert client.post(f"/api/v1/evaluation-cycles/{cycle['id']}/evaluations", json={"phase": EvaluationPhase.WOLVS_FINAL_EVALUATION.value}).status_code == 400
        result = second_result if number == 2 else "passed"
        phase(client, cycle, EvaluationPhase.WOLVS_PRE_EVALUATION, result)
        if result == "passed":
            phase(client, cycle, EvaluationPhase.WOLVS_FINAL_EVALUATION, "passed")
            response = client.post(f"/api/v1/evaluation-cycles/{cycle['id']}/reward", json={"amount_retained_by_wolvstreet": "10000"})
            assert response.status_code == 201, response.text
            reward_ids.add(response.json()["id"])
            assert client.patch(f"/api/v1/rewards/{response.json()['id']}/disburse", json={}).status_code == 200
        data = lifecycle(client, eid)
        assert data["early_completion_eligible"] is True
        assert data["status"] == "active"
        assert data["completed"] is False
    assert len(cycle_ids) == len(payment_ids) == 3
    assert len(reward_ids) == (3 if second_result == "passed" else 2)
    with Session(engine) as session:
        assert len(session.exec(select(Reward)).all()) == len(reward_ids)
        assert session.get(Enrollment, eid).fee_amount == Decimal("100000")
        assert session.exec(select(Payment)).one().status == PaymentStatus.PAID


def test_completion_auth_missing_ineligible_and_non_academy(setup):
    client, engine, eid = setup
    from uuid import uuid4
    assert client.post(f"/api/v1/enrollments/{uuid4()}/complete").status_code == 404
    assert client.post(f"/api/v1/enrollments/{eid}/complete").status_code == 409
    with Session(engine) as session:
        enrollment = session.get(Enrollment, eid)
        product = session.get(Product, enrollment.product_id)
        product.type = ProductType.WOLVS_FLOOR
        session.add(product); session.commit()
    assert client.post(f"/api/v1/enrollments/{eid}/complete").status_code == 400
    del app.dependency_overrides[get_current_admin]
    assert client.post(f"/api/v1/enrollments/{eid}/complete").status_code == 401
    assert client.get("/api/v1/admin/evaluations").status_code == 401


@pytest.mark.parametrize("mode", ["early", "normal", "both"])
def test_guarded_completion_preserves_finances_and_history(setup, monkeypatch, mode):
    client, engine, eid = setup
    if mode != "normal":
        cycle = start(client, eid, 1)
        for name in EvaluationPhase:
            phase(client, cycle, name, "passed")
        reward = client.post(f"/api/v1/evaluation-cycles/{cycle['id']}/reward", json={"amount_retained_by_wolvstreet": "10000"}).json()
        client.patch(f"/api/v1/rewards/{reward['id']}/disburse", json={})
        monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 3, 31))
        failed = start(client, eid, 2)
        phase(client, failed, EvaluationPhase.WOLVS_PRE_EVALUATION, "failed")
    if mode != "early":
        monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 4, 30))
    with Session(engine) as session:
        before = {m.__name__: [r.model_dump() for r in session.exec(select(m)).all()] for m in [Payment, Product, EvaluationCycle, EvaluationAttempt, Reward]}
    response = client.post(f"/api/v1/enrollments/{eid}/complete")
    assert response.status_code == 200, response.text
    assert response.json()["mode"] == ("early" if mode == "early" else "normal")
    assert response.json()["lifecycle"]["status"] == "completed"
    assert response.json()["lifecycle"]["completed"] is True
    assert client.post(f"/api/v1/enrollments/{eid}/complete").status_code == 409
    assert client.post(path(eid, 3, "payment")).status_code == 400
    with Session(engine) as session:
        after = {m.__name__: [r.model_dump() for r in session.exec(select(m)).all()] for m in [Payment, Product, EvaluationCycle, EvaluationAttempt, Reward]}
        assert before == after
        assert session.get(Enrollment, eid).fee_amount == Decimal("100000")
        assert len(session.exec(select(Enrollment)).all()) == 1


def test_registry_filters_pagination_and_grouped_queries(setup, monkeypatch):
    from sqlalchemy import event
    client, engine, eid = setup
    monkeypatch.setattr("app.api.routes.evaluation_workspace.academy_today", lambda: date(2026, 2, 28))
    with Session(engine) as session:
        first = session.get(Enrollment, eid)
        for _ in range(3):
            session.add(Enrollment(student_id=first.student_id, product_id=first.product_id, cohort_id=first.cohort_id, fee_amount=first.fee_amount, status=EnrollmentStatus.ACTIVE))
        session.commit()
    statements = []
    def count(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().startswith("SELECT"):
            statements.append(statement)
    event.listen(engine, "before_cursor_execute", count)
    response = client.get("/api/v1/admin/evaluations?limit=2")
    event.remove(engine, "before_cursor_execute", count)
    assert response.status_code == 200, response.text
    assert response.json()["total"] == 4
    assert len(response.json()["items"]) == 2
    assert len(statements) == 5
    second = client.get("/api/v1/admin/evaluations?limit=2&offset=2").json()
    assert {r["enrollment_id"] for r in second["items"]}.isdisjoint(r["enrollment_id"] for r in response.json()["items"])
    assert client.get("/api/v1/admin/evaluations?search=missing").json()["total"] == 0
    assert client.get("/api/v1/admin/evaluations?early_completion_eligible=true").json()["total"] == 0
    assert client.get("/api/v1/admin/evaluations?available=true&state=not_started").json()["total"] == 4
    purchase(client, eid, 1)
    assert client.get("/api/v1/admin/evaluations?payment_state=paid").json()["total"] == 1
    with Session(engine) as session:
        product = session.get(Product, session.get(Enrollment, eid).product_id)
        product.type = ProductType.WOLVS_FLOOR
        session.add(product); session.commit()
    assert client.get("/api/v1/admin/evaluations").json()["total"] == 0
