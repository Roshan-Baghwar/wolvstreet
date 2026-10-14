"""Layer 1 browser authentication over HTTP (Phase 03B; D-35 to D-46):
login, logout, ``/auth/me``, the session cookie, renewal, status semantics
and authorization from the resolved session's role snapshot.

The Origin / Fetch Metadata matrix is in test_request_security.py, login
throttling in test_login_throttle.py, and concurrency against real PostgreSQL
in test_postgres_auth_cutover.py.
"""
import ast
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, inspect
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core import deps
from app.core.deps import current_session, get_current_admin, get_current_user, get_session, require_role
from app.core.session_cookie import SESSION_COOKIE_NAME
from app.core.time import utc_now_naive
from app.main import app
from app.models import AccountStatus, AuthSession, IdentityRole, SessionRevocationReason, UserAccount
from app.services import identity as identity_service
from app.services.auth_sessions import (
    ADMIN_SESSION_IDLE_TIMEOUT,
    SESSION_ABSOLUTE_LIFETIME,
    SESSION_IDLE_TIMEOUT,
    SESSION_RENEWAL_INTERVAL,
    ResolvedSession,
    generate_session_token,
    revoke_session_by_token,
    session_token_digest,
)
from app.services.identity import create_user, deactivate_identity, grant_role, revoke_role, suspend_identity
from tests.auth_helpers import (
    APP_ORIGIN, AUTHENTICATION_REQUIRED, INVALID_CREDENTIALS, LOGIN, LOGOUT, ME, app_client, cookie, login, session_for,
    sign_in,
)


BACKEND = Path(__file__).resolve().parents[1]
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


@pytest.fixture
def clock(monkeypatch):
    """Controls the time ``current_session`` sees."""
    state = {"now": utc_now_naive()}
    monkeypatch.setattr(deps, "utc_now_naive", lambda: state["now"])
    return state


def make_user(email="person@example.com", *roles, status=AccountStatus.ACTIVE, verified=True) -> uuid.UUID:
    with Session(engine) as session:
        user = create_user(session, email=email, password=PASSWORD, full_name="Test Person", roles=roles,
                           email_verified=verified)
        if verified:
            user.status = status
        session.commit()
        return user.id


def sessions_of(user_id) -> list[AuthSession]:
    with Session(engine) as session:
        return session.exec(select(AuthSession).where(AuthSession.user_id == user_id)).all()


def stored_session(token) -> AuthSession:
    with Session(engine) as session:
        return session.exec(select(AuthSession).where(AuthSession.token_hash == session_token_digest(token))).one()


def token_of(headers: dict) -> str:
    return headers["Cookie"].split("=", 1)[1]


def set_cookie_headers(response) -> list[str]:
    return response.headers.get_list("set-cookie")


def attributes(header: str) -> dict:
    parts = [part.strip() for part in header.split(";")]
    name, _, value = parts[0].partition("=")
    attrs = {}
    for part in parts[1:]:
        key, _, val = part.partition("=")
        attrs[key.lower()] = val
    return {"name": name, "value": value, **attrs}


# --- Login: success and the cookie ------------------------------------------------

def test_login_sets_exactly_the_host_only_session_cookie(client):
    user_id = make_user()
    response = login(client, "Person@Example.com ", PASSWORD)
    assert response.status_code == 204 and response.content == b""
    [header] = set_cookie_headers(response)
    cookie_attributes = attributes(header)
    assert cookie_attributes["name"] == SESSION_COOKIE_NAME == "__Host-wolvstreet_session"
    assert {"secure", "httponly", "path", "samesite", "max-age"} == set(cookie_attributes) - {"name", "value"}
    assert cookie_attributes["path"] == "/" and cookie_attributes["samesite"].lower() == "strict"
    assert "domain" not in header.lower()
    assert SESSION_ABSOLUTE_LIFETIME.total_seconds() - 5 <= int(cookie_attributes["max-age"]) \
        <= SESSION_ABSOLUTE_LIFETIME.total_seconds()
    assert response.headers["cache-control"] == "no-store"

    token = cookie_attributes["value"]
    [row] = sessions_of(user_id)
    assert row.token_hash == session_token_digest(token) and token not in row.token_hash
    assert row.revoked_at is None and row.absolute_expires_at == row.created_at + SESSION_ABSOLUTE_LIFETIME


def test_the_cookie_jar_of_a_browser_on_the_app_origin_authenticates(client):
    make_user()
    assert login(client, "person@example.com", PASSWORD).status_code == 204
    me = client.get(ME)  # the cookie travels from the jar, as in a browser
    assert me.status_code == 200 and me.json()["email"] == "person@example.com"


def test_each_login_creates_its_own_session(client):
    user_id = make_user()
    first, second = sign_in(client, "person@example.com", PASSWORD), sign_in(client, "person@example.com", PASSWORD)
    assert first != second and len(sessions_of(user_id)) == 2
    assert client.get(ME, headers=first).status_code == client.get(ME, headers=second).status_code == 200


def test_only_login_and_password_change_issue_and_only_logout_and_reset_clear_the_cookie():
    """No other code path hands a session token to a browser or clears it. A
    completed password reset revokes every session and creates none (D-10)."""
    callers = {"set_session_cookie": set(), "clear_session_cookie": set()}
    for path in (BACKEND / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in (node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)):
            for call in (node for node in ast.walk(function) if isinstance(node, ast.Call)):
                name = getattr(call.func, "id", getattr(call.func, "attr", None))
                if name in callers:
                    callers[name].add((path.relative_to(BACKEND).as_posix(), function.name))
    assert callers == {"set_session_cookie": {("app/api/routes/auth.py", "login"),
                                              ("app/api/routes/auth.py", "change_password")},
                       "clear_session_cookie": {("app/api/routes/auth.py", "logout"),
                                                ("app/api/routes/auth.py", "complete_password_reset")}}


# --- Login: refusals ----------------------------------------------------------------

@pytest.mark.parametrize("case", ["wrong_password", "unknown", "suspended", "deactivated", "pending_wrong_password"])
def test_login_failures_are_one_generic_401_with_no_session_or_cookie(client, case):
    make_user("person@example.com")
    make_user("suspended@example.com", IdentityRole.ADMIN, status=AccountStatus.SUSPENDED)
    make_user("deactivated@example.com", status=AccountStatus.DEACTIVATED)
    make_user("pending@example.com", verified=False)
    email, password = {
        "wrong_password": ("person@example.com", "not-the-password"),
        "unknown": ("nobody@example.com", PASSWORD),
        "suspended": ("suspended@example.com", PASSWORD),
        "deactivated": ("deactivated@example.com", PASSWORD),
        "pending_wrong_password": ("pending@example.com", "not-the-password"),
    }[case]
    response = login(client, email, password)
    assert response.status_code == 401
    assert response.json() == INVALID_CREDENTIALS
    assert set_cookie_headers(response) == [] and response.headers["cache-control"] == "no-store"
    with Session(engine) as session:
        assert session.exec(select(AuthSession)).all() == []


def test_pending_identity_with_the_correct_password_gets_403_and_no_session(client):
    user_id = make_user("pending@example.com", verified=False)
    response = login(client, "pending@example.com", PASSWORD)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "email_verification_required"
    assert set_cookie_headers(response) == [] and response.headers["cache-control"] == "no-store"
    assert sessions_of(user_id) == []


@pytest.mark.parametrize("payload", [{}, {"email": "person@example.com"}, {"email": "not-an-email", "password": "x"},
                                     {"email": "person@example.com", "password": "p" * 1025}])
def test_malformed_login_is_422_without_a_session(client, payload):
    make_user()
    response = client.post(LOGIN, json=payload)
    assert response.status_code == 422 and set_cookie_headers(response) == []


def test_no_session_and_no_cookie_unless_the_session_commits(client, monkeypatch):
    """The cookie is set only after the session transaction commits: if that
    commit fails, the browser gets nothing and no session exists."""
    user_id = make_user()
    commits = []

    class FailingSecondCommit(Session):
        def commit(self):
            commits.append(len(commits) + 1)
            if len(commits) == 2:  # 1: throttle counters; 2: the session
                raise RuntimeError("commit failed")
            super().commit()

    def failing():
        with FailingSecondCommit(engine) as session:
            yield session

    app.dependency_overrides[get_session] = failing
    response = login(client, "person@example.com", PASSWORD)
    assert response.status_code == 500 and set_cookie_headers(response) == []
    assert commits == [1, 2] and sessions_of(user_id) == []


def test_an_identity_suspended_after_verification_gets_no_session(client, monkeypatch):
    """Between Argon2id and the session transaction the identity is
    suspended: the re-read on the serialization anchor refuses (D-39)."""
    user_id = make_user()
    real_verify = identity_service.verify_credential

    def verify_then_suspend(password, stored):
        check = real_verify(password, stored)
        with Session(engine) as other:
            suspend_identity(other, user_id)
            other.commit()
        return check

    monkeypatch.setattr(identity_service, "verify_credential", verify_then_suspend)
    response = login(client, "person@example.com", PASSWORD)
    assert response.status_code == 401 and response.json() == INVALID_CREDENTIALS
    assert set_cookie_headers(response) == [] and sessions_of(user_id) == []


# --- Logout -------------------------------------------------------------------------

def assert_cleared(response):
    assert response.status_code == 204 and response.headers["cache-control"] == "no-store"
    [header] = set_cookie_headers(response)
    cleared = attributes(header)
    assert cleared["name"] == SESSION_COOKIE_NAME and cleared["value"] in ('""', "")
    assert cleared["max-age"] == "0" and cleared["path"] == "/" and cleared["samesite"].lower() == "strict"
    assert {"secure", "httponly"} <= set(cleared) and "domain" not in header.lower()


def test_logout_revokes_the_session_and_clears_the_cookie(client):
    make_user()
    headers = sign_in(client, "person@example.com", PASSWORD)
    other = sign_in(client, "person@example.com", PASSWORD)
    assert_cleared(client.post(LOGOUT, headers=headers))
    row = stored_session(token_of(headers))
    assert row.revoked_reason == SessionRevocationReason.LOGOUT.value and row.revoked_at is not None
    assert client.get(ME, headers=headers).status_code == 401
    assert client.get(ME, headers=other).status_code == 200  # only the presented session ends


def test_logout_from_the_cookie_jar_signs_the_browser_out(client):
    make_user()
    login(client, "person@example.com", PASSWORD)
    assert client.get(ME).status_code == 200
    assert_cleared(client.post(LOGOUT))
    assert client.get(ME).status_code == 401


@pytest.mark.parametrize("age", [SESSION_ABSOLUTE_LIFETIME + timedelta(days=1), SESSION_IDLE_TIMEOUT + timedelta(days=1)])
def test_logout_of_an_expired_session_still_revokes_it(client, age):
    user_id = make_user()
    headers = session_for(engine, user_id, now=utc_now_naive() - age)
    assert client.get(ME, headers=headers).status_code == 401
    assert_cleared(client.post(LOGOUT, headers=headers))
    assert stored_session(token_of(headers)).revoked_reason == "LOGOUT"


def test_logout_of_a_revoked_session_keeps_its_original_revocation(client):
    user_id = make_user()
    headers = session_for(engine, user_id)
    with Session(engine) as session:
        suspend_identity(session, user_id)
        session.commit()
    first = stored_session(token_of(headers))
    assert_cleared(client.post(LOGOUT, headers=headers))
    assert stored_session(token_of(headers)).revoked_reason == first.revoked_reason == "SUSPENDED"


@pytest.mark.parametrize("headers", [{}, cookie("malformed"), cookie(generate_session_token())])
def test_logout_without_a_valid_session_still_succeeds(client, headers):
    assert_cleared(client.post(LOGOUT, headers=headers))


def test_logout_is_idempotent(client):
    make_user()
    headers = sign_in(client, "person@example.com", PASSWORD)
    for _ in range(3):
        assert_cleared(client.post(LOGOUT, headers=headers))
    assert stored_session(token_of(headers)).revoked_reason == "LOGOUT"


# --- /auth/me ---------------------------------------------------------------------

def test_me_returns_the_identity_and_its_authorization_snapshot(client):
    user_id = make_user("staff@example.com", IdentityRole.STAFF, IdentityRole.MENTOR)
    headers = sign_in(client, "staff@example.com", PASSWORD)
    me = client.get(ME, headers=headers)
    assert me.status_code == 200 and me.headers["cache-control"] == "no-store"
    assert me.json() == {"id": str(user_id), "email": "staff@example.com", "full_name": "Test Person",
                         "status": "active", "roles": ["mentor", "staff"]}
    for secret in ("hashed_password", "$argon2id$", "token", token_of(headers), stored_session(token_of(headers)).token_hash):
        assert secret not in me.text
    assert set_cookie_headers(me) == []


def invalid_session_headers(kind: str) -> dict:
    """Cookie headers for a session that must not authenticate."""
    if kind == "missing":
        return {}
    if kind == "malformed":
        return cookie("not-a-session-token")
    if kind == "unknown":
        return cookie(generate_session_token())
    if kind == "bearer_only":
        return {"Authorization": f"Bearer {generate_session_token()}"}
    user_id = make_user(f"{kind}@example.com")
    now = utc_now_naive()
    if kind == "expired_absolute":
        return session_for(engine, user_id, now=now - SESSION_ABSOLUTE_LIFETIME - timedelta(seconds=1))
    if kind == "expired_idle":
        return session_for(engine, user_id, now=now - SESSION_IDLE_TIMEOUT - timedelta(seconds=1))
    headers = session_for(engine, user_id)
    with Session(engine) as session:
        if kind == "revoked":
            revoke_session_by_token(session, token_of(headers), SessionRevocationReason.LOGOUT)
        elif kind == "suspended":
            suspend_identity(session, user_id)
        elif kind == "deactivated":
            deactivate_identity(session, user_id)
        session.commit()
    return headers


INVALID_SESSIONS = ["missing", "malformed", "unknown", "bearer_only", "expired_absolute", "expired_idle", "revoked",
                    "suspended", "deactivated"]


@pytest.mark.parametrize("kind", INVALID_SESSIONS)
def test_me_without_a_valid_session_is_401_and_never_clears_the_cookie(client, kind):
    response = client.get(ME, headers=invalid_session_headers(kind))
    assert response.status_code == 401 and response.json() == AUTHENTICATION_REQUIRED
    assert set_cookie_headers(response) == []  # only logout clears (multi-tab safety)
    assert response.headers["cache-control"] == "no-store"


def test_sessions_are_not_consumed_on_another_host(client):
    """D-40: www.wolvstreet.com never consumes a session, even if the cookie
    reached it (e.g. a misrouted proxy)."""
    user_id = make_user()
    headers = session_for(engine, user_id)
    www = TestClient(app, base_url="https://www.wolvstreet.test",
                     headers={"Origin": "https://www.wolvstreet.test", "Sec-Fetch-Site": "same-origin"})
    assert www.get(ME, headers=headers).status_code == 401
    assert www.get("/api/v1/academy/events").status_code == 200  # public API stays available there
    proxied = www.post(LOGIN, json={"email": "person@example.com", "password": PASSWORD},
                       headers={"Origin": APP_ORIGIN})
    assert proxied.status_code == 403 and set_cookie_headers(proxied) == []
    assert www.post(LOGOUT, headers={**headers, "Origin": APP_ORIGIN}).status_code == 403
    assert len(sessions_of(user_id)) == 1 and sessions_of(user_id)[0].revoked_at is None


# --- Renewal and timeouts (D-16, D-35, D-37) --------------------------------------

def last_seen(headers) -> object:
    return stored_session(token_of(headers)).last_seen_at


def test_renewal_happens_at_most_once_per_five_minutes(client, clock):
    t0 = clock["now"]
    headers = session_for(engine, make_user(), now=t0)
    clock["now"] = t0 + SESSION_RENEWAL_INTERVAL - timedelta(seconds=1)
    assert client.get(ME, headers=headers).status_code == 200
    assert last_seen(headers) == t0
    clock["now"] = t0 + SESSION_RENEWAL_INTERVAL  # the boundary itself renews
    assert client.get(ME, headers=headers).status_code == 200
    assert last_seen(headers) == t0 + SESSION_RENEWAL_INTERVAL
    clock["now"] += timedelta(minutes=1)
    assert client.get(ME, headers=headers).status_code == 200
    assert last_seen(headers) == t0 + SESSION_RENEWAL_INTERVAL


def test_renewal_never_sets_a_cookie_or_rotates_the_token(client, clock):
    t0 = clock["now"]
    headers = session_for(engine, make_user(), now=t0)
    clock["now"] = t0 + timedelta(hours=1)
    response = client.get(ME, headers=headers)
    assert response.status_code == 200 and set_cookie_headers(response) == []
    assert stored_session(token_of(headers)).last_seen_at == clock["now"]


def test_idle_timeout_is_rolling(client, clock):
    t0 = clock["now"]
    headers = session_for(engine, make_user(), now=t0)
    clock["now"] = t0 + SESSION_IDLE_TIMEOUT - timedelta(seconds=1)
    assert client.get(ME, headers=headers).status_code == 200  # renews
    clock["now"] += SESSION_IDLE_TIMEOUT - timedelta(seconds=1)
    assert client.get(ME, headers=headers).status_code == 200
    clock["now"] += SESSION_IDLE_TIMEOUT
    before = last_seen(headers)
    assert before == clock["now"] - SESSION_IDLE_TIMEOUT
    assert client.get(ME, headers=headers).status_code == 401
    assert last_seen(headers) == before  # an expired session is never renewed


def test_absolute_lifetime_is_never_extended_by_activity(client, clock):
    t0 = clock["now"]
    headers = session_for(engine, make_user(), now=t0)
    while clock["now"] + timedelta(days=29) < t0 + SESSION_ABSOLUTE_LIFETIME:
        clock["now"] += timedelta(days=29)
        assert client.get(ME, headers=headers).status_code == 200
    clock["now"] = t0 + SESSION_ABSOLUTE_LIFETIME
    assert client.get(ME, headers=headers).status_code == 401
    row = stored_session(token_of(headers))
    assert row.absolute_expires_at == t0 + SESSION_ABSOLUTE_LIFETIME


def test_admin_sessions_have_the_twelve_hour_idle_timeout(client, clock):
    t0 = clock["now"]
    admin = session_for(engine, make_user("admin@example.com", IdentityRole.ADMIN), now=t0)
    person = session_for(engine, make_user("person@example.com"), now=t0)
    clock["now"] = t0 + ADMIN_SESSION_IDLE_TIMEOUT - timedelta(seconds=1)
    assert client.get(ME, headers=admin).status_code == 200
    clock["now"] += ADMIN_SESSION_IDLE_TIMEOUT
    assert client.get(ME, headers=admin).status_code == 401
    assert client.get(ME, headers=person).status_code == 200


def admin_probe() -> TestClient:
    probe = FastAPI()
    probe.add_api_route("/api/v1/admin-probe", lambda admin=Depends(get_current_admin): {"ok": True})
    probe.add_api_route("/api/v1/staff-probe", lambda user=Depends(require_role(IdentityRole.STAFF)): {"ok": True})
    probe.dependency_overrides[get_session] = override_get_session
    return app_client(probe)


def test_a_request_refused_with_403_is_still_authenticated_activity(clock):
    """D-35: the session resolved, so the request renews, though authorization refuses it."""
    t0 = clock["now"]
    headers = session_for(engine, make_user(), now=t0)
    clock["now"] = t0 + timedelta(minutes=10)
    assert admin_probe().get("/api/v1/admin-probe", headers=headers).status_code == 403
    assert last_seen(headers) == clock["now"]


@pytest.mark.parametrize("kind", ["revoked", "suspended", "expired_idle"])
def test_invalid_sessions_never_renew(client, kind):
    headers = invalid_session_headers(kind)
    before = last_seen(headers)
    assert client.get(ME, headers=headers).status_code == 401
    assert last_seen(headers) == before


def test_renewal_keeps_the_request_on_its_resolved_snapshot(client, clock):
    """After the renewal commit the handler's identity is not expired, so
    nothing lazily reloads a later state (in particular, no role reload)."""
    t0 = clock["now"]
    headers = session_for(engine, make_user("staff@example.com", IdentityRole.STAFF), now=t0)
    clock["now"] = t0 + timedelta(hours=1)
    probe = FastAPI()
    seen = {}

    @probe.get("/api/v1/snapshot")
    def snapshot(resolved: ResolvedSession = Depends(current_session)):
        seen["expired"] = set(inspect(resolved.user).expired_attributes)
        statements = []
        listener = lambda *args: statements.append(args[2])  # noqa: E731
        event.listen(engine, "before_cursor_execute", listener)
        try:
            seen["roles"] = resolved.user.roles, resolved.roles
        finally:
            event.remove(engine, "before_cursor_execute", listener)
        seen["statements"] = statements
        return {}

    probe.dependency_overrides[get_session] = override_get_session
    assert app_client(probe).get("/api/v1/snapshot", headers=headers).status_code == 200
    assert last_seen(headers) == clock["now"]  # it did renew
    assert seen["expired"] == set() and seen["statements"] == []
    assert seen["roles"] == ({IdentityRole.STAFF}, frozenset({IdentityRole.STAFF}))


# --- Authorization from ResolvedSession.roles (D-36) -------------------------------

def test_authorization_uses_the_resolved_role_snapshot_not_the_identity_object(monkeypatch):
    """The role dependencies read ResolvedSession.roles: a snapshot without
    ADMIN is refused even if the loaded identity object says ADMIN, and the
    other way round."""
    headers = session_for(engine, make_user("admin@example.com", IdentityRole.ADMIN))
    real_resolve = deps.resolve_session
    snapshot_roles = {"value": frozenset()}

    def resolve_with_snapshot(db, token, now=None):
        resolved = real_resolve(db, token, now=now)
        return ResolvedSession(auth_session=resolved.auth_session, user=resolved.user, roles=snapshot_roles["value"])

    monkeypatch.setattr(deps, "resolve_session", resolve_with_snapshot)
    probe = admin_probe()
    assert probe.get("/api/v1/admin-probe", headers=headers).status_code == 403   # user.roles has ADMIN
    snapshot_roles["value"] = frozenset({IdentityRole.STAFF})
    assert probe.get("/api/v1/staff-probe", headers=headers).status_code == 200   # user.roles lacks STAFF
    assert app_client().get(ME, headers=headers).json()["roles"] == ["staff"]


def test_non_admin_role_changes_apply_on_the_next_request(client):
    user_id = make_user("person@example.com")
    headers = sign_in(client, "person@example.com", PASSWORD)
    probe = admin_probe()
    assert probe.get("/api/v1/staff-probe", headers=headers).status_code == 403
    with Session(engine) as session:
        grant_role(session, session.get(UserAccount, user_id), IdentityRole.STAFF)
        session.commit()
    assert probe.get("/api/v1/staff-probe", headers=headers).status_code == 200  # STAFF leaves sessions alone
    with Session(engine) as session:
        revoke_role(session, session.get(UserAccount, user_id), IdentityRole.STAFF)
        session.commit()
    assert probe.get("/api/v1/staff-probe", headers=headers).status_code == 403


@pytest.mark.parametrize("change", ["grant", "remove"])
def test_admin_grant_or_removal_requires_fresh_authentication(client, change):
    roles = (IdentityRole.ADMIN,) if change == "remove" else ()
    user_id = make_user("person@example.com", *roles)
    headers = sign_in(client, "person@example.com", PASSWORD)
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        (grant_role if change == "grant" else revoke_role)(session, user, IdentityRole.ADMIN)
        session.commit()
    assert client.get(ME, headers=headers).status_code == 401
    assert admin_probe().get("/api/v1/admin-probe", headers=headers).status_code == 401
    fresh = sign_in(client, "person@example.com", PASSWORD)
    expected = 200 if change == "grant" else 403
    assert admin_probe().get("/api/v1/admin-probe", headers=fresh).status_code == expected


def test_every_authentication_dependency_reads_the_session_cookie():
    """All protected routes authenticate through current_session; nothing
    reads an Authorization header."""
    for dependency in (get_current_user, get_current_admin, require_role(IdentityRole.STAFF)):
        assert "resolved" in dependency.__code__.co_varnames
    assert deps.session_cookie.model.name == SESSION_COOKIE_NAME
    assert deps.session_cookie.model.in_.value == "cookie"


def test_the_openapi_contract_documents_cookie_sessions_only(client):
    schema = client.get("/openapi.json").json()
    assert schema["components"]["securitySchemes"] == {"SessionCookie": {
        "type": "apiKey", "in": "cookie", "name": SESSION_COOKIE_NAME,
        "description": deps.session_cookie.model.description}}
    paths = schema["paths"]
    assert "/api/v1/auth/token" not in paths
    assert set(paths["/api/v1/auth/login"]["post"]["responses"]) >= {"204", "401", "403", "422", "429"}
    assert set(paths["/api/v1/auth/logout"]["post"]["responses"]) >= {"204", "403"}
    assert "TokenResponse" not in schema["components"]["schemas"]
