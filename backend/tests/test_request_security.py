"""The browser request-security boundary (D-44) and the JWT / CORS / bcrypt
cutover (D-42, D-43).

The matrix covers the guard function itself and the mounted application, for
unauthenticated state-changing endpoints (login CSRF), authenticated unsafe
and safe endpoints, and public reads.
"""
import ast
import asyncio
import re
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.config import Settings, get_settings
from app.core.deps import get_session
from app.core.request_security import RequestOriginGuard, request_refusal
from app.core.time import utc_now_naive
from app.main import app
from app.models import AuthSession, LoginThrottle
from app.services.identity import create_user
from tests.auth_helpers import APP_ORIGIN, LOGIN, LOGOUT, ME, session_for


BACKEND = Path(__file__).resolve().parents[1]
PASSWORD = "correct-horse-battery"
engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

SIBLING = "https://www.wolvstreet.test"     # same site, other origin
FOREIGN = "https://evil.example"            # another site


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
def raw():
    """A client on the application host that adds no browser headers itself."""
    return TestClient(app, base_url=APP_ORIGIN)


def make_user(email="person@example.com"):
    with Session(engine) as session:
        user = create_user(session, email=email, password=PASSWORD, full_name="Person")
        session.commit()
        return user.id


def rows(model) -> list:
    with Session(engine) as session:
        return session.exec(select(model)).all()


def browser(origin=None, site=None) -> dict:
    headers = {}
    if origin is not None:
        headers["Origin"] = origin
    if site is not None:
        headers["Sec-Fetch-Site"] = site
    return headers


# --- The decision itself --------------------------------------------------------------

UNSAFE = ["POST", "PUT", "PATCH", "DELETE"]
SAFE = ["GET", "HEAD", "OPTIONS"]

# (Origin values, Sec-Fetch-Site values, allowed for unsafe methods, allowed for safe methods)
MATRIX = {
    "same-origin":                    ([APP_ORIGIN], ["same-origin"], True, True),
    "valid Origin, no Fetch Metadata": ([APP_ORIGIN], [], True, True),
    "same-site sibling":              ([SIBLING], ["same-site"], False, False),
    "same-site, forged app Origin":   ([APP_ORIGIN], ["same-site"], False, False),
    "cross-site":                     ([FOREIGN], ["cross-site"], False, False),
    "cross-site, forged app Origin":  ([APP_ORIGIN], ["cross-site"], False, False),
    "cross-origin, no Fetch Metadata": ([FOREIGN], [], False, True),
    "sibling, no Fetch Metadata":     ([SIBLING], [], False, True),
    "missing Origin, same-origin":    ([], ["same-origin"], False, True),
    "missing Origin, nothing":        ([], [], False, True),
    "Origin null":                    (["null"], [], False, True),
    "Origin null, same-origin":       (["null"], ["same-origin"], False, True),
    "Sec-Fetch-Site none":            ([], ["none"], False, True),
    "Sec-Fetch-Site none, app Origin": ([APP_ORIGIN], ["none"], False, True),
    "unknown Sec-Fetch-Site":         ([APP_ORIGIN], ["same-ish"], False, False),
    "repeated Sec-Fetch-Site":        ([APP_ORIGIN], ["same-origin", "same-origin"], False, False),
    "repeated Origin":                ([APP_ORIGIN, APP_ORIGIN], ["same-origin"], False, True),
    "trailing slash":                 ([APP_ORIGIN + "/"], ["same-origin"], False, True),
    "upper case":                     ([APP_ORIGIN.upper()], ["same-origin"], False, True),
    "explicit default port":          ([APP_ORIGIN + ":443"], ["same-origin"], False, True),
    "other port":                     ([APP_ORIGIN + ":8443"], ["same-origin"], False, True),
    "plain http":                     ([APP_ORIGIN.replace("https", "http")], ["same-origin"], False, True),
    "subdomain of the app":           ([APP_ORIGIN.replace("://", "://x.")], ["same-origin"], False, True),
    "suffix attack":                  ([APP_ORIGIN + ".evil.example"], ["same-origin"], False, True),
}


@pytest.mark.parametrize("case", MATRIX)
@pytest.mark.parametrize("method", UNSAFE + SAFE)
def test_request_refusal_matrix(case, method):
    origins, sites, unsafe_allowed, safe_allowed = MATRIX[case]
    allowed = safe_allowed if method in SAFE else unsafe_allowed
    assert (request_refusal(method, origins, sites, APP_ORIGIN) is None) is allowed, (case, method)


# --- The mounted application: login CSRF and unauthenticated writes ----------------------

UNAUTHENTICATED_WRITES = [
    (LOGIN, {"email": "person@example.com", "password": PASSWORD}),
    ("/api/v1/auth/register", {"email": "new@example.com", "password": "tulip orbit canyon lantern", "full_name": "N",
                               "accepted_terms_of_service_version": "terms-test-1",
                               "accepted_privacy_policy_version": "privacy-test-1"}),
    ("/api/v1/auth/verify-email", {"token": "x", "password": "tulip orbit canyon lantern"}),
    ("/api/v1/auth/resend-verification", {"email": "person@example.com"}),
    (LOGOUT, None),
]
REFUSED = [case for case, (_, _, unsafe_allowed, _) in MATRIX.items() if not unsafe_allowed]


def assert_refused(response):
    assert response.status_code == 403, response.text
    assert response.json() == {"detail": {"code": "request_origin_rejected",
                                          "message": "This request must come from the WOLVSTREET application."}}
    assert response.headers["cache-control"] == "no-store" and "set-cookie" not in response.headers


@pytest.mark.parametrize("case", REFUSED)
@pytest.mark.parametrize("path, body", UNAUTHENTICATED_WRITES)
def test_state_changing_requests_need_the_app_origin_even_unauthenticated(raw, case, path, body):
    make_user()
    origins, sites, _, _ = MATRIX[case]
    headers = [("origin", value) for value in origins] + [("sec-fetch-site", value) for value in sites]
    assert_refused(raw.post(path, json=body, headers=headers))
    assert rows(AuthSession) == [] and rows(LoginThrottle) == []  # refused before the handler ran


def test_login_csrf_from_a_sibling_or_foreign_site_creates_nothing(raw):
    """An attacker page cannot sign the victim's browser into the attacker's account."""
    make_user("attacker@example.com")
    for origin, site in ((SIBLING, "same-site"), (FOREIGN, "cross-site"), (FOREIGN, None), (None, None), ("null", None)):
        response = raw.post(LOGIN, json={"email": "attacker@example.com", "password": PASSWORD},
                            headers=browser(origin, site))
        assert_refused(response)
    assert rows(AuthSession) == [] and rows(LoginThrottle) == []


def test_same_origin_and_legacy_browsers_can_log_in(raw):
    make_user()
    for headers in (browser(APP_ORIGIN, "same-origin"), browser(APP_ORIGIN)):
        response = raw.post(LOGIN, json={"email": "person@example.com", "password": PASSWORD}, headers=headers)
        assert response.status_code == 204 and "set-cookie" in response.headers


@pytest.mark.parametrize("body", ["{not json", "email=a&password=b", "<xml/>"])
def test_refusal_happens_before_the_body_is_parsed(raw, body):
    response = raw.post(LOGIN, content=body, headers={**browser(FOREIGN, "cross-site"), "Content-Type": "text/plain"})
    assert_refused(response)  # not a 422: the body never reached validation


def test_a_form_post_from_a_foreign_page_is_refused(raw):
    response = raw.post(LOGIN, data={"email": "person@example.com", "password": PASSWORD},
                        headers=browser(FOREIGN, "cross-site"))
    assert_refused(response)


# --- The mounted application: authenticated requests -------------------------------------

REGISTRATION = {"event_id": "00000000-0000-0000-0000-000000000000",
                "participation_policy_version": "policy-test-1"}  # tests/conftest.py


def test_authenticated_unsafe_requests_need_the_app_origin(raw):
    headers = session_for(engine, make_user())
    path = "/api/v1/academy/me/registrations"
    for case in REFUSED:
        origins, sites, _, _ = MATRIX[case]
        request_headers = [("cookie", headers["Cookie"])] + [("origin", v) for v in origins] + \
                          [("sec-fetch-site", v) for v in sites]
        assert_refused(raw.post(path, json=REGISTRATION,
                                headers=request_headers))
    response = raw.post(path, json=REGISTRATION,
                        headers={**headers, **browser(APP_ORIGIN, "same-origin")})
    assert response.status_code == 404  # reached the handler: the event does not exist


@pytest.mark.parametrize("site", ["same-site", "cross-site"])
def test_sibling_and_foreign_reads_of_the_authenticated_api_are_refused_without_renewal(raw, site):
    """An authenticated GET renews activity (D-35), so a sibling host's read
    is not harmless: it is refused before the session is even resolved."""
    headers = session_for(engine, make_user(), now=utc_now_naive() - timedelta(hours=1))
    [before] = rows(AuthSession)
    assert_refused(raw.get(ME, headers={**headers, "Sec-Fetch-Site": site,
                                        "Origin": SIBLING if site == "same-site" else FOREIGN}))
    [after] = rows(AuthSession)
    assert after.last_seen_at == before.last_seen_at


@pytest.mark.parametrize("headers", [browser(None, "same-origin"), browser(None, "none"), browser(None, None),
                                     browser(FOREIGN, None)])
def test_safe_reads_from_the_app_navigation_or_non_browsers_pass_the_guard(raw, headers):
    session = session_for(engine, make_user())
    assert raw.get(ME, headers={**session, **headers}).status_code == 200


def test_public_reads_stay_open_to_same_origin_pages_on_either_host():
    for host in (APP_ORIGIN, "https://www.wolvstreet.test"):
        client = TestClient(app, base_url=host, headers={"Sec-Fetch-Site": "same-origin"})
        assert client.get("/api/v1/academy/events").status_code == 200
        assert client.get("/api/v1/health").json() == {"status": "ok"}


def test_navigation_outside_the_api_is_not_guarded(raw):
    """D-46: cross-host navigation is free; the boundary is the API."""
    assert raw.get("/", headers=browser(FOREIGN, "cross-site")).status_code == 200


def test_the_guard_only_covers_the_api_prefix():
    calls = []

    async def inner(scope, receive, send):
        calls.append(scope["path"])

    guard = RequestOriginGuard(inner, app_origin=APP_ORIGIN, api_prefix="/api/v1")
    for path in ("/", "/docs", "/api/v10/x", "/apiv1"):
        asyncio.run(guard({"type": "http", "method": "POST", "path": path, "headers": []}, None, None))
    assert calls == ["/", "/docs", "/api/v10/x", "/apiv1"]


# --- No CORS (D-14, D-43) ----------------------------------------------------------------

@pytest.mark.parametrize("origin", [APP_ORIGIN, SIBLING, FOREIGN, "http://localhost:5174"])
def test_no_cors_headers_are_ever_granted(raw, origin):
    preflight = raw.options(LOGIN, headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
    read = raw.get("/api/v1/academy/events", headers={"Origin": origin})
    for response in (preflight, read):
        assert not any(name.lower().startswith("access-control-") for name in response.headers), origin


def test_cors_is_gone_from_the_application_and_its_configuration():
    assert not any("cors" in middleware.cls.__name__.lower() for middleware in app.user_middleware)
    assert not any(name.startswith("CORS") for name in Settings.model_fields)
    for path in (BACKEND / "app").rglob("*.py"):
        assert "CORSMiddleware" not in path.read_text(encoding="utf-8"), path


# --- No JWT (D-43) --------------------------------------------------------------------

def _imports(path: Path) -> set[str]:
    modules = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
        elif isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
    return modules


def test_no_jwt_or_bearer_authentication_remains_in_the_backend():
    for path in (BACKEND / "app").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert not {m for m in _imports(path) if m.split(".")[0] in {"jose", "jwt"}}, path
        for marker in ("OAuth2PasswordBearer", "OAuth2PasswordRequestForm", "HTTPBearer", "create_access_token",
                       "decode_access_token", "JWT_SECRET_KEY", "access_token"):
            assert marker not in source, (path, marker)
    assert not (BACKEND / "app" / "core" / "security.py").exists()
    assert not any(name.startswith("JWT") or name == "ACCESS_TOKEN_EXPIRE_MINUTES" for name in Settings.model_fields)


def test_the_token_endpoint_and_bearer_credentials_are_gone(raw):
    make_user()
    assert raw.post("/api/v1/auth/token", data={"username": "person@example.com", "password": PASSWORD},
                    headers=browser(APP_ORIGIN, "same-origin")).status_code in {404, 405}
    bearer = raw.get(ME, headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.e30.x"})
    assert bearer.status_code == 401 and "www-authenticate" not in bearer.headers


def test_obsolete_dependencies_are_removed():
    requirements = {re.split(r"[=<>\[]", line.strip())[0].lower()
                    for line in (BACKEND / "requirements.txt").read_text().splitlines() if line.strip()}
    assert not requirements & {"python-jose", "pyjwt", "bcrypt", "passlib", "python-multipart"}
    assert "argon2-cffi" in requirements


def test_no_bcrypt_authentication_path_remains():
    for path in (BACKEND / "app").rglob("*.py"):
        assert "bcrypt" not in {m.split(".")[0] for m in _imports(path)}, path


def test_configuration_no_longer_needs_a_signing_secret():
    assert not hasattr(get_settings(), "JWT_SECRET_KEY")
    assert get_settings().LOGIN_THROTTLE_SECRET  # application secrets still exist where needed

