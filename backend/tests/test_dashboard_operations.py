import os
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

os.environ["DATABASE_URL"] = "sqlite:///./test_db.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.api.routes.admin import _notification_counts
from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    AcademySession, Attendance, Cohort, Enrollment, Lead,
    LegalConsent, Payment, Product, Student,
)
from app.models.enums import (
    AcademySessionStatus, AttendanceStatus, BillingCycle, ConsentDocumentType,
    EnrollmentStatus, LeadStatus, PaymentStatus, ProductType,
)
from tests.identity_helpers import admin_account


test_engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
)


def override_get_session():
    with Session(test_engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(test_engine)
    SQLModel.metadata.create_all(test_engine)
    app.dependency_overrides[get_session] = override_get_session
    yield
    app.dependency_overrides.clear()
    SQLModel.metadata.drop_all(test_engine)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def headers():
    with Session(test_engine) as session:
        admin = admin_account(
            email="operations-admin@example.com",
            hashed_password=hash_password("test-password"),
            full_name="Operations Admin",
        )
        session.add(admin)
        session.commit()
        token = create_access_token(str(admin.id))
    return {"Authorization": f"Bearer {token}"}


def add_enrollment(session, *, status=EnrollmentStatus.PENDING):
    student = Student(full_name="A Student", email=f"student-{uuid.uuid4()}@example.com", phone="1")
    product = Product(name="Academy", type=ProductType.ACADEMY, price=Decimal("100"), billing_cycle=BillingCycle.ONE_TIME)
    cohort = Cohort(name="September", city="Ranchi", start_date=date(2026, 1, 1), end_date=date(2027, 1, 1))
    session.add_all([student, product, cohort]); session.commit()
    enrollment = Enrollment(student_id=student.id, product_id=product.id, cohort_id=cohort.id, status=status, fee_amount=product.price)
    session.add(enrollment); session.commit()
    return student, product, cohort, enrollment


def notification_map(session, now):
    return {item.key: item.count for item in _notification_counts(session, now)}


def test_operations_requires_authentication(client):
    assert client.get("/api/v1/admin/dashboard/operations").status_code == 401


def test_empty_operations(client, headers):
    response = client.get("/api/v1/admin/dashboard/operations", headers=headers)
    assert response.status_code == 200
    assert response.json() == {"notifications": [], "recent_activity": []}


def test_lead_notifications(client, headers):
    with Session(test_engine) as session:
        session.add_all([
            Lead(full_name="New", email="new@example.com", phone="1", status=LeadStatus.NEW),
            Lead(full_name="Follow", email="follow@example.com", phone="2", status=LeadStatus.FOLLOW_UP),
            Lead(full_name="Closed", email="closed@example.com", phone="3", status=LeadStatus.CLOSED),
        ]); session.commit()
    items = {item["key"]: item for item in client.get("/api/v1/admin/dashboard/operations", headers=headers).json()["notifications"]}
    assert items["new_leads"]["count"] == 1
    assert items["follow_up_leads"]["count"] == 1
    assert "overdue" not in items["follow_up_leads"]["message"]


def test_consent_and_payment_ready_counts_are_distinct(client, headers):
    with Session(test_engine) as session:
        _student, _product, _cohort, incomplete = add_enrollment(session)
        for document_type in [ConsentDocumentType.ENROLLMENT_AGREEMENT, ConsentDocumentType.RISK_DISCLOSURE]:
            session.add(LegalConsent(enrollment_id=incomplete.id, document_type=document_type, is_legacy_accepted=True))
        _student, _product, _cohort, ready = add_enrollment(session)
        for document_type in ConsentDocumentType:
            session.add(LegalConsent(enrollment_id=ready.id, document_type=document_type, is_legacy_accepted=True))
        session.add_all([
            Payment(enrollment_id=ready.id, amount=Decimal("100"), status=PaymentStatus.PENDING),
            Payment(enrollment_id=ready.id, amount=Decimal("100"), status=PaymentStatus.FAILED),
        ]); session.commit()
    items = {item["key"]: item["count"] for item in client.get("/api/v1/admin/dashboard/operations", headers=headers).json()["notifications"]}
    assert items["incomplete_consents"] == 1
    assert items["payment_ready"] == 1


def test_later_paid_payment_prevents_payment_ready_alert(client, headers):
    with Session(test_engine) as session:
        _student, _product, _cohort, enrollment = add_enrollment(session)
        session.add_all([LegalConsent(enrollment_id=enrollment.id, document_type=item, is_legacy_accepted=True) for item in ConsentDocumentType])
        session.add_all([
            Payment(enrollment_id=enrollment.id, amount=Decimal("100"), status=PaymentStatus.PENDING),
            Payment(enrollment_id=enrollment.id, amount=Decimal("100"), status=PaymentStatus.PAID, paid_at=datetime.now(timezone.utc)),
        ]); session.commit()
    keys = {item["key"] for item in client.get("/api/v1/admin/dashboard/operations", headers=headers).json()["notifications"]}
    assert "payment_ready" not in keys


def test_session_today_and_attendance_due_rules():
    now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)  # 17:30 India
    with Session(test_engine) as session:
        _student, _product, cohort, enrollment = add_enrollment(session, status=EnrollmentStatus.ACTIVE)
        second_student = Student(full_name="Second", email="second@example.com", phone="2")
        session.add(second_student); session.commit()
        second_enrollment = Enrollment(student_id=second_student.id, product_id=enrollment.product_id, cohort_id=cohort.id, status=EnrollmentStatus.ACTIVE, fee_amount=Decimal("100"))
        session.add(second_enrollment); session.commit()
        ended = AcademySession(cohort_id=cohort.id, title="Ended", session_date=date(2026, 9, 3), start_time=time(9), end_time=time(10))
        future = AcademySession(cohort_id=cohort.id, title="Future", session_date=date(2026, 9, 3), start_time=time(18), end_time=time(19))
        cancelled = AcademySession(cohort_id=cohort.id, title="Cancelled", session_date=date(2026, 9, 3), start_time=time(9), end_time=time(10), status=AcademySessionStatus.CANCELLED)
        session.add_all([ended, future, cancelled]); session.commit()
        counts = notification_map(session, now)
        assert counts["sessions_today"] == 2
        assert counts["attendance_due"] == 1
        session.add(Attendance(academy_session_id=ended.id, enrollment_id=enrollment.id, status=AttendanceStatus.PRESENT)); session.commit()
        assert notification_map(session, now)["attendance_due"] == 1
        session.add(Attendance(academy_session_id=ended.id, enrollment_id=second_enrollment.id, status=AttendanceStatus.ABSENT)); session.commit()
        assert "attendance_due" not in notification_map(session, now)


def test_activity_families_aggregation_sort_limit_and_paid_timestamp(client, headers):
    base = datetime(2026, 9, 1, 8, 0)
    with Session(test_engine) as session:
        student, product, cohort, enrollment = add_enrollment(session, status=EnrollmentStatus.ACTIVE)
        student.created_at = base + timedelta(minutes=1)
        enrollment.enrolled_at = base + timedelta(minutes=2)
        lead = Lead(full_name="Lead", email="activity@example.com", phone="1", created_at=base)
        consent = LegalConsent(enrollment_id=enrollment.id, document_type=ConsentDocumentType.ENROLLMENT_AGREEMENT, signed_at=base + timedelta(minutes=3))
        paid = Payment(enrollment_id=enrollment.id, amount=Decimal("100"), status=PaymentStatus.PAID, paid_at=base + timedelta(minutes=4))
        paid_without_time = Payment(enrollment_id=enrollment.id, amount=Decimal("50"), status=PaymentStatus.PAID)
        failed = Payment(enrollment_id=enrollment.id, amount=Decimal("50"), status=PaymentStatus.FAILED, paid_at=base + timedelta(minutes=20))
        academy_session = AcademySession(cohort_id=cohort.id, title="Markets", session_date=date(2026, 9, 2), start_time=time(9), end_time=time(10), created_at=base + timedelta(minutes=5))
        session.add_all([student, enrollment, lead, consent, paid, paid_without_time, failed, academy_session]); session.commit()
        expected_session_destination = f"/admin/sessions/{academy_session.id}"
        session.add_all([
            Attendance(academy_session_id=academy_session.id, enrollment_id=enrollment.id, status=AttendanceStatus.PRESENT, recorded_at=base + timedelta(minutes=6)),
            Attendance(academy_session_id=academy_session.id, enrollment_id=add_enrollment(session, status=EnrollmentStatus.ACTIVE)[3].id, status=AttendanceStatus.ABSENT, recorded_at=base + timedelta(minutes=7)),
        ]); session.commit()
        for index in range(11):
            session.add(Lead(full_name=f"Extra {index}", email=f"extra-{index}@example.com", phone="1", created_at=base + timedelta(hours=index + 1)))
        session.commit()
    activity = client.get("/api/v1/admin/dashboard/operations", headers=headers).json()["recent_activity"]
    assert len(activity) == 10
    assert [item["timestamp"] for item in activity] == sorted((item["timestamp"] for item in activity), reverse=True)
    types = {item["type"] for item in activity}
    assert "lead_created" in types
    # Verify all families without the extra leads crowding the global top ten.
    with Session(test_engine) as session:
        for lead in session.exec(select(Lead).where(Lead.full_name.like("Extra %"))):
            session.delete(lead)
        session.commit()
    activity = client.get("/api/v1/admin/dashboard/operations", headers=headers).json()["recent_activity"]
    by_type = {item["type"]: item for item in activity}
    assert {"lead_created", "student_created", "enrollment_created", "consent_recorded", "payment_received", "session_scheduled", "attendance_recorded"} <= set(by_type)
    assert by_type["session_scheduled"]["destination"] == expected_session_destination
    assert by_type["attendance_recorded"]["destination"] == expected_session_destination
    assert by_type["attendance_recorded"]["title"] == "Attendance recorded for 2 students"
    assert sum(item["type"] == "payment_received" for item in activity) == 1
