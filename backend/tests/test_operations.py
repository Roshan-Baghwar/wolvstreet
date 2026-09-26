import os
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal

os.environ["DATABASE_URL"] = "sqlite:///./test_operations.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.api.routes import operations
from app.api.routes.admin import _notification_counts
from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import AcademySession, Attendance, Cohort, Enrollment, Product, Student
from app.models.enums import (
    AcademySessionStatus,
    AttendanceStatus,
    BillingCycle,
    EnrollmentStatus,
    ProductType,
)
from tests.identity_helpers import admin_account


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
NOW = datetime(2026, 9, 3, 6, 30, tzinfo=timezone.utc)  # 12:00 Asia/Kolkata


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database(monkeypatch):
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    monkeypatch.setattr(operations, "_now", lambda: NOW)
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def headers():
    with Session(engine) as session:
        admin = admin_account(email="operations-v1@example.com", hashed_password=hash_password("password"), full_name="Operations Admin")
        session.add(admin); session.commit()
        return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


def seed_operations():
    with Session(engine) as session:
        cohort = Cohort(name="Ranchi September", city="Ranchi", start_date=date(2026, 9, 1), end_date=date(2026, 12, 1))
        inactive_cohort = Cohort(name="Future Cohort", city="Delhi", start_date=date(2026, 10, 1), end_date=date(2026, 12, 1))
        product = Product(name="Academy", type=ProductType.ACADEMY, price=Decimal("1000"), billing_cycle=BillingCycle.ONE_TIME)
        students = [Student(full_name=f"Student {index}", email=f"student-{index}-{uuid.uuid4()}@example.com", phone=str(index)) for index in range(4)]
        session.add_all([cohort, inactive_cohort, product, *students]); session.commit()
        enrollments = [
            Enrollment(student_id=students[0].id, product_id=product.id, cohort_id=cohort.id, status=EnrollmentStatus.ACTIVE, fee_amount=product.price),
            Enrollment(student_id=students[1].id, product_id=product.id, cohort_id=cohort.id, status=EnrollmentStatus.ACTIVE, fee_amount=product.price),
            Enrollment(student_id=students[2].id, product_id=product.id, cohort_id=cohort.id, status=EnrollmentStatus.COMPLETED, fee_amount=product.price),
            Enrollment(student_id=students[3].id, product_id=product.id, cohort_id=cohort.id, status=EnrollmentStatus.WITHDRAWN, fee_amount=product.price),
        ]
        session.add_all(enrollments); session.commit()
        sessions = {
            "past": AcademySession(cohort_id=cohort.id, title="Past Due", session_date=date(2026, 9, 2), start_time=time(10), end_time=time(11)),
            "ended": AcademySession(cohort_id=cohort.id, title="Exact End", session_date=date(2026, 9, 3), start_time=time(10), end_time=time(12)),
            "progress": AcademySession(cohort_id=cohort.id, title="Live Workshop", session_date=date(2026, 9, 3), start_time=time(11), end_time=time(13)),
            "remaining": AcademySession(cohort_id=cohort.id, title="Afternoon Class", session_date=date(2026, 9, 3), start_time=time(14), end_time=time(15)),
            "week": AcademySession(cohort_id=cohort.id, title="Week Ahead", session_date=date(2026, 9, 10), start_time=time(9), end_time=time(10)),
            "outside": AcademySession(cohort_id=cohort.id, title="Outside Window", session_date=date(2026, 9, 11), start_time=time(9), end_time=time(10)),
            "cancelled": AcademySession(cohort_id=cohort.id, title="Cancelled", session_date=date(2026, 9, 3), start_time=time(9), end_time=time(10), status=AcademySessionStatus.CANCELLED),
        }
        session.add_all(list(sessions.values())); session.commit()
        session_ids = {key: value.id for key, value in sessions.items()}
        cohort_id = cohort.id
        session.add_all([
            Attendance(academy_session_id=session_ids["ended"], enrollment_id=enrollments[0].id, status=AttendanceStatus.PRESENT),
            Attendance(academy_session_id=session_ids["progress"], enrollment_id=enrollments[0].id, status=AttendanceStatus.PRESENT),
            Attendance(academy_session_id=session_ids["progress"], enrollment_id=enrollments[1].id, status=AttendanceStatus.LATE),
            Attendance(academy_session_id=session_ids["progress"], enrollment_id=enrollments[2].id, status=AttendanceStatus.PRESENT),
        ]); session.commit()
        return cohort_id, enrollments, session_ids


def test_operations_endpoints_require_authentication(client):
    assert client.get("/api/v1/admin/operations/summary").status_code == 401
    assert client.get("/api/v1/admin/operations/sessions").status_code == 401


def test_summary_time_boundaries_counts_and_upcoming_window(client, headers):
    _cohort, _enrollments, sessions = seed_operations()
    response = client.get("/api/v1/admin/operations/summary", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["counts"] == {
        "sessions_today": 3,
        "remaining_today": 1,
        "in_progress": 1,
        "attendance_due": 2,
        "attendance_complete_today": 1,
        "active_cohorts_today": 1,
    }
    assert data["as_of"].endswith("+05:30")
    assert [item["id"] for item in data["in_progress_sessions"]] == [str(sessions["progress"])]
    assert {item["id"] for item in data["attendance_due_sessions"]} == {str(sessions["past"]), str(sessions["ended"])}
    assert [item["id"] for item in data["upcoming_sessions"]] == [str(sessions["week"])]
    ended = next(item for item in data["today_sessions"] if item["id"] == str(sessions["ended"]))
    assert ended["timing_state"] == "ended"
    assert ended["status"] == "scheduled"


def test_india_midnight_boundary_uses_local_calendar_date(client, headers, monkeypatch):
    monkeypatch.setattr(
        operations,
        "_now",
        lambda: datetime(2026, 9, 2, 18, 30, tzinfo=timezone.utc),
    )  # 00:00 on 3 September in India
    with Session(engine) as session:
        cohort = Cohort(name="Midnight", city="Kolkata", start_date=date(2026, 9, 3), end_date=date(2026, 9, 30))
        session.add(cohort); session.commit()
        session.add(AcademySession(cohort_id=cohort.id, title="Midnight Session", session_date=date(2026, 9, 3), start_time=time(0), end_time=time(1)))
        session.commit()
    data = client.get("/api/v1/admin/operations/summary", headers=headers).json()
    assert data["counts"]["sessions_today"] == 1
    assert data["counts"]["in_progress"] == 1
    assert data["today_sessions"][0]["session_date"] == "2026-09-03"


def test_attendance_aggregate_roster_semantics(client, headers):
    _cohort, _enrollments, sessions = seed_operations()
    data = client.get("/api/v1/admin/operations/sessions?limit=100", headers=headers).json()["items"]
    by_id = {item["id"]: item for item in data}
    progress = by_id[str(sessions["progress"])]
    assert (progress["expected_roster_count"], progress["recorded_attendance_count"], progress["missing_active_count"], progress["attendance_state"]) == (3, 3, 0, "complete")
    ended = by_id[str(sessions["ended"])]
    assert (ended["expected_roster_count"], ended["recorded_attendance_count"], ended["missing_active_count"], ended["attendance_state"]) == (2, 1, 1, "partial")
    not_started = by_id[str(sessions["remaining"])]
    assert not_started["attendance_state"] == "not_started"
    cancelled = by_id[str(sessions["cancelled"])]
    assert cancelled["attendance_state"] == "not_applicable"
    with Session(engine) as session:
        empty_cohort = Cohort(name="Empty", city="Pune", start_date=date(2026, 9, 1), end_date=date(2026, 9, 30))
        session.add(empty_cohort); session.commit()
        empty = AcademySession(cohort_id=empty_cohort.id, title="No Roster", session_date=date(2026, 9, 4), start_time=time(9), end_time=time(10))
        session.add(empty); session.commit()
    item = client.get("/api/v1/admin/operations/sessions?search=No%20Roster", headers=headers).json()["items"][0]
    assert item["attendance_state"] == "no_roster"


def test_registry_filters_pagination_order_and_dashboard_consistency(client, headers):
    cohort, _enrollments, sessions = seed_operations()
    search = client.get("/api/v1/admin/operations/sessions?search=workshop", headers=headers).json()
    assert [item["title"] for item in search["items"]] == ["Live Workshop"]
    assert client.get(f"/api/v1/admin/operations/sessions?cohort_id={cohort}", headers=headers).json()["total"] == 7
    assert client.get("/api/v1/admin/operations/sessions?status=cancelled", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/admin/operations/sessions?attendance_state=complete", headers=headers).json()["total"] == 1
    ranged = client.get("/api/v1/admin/operations/sessions?date_from=2026-09-03&date_to=2026-09-03", headers=headers).json()
    assert ranged["total"] == 4
    page = client.get("/api/v1/admin/operations/sessions?limit=2&offset=1", headers=headers).json()
    assert page["total"] == 7 and page["limit"] == 2 and page["offset"] == 1
    chronological = client.get("/api/v1/admin/operations/sessions?limit=100", headers=headers).json()["items"]
    keys = [(item["session_date"], item["start_time"], item["id"]) for item in chronological]
    assert keys == sorted(keys)
    operations_due = client.get("/api/v1/admin/operations/summary", headers=headers).json()["counts"]["attendance_due"]
    with Session(engine) as session:
        dashboard_due = {item.key: item.count for item in _notification_counts(session, NOW)}["attendance_due"]
    assert operations_due == dashboard_due == 2
    cancelled = next(item for item in chronological if item["id"] == str(sessions["cancelled"]))
    assert cancelled["status"] == AcademySessionStatus.CANCELLED.value
