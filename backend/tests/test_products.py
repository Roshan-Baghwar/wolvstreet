import os

os.environ["DATABASE_URL"] = "sqlite:///./test_products.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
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
        admin = admin_account(email="products@example.com", hashed_password=hash_password("password"), full_name="Products Admin")
        session.add(admin); session.commit(); session.refresh(admin)
        return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


def product_payload(**overrides):
    return {"name": "Academy 3-Month Training", "type": "academy", "price": "50000.00", "billing_cycle": "one_time", "duration_months": 3, **overrides}


def create_product(client, headers, **overrides):
    response = client.post("/api/v1/products", headers=headers, json=product_payload(**overrides))
    assert response.status_code == 201
    return response.json()


def create_student(client, headers, email="student@example.com"):
    response = client.post("/api/v1/students", headers=headers, json={"full_name": "Product Student", "email": email, "phone": "9999999999"})
    assert response.status_code == 201
    return response.json()


def test_create_valid_product(client, headers):
    product = create_product(client, headers, name="  Academy  ", is_active=False)
    assert product["name"] == "Academy"
    assert float(product["price"]) == 50000.00
    assert product["is_active"] is False


@pytest.mark.parametrize("overrides", [
    {"name": "   "}, {"price": "-0.01"}, {"duration_months": 0}, {"duration_months": -2},
    {"type": "unknown"}, {"billing_cycle": "yearly"},
])
def test_create_rejects_invalid_values(client, headers, overrides):
    assert client.post("/api/v1/products", headers=headers, json=product_payload(**overrides)).status_code == 422


def test_get_product_and_missing_product(client, headers):
    product = create_product(client, headers)
    assert client.get(f"/api/v1/products/{product['id']}", headers=headers).json()["id"] == product["id"]
    missing = client.get("/api/v1/products/00000000-0000-0000-0000-000000000000", headers=headers)
    assert missing.status_code == 404 and missing.json()["detail"] == "Product not found."


def test_partial_updates_and_lifecycle(client, headers):
    product = create_product(client, headers)
    updates = [
        ({"name": "New name"}, "name", "New name"), ({"price": "750.25"}, "price", 750.25),
        ({"billing_cycle": "one_time"}, "billing_cycle", "one_time"), ({"duration_months": 3}, "duration_months", 3),
        ({"is_active": False}, "is_active", False), ({"is_active": True}, "is_active", True),
    ]
    for payload, key, expected in updates:
        response = client.patch(f"/api/v1/products/{product['id']}", headers=headers, json=payload)
        assert response.status_code == 200
        actual = float(response.json()[key]) if key == "price" else response.json()[key]
        assert actual == expected
    assert client.patch(f"/api/v1/products/{product['id']}", headers=headers, json={"type": "wolvs_floor"}).status_code == 422


@pytest.mark.parametrize("payload", [{"name": " "}, {"price": -1}, {"duration_months": 0}, {"billing_cycle": "annual"}])
def test_update_rejects_invalid_values(client, headers, payload):
    product = create_product(client, headers)
    assert client.patch(f"/api/v1/products/{product['id']}", headers=headers, json=payload).status_code == 422


def test_update_missing_product(client, headers):
    response = client.patch("/api/v1/products/00000000-0000-0000-0000-000000000000", headers=headers, json={"name": "Missing"})
    assert response.status_code == 404 and response.json()["detail"] == "Product not found."


def test_inactive_product_rejects_new_enrollment_but_history_remains_readable(client, headers):
    product = create_product(client, headers)
    student = create_student(client, headers)
    enrollment = client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": product["id"]})
    assert enrollment.status_code == 201
    client.patch(f"/api/v1/products/{product['id']}", headers=headers, json={"is_active": False})
    existing = client.get(f"/api/v1/enrollments/{enrollment.json()['id']}", headers=headers)
    assert existing.status_code == 200 and existing.json()["product_id"] == product["id"]
    second = create_student(client, headers, "second@example.com")
    rejected = client.post("/api/v1/enrollments", headers=headers, json={"student_id": second["id"], "product_id": product["id"]})
    assert rejected.status_code == 400 and rejected.json()["detail"] == "Product is not active."


def test_product_summaries_count_total_active_and_zero(client, headers):
    used = create_product(client, headers)
    unused = create_product(client, headers, name="Unused")
    for index in range(3):
        student = create_student(client, headers, f"summary-{index}@example.com")
        enrollment = client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": used["id"]}).json()
        if index < 2:
            with Session(engine) as session:
                row = session.get(Enrollment, UUID(enrollment["id"]))
                row.status = EnrollmentStatus.ACTIVE
                session.add(row)
                session.commit()
    summary = client.get(f"/api/v1/products/{used['id']}/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json() == {"product_id": used["id"], "total_enrollment_count": 3, "active_enrollment_count": 2}
    summaries = {item["product_id"]: item for item in client.get("/api/v1/products/management/summaries", headers=headers).json()}
    assert summaries[used["id"]]["total_enrollment_count"] == 3
    assert summaries[unused["id"]]["total_enrollment_count"] == 0
    assert summaries[unused["id"]]["active_enrollment_count"] == 0
