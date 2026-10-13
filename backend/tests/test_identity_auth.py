"""Unified identity, authentication and role-authorisation behaviour."""
import re
import uuid
from datetime import datetime

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.routing import APIRoute, iter_route_contexts
from sqlalchemy import UniqueConstraint
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.config import get_settings
from app.core.deps import (
    current_session,
    get_current_admin,
    get_current_user,
    get_session,
    require_any_role,
    require_authenticated_user,
    require_role,
)
from app.core.session_cookie import SESSION_COOKIE_NAME
from app.main import app
from app.models import (
    AccountStatus,
    AuthSession,
    IdentityRole,
    LegalConsent,
    LegalDocumentType,
    SessionRevocationReason,
    UserAccount,
    UserRole,
)
from app.services.auth_sessions import (
    generate_session_token,
    is_well_formed_session_token,
    revoke_session_by_token,
    session_token_digest,
)
from app.services.identity import LoginRefused, create_user, grant_role, revoke_role, verify_login
from tests.auth_helpers import INVALID_CREDENTIALS, app_client, cookie, session_for, sign_in
from tests.identity_helpers import user_account


PASSWORD = "correct-horse-battery"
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
    return app_client()


# The foundation mounts no administrative API yet (V2 domains add them), so
# ADMIN behaviour is exercised on a probe guarded exactly as product admin
# routes are: by app.core.deps.get_current_admin.
ADMIN_PROBE = "/admin-probe"


@pytest.fixture
def admin_probe():
    probe = FastAPI()
    probe.add_api_route(ADMIN_PROBE, lambda admin=Depends(get_current_admin): {"ok": True})
    probe.dependency_overrides[get_session] = override_get_session
    return app_client(probe)


def make_user(email="member@example.com", *roles, status=AccountStatus.ACTIVE) -> uuid.UUID:
    with Session(engine) as session:
        user = create_user(session, email=email, password=PASSWORD, full_name="Test Person", roles=roles)
        user.status = status
        session.commit()
        return user.id


def login(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def bearer(client, email) -> dict:
    """Session cookie headers from a real login (the name predates sessions)."""
    return sign_in(client, email, PASSWORD)


# --- Identity -----------------------------------------------------------------


def test_identity_is_created_without_roles_or_product_membership():
    user_id = make_user("New.Person@Example.com ")
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        assert user.email == "new.person@example.com"
        assert user.status == AccountStatus.ACTIVE
        assert user.roles == set()
        assert user.created_at is not None and user.updated_at is not None
        assert user.hashed_password != PASSWORD and user.hashed_password.startswith("$argon2id$")
    columns = set(UserAccount.__table__.columns.keys())
    assert columns == {"id", "email", "hashed_password", "full_name", "status", "email_verified_at", "created_at", "updated_at"}


def test_email_is_a_unique_case_insensitive_login_identifier():
    make_user("person@example.com")
    with Session(engine) as session:
        create_user(session, email="PERSON@example.com", password=PASSWORD, full_name="Duplicate")
        with pytest.raises(IntegrityError):
            session.commit()
    with Session(engine) as session:
        session.add(UserAccount(email="Mixed@Example.com", hashed_password="x", full_name="Bypass"))
        with pytest.raises(IntegrityError):  # ck_useraccount_email_lowercase
            session.commit()


def test_a_user_may_hold_several_roles_and_roles_are_unique_per_user():
    user_id = make_user("mentor@example.com", IdentityRole.STAFF, IdentityRole.MENTOR, IdentityRole.STAFF)
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        assert user.roles == {IdentityRole.STAFF, IdentityRole.MENTOR}
        grant_role(session, user, IdentityRole.ADMIN)
        grant_role(session, user, IdentityRole.ADMIN)
        revoke_role(session, user, IdentityRole.STAFF)
        session.commit()
    with Session(engine) as session:
        assert session.get(UserAccount, user_id).roles == {IdentityRole.MENTOR, IdentityRole.ADMIN}
        assert len(session.exec(select(UserRole).where(UserRole.user_id == user_id)).all()) == 2
        session.add(UserRole(user_id=user_id, role=IdentityRole.ADMIN))
        with pytest.raises(IntegrityError):
            session.commit()


# --- Authentication -----------------------------------------------------------


def test_verify_login_accepts_only_active_matching_credentials():
    active = make_user("active@example.com")
    make_user("disabled@example.com", status=AccountStatus.DEACTIVATED)
    with Session(engine) as session:
        assert verify_login(session, " ACTIVE@example.com", PASSWORD).user_id == active
        for email, password in (("active@example.com", "wrong-password"), ("missing@example.com", PASSWORD),
                                ("disabled@example.com", PASSWORD)):
            with pytest.raises(LoginRefused):
                verify_login(session, email, password)


def test_an_identity_without_roles_can_log_in_and_resolve_itself(client):
    user_id = make_user("member@example.com")
    response = login(client, "Member@Example.com")
    assert response.status_code == 204 and SESSION_COOKIE_NAME in response.cookies
    client.cookies.clear()
    me = client.get("/api/v1/auth/me", headers=bearer(client, "member@example.com"))
    assert me.status_code == 200
    assert me.json() == {
        "id": str(user_id), "email": "member@example.com", "full_name": "Test Person",
        "status": "active", "roles": [],
    }
    assert "hashed_password" not in me.text


@pytest.mark.parametrize("case", ["wrong_password", "unknown", "disabled"])
def test_login_failures_are_indistinguishable(client, case):
    make_user("member@example.com")
    make_user("disabled@example.com", IdentityRole.ADMIN, status=AccountStatus.DEACTIVATED)
    email, password = {
        "wrong_password": ("member@example.com", "not-the-password"),
        "unknown": ("nobody@example.com", PASSWORD),
        "disabled": ("disabled@example.com", PASSWORD),
    }[case]
    response = login(client, email, password)
    assert response.status_code == 401
    assert response.json() == INVALID_CREDENTIALS


def test_the_session_cookie_is_opaque_and_carries_no_identity(client):
    user_id = make_user("admin@example.com", IdentityRole.ADMIN)
    token = bearer(client, "admin@example.com")["Cookie"].split("=", 1)[1]
    assert is_well_formed_session_token(token)
    assert str(user_id) not in token and user_id.hex not in token and "admin" not in token
    with Session(engine) as session:
        [row] = session.exec(select(AuthSession)).all()
    assert row.user_id == user_id and row.token_hash == session_token_digest(token)  # linked only server-side


@pytest.mark.parametrize("token_kind", ["missing", "malformed", "unknown", "revoked", "jwt_shaped", "bearer_header"])
def test_invalid_sessions_are_rejected_with_401(client, token_kind):
    user_id = make_user("member@example.com")
    if token_kind == "revoked":
        headers = session_for(engine, user_id)
        with Session(engine) as session:
            revoke_session_by_token(session, headers["Cookie"].split("=", 1)[1], SessionRevocationReason.LOGOUT)
            session.commit()
    else:
        headers = {
            "missing": {},
            "malformed": cookie("not-a-session-token"),
            "unknown": cookie(generate_session_token()),
            "jwt_shaped": cookie("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0.c2lnbmF0dXJl"),
            "bearer_header": {"Authorization": f"Bearer {session_for(engine, user_id)['Cookie'].split('=', 1)[1]}"},
        }[token_kind]
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
    assert "www-authenticate" not in response.headers


def test_disabling_an_account_revokes_its_existing_tokens(client, admin_probe):
    user_id = make_user("admin@example.com", IdentityRole.ADMIN)
    headers = bearer(client, "admin@example.com")
    assert admin_probe.get(ADMIN_PROBE, headers=headers).status_code == 200
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        user.status = AccountStatus.DEACTIVATED
        session.commit()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert admin_probe.get(ADMIN_PROBE, headers=headers).status_code == 401


# --- Authorisation ------------------------------------------------------------


def test_authentication_and_admin_authorisation_are_distinct(client, admin_probe):
    make_user("member@example.com")
    make_user("admin@example.com", IdentityRole.ADMIN)
    assert admin_probe.get(ADMIN_PROBE).status_code == 401
    member = bearer(client, "member@example.com")
    assert client.get("/api/v1/auth/me", headers=member).status_code == 200
    denied = admin_probe.get(ADMIN_PROBE, headers=member)
    assert denied.status_code == 403
    assert denied.json() == {"detail": {"code": "forbidden", "message": "You do not have access to this resource."}}
    assert admin_probe.get(ADMIN_PROBE, headers=bearer(client, "admin@example.com")).status_code == 200


@pytest.mark.parametrize("roles", [(), (IdentityRole.STAFF,), (IdentityRole.MENTOR,), (IdentityRole.STAFF, IdentityRole.MENTOR)])
def test_non_admin_roles_cannot_use_admin_routes(client, admin_probe, roles):
    make_user("person@example.com", *roles)
    headers = bearer(client, "person@example.com")
    assert admin_probe.get(ADMIN_PROBE, headers=headers).status_code == 403


def test_revoking_admin_role_takes_effect_on_the_next_request(client, admin_probe):
    """Removing ADMIN revokes the identity's sessions (D-36): the next request
    is unauthenticated, and a fresh sign-in has the remaining roles only."""
    user_id = make_user("admin@example.com", IdentityRole.ADMIN, IdentityRole.STAFF)
    headers = bearer(client, "admin@example.com")
    assert admin_probe.get(ADMIN_PROBE, headers=headers).status_code == 200
    with Session(engine) as session:
        revoke_role(session, session.get(UserAccount, user_id), IdentityRole.ADMIN)
        session.commit()
    assert admin_probe.get(ADMIN_PROBE, headers=headers).status_code == 401
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    fresh = bearer(client, "admin@example.com")
    assert admin_probe.get(ADMIN_PROBE, headers=fresh).status_code == 403
    assert client.get("/api/v1/auth/me", headers=fresh).json()["roles"] == ["staff"]


def _mounted_api_routes():
    """Every API route of the application as mounted: its effective path,
    methods and dependant, including prefixes and dependencies added by
    include_router(...). app.routes alone holds the included routers
    unexpanded, and the routers' own routes lack those include-time parts."""
    return [route for route in iter_route_contexts(app.routes)
            if isinstance(route.original_route, APIRoute) and route.path != "/"]  # "/": service banner


def _depends_on(dependant, call) -> bool:
    return any(dep.call is call or _depends_on(dep, call) for dep in dependant.dependencies)


def _admin_routes():
    """(path, route) for every mounted API route that depends on get_current_admin."""
    return [(route.path, route) for route in _mounted_api_routes() if _depends_on(route.dependant, get_current_admin)]


def test_every_admin_route_rejects_an_authenticated_member(client):
    """Guards against any route regressing to 'authenticated == admin'.

    The foundation mounts no admin route yet; every admin route a V2 domain
    adds is covered here automatically."""
    make_user("member@example.com", IdentityRole.STAFF, IdentityRole.MENTOR)
    headers = bearer(client, "member@example.com")
    for route_path, route in _admin_routes():
        path = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), route_path)
        for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
            response = client.request(method, path, headers=headers)
            assert response.status_code == 403, (method, route.path, response.status_code)


def test_admin_route_audit_sees_mounted_routes():
    """Guards the audit itself: an empty route list would pass vacuously."""
    assert any(path.startswith(get_settings().API_V1_PREFIX + "/academy/admin/") for path, _ in _admin_routes())


def test_role_primitives_compose_for_future_product_apis():
    probe = FastAPI()
    router = APIRouter()

    @router.get("/any")
    def any_user(user: UserAccount = Depends(require_authenticated_user)):
        return {"email": user.email}

    @router.get("/staff")
    def staff_only(user: UserAccount = Depends(require_role(IdentityRole.STAFF))):
        return {"ok": True}

    @router.get("/mentoring")
    def mentor_or_admin(user: UserAccount = Depends(require_any_role(IdentityRole.MENTOR, IdentityRole.ADMIN))):
        return {"ok": True}

    probe.include_router(router)
    probe.dependency_overrides[get_session] = override_get_session
    probe_client = app_client(probe)
    make_user("member@example.com")
    make_user("staff@example.com", IdentityRole.STAFF)
    make_user("mentor@example.com", IdentityRole.MENTOR)
    make_user("admin@example.com", IdentityRole.ADMIN)
    tokens = {name: bearer(app_client(), f"{name}@example.com") for name in ("member", "staff", "mentor", "admin")}

    expected = {
        "/any": {"member": 200, "staff": 200, "mentor": 200, "admin": 200},
        "/staff": {"member": 403, "staff": 200, "mentor": 403, "admin": 403},
        "/mentoring": {"member": 403, "staff": 403, "mentor": 200, "admin": 200},
    }
    for path, outcomes in expected.items():
        assert probe_client.get(path).status_code == 401
        for name, status_code in outcomes.items():
            assert probe_client.get(path, headers=tokens[name]).status_code == status_code, (path, name)
    assert require_authenticated_user is get_current_user
    with pytest.raises(ValueError):
        require_any_role()


def test_current_user_resolves_identities_with_reserved_email_domains(client):
    """Stored identities (e.g. verifier accounts at example.invalid) must not 500 on /auth/me."""
    with Session(engine) as session:  # verifier scripts write such rows directly, bypassing create_user
        user = user_account(IdentityRole.ADMIN, email="verifier@example.invalid", hashed_password="x", full_name="Verifier")
        session.add(user)
        session.commit()
        user_id = user.id
    headers = session_for(engine, user_id)
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "verifier@example.invalid"



# --- Hardening: status, roles, email, route inventory -------------------------


@pytest.mark.parametrize("status", list(AccountStatus))
def test_only_the_active_status_counts_as_active(status):
    assert UserAccount(email="x@example.com", hashed_password="x", full_name="X", status=status).is_active is (status == AccountStatus.ACTIVE)


def test_identity_states_are_exactly_the_layer1_lifecycle():
    """Identity state answers only 'can this identity authenticate?': no
    environment-specific states (ACADEMY_ACTIVE, ...) and no participation."""
    assert [state.name for state in AccountStatus] == ["PENDING_VERIFICATION", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
    now = datetime(2026, 10, 2)
    for state in AccountStatus:
        user = UserAccount(email="x@example.com", hashed_password="x", full_name="X", status=state, email_verified_at=now)
        assert user.can_authenticate is (state == AccountStatus.ACTIVE)


def test_legal_consent_is_an_append_only_record_without_a_current_flag():
    assert set(LegalConsent.__table__.columns.keys()) == {"id", "user_id", "document_type", "document_version", "accepted_at"}
    assert [document.name for document in LegalDocumentType] == ["TERMS_OF_SERVICE", "PRIVACY_POLICY"]
    table = LegalConsent.__table__  # several acceptances per identity and document may coexist
    assert table.indexes and not any(index.unique for index in table.indexes)
    assert not [c for c in table.constraints if isinstance(c, UniqueConstraint)]


def test_status_is_required_at_the_database_level():
    column = UserAccount.__table__.c.status
    assert column.nullable is False and column.server_default is None  # no DB-side path to an implicit status
    # Fail closed: an identity that nobody has activated cannot authenticate.
    assert UserAccount(email="x@example.com", hashed_password="x", full_name="X").status == AccountStatus.PENDING_VERIFICATION


def test_disabled_users_are_rejected_by_every_identity_dependency(client):
    user_id = make_user("staff@example.com", IdentityRole.ADMIN, IdentityRole.STAFF)
    headers = session_for(engine, user_id)  # issued while ACTIVE; the status change below does not revoke it
    with Session(engine) as session:
        session.get(UserAccount, user_id).status = AccountStatus.DEACTIVATED
        session.commit()

    probe = FastAPI()
    for path, dependency in (("/user", get_current_user), ("/role", require_role(IdentityRole.STAFF)), ("/admin", get_current_admin)):
        probe.add_api_route(path, lambda user=Depends(dependency): {"ok": True})
    probe.dependency_overrides[get_session] = override_get_session
    probe_client = app_client(probe)
    for path in ("/user", "/role", "/admin"):
        assert probe_client.get(path, headers=headers).status_code == 401, path
    assert login(client, "staff@example.com").status_code == 401


def test_an_identity_may_exist_without_any_role_and_is_not_an_administrator(client, admin_probe):
    make_user("person@example.com")
    headers = bearer(client, "person@example.com")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["roles"] == []
    assert admin_probe.get(ADMIN_PROBE, headers=headers).status_code == 403


def test_roles_are_granted_only_explicitly():
    with Session(engine) as session:
        plain = create_user(session, email="plain@example.com", password=PASSWORD, full_name="Plain")
        staff = create_user(session, email="staff@example.com", password=PASSWORD, full_name="Staff", roles=[IdentityRole.STAFF])
        session.commit()
        assert plain.roles == set()
        assert staff.roles == {IdentityRole.STAFF}
        assert session.exec(select(UserRole).where(UserRole.role == IdentityRole.ADMIN)).all() == []


@pytest.mark.parametrize("email", ["not-an-email", "someone@example.invalid", "someone@localhost", ""])
def test_provisioning_rejects_invalid_or_reserved_email_addresses(email):
    with Session(engine) as session:
        with pytest.raises(ValueError):
            create_user(session, email=email, password=PASSWORD, full_name="Invalid")


# Every API route must be ADMIN-guarded unless it is listed here. A new public
# or identity-only route is a deliberate decision recorded by adding it.
NON_ADMIN_ROUTES = {
    ("GET", "/auth/me"): "identity",
    ("POST", "/auth/change-password"): "identity",
    ("POST", "/auth/login"): "public",
    # Revokes whatever session the cookie names, valid or not; idempotent.
    ("POST", "/auth/logout"): "public",
    # Public account acquisition (Academy OQ-1): creates a PENDING_VERIFICATION identity only.
    # The published consent versions a registration must accept (D-20); identity-free.
    ("GET", "/auth/registration-terms"): "public",
    ("POST", "/auth/register"): "public",
    ("POST", "/auth/verify-email"): "public",
    # Asks for another verification email for a pending identity; generic answer, no session.
    ("POST", "/auth/resend-verification"): "public",
    # Password reset (D-10): a generic request answer; completion revokes every session and creates none.
    ("POST", "/auth/password-reset/request"): "public",
    ("POST", "/auth/password-reset/complete"): "public",
    ("GET", "/health"): "public",
    ("GET", "/ready"): "public",
    # Academy public surface (Academy spec §17, BR-8): public schemas only.
    ("GET", "/academy/events"): "public",
    ("GET", "/academy/events/{slug}"): "public",
    ("GET", "/academy/events/{slug}/sessions/{session_id}"): "public",
    ("GET", "/academy/events/{slug}/resources"): "public",
    # The published participation-policy version (OQ-4, §9.9.4); identity-free.
    ("GET", "/academy/participation-policy"): "public",
    # Academy participant surface (§16, §19): the caller's own records only.
    ("POST", "/academy/me/registrations"): "identity",
    ("GET", "/academy/me/registrations"): "identity",
    ("GET", "/academy/me/registrations/{registration_id}"): "identity",
    ("POST", "/academy/me/registrations/{registration_id}/cancel"): "identity",
    ("GET", "/academy/me/attendance"): "identity",
    ("GET", "/academy/me/events/{event_id}/resources"): "identity",
    ("GET", "/academy/me/sessions/{session_id}/join"): "identity",
}


def test_route_inventory_every_non_public_route_keeps_its_admin_guard():
    prefix = get_settings().API_V1_PREFIX
    other_routes = {}
    for route in _mounted_api_routes():
        if _depends_on(route.dependant, get_current_admin):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            key = (method, route.path.removeprefix(prefix))
            other_routes[key] = "identity" if _depends_on(route.dependant, current_session) else "public"
    assert other_routes == NON_ADMIN_ROUTES


def test_every_mounted_api_route_is_versioned():
    """The inventory above keys routes by their path under the API prefix;
    nothing may be mounted on the application outside it."""
    prefix = get_settings().API_V1_PREFIX
    for route in _mounted_api_routes():
        assert route.path.startswith(prefix + "/"), route.path


def test_placeholder_password_hashes_fail_like_any_bad_credential(client):
    """Verifier rows store hashed_password='x'; that must be a 401, not a 500 that reveals the account."""
    with Session(engine) as session:
        session.add(user_account(IdentityRole.ADMIN, email="verifier@example.com", hashed_password="x", full_name="Verifier"))
        session.commit()
    response = client.post("/api/v1/auth/login", json={"email": "verifier@example.com", "password": "x"})
    assert response.status_code == 401
    assert response.json() == INVALID_CREDENTIALS
