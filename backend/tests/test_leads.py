import os

os.environ["DATABASE_URL"] = "sqlite:///./test_db.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.enums import LeadStatus
from tests.identity_helpers import admin_account


test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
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
            email="lead-admin@example.com",
            hashed_password=hash_password("test-password"),
            full_name="Lead Test Admin",
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        token = create_access_token(str(admin.id))
    return {"Authorization": f"Bearer {token}"}


def create_lead(client):
    response = client.post(
        "/api/v1/leads",
        json={
            "full_name": "CRM Status Lead",
            "email": "crm-status@example.com",
            "phone": "9999999999",
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == LeadStatus.NEW.value
    return response.json()


def test_lead_status_values_match_crm_contract():
    assert [status.value for status in LeadStatus] == [
        "new",
        "assigned",
        "contacted",
        "follow_up",
        "interested",
        "visit_scheduled",
        "converted",
        "not_interested",
        "unreachable",
        "closed",
    ]


@pytest.mark.parametrize("lead_status", [s for s in LeadStatus if s != LeadStatus.CONVERTED])
def test_every_lead_status_is_accepted_and_serialized(
    client,
    headers,
    lead_status,
):
    lead = create_lead(client)

    response = client.patch(
        f"/api/v1/leads/{lead['id']}/status",
        json={"status": lead_status.value},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == lead_status.value

    list_response = client.get("/api/v1/leads", headers=headers)
    assert list_response.status_code == 200, list_response.text
    assert list_response.json()[0]["status"] == lead_status.value


def test_existing_lead_status_values_remain_compatible(client, headers):
    lead = create_lead(client)

    for status_value in ["new", "contacted", "closed"]:
        response = client.patch(
            f"/api/v1/leads/{lead['id']}/status",
            json={"status": status_value},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status_value


def test_convert_lead_creates_student_and_marks_lead_converted(client, headers):
    lead = create_lead(client)

    response = client.post(
        f"/api/v1/leads/{lead['id']}/convert",
        headers=headers,
    )

    assert response.status_code == 201, response.text

    student = response.json()
    assert student["full_name"] == lead["full_name"]
    assert student["email"] == lead["email"]
    assert student["phone"] == lead["phone"]

    leads_response = client.get("/api/v1/leads", headers=headers)
    assert leads_response.status_code == 200

    updated_lead = next(
        item for item in leads_response.json()
        if item["id"] == lead["id"]
    )
    assert updated_lead["status"] == LeadStatus.CONVERTED.value


def test_convert_missing_lead_returns_404(client, headers):
    response = client.post(
        "/api/v1/leads/00000000-0000-0000-0000-000000000001/convert",
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Lead not found."


def test_converting_already_converted_lead_does_not_create_duplicate_student(
    client,
    headers,
):
    lead = create_lead(client)

    first_response = client.post(
        f"/api/v1/leads/{lead['id']}/convert",
        headers=headers,
    )
    assert first_response.status_code == 201

    second_response = client.post(
        f"/api/v1/leads/{lead['id']}/convert",
        headers=headers,
    )

    assert second_response.status_code == 409
    assert second_response.json()["detail"] == "Lead has already been converted."

    students_response = client.get(
        "/api/v1/students",
        headers=headers,
    )
    assert students_response.status_code == 200
    assert len(students_response.json()) == 1


def test_convert_lead_returns_409_if_student_email_already_exists(
    client,
    headers,
):
    lead = create_lead(client)

    student_response = client.post(
        "/api/v1/students",
        json={
            "full_name": "Existing Student",
            "email": lead["email"],
            "phone": "8888888888",
        },
        headers=headers,
    )
    assert student_response.status_code == 201

    conversion_response = client.post(
        f"/api/v1/leads/{lead['id']}/convert",
        headers=headers,
    )

    assert conversion_response.status_code == 409
    assert (
        conversion_response.json()["detail"]
        == "A student with this email already exists."
    )

    leads_response = client.get("/api/v1/leads", headers=headers)
    updated_lead = next(
        item for item in leads_response.json()
        if item["id"] == lead["id"]
    )

    assert updated_lead["status"] == LeadStatus.NEW.value
