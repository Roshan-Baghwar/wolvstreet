import os

os.environ["DATABASE_URL"] = "sqlite:///./test_academy_operations.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from datetime import date
from uuid import UUID
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Enrollment
from app.models.enums import EnrollmentStatus
from tests.identity_helpers import admin_account


engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database(monkeypatch):
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2027, 1, 1))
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
        admin = admin_account(
            email="academy-ops-admin@example.com",
            hashed_password=hash_password("password"),
            full_name="Academy Ops Admin",
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


def create_cohort(client, headers, name="Cohort A"):
    response = client.post("/api/v1/cohorts", headers=headers, json={
        "name": name, "city": "Ranchi",
        "start_date": "2026-09-01", "end_date": "2026-12-01",
    })
    assert response.status_code == 201
    return response.json()


def create_session(client, headers, cohort_id, day="2026-09-10"):
    return client.post(f"/api/v1/cohorts/{cohort_id}/sessions", headers=headers, json={
        "title": "Market Structure", "session_date": day,
        "start_time": "10:00:00", "end_time": "12:00:00",
    })


def create_product(client, headers):
    response = client.post("/api/v1/products", headers=headers, json={
        "name": "Academy", "type": "academy", "price": "1000.00",
        "billing_cycle": "one_time", "duration_months": 3,
    })
    assert response.status_code == 201
    return response.json()


def create_enrollment(client, headers, cohort_id, email, status="active"):
    student = client.post("/api/v1/students", headers=headers, json={
        "full_name": email.split("@")[0].title(), "email": email, "phone": "9999999999",
    }).json()
    product = create_product(client, headers)
    enrollment = client.post("/api/v1/enrollments", headers=headers, json={
        "student_id": student["id"], "product_id": product["id"], "cohort_id": cohort_id,
    }).json()
    if status != "pending":
        # Attendance regressions model historical state directly; production
        # activation must pass the payment/consent readiness guard.
        with Session(engine) as session:
            row = session.get(Enrollment, UUID(enrollment["id"]))
            row.status = EnrollmentStatus(status)
            session.add(row)
            session.commit()
        enrollment = client.get(f"/api/v1/enrollments/{enrollment['id']}", headers=headers).json()
    return student, enrollment


def test_cohort_create_get_and_validation(client, headers):
    cohort = create_cohort(client, headers)
    fetched = client.get(f"/api/v1/cohorts/{cohort['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json() == cohort
    missing = client.get(
        "/api/v1/cohorts/00000000-0000-0000-0000-000000000000", headers=headers,
    )
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Cohort not found."

    invalid_payloads = [
        {"name": " ", "city": "Ranchi", "start_date": "2026-09-01", "end_date": "2026-12-01"},
        {"name": "Cohort", "city": " ", "start_date": "2026-09-01", "end_date": "2026-12-01"},
        {"name": "Cohort", "city": "Ranchi", "start_date": "2026-12-02", "end_date": "2026-12-01"},
        {"name": "Cohort", "city": "Ranchi", "start_date": "2026-09-01", "end_date": "2026-12-01", "capacity": 0},
        {"name": "Cohort", "city": "Ranchi", "start_date": "2026-09-01", "end_date": "2026-12-01", "capacity": -1},
    ]
    for payload in invalid_payloads:
        response = client.post("/api/v1/cohorts", headers=headers, json=payload)
        assert response.status_code == 422


def test_cohort_update_and_session_date_integrity(client, headers):
    cohort = create_cohort(client, headers)
    updated = client.patch(f"/api/v1/cohorts/{cohort['id']}", headers=headers, json={
        "name": " Ranchi Advanced ", "city": "Jamshedpur", "capacity": 30,
        "start_date": "2026-08-15", "end_date": "2026-12-15",
    })
    assert updated.status_code == 200
    assert updated.json()["name"] == "Ranchi Advanced"
    assert updated.json()["city"] == "Jamshedpur"
    assert updated.json()["capacity"] == 30
    assert updated.json()["start_date"] == "2026-08-15"
    assert client.patch(f"/api/v1/cohorts/{cohort['id']}", headers=headers, json={
        "start_date": "2027-01-01",
    }).status_code == 400

    assert create_session(client, headers, cohort["id"]).status_code == 201
    excludes_session = client.patch(f"/api/v1/cohorts/{cohort['id']}", headers=headers, json={
        "end_date": "2026-09-01",
    })
    assert excludes_session.status_code == 400
    assert "existing session dates" in excludes_session.json()["detail"]
    missing = client.patch(
        "/api/v1/cohorts/00000000-0000-0000-0000-000000000000",
        headers=headers, json={"name": "Missing"},
    )
    assert missing.status_code == 404


def test_cohort_summary_counts_and_capacity(client, headers):
    cohort = create_cohort(client, headers)
    client.patch(f"/api/v1/cohorts/{cohort['id']}", headers=headers, json={"capacity": 3})
    create_enrollment(client, headers, cohort["id"], "active-summary@example.com")
    create_enrollment(client, headers, cohort["id"], "pending-summary@example.com", "pending")
    summary = client.get(f"/api/v1/cohorts/{cohort['id']}/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json() == {
        "cohort_id": cohort["id"], "enrollment_count": 2,
        "active_enrollment_count": 1, "capacity": 3, "remaining_capacity": 1,
    }

    unlimited = create_cohort(client, headers, "Unlimited")
    no_capacity = client.get(f"/api/v1/cohorts/{unlimited['id']}/summary", headers=headers)
    assert no_capacity.json()["capacity"] is None
    assert no_capacity.json()["remaining_capacity"] is None


def test_session_create_list_get_and_status_update(client, headers):
    cohort = create_cohort(client, headers)
    created = create_session(client, headers, cohort["id"])
    assert created.status_code == 201
    assert created.json()["status"] == "scheduled"
    assert client.get(f"/api/v1/academy/sessions/{created.json()['id']}", headers=headers).status_code == 200
    listed = client.get(f"/api/v1/cohorts/{cohort['id']}/sessions", headers=headers)
    assert [item["id"] for item in listed.json()] == [created.json()["id"]]
    updated = client.patch(
        f"/api/v1/academy/sessions/{created.json()['id']}/status",
        headers=headers, json={"status": "completed"},
    )
    assert updated.json()["status"] == "completed"


def test_session_validation(client, headers):
    cohort = create_cohort(client, headers)
    missing = create_session(client, headers, "00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404
    invalid_time = client.post(f"/api/v1/cohorts/{cohort['id']}/sessions", headers=headers, json={
        "title": "Bad", "session_date": "2026-09-10",
        "start_time": "12:00:00", "end_time": "10:00:00",
    })
    assert invalid_time.status_code == 400
    outside = create_session(client, headers, cohort["id"], "2027-01-01")
    assert outside.status_code == 400


@pytest.mark.parametrize("enrollment_status", ["pending", "withdrawn", "completed"])
def test_only_active_enrollment_can_receive_attendance(client, headers, enrollment_status):
    cohort = create_cohort(client, headers)
    academy_session = create_session(client, headers, cohort["id"]).json()
    _, enrollment = create_enrollment(client, headers, cohort["id"], f"{enrollment_status}@example.com", enrollment_status)
    response = client.post(f"/api/v1/academy/sessions/{academy_session['id']}/attendance", headers=headers, json={
        "enrollment_id": enrollment["id"], "status": "present",
    })
    assert response.status_code == 400


def test_attendance_uniqueness_scope_and_correction(client, headers):
    cohort = create_cohort(client, headers)
    other_cohort = create_cohort(client, headers, "Cohort B")
    session_one = create_session(client, headers, cohort["id"]).json()
    session_two = create_session(client, headers, cohort["id"], "2026-09-11").json()
    student, enrollment = create_enrollment(client, headers, cohort["id"], "active@example.com")
    _, second_enrollment = create_enrollment(client, headers, cohort["id"], "second@example.com")
    _, outsider = create_enrollment(client, headers, other_cohort["id"], "outsider@example.com")

    url = f"/api/v1/academy/sessions/{session_one['id']}/attendance"
    first = client.post(url, headers=headers, json={"enrollment_id": enrollment["id"], "status": "absent"})
    assert first.status_code == 201
    assert client.post(url, headers=headers, json={"enrollment_id": enrollment["id"], "status": "present"}).status_code == 409
    assert client.post(url, headers=headers, json={"enrollment_id": second_enrollment["id"], "status": "present"}).status_code == 201
    assert client.post(
        f"/api/v1/academy/sessions/{session_two['id']}/attendance", headers=headers,
        json={"enrollment_id": enrollment["id"], "status": "late"},
    ).status_code == 201
    assert client.post(url, headers=headers, json={"enrollment_id": outsider["id"], "status": "present"}).status_code == 400

    corrected = client.patch(f"/api/v1/attendance/{first.json()['id']}", headers=headers, json={
        "status": "present", "checked_in_at": "2026-09-10T10:05:00", "notes": "Corrected",
    })
    assert corrected.status_code == 200
    assert corrected.json()["status"] == "present"
    assert corrected.json()["enrollment_id"] == enrollment["id"]

    roster = client.get(f"/api/v1/academy/sessions/{session_one['id']}/roster", headers=headers)
    assert roster.status_code == 200
    rows = {row["enrollment_id"]: row for row in roster.json()}
    assert enrollment["id"] in rows and second_enrollment["id"] in rows
    assert outsider["id"] not in rows
    assert rows[enrollment["id"]]["student_id"] == student["id"]
    assert rows[enrollment["id"]]["attendance"]["status"] == "present"

    withdrawn = client.post(
        f"/api/v1/enrollments/{enrollment['id']}/withdraw",
        headers=headers, json={"reason": "Student withdrew from the course."},
    )
    assert withdrawn.status_code == 200
    historical_roster = client.get(
        f"/api/v1/academy/sessions/{session_one['id']}/roster", headers=headers,
    ).json()
    historical_rows = {row["enrollment_id"]: row for row in historical_roster}
    assert historical_rows[enrollment["id"]]["enrollment_status"] == "withdrawn"
    assert historical_rows[enrollment["id"]]["attendance"]["status"] == "present"

    with Session(engine) as session:
        row = session.get(Enrollment, UUID(second_enrollment["id"]))
        row.status = EnrollmentStatus.COMPLETED
        session.add(row); session.commit()
    completed_roster = client.get(
        f"/api/v1/academy/sessions/{session_one['id']}/roster", headers=headers,
    ).json()
    completed_rows = {row["enrollment_id"]: row for row in completed_roster}
    assert completed_rows[second_enrollment["id"]]["enrollment_status"] == "completed"
    assert completed_rows[second_enrollment["id"]]["attendance"]["status"] == "present"


def test_absent_or_excused_cannot_have_check_in(client, headers):
    cohort = create_cohort(client, headers)
    academy_session = create_session(client, headers, cohort["id"]).json()
    _, enrollment = create_enrollment(client, headers, cohort["id"], "checkin@example.com")
    response = client.post(
        f"/api/v1/academy/sessions/{academy_session['id']}/attendance",
        headers=headers,
        json={"enrollment_id": enrollment["id"], "status": "absent", "checked_in_at": "2026-09-10T10:00:00"},
    )
    assert response.status_code == 400


def test_student_attendance_empty_summary_and_not_found(client, headers):
    cohort = create_cohort(client, headers)
    student, _ = create_enrollment(
        client, headers, cohort["id"], "empty-history@example.com"
    )
    response = client.get(
        f"/api/v1/students/{student['id']}/attendance", headers=headers,
    )
    assert response.status_code == 200
    assert response.json() == {
        "summary": {
            "total_recorded": 0,
            "present": 0,
            "late": 0,
            "absent": 0,
            "excused": 0,
            "attendance_percentage": 0.0,
        },
        "records": [],
    }

    missing = client.get(
        "/api/v1/students/00000000-0000-0000-0000-000000000000/attendance",
        headers=headers,
    )
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Student not found."


def test_student_attendance_history_summary_order_and_student_scope(client, headers):
    cohort = create_cohort(client, headers)
    student, enrollment = create_enrollment(
        client, headers, cohort["id"], "history@example.com"
    )
    _, other_enrollment = create_enrollment(
        client, headers, cohort["id"], "other-history@example.com"
    )
    attendance_statuses = ["present", "late", "absent", "excused"]
    session_ids = []
    for index, attendance_status in enumerate(attendance_statuses, start=10):
        academy_session = create_session(
            client, headers, cohort["id"], f"2026-09-{index}"
        ).json()
        session_ids.append(academy_session["id"])
        response = client.post(
            f"/api/v1/academy/sessions/{academy_session['id']}/attendance",
            headers=headers,
            json={
                "enrollment_id": enrollment["id"],
                "status": attendance_status,
                "notes": f"{attendance_status} note",
            },
        )
        assert response.status_code == 201

    other_session = create_session(
        client, headers, cohort["id"], "2026-09-20"
    ).json()
    assert client.post(
        f"/api/v1/academy/sessions/{other_session['id']}/attendance",
        headers=headers,
        json={"enrollment_id": other_enrollment["id"], "status": "present"},
    ).status_code == 201

    history = client.get(
        f"/api/v1/students/{student['id']}/attendance", headers=headers,
    )
    assert history.status_code == 200
    data = history.json()
    assert data["summary"] == {
        "total_recorded": 4,
        "present": 1,
        "late": 1,
        "absent": 1,
        "excused": 1,
        "attendance_percentage": 66.67,
    }
    assert [record["academy_session_id"] for record in data["records"]] == list(
        reversed(session_ids)
    )
    assert {record["student_id"] for record in data["records"]} == {student["id"]}
    assert data["records"][0]["cohort_name"] == cohort["name"]
    assert data["records"][0]["notes"] == "excused note"


@pytest.mark.parametrize("final_status", ["completed", "withdrawn"])
def test_student_attendance_remains_visible_for_inactive_enrollment(
    client, headers, final_status,
):
    cohort = create_cohort(client, headers)
    student, enrollment = create_enrollment(
        client, headers, cohort["id"], f"{final_status}-history@example.com"
    )
    academy_session = create_session(client, headers, cohort["id"]).json()
    assert client.post(
        f"/api/v1/academy/sessions/{academy_session['id']}/attendance",
        headers=headers,
        json={"enrollment_id": enrollment["id"], "status": "present"},
    ).status_code == 201
    if final_status == "completed":
        with Session(engine) as session:
            row = session.get(Enrollment, UUID(enrollment["id"]))
            row.status = EnrollmentStatus.COMPLETED
            session.add(row); session.commit()
        response = client.get(f"/api/v1/enrollments/{enrollment['id']}", headers=headers)
    else:
        response = client.post(
            f"/api/v1/enrollments/{enrollment['id']}/withdraw",
            headers=headers, json={"reason": "Student withdrew from the course."},
        )
    assert response.status_code == 200

    history = client.get(
        f"/api/v1/students/{student['id']}/attendance", headers=headers,
    ).json()
    assert history["summary"]["total_recorded"] == 1
    assert history["records"][0]["enrollment_status"] == final_status
