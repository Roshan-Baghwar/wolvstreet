"""Authorisation layering: authentication -> platform role -> domain access.

Platform roles are exercised through app/core/deps.py on a probe app. Domain
access (Academy, Lab, ...) belongs to each V2 domain's own access module; none
exists yet, so this file guards the layers below it and the boundaries that
future domains must respect.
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

from app.core.config import get_settings
from app.core.deps import get_current_admin, get_session, require_any_role, require_role
from app.core.security import create_access_token
from app.main import app
from app.models import AccountStatus, IdentityRole
from app.services.identity import create_user


BACKEND = Path(__file__).resolve().parents[1]
engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_get_session():
    with Session(engine) as session:
        yield session


def build_probe() -> FastAPI:
    probe = FastAPI()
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


def auth(user_id: uuid.UUID) -> dict:
    return {"Authorization": f"Bearer {create_access_token(str(user_id))}"}


# --- Authentication (401) -------------------------------------------------------

PROBE_PATHS = ["/role/staff", "/role/mentor", "/ops", "/admin"]


def expired_token(user_id: uuid.UUID) -> str:
    settings = get_settings()
    payload = {"sub": str(user_id), "exp": datetime.now(timezone.utc) - timedelta(minutes=1)}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


@pytest.mark.parametrize("path", PROBE_PATHS)
def test_missing_invalid_expired_or_disabled_credentials_are_401_on_every_layer(probe, path):
    active = make_user("active@example.com", *IdentityRole)
    disabled = make_user("disabled@example.com", *IdentityRole, status=AccountStatus.DEACTIVATED)
    for headers in (
        {},
        {"Authorization": "Bearer not-a-jwt"},
        {"Authorization": f"Bearer {expired_token(active)}"},
        {"Authorization": f"Bearer {create_access_token(str(uuid.uuid4()))}"},  # unknown identity
        auth(disabled),  # holds every role, still 401
    ):
        response = probe.get(path, headers=headers)
        assert response.status_code == 401, (path, headers, response.status_code)
        assert response.headers["WWW-Authenticate"] == "Bearer"


# --- Platform roles (403) -------------------------------------------------------

@pytest.mark.parametrize("held", list(IdentityRole))
def test_each_role_grants_only_itself(probe, held):
    """Roles are not hierarchical: ADMIN does not imply STAFF/MENTOR and no role implies ADMIN."""
    headers = auth(make_user(f"{held.value}@example.com", held))
    for required in IdentityRole:
        expected = 200 if required == held else 403
        assert probe.get(f"/role/{required.value}", headers=headers).status_code == expected, (held, required)
    assert probe.get("/ops", headers=headers).status_code == (200 if held in {IdentityRole.STAFF, IdentityRole.ADMIN} else 403)
    assert probe.get("/admin", headers=headers).status_code == (200 if held == IdentityRole.ADMIN else 403)


def test_identity_without_roles_is_authenticated_but_authorised_for_nothing(probe):
    headers = auth(make_user("plain@example.com"))
    assert TestClient(app).get("/api/v1/auth/me", headers=headers).status_code == 200
    for path in PROBE_PATHS:
        assert probe.get(path, headers=headers).status_code == 403, path


def test_platform_roles_are_exactly_the_global_operator_roles():
    """Product relationships are domain records, never platform roles, and an
    ordinary participant holds no role: the generic MEMBER role is retired."""
    assert {role.name for role in IdentityRole} == {"STAFF", "MENTOR", "ADMIN"}
    assert "MEMBER" not in IdentityRole.__members__ and "member" not in {role.value for role in IdentityRole}


def test_role_primitives_reject_empty_role_sets():
    with pytest.raises(ValueError):
        require_any_role()
    with pytest.raises(TypeError):
        require_role()


def test_forbidden_does_not_describe_the_missing_role(probe):
    response = probe.get("/admin", headers=auth(make_user("member@example.com", IdentityRole.STAFF)))
    assert response.status_code == 403
    assert response.json() == {"detail": "You do not have access to this resource."}


# --- Layer separation ---------------------------------------------------------------

IDENTITY_LAYER = ("app/core/deps.py", "app/core/security.py", "app/services/identity.py", "app/models/identity.py",
                  "app/api/routes/auth.py", "app/core/passwords.py", "app/services/credentials/__init__.py",
                  "app/services/credentials/policy.py", "app/services/credentials/breach.py",
                  "app/services/auth_sessions.py", "app/core/session_cookie.py")

# The only application modules the identity/platform-authorisation layer may
# depend on. Product domains are layered on top of it, never underneath.
IDENTITY_LAYER_DEPENDENCIES = {
    "app.core.config", "app.core.deps", "app.core.passwords", "app.core.security", "app.core.time",
    "app.models", "app.models.enums", "app.models.identity",
    "app.schemas.auth", "app.services.identity", "app.services.auth_sessions", "app.core.session_cookie",
    "app.services.credentials", "app.services.credentials.breach", "app.services.credentials.policy",
}


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
        elif isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
    return modules


def test_identity_and_platform_authorisation_depend_only_on_the_identity_layer():
    for module in IDENTITY_LAYER:
        app_imports = {name for name in _imported_modules(BACKEND / module) if name == "app" or name.startswith("app.")}
        leaked = app_imports - IDENTITY_LAYER_DEPENDENCIES
        assert not leaked, f"{module} imports {leaked}"


def test_identity_layer_does_not_reference_product_participation():
    for module in IDENTITY_LAYER:
        source = (BACKEND / module).read_text(encoding="utf-8")
        for product_term in ("Student", "Enrollment", "Participant", "LabMember", "Membership", "academy_", "lab_"):
            assert product_term not in source, f"{module} references {product_term}"


def test_lab_modules_never_import_academy_modules():
    """Lab is independent of Academy (Lab spec §4, §24). Applies to every Lab
    module a V2 task adds."""
    for path in (BACKEND / "app").rglob("*.py"):
        if "lab" not in path.relative_to(BACKEND).as_posix().lower():
            continue
        leaked = {name for name in _imported_modules(path) if "academy" in name.lower()}
        assert not leaked, f"{path.relative_to(BACKEND)} imports {leaked}"


def test_no_generic_product_membership_abstraction_exists():
    for path in (BACKEND / "app").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "ProductMembership" not in source and "require_product_membership" not in source, path
