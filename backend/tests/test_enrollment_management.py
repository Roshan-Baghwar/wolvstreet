import os
from decimal import Decimal
from datetime import date
from uuid import UUID

os.environ["DATABASE_URL"] = "sqlite:///./test_enrollment_management.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Cohort, Enrollment, LegalConsent, Payment, Product, Student
from app.models.enums import BillingCycle, ConsentDocumentType, EnrollmentStatus, PaymentStatus, ProductType
from tests.identity_helpers import admin_account


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine); SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client(): return TestClient(app)


@pytest.fixture
def headers():
    with Session(engine) as session:
        admin = admin_account(email="registry@example.com", hashed_password=hash_password("password"), full_name="Registry Admin")
        session.add(admin); session.commit(); session.refresh(admin)
        return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


@pytest.fixture
def registry_data():
    with Session(engine) as session:
        academy = Product(name="Academy", type=ProductType.ACADEMY, price=Decimal("50000"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        floor = Product(name="Floor", type=ProductType.WOLVS_FLOOR, price=Decimal("5000"), billing_cycle=BillingCycle.MONTHLY)
        ranchi = Cohort(name="Ranchi September", city="Ranchi", start_date=date(2026, 9, 1), end_date=date(2026, 12, 1))
        students = [
            Student(full_name="Aarav Mehta", email="aarav@example.com", phone="9000000001"),
            Student(full_name="Diya Sharma", email="diya@example.com", phone="9000000002"),
            Student(full_name="Kabir Singh", email="kabir@example.com", phone="9000000003"),
            Student(full_name="Mira Das", email="mira@example.com", phone="9000000004"),
        ]
        session.add(academy); session.add(floor); session.add(ranchi); session.add_all(students); session.commit()
        enrollments = [
            Enrollment(student_id=students[0].id, product_id=academy.id, cohort_id=ranchi.id, status=EnrollmentStatus.PENDING, fee_amount=academy.price),
            Enrollment(student_id=students[1].id, product_id=academy.id, cohort_id=ranchi.id, status=EnrollmentStatus.ACTIVE, fee_amount=academy.price),
            Enrollment(student_id=students[2].id, product_id=floor.id, status=EnrollmentStatus.COMPLETED, fee_amount=floor.price),
            Enrollment(student_id=students[3].id, product_id=floor.id, status=EnrollmentStatus.WITHDRAWN, fee_amount=floor.price),
        ]
        session.add_all(enrollments); session.commit()
        session.add_all([
            LegalConsent(enrollment_id=enrollments[0].id, document_type=ConsentDocumentType.ENROLLMENT_AGREEMENT, document_url="https://example.com/1", is_legacy_accepted=True),
            LegalConsent(enrollment_id=enrollments[0].id, document_type=ConsentDocumentType.RISK_DISCLOSURE, document_url="https://example.com/2", is_legacy_accepted=True),
            *[LegalConsent(enrollment_id=enrollments[1].id, document_type=item, document_url=f"https://example.com/{item.value}", is_legacy_accepted=True) for item in ConsentDocumentType],
            Payment(enrollment_id=enrollments[0].id, amount=academy.price, status=PaymentStatus.PENDING),
            Payment(enrollment_id=enrollments[1].id, amount=academy.price, status=PaymentStatus.PAID),
            Payment(enrollment_id=enrollments[2].id, amount=floor.price, status=PaymentStatus.FAILED),
            Payment(enrollment_id=enrollments[3].id, amount=floor.price, status=PaymentStatus.REFUNDED),
        ])
        session.commit()
        return {
            "academy": str(academy.id), "floor": str(floor.id), "cohort": str(ranchi.id),
            "enrollments": {item.status.value: str(item.id) for item in enrollments},
        }


def get_rows(client, headers, params=None):
    response = client.get("/api/v1/enrollments/management", headers=headers, params=params)
    assert response.status_code == 200
    return response.json()


def test_management_list_returns_context_progress_and_payments(client, headers, registry_data):
    rows = {row["status"]: row for row in get_rows(client, headers)}
    pending = rows["pending"]
    assert pending["student"] == {"id": pending["student"]["id"], "full_name": "Aarav Mehta", "email": "aarav@example.com", "phone": "9000000001"}
    assert pending["product"]["name"] == "Academy" and pending["product"]["type"] == "academy"
    assert pending["cohort"]["name"] == "Ranchi September" and pending["cohort"]["city"] == "Ranchi"
    assert pending["consent_progress"] == {"required_count": 3, "recorded_count": 2, "complete": False}
    assert pending["payment_summary"]["status"] == "pending"
    assert rows["active"]["consent_progress"]["complete"] is True
    assert float(rows["active"]["payment_summary"]["paid_amount"]) == 50000
    assert rows["completed"]["cohort"] is None
    assert rows["completed"]["payment_summary"]["status"] == "failed"
    assert rows["withdrawn"]["payment_summary"]["status"] == "refunded"


@pytest.mark.parametrize("status", ["pending", "active", "completed", "withdrawn"])
def test_status_filters(client, headers, registry_data, status):
    rows = get_rows(client, headers, {"status": status})
    assert len(rows) == 1 and rows[0]["status"] == status


@pytest.mark.parametrize("search,expected", [("aarav", "Aarav Mehta"), ("DIYA@EXAMPLE", "Diya Sharma"), ("000003", "Kabir Singh")])
def test_student_searches_name_email_and_phone(client, headers, registry_data, search, expected):
    rows = get_rows(client, headers, {"search": search})
    assert [row["student"]["full_name"] for row in rows] == [expected]


def test_product_and_cohort_filters_keep_enrollments_isolated(client, headers, registry_data):
    floor_rows = get_rows(client, headers, {"product_id": registry_data["floor"]})
    assert {row["student"]["full_name"] for row in floor_rows} == {"Kabir Singh", "Mira Das"}
    cohort_rows = get_rows(client, headers, {"cohort_id": registry_data["cohort"]})
    assert {row["student"]["full_name"] for row in cohort_rows} == {"Aarav Mehta", "Diya Sharma"}


def test_no_payment_is_reported_as_unpaid(client, headers, registry_data):
    with Session(engine) as session:
        payment = session.exec(select(Payment).where(Payment.enrollment_id == UUID(registry_data["enrollments"]["pending"]))).one()
        session.delete(payment); session.commit()
    rows = get_rows(client, headers)
    assert any(row["payment_summary"]["status"] is None for row in rows)


def test_management_requires_authentication(client):
    assert client.get("/api/v1/enrollments/management").status_code == 401
