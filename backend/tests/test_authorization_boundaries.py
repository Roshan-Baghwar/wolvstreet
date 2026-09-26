"""Authorisation layering: authentication -> platform role -> domain access.

Platform roles are exercised through app/core/deps.py; Academy participant
access through app/core/academy_access.py. No production route uses the
participant dependency yet, so it is mounted on a probe app here.
"""
import ast
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.academy_access import ensure_own_student, require_academy_participant
from app.core.config import get_settings
from app.core.deps import get_current_admin, get_session, require_any_role, require_role
from app.core.security import create_access_token
from app.main import app
from app.models import AccountStatus, IdentityRole, Student, UserAccount
from app.services.academy_participants import link_student_identity
from app.services.identity import create_user


BACKEND = Path(__file__).resolve().parents[1]
engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_get_session():
    with Session(engine) as session:
        yield session


def build_probe() -> FastAPI:
    probe = FastAPI()

    @probe.get("/academy/me")
    def my_record(participant: Student = Depends(require_academy_participant)):
        return {"student_id": str(participant.id)}

    @probe.get("/academy/students/{student_id}")
    def student_record(student_id: uuid.UUID, participant: Student = Depends(require_academy_participant)):
        ensure_own_student(participant, student_id)
        return {"student_id": str(participant.id)}

    for role in IdentityRole:
        probe.add_api_route(f"/role/{role.value}", lambda: {"ok": True}, dependencies=[Depends(require_role(role))])
    probe.add_api_route("/ops", lambda: {"ok": True}, dependencies=[Depends(require_any_role(IdentityRole.STAFF, IdentityRole.ADMIN))])
    probe.add_api_route("/admin", lambda: {"ok": True}, dependencies=[Depends(get_current_admin)])
    probe.dependency_overrides[get_session] = override_get_session
    return probe


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def probe():
    return TestClient(build_probe())


def make_user(email, *roles, status=AccountStatus.ACTIVE) -> uuid.UUID:
    with Session(engine) as session:
        user = create_user(session, email=email, password="authz-password", full_name="Person", roles=roles)
        user.status = status
        session.commit()
        return user.id


def make_student(email, user_id=None) -> uuid.UUID:
    with Session(engine) as session:
        student = Student(full_name="Student", email=email, phone="1")
        session.add(student)
        session.commit()
        if user_id is not None:
            link_student_identity(session, student.id, user_id)
            session.commit()
        return student.id


def auth(user_id: uuid.UUID) -> dict:
    return {"Authorization": f"Bearer {create_access_token(str(user_id))}"}


# --- Authentication (401) -------------------------------------------------------

PROBE_PATHS = ["/academy/me", f"/academy/students/{uuid.uuid4()}", "/role/member", "/ops", "/admin"]


def expired_token(user_id: uuid.UUID) -> str:
    settings = get_settings()
    payload = {"sub": str(user_id), "exp": datetime.now(timezone.utc) - timedelta(minutes=1)}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


@pytest.mark.parametrize("path", PROBE_PATHS)
def test_missing_invalid_expired_or_disabled_credentials_are_401_on_every_layer(probe, path):
    active = make_user("active@example.com", *IdentityRole)
    disabled = make_user("disabled@example.com", *IdentityRole, status=AccountStatus.DISABLED)
    make_student("disabled@example.com", disabled)
    for headers in (
        {},
        {"Authorization": "Bearer not-a-jwt"},
        {"Authorization": f"Bearer {expired_token(active)}"},
        {"Authorization": f"Bearer {create_access_token(str(uuid.uuid4()))}"},  # unknown identity
        auth(disabled),  # holds every role and an Academy link, still 401
    ):
        response = probe.get(path, headers=headers)
        assert response.status_code == 401, (path, headers, response.status_code)
        assert response.headers["WWW-Authenticate"] == "Bearer"


# --- Platform roles (403) -------------------------------------------------------

@pytest.mark.parametrize("held", list(IdentityRole))
def test_each_role_grants_only_itself(probe, held):
    """Roles are not hierarchical: ADMIN does not imply STAFF/MENTOR/MEMBER and no role implies ADMIN."""
    headers = auth(make_user(f"{held.value}@example.com", held))
    for required in IdentityRole:
        expected = 200 if required == held else 403
        assert probe.get(f"/role/{required.value}", headers=headers).status_code == expected, (held, required)
    assert probe.get("/ops", headers=headers).status_code == (200 if held in {IdentityRole.STAFF, IdentityRole.ADMIN} else 403)
    assert probe.get("/admin", headers=headers).status_code == (200 if held == IdentityRole.ADMIN else 403)


def test_identity_without_roles_is_authenticated_but_authorised_for_nothing(probe):
    headers = auth(make_user("plain@example.com"))
    assert TestClient(app).get("/api/v1/auth/me", headers=headers).status_code == 200
    for path in ("/role/member", "/ops", "/admin", "/academy/me"):
        assert probe.get(path, headers=headers).status_code == 403, path


def test_role_primitives_reject_empty_role_sets():
    with pytest.raises(ValueError):
        require_any_role()
    with pytest.raises(TypeError):
        require_role()


def test_forbidden_does_not_describe_the_missing_role(probe):
    response = probe.get("/admin", headers=auth(make_user("member@example.com", IdentityRole.MEMBER)))
    assert response.status_code == 403
    assert response.json() == {"detail": "You do not have access to this resource."}


# --- Academy domain access -------------------------------------------------------

def test_linked_participant_reaches_only_their_own_academy_record(probe):
    user = make_user("asha@example.com")  # no platform role at all
    own = make_student("asha@example.com", user)
    other = make_student("ravi@example.com", make_user("ravi@example.com", IdentityRole.MEMBER))
    headers = auth(user)
    assert probe.get("/academy/me", headers=headers).json() == {"student_id": str(own)}
    assert probe.get(f"/academy/students/{own}", headers=headers).status_code == 200
    someone_elses = probe.get(f"/academy/students/{other}", headers=headers)
    nonexistent = probe.get(f"/academy/students/{uuid.uuid4()}", headers=headers)
    # Another participant's record is indistinguishable from one that does not exist.
    assert someone_elses.status_code == nonexistent.status_code == 404
    assert someone_elses.json() == nonexistent.json()


@pytest.mark.parametrize("roles", [(), (IdentityRole.MEMBER,), tuple(IdentityRole)])
def test_identity_without_a_student_link_is_not_an_academy_participant(probe, roles):
    """Neither authentication nor any platform role (ADMIN included) substitutes for the participant link."""
    user = make_user("unlinked@example.com", *roles)
    make_student("unlinked@example.com")  # same email, but not linked: email equality is not authorisation
    student_of_someone_else = make_student("other@example.com", make_user("other@example.com"))
    headers = auth(user)
    assert probe.get("/academy/me", headers=headers).status_code == 403
    assert probe.get(f"/academy/students/{student_of_someone_else}", headers=headers).status_code == 403


def test_academy_link_grants_no_role_and_no_other_product_or_admin_access(probe):
    user = make_user("linked@example.com", IdentityRole.MEMBER)
    student = make_student("linked@example.com", user)
    headers = auth(user)
    client = TestClient(app)
    assert probe.get("/academy/me", headers=headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).json()["roles"] == ["member"]
    for path in (
        f"/api/v1/students/{student}",  # Academy admin view of their own record
        f"/api/v1/students/{student}/lab-eligibility",
        f"/api/v1/enrollments/{uuid.uuid4()}/lab-membership",
    ):
        assert client.get(path, headers=headers).status_code == 403, path
    for path in ("/role/staff", "/role/mentor", "/admin"):
        assert probe.get(path, headers=headers).status_code == 403, path


def test_participant_access_follows_the_link_not_the_email(probe):
    user = make_user("first@example.com")
    student = make_student("renamed@example.com", user)
    assert probe.get("/academy/me", headers=auth(user)).json() == {"student_id": str(student)}


# --- Layer separation ---------------------------------------------------------------

def _imported_modules(relative_path: str) -> set[str]:
    tree = ast.parse((BACKEND / relative_path).read_text())
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
        elif isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
    return modules


def test_identity_and_platform_authorisation_do_not_import_domain_modules():
    domain_prefixes = ("app.core.academy_access", "app.services.academy", "app.services.lab", "app.core.lab_policy",
                       "app.models.academy", "app.models.lab", "app.models.enrollment")
    for module in ("app/core/deps.py", "app/core/security.py", "app/services/identity.py", "app/models/identity.py",
                   "app/api/routes/auth.py"):
        leaked = {name for name in _imported_modules(module) if name.startswith(domain_prefixes)}
        assert not leaked, f"{module} imports {leaked}"


def test_academy_access_depends_on_identity_but_not_on_roles_or_other_products():
    imports = _imported_modules("app/core/academy_access.py")
    assert "app.core.deps" in imports
    source = (BACKEND / "app/core/academy_access.py").read_text()
    assert "IdentityRole" not in source and "require_role" not in source and "get_current_admin" not in source
    assert not any("lab" in name for name in imports)


def test_no_generic_product_membership_abstraction_exists():
    for path in (BACKEND / "app").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "ProductMembership" not in source and "require_product_membership" not in source, path
