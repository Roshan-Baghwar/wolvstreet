import os

os.environ["DATABASE_URL"] = "sqlite:///./test_auth.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.deps import get_session
from app.core.passwords import hash_password
from app.main import app
from app.models import AccountStatus, UserAccount
from tests.identity_helpers import admin_account


engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)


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


def add_admin(email="admin@example.com", password="test-password", is_active=True):
    with Session(engine) as session:
        admin = admin_account(
            email=email,
            hashed_password=hash_password(password),
            full_name="Test Admin",
            status=AccountStatus.ACTIVE if is_active else AccountStatus.DEACTIVATED,
        )
        session.add(admin)
        session.commit()


def test_json_login_contract_still_works(client):
    add_admin()
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "test-password"},
    )
    assert response.status_code == 200
    assert response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"


def test_oauth2_form_login_and_protected_endpoint(client):
    add_admin()
    response = client.post(
        "/api/v1/auth/token",
        data={"username": "admin@example.com", "password": "test-password"},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {response.json()['access_token']}"},
    )
    assert me.status_code == 200
    body = me.json()
    assert {key: body[key] for key in ("email", "full_name", "status", "roles")} == {
        "email": "admin@example.com", "full_name": "Test Admin", "status": "active", "roles": ["admin"],
    }


def test_oauth2_wrong_password_returns_401(client):
    add_admin()
    response = client.post(
        "/api/v1/auth/token",
        data={"username": "admin@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


@pytest.mark.parametrize(
    ("email", "create_inactive"),
    [("missing@example.com", False), ("inactive@example.com", True)],
)
def test_oauth2_nonexistent_or_inactive_admin_returns_401(client, email, create_inactive):
    if create_inactive:
        add_admin(email=email, is_active=False)
    response = client.post(
        "/api/v1/auth/token",
        data={"username": email, "password": "test-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_openapi_oauth2_scheme_uses_token_endpoint(client):
    schema = client.get("/openapi.json").json()
    password_flow = schema["components"]["securitySchemes"]["OAuth2PasswordBearer"]["flows"]["password"]
    assert password_flow["tokenUrl"] == "/api/v1/auth/token"


def test_deactivated_admin_token_stops_working(client):
    from sqlmodel import select
    add_admin()
    token = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'test-password'}).json()['access_token']
    with Session(engine) as session:
        admin = session.exec(select(UserAccount)).one()
        admin.status = AccountStatus.DEACTIVATED
        session.add(admin); session.commit()
    assert client.get('/api/v1/auth/me', headers={'Authorization': f'Bearer {token}'}).status_code == 401


@pytest.mark.parametrize('token', ['malformed', 'eyJhbGciOiJub25lIn0.e30.'])
def test_malformed_bearer_returns_401(client, token):
    assert client.get('/api/v1/auth/me', headers={'Authorization': f'Bearer {token}'}).status_code == 401
