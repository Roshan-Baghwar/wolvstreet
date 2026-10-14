"""Authorisation layering: authentication -> platform role -> domain access.

Platform roles are exercised through app/core/deps.py on a probe app. Domain
access (Academy, Lab, ...) belongs to each V2 domain's own access module; none
exists yet, so this file guards the layers below it and the boundaries that
future domains must respect.
"""
import ast
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import Depends, FastAPI
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.deps import get_current_admin, get_session, require_any_role, require_role
from app.core.time import utc_now_naive
from app.main import app
from app.models import AccountStatus, IdentityRole, UserAccount
from app.services.auth_sessions import SESSION_ABSOLUTE_LIFETIME, generate_session_token
from app.services.identity import create_user
from tests.auth_helpers import app_client, cookie, session_for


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
    return app_client(build_probe())


def make_user(email, *roles, status=AccountStatus.ACTIVE) -> uuid.UUID:
    with Session(engine) as session:
        user = create_user(session, email=email, password="authz-password", full_name="Person", roles=roles)
        user.status = status
        session.commit()
        return user.id


def auth(user_id: uuid.UUID) -> dict:
    return session_for(engine, user_id)


# --- Authentication (401) -------------------------------------------------------

PROBE_PATHS = ["/role/staff", "/role/mentor", "/ops", "/admin"]


def disabled_session() -> dict:
    """A session created while ACTIVE whose identity was then deactivated
    without revoking it: identity state is checked on every request."""
    user_id = make_user("disabled@example.com", *IdentityRole)
    headers = auth(user_id)
    with Session(engine) as session:
        session.get(UserAccount, user_id).status = AccountStatus.DEACTIVATED
        session.commit()
    return headers


@pytest.mark.parametrize("path", PROBE_PATHS)
def test_missing_invalid_expired_or_disabled_credentials_are_401_on_every_layer(probe, path):
    active = make_user("active@example.com", *IdentityRole)
    expired = session_for(engine, active, now=utc_now_naive() - SESSION_ABSOLUTE_LIFETIME - timedelta(minutes=1))
    for headers in (
        {},
        cookie("not-a-session-token"),
        {"Authorization": f"Bearer {generate_session_token()}"},  # bearer credentials are not accepted
        expired,
        cookie(generate_session_token()),  # unknown session
        disabled_session(),  # holds every role, still 401
    ):
        response = probe.get(path, headers=headers)
        assert response.status_code == 401, (path, headers, response.status_code)
        assert "WWW-Authenticate" not in response.headers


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
    assert app_client().get("/api/v1/auth/me", headers=headers).status_code == 200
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
    assert response.json() == {"detail": {"code": "forbidden", "message": "You do not have access to this resource."}}


# --- The ADMIN identity lifecycle routes (G-3A, Issue #140) ---------------------------

def _admin_identity_routes() -> list[tuple[str, str]]:
    """Every operation the real application documents under /admin/identities."""
    target = str(uuid.uuid4())
    return sorted((method.upper(), path.replace("{identity_id}", target))
                  for path, operations in app.openapi()["paths"].items()
                  if path.startswith("/api/v1/admin/identities") for method in operations)


def test_admin_identity_routes_are_admin_only_on_every_layer():
    routes = _admin_identity_routes()
    # lookup, read, suspend, restore: no deactivation (D1), no listing or search (D4), no state-changing GET
    assert sorted((method, path.rsplit("/", 1)[-1]) for method, path in routes
                  if path.endswith(("lookup", "suspend", "restore"))) == [
        ("POST", "lookup"), ("POST", "restore"), ("POST", "suspend")]
    assert len(routes) == 4 and [method for method, _ in routes].count("GET") == 1
    disabled = disabled_session()
    for method, path in routes:
        call = getattr(app_client(), method.lower())
        assert call(path).status_code == 401, path
        assert call(path, headers=disabled).status_code == 401, path
        for held in ((), (IdentityRole.STAFF,), (IdentityRole.MENTOR,), (IdentityRole.STAFF, IdentityRole.MENTOR)):
            headers = auth(make_user(f"{uuid.uuid4().hex}@example.com", *held))
            assert call(path, headers=headers).status_code == 403, (path, held)


# --- Layer separation ---------------------------------------------------------------

IDENTITY_LAYER = ("app/core/deps.py", "app/services/identity.py", "app/models/identity.py",
                  "app/api/routes/auth.py", "app/core/passwords.py", "app/services/credentials/__init__.py",
                  "app/services/credentials/policy.py", "app/services/credentials/breach.py",
                  "app/services/auth_sessions.py", "app/core/session_cookie.py", "app/core/request_security.py",
                  "app/core/client_ip.py", "app/services/login_throttle.py", "app/core/api_errors.py",
                  "app/services/security_email.py",  # D-47: security email is part of the identity layer
                  "app/api/routes/identity_admin.py", "app/schemas/identity_admin.py")  # G-3A, Issue #140

# The only application modules the identity/platform-authorisation layer may
# depend on. Product domains are layered on top of it, never underneath.
IDENTITY_LAYER_DEPENDENCIES = {
    "app.core.api_errors", "app.core.config", "app.core.deps", "app.core.passwords", "app.core.time",
    "app.core.request_security", "app.core.client_ip", "app.services.login_throttle",
    "app.models", "app.models.enums", "app.models.identity",
    "app.schemas.auth", "app.services.identity", "app.services.auth_sessions", "app.core.session_cookie",
    "app.services.credentials", "app.services.credentials.breach", "app.services.credentials.policy",
    "app.services.security_email", "app.schemas.identity_admin",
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
