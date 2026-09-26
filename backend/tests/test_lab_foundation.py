import hashlib
import hmac
import json
import os
from datetime import date
from decimal import Decimal
from uuid import UUID

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET_KEY"] = "testsecret"
os.environ["RAZORPAY_WEBHOOK_SECRET"] = "test-webhook-secret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import AcademyEnrollmentTerm, AdmissionAppointment, Cohort, Enrollment, EvaluationCycle, Lead, Payment, Product, Reward, Student, Subscription
from app.models.enums import AcademyTermSource, BillingCycle, EnrollmentStatus, PaymentSource, PaymentStatus, ProductType
from app.core.time import utc_now_naive
from app.services.academy_lifecycle import add_calendar_months
from tests.identity_helpers import admin_account


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def headers():
    with Session(engine) as session:
        admin = admin_account(email="lab-admin@example.com", hashed_password=hash_password("password"), full_name="Lab Admin")
        session.add(admin); session.commit(); session.refresh(admin)
        return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


def create_student(client, headers, suffix="one"):
    response = client.post("/api/v1/students", headers=headers, json={"full_name": f"Lab Student {suffix}", "email": f"lab-{suffix}@example.com", "phone": "9999999999"})
    assert response.status_code == 201
    return response.json()


def create_product(client, headers, product_type="lab", **overrides):
    defaults = {"name": "WOLVS Lab", "type": product_type, "price": "4999.00" if product_type == "lab" else "50000.00", "billing_cycle": "monthly" if product_type == "lab" else "one_time", "duration_months": None if product_type == "lab" else 3}
    response = client.post("/api/v1/products", headers=headers, json={**defaults, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def add_academy_enrollment(student_id, enrollment_status=EnrollmentStatus.ACTIVE):
    with Session(engine) as session:
        product = Product(name=f"Academy {enrollment_status.value}", type=ProductType.ACADEMY, price=Decimal("50000"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        session.add(product); session.commit(); session.refresh(product)
        enrollment = Enrollment(student_id=UUID(student_id), product_id=product.id, status=enrollment_status, fee_amount=product.price)
        session.add(enrollment); session.commit(); session.refresh(enrollment)
        if enrollment_status == EnrollmentStatus.ACTIVE:
            now = utc_now_naive()
            session.add(AcademyEnrollmentTerm(enrollment_id=enrollment.id, source=AcademyTermSource.ACTIVATION,
                scheduled_start=now, scheduled_end=add_calendar_months(now, 3), activated_at=now))
            session.commit()
        return str(enrollment.id)


@pytest.mark.parametrize("overrides", [{"billing_cycle": "one_time"}, {"price": "4998.99"}, {"price": "4999.01"}, {"duration_months": 1}])
def test_lab_product_rejects_unsupported_launch_configuration(client, headers, overrides):
    payload = {"name": "WOLVS Lab", "type": "lab", "price": "4999.00", "billing_cycle": "monthly", "duration_months": None, **overrides}
    assert client.post("/api/v1/products", headers=headers, json=payload).status_code == 422


def test_lab_product_serializes_exact_decimal_and_openapi_enum(client, headers):
    product = create_product(client, headers)
    assert product["type"] == "lab" and Decimal(product["price"]) == Decimal("4999")
    assert product["billing_cycle"] == "monthly" and product["duration_months"] is None
    schema = client.get("/openapi.json").json()
    assert set(schema["components"]["schemas"]["ProductType"]["enum"]) == {"academy", "wolvs_floor", "lab"}


def test_lab_product_update_preserves_fixed_policy(client, headers):
    product = create_product(client, headers)
    assert client.patch(f"/api/v1/products/{product['id']}", headers=headers, json={"name": "Lab Membership"}).status_code == 200
    for change in ({"price": "5000"}, {"billing_cycle": "one_time"}, {"duration_months": 2}):
        assert client.patch(f"/api/v1/products/{product['id']}", headers=headers, json=change).status_code == 409


@pytest.mark.parametrize("academy_status,reason,eligible", [(EnrollmentStatus.ACTIVE, "eligible_active_academy", True), (EnrollmentStatus.COMPLETED, "eligible_academy_graduate", True), (EnrollmentStatus.PENDING, "academy_enrollment_pending", False), (EnrollmentStatus.WITHDRAWN, "academy_enrollment_required", False)])
def test_lab_eligibility_comes_from_academy_status(client, headers, academy_status, reason, eligible):
    student = create_student(client, headers, academy_status.value)
    academy_id = add_academy_enrollment(student["id"], academy_status)
    response = client.get(f"/api/v1/students/{student['id']}/lab-eligibility", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is eligible and body["reason_code"] == reason and body["may_create_enrollment"] is eligible
    if eligible:
        assert body["qualifying_academy_enrollment"] == {"id": academy_id, "status": academy_status.value}


def test_floor_only_and_missing_students_do_not_qualify(client, headers):
    student = create_student(client, headers, "floor")
    floor = create_product(client, headers, "wolvs_floor", name="Floor", price="5000", billing_cycle="monthly", duration_months=None)
    with Session(engine) as session:
        session.add(Enrollment(student_id=UUID(student["id"]), product_id=UUID(floor["id"]), status=EnrollmentStatus.ACTIVE, fee_amount=Decimal("5000"))); session.commit()
    assert client.get(f"/api/v1/students/{student['id']}/lab-eligibility", headers=headers).json()["reason_code"] == "academy_enrollment_required"
    assert client.get("/api/v1/students/00000000-0000-0000-0000-000000000000/lab-eligibility", headers=headers).status_code == 404
    assert client.get(f"/api/v1/students/{student['id']}/lab-eligibility").status_code == 401


def test_student_without_any_enrollment_does_not_qualify(client, headers):
    student = create_student(client, headers, "none")
    body = client.get(f"/api/v1/students/{student['id']}/lab-eligibility", headers=headers).json()
    assert body["eligible"] is False and body["reason_code"] == "academy_enrollment_required"


def test_legacy_evaluation_and_reward_history_does_not_grant_eligibility(client, headers):
    student = create_student(client, headers, "legacy")
    floor = create_product(client, headers, "wolvs_floor", name="Legacy Floor", price="5000", billing_cycle="monthly", duration_months=None)
    with Session(engine) as session:
        enrollment = Enrollment(student_id=UUID(student["id"]), product_id=UUID(floor["id"]), status=EnrollmentStatus.ACTIVE, fee_amount=Decimal("5000"))
        session.add(enrollment); session.commit(); session.refresh(enrollment)
        cycle = EvaluationCycle(enrollment_id=enrollment.id, cycle_number=1)
        session.add(cycle); session.commit(); session.refresh(cycle)
        session.add(Reward(evaluation_cycle_id=cycle.id, amount_retained_by_wolvstreet=Decimal("1"))); session.commit()
    assert client.get(f"/api/v1/students/{student['id']}/lab-eligibility", headers=headers).json()["eligible"] is False


def test_eligible_lab_enrollment_is_pending_has_no_side_effects_and_rejects_forgery(client, headers):
    student = create_student(client, headers, "eligible")
    add_academy_enrollment(student["id"])
    lab = create_product(client, headers)
    assert client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": lab["id"], "eligible": True}).status_code == 422
    response = client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": lab["id"]})
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending" and body["cohort_id"] is None and Decimal(body["fee_amount"]) == Decimal("4999")
    with Session(engine) as session:
        assert session.exec(select(Payment).where(Payment.enrollment_id == UUID(body["id"]))).first() is None
        assert session.exec(select(Subscription).where(Subscription.enrollment_id == UUID(body["id"]))).first() is None


def test_lab_enrollment_rejects_ineligible_cohort_and_duplicate_but_allows_completed_reentry(client, headers):
    student = create_student(client, headers, "duplicate")
    add_academy_enrollment(student["id"])
    lab = create_product(client, headers)
    with Session(engine) as session:
        cohort = Cohort(name="Not for Lab", city="Ranchi", start_date=date(2026, 1, 1), end_date=date(2026, 2, 1))
        session.add(cohort); session.commit(); cohort_id = str(cohort.id)
    payload = {"student_id": student["id"], "product_id": lab["id"]}
    assert client.post("/api/v1/enrollments", headers=headers, json={**payload, "cohort_id": cohort_id}).status_code == 422
    first = client.post("/api/v1/enrollments", headers=headers, json=payload)
    assert first.status_code == 201
    duplicate = client.post("/api/v1/enrollments", headers=headers, json=payload)
    assert duplicate.status_code == 409 and duplicate.json()["detail"]["reason_code"] == "existing_lab_enrollment"
    with Session(engine) as session:
        enrollment = session.get(Enrollment, UUID(first.json()["id"])); enrollment.status = EnrollmentStatus.COMPLETED
        session.add(enrollment); session.commit()
    assert client.get(f"/api/v1/students/{student['id']}/lab-eligibility", headers=headers).json()["may_create_enrollment"] is True
    assert client.post("/api/v1/enrollments", headers=headers, json=payload).status_code == 201


def test_existing_active_lab_enrollment_blocks_any_other_lab_product(client, headers):
    student = create_student(client, headers, "active-current")
    add_academy_enrollment(student["id"])
    first_product = create_product(client, headers, name="Lab One")
    second_product = create_product(client, headers, name="Lab Two")
    first = client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": first_product["id"]}).json()
    with Session(engine) as session:
        row = session.get(Enrollment, UUID(first["id"])); row.status = EnrollmentStatus.ACTIVE
        session.add(row); session.commit()
    eligibility = client.get(f"/api/v1/students/{student['id']}/lab-eligibility", headers=headers).json()
    assert eligibility["reason_code"] == "existing_lab_enrollment"
    assert eligibility["existing_lab_enrollment"]["status"] == "active"
    assert client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": second_product["id"]}).status_code == 409


def test_lab_finance_consent_activation_and_evaluation_paths_are_isolated(client, headers):
    student = create_student(client, headers, "finance")
    add_academy_enrollment(student["id"])
    lab = create_product(client, headers)
    enrollment = client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": lab["id"]}).json()
    enrollment_id = enrollment["id"]
    assert client.post(f"/api/v1/enrollments/{enrollment_id}/payments", headers=headers, json={"amount": "4999"}).status_code == 409
    assert client.post(f"/api/v1/enrollments/{enrollment_id}/payments/link", headers=headers).status_code == 409
    assert client.post(f"/api/v1/enrollments/{enrollment_id}/subscription", headers=headers).status_code == 409
    assert client.patch(f"/api/v1/enrollments/{enrollment_id}/status", headers=headers, json={"status": "active"}).status_code == 409
    assert client.post(f"/api/v1/enrollments/{enrollment_id}/evaluation-cycles", headers=headers, json={"enrollment_id": enrollment_id, "opportunity_number": 1}).status_code == 410
    with Session(engine) as session:
        legacy_cycle = EvaluationCycle(enrollment_id=UUID(enrollment_id), cycle_number=1)
        session.add(legacy_cycle); session.commit(); session.refresh(legacy_cycle)
        legacy_cycle_id = legacy_cycle.id
    assert client.post(f"/api/v1/evaluation-cycles/{legacy_cycle_id}/reward", headers=headers, json={"amount_retained_by_wolvstreet": "1.00"}).status_code == 410
    readiness = client.get(f"/api/v1/enrollments/{enrollment_id}/readiness", headers=headers).json()
    assert readiness["activation_state"] == "awaiting_lab_consent"
    assert set(readiness["required_types"]) == {"lab_membership_agreement", "lab_risk_acknowledgement"}
    assert readiness["payment_actions_allowed"] is False
    with Session(engine) as session:
        assert session.get(Enrollment, UUID(enrollment_id)).status == EnrollmentStatus.PENDING


def test_existing_lab_payment_status_and_webhook_cannot_activate(client, headers):
    student = create_student(client, headers, "webhook")
    add_academy_enrollment(student["id"])
    lab = create_product(client, headers)
    enrollment = client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": lab["id"]}).json()
    with Session(engine) as session:
        payment = Payment(enrollment_id=UUID(enrollment["id"]), amount=Decimal("4999"), source=PaymentSource.GATEWAY_LINK, gateway_order_id="plink_lab")
        session.add(payment); session.commit(); session.refresh(payment); payment_id = str(payment.id)
    assert client.patch(f"/api/v1/payments/{payment_id}/status", headers=headers, json={"status": "paid"}).status_code == 409
    event = {"event": "payment_link.paid", "payload": {"payment_link": {"entity": {"id": "plink_lab", "amount": 499900, "currency": "INR", "notes": {"payment_id": payment_id}}}, "payment": {"entity": {"id": "pay_lab", "amount": 499900, "currency": "INR"}}}}
    body = json.dumps(event, separators=(",", ":")).encode()
    signature = hmac.new(b"test-webhook-secret", body, hashlib.sha256).hexdigest()
    assert client.post("/api/v1/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": signature, "Content-Type": "application/json"}).status_code == 409
    with Session(engine) as session:
        assert session.get(Payment, UUID(payment_id)).status == PaymentStatus.PENDING
        assert session.get(Enrollment, UUID(enrollment["id"])).status == EnrollmentStatus.PENDING


def test_public_lab_enquiry_creates_only_classified_lead(client):
    response = client.post("/api/v1/leads", json={"full_name": "Lab Applicant", "email": "applicant@example.com", "phone": "9999999999", "interested_in": "lab", "message": "Academy graduate"})
    assert response.status_code == 201 and response.json()["interested_in"] == "lab"
    with Session(engine) as session:
        assert len(list(session.exec(select(Lead)))) == 1
        assert len(list(session.exec(select(Student)))) == 0
        assert len(list(session.exec(select(Enrollment)))) == 0
        assert len(list(session.exec(select(Payment)))) == 0
        assert len(list(session.exec(select(AdmissionAppointment)))) == 0
    assert client.post("/api/v1/leads", json={"full_name": "Invalid", "email": "invalid@example.com", "phone": "1", "interested_in": "future"}).status_code == 422
