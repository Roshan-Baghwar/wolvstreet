"""Authenticated password change (Phase 03C; D-10, D-29, D-36, D-39, D-41
pattern): ``POST /auth/change-password``.

Over HTTP on SQLite: the happy path and the D-29 session outcome (every
session revoked, exactly one new session for the changing browser, cookie
only after commit), authentication and request refusals, the existing
password policy, the current-password throttle, and the re-checks made on the
serialization anchor. Races against real PostgreSQL are in
test_postgres_password_change.py.
"""
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.config import get_settings
from app.core.deps import get_session
from app.core.passwords import verify_password
from app.core.session_cookie import SESSION_COOKIE_NAME
from app.core.time import utc_now_naive
from app.main import app
from app.models import AccountStatus, AuthSession, IdentityRole, LoginThrottle, SessionRevocationReason, UserAccount
from app.services import credentials
from app.services import identity as identity_service
from app.services import login_throttle
from app.services.auth_sessions import SESSION_ABSOLUTE_LIFETIME, revoke_session, session_token_digest
from app.services.credentials import PasswordRejected, assess_new_password
from app.services.credentials.breach import BreachStatus
from app.services.identity import (
    PasswordChangeRefused,
    apply_password_change,
    create_user,
    prepare_password_change,
    suspend_identity,
)
from app.services.login_throttle import password_change_throttle_key
from tests.auth_helpers import APP_ORIGIN, AUTHENTICATION_REQUIRED, ME, app_client, cookie, login, session_for, sign_in

CHANGE = "/api/v1/auth/change-password"
EMAIL = "person@example.com"
PASSWORD = "correct-horse-battery"
NEW_PASSWORD = "lantern-orchard-gravel"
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
def limit(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "PASSWORD_CHANGE_THROTTLE_MAX_ATTEMPTS", 3)
    monkeypatch.setattr(settings, "LOGIN_THROTTLE_WINDOW_SECONDS", 600)
    return 3


@pytest.fixture
def argon2_calls(monkeypatch):
    calls = []
    real = identity_service.verify_credential

    def spy(password, stored):
        calls.append(stored)
        return real(password, stored)

    monkeypatch.setattr(identity_service, "verify_credential", spy)
    return calls


def make_user(email=EMAIL, *roles) -> uuid.UUID:
    with Session(engine) as session:
        user = create_user(session, email=email, password=PASSWORD, full_name="Test Person", roles=roles)
        session.commit()
        return user.id


def identity(user_id) -> UserAccount:
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        session.expunge(user)
        return user


def sessions_of(user_id) -> list[AuthSession]:
    with Session(engine) as session:
        return session.exec(select(AuthSession).where(AuthSession.user_id == user_id)).all()


def active_sessions(user_id) -> list[AuthSession]:
    return [row for row in sessions_of(user_id) if row.revoked_at is None]


def change(client, headers, current=PASSWORD, new=NEW_PASSWORD, **kwargs):
    return client.post(CHANGE, json={"current_password": current, "new_password": new}, headers=headers, **kwargs)


def assert_nothing_changed(user_id, headers_list):
    assert verify_password(PASSWORD, identity(user_id).hashed_password)
    assert all(row.revoked_at is None for row in sessions_of(user_id))
    for headers in headers_list:
        assert app_client().get(ME, headers=headers).status_code == 200


# --- Happy path and the D-29 session outcome ----------------------------------------------

def test_password_change_replaces_every_session_with_one_new_session_for_this_browser(client):
    user_id = make_user()
    browser_a, browser_b, browser_c = (sign_in(client, EMAIL, PASSWORD) for _ in range(3))

    response = change(client, browser_a)
    assert response.status_code == 204 and response.content == b""
    assert response.headers["cache-control"] == "no-store"
    [set_cookie] = response.headers.get_list("set-cookie")
    assert set_cookie.startswith(f"{SESSION_COOKIE_NAME}=") and "HttpOnly" in set_cookie and "Secure" in set_cookie
    new_token = response.cookies[SESSION_COOKIE_NAME]
    client.cookies.clear()

    # This browser stays signed in with the new session; every old one is gone.
    assert client.get(ME, headers=cookie(new_token)).status_code == 200
    for old in (browser_a, browser_b, browser_c):
        assert client.get(ME, headers=old).status_code == 401
    rows = sessions_of(user_id)
    assert len(rows) == 4
    [survivor] = [row for row in rows if row.revoked_at is None]
    assert survivor.token_hash == session_token_digest(new_token)
    assert {row.revoked_reason for row in rows if row.revoked_at is not None} == {"PASSWORD_CHANGE"}

    # The new password is the credential; the old one no longer is.
    assert login(client, EMAIL, PASSWORD).status_code == 401
    assert login(client, EMAIL, NEW_PASSWORD).status_code == 204


def test_the_new_session_has_a_fresh_normal_lifetime(client):
    user_id = make_user()
    aged = session_for(engine, user_id, now=utc_now_naive() - timedelta(days=20))  # within the idle timeout
    response = change(client, aged)
    assert response.status_code == 204
    [survivor] = active_sessions(user_id)
    assert survivor.absolute_expires_at == survivor.created_at + SESSION_ABSOLUTE_LIFETIME
    assert survivor.created_at >= utc_now_naive() - timedelta(minutes=1)  # not inherited from the old session
    max_age = int(response.headers["set-cookie"].lower().split("max-age=")[1].split(";")[0])
    assert SESSION_ABSOLUTE_LIFETIME.total_seconds() - 5 <= max_age <= SESSION_ABSOLUTE_LIFETIME.total_seconds()


def test_password_change_leaves_state_roles_and_verification_untouched(client):
    user_id = make_user(EMAIL, IdentityRole.STAFF, IdentityRole.MENTOR)
    before = identity(user_id)
    response = change(client, session_for(engine, user_id))
    assert response.status_code == 204
    after = identity(user_id)
    assert (after.status, after.email, after.full_name, after.email_verified_at) == \
        (before.status, before.email, before.full_name, before.email_verified_at)
    with Session(engine) as session:
        assert session.get(UserAccount, user_id).roles == {IdentityRole.STAFF, IdentityRole.MENTOR}
    me = client.get(ME, headers=cookie(response.cookies[SESSION_COOKIE_NAME]))
    assert me.json()["roles"] == ["mentor", "staff"] and me.json()["status"] == "active"
    assert after.hashed_password != before.hashed_password and after.hashed_password.startswith("$argon2id$")


def test_other_identities_sessions_are_not_touched(client):
    user_id, other_id = make_user(), make_user("other@example.com")
    other = session_for(engine, other_id)
    assert change(client, session_for(engine, user_id)).status_code == 204
    assert client.get(ME, headers=other).status_code == 200 and len(active_sessions(other_id)) == 1


# --- Authentication and request refusals -----------------------------------------------------

@pytest.mark.parametrize("headers", [{}, cookie("not-a-token"), cookie("A" * 43)], ids=["none", "malformed", "unknown"])
def test_unauthenticated_requests_are_401_and_count_nothing(client, headers):
    user_id = make_user()
    response = change(client, headers)
    assert response.status_code == 401 and response.json() == AUTHENTICATION_REQUIRED
    assert "set-cookie" not in response.headers
    assert verify_password(PASSWORD, identity(user_id).hashed_password)
    with Session(engine) as session:
        assert session.exec(select(LoginThrottle)).all() == []


def test_a_revoked_session_cannot_change_the_password(client):
    user_id = make_user()
    headers = session_for(engine, user_id)
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    client.cookies.clear()
    assert change(client, headers).status_code == 401
    assert verify_password(PASSWORD, identity(user_id).hashed_password)


@pytest.mark.parametrize("status", [AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED,
                                    AccountStatus.PENDING_VERIFICATION])
def test_an_identity_that_is_not_active_cannot_change_its_password(client, status):
    """Even with a session row left unrevoked, the identity state decides."""
    user_id = make_user()
    headers = session_for(engine, user_id)
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        user.status = status
        if status == AccountStatus.PENDING_VERIFICATION:
            user.email_verified_at = None
        session.add(user)
        session.commit()
    response = change(client, headers)
    assert response.status_code == 401 and "set-cookie" not in response.headers
    assert verify_password(PASSWORD, identity(user_id).hashed_password)
    assert identity(user_id).status == status


def test_a_suspended_identity_has_no_session_to_change_with(client):
    user_id = make_user()
    headers = session_for(engine, user_id)
    with Session(engine) as session:
        suspend_identity(session, user_id)
        session.commit()
    assert change(client, headers).status_code == 401


def test_wrong_current_password_is_refused_and_changes_nothing(client):
    user_id = make_user()
    headers, other = session_for(engine, user_id), session_for(engine, user_id)
    response = change(client, headers, current="not-the-password")
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "current_password_incorrect"
    assert "set-cookie" not in response.headers
    assert_nothing_changed(user_id, [headers, other])


@pytest.mark.parametrize("body", [
    {},
    {"current_password": PASSWORD},
    {"new_password": NEW_PASSWORD},
    {"current_password": "", "new_password": NEW_PASSWORD},
    {"current_password": PASSWORD, "new_password": ""},
    {"current_password": 123456789012, "new_password": NEW_PASSWORD},
    {"current_password": PASSWORD, "new_password": None},
    {"current_password": "x" * 1025, "new_password": NEW_PASSWORD},
    {"current_password": PASSWORD, "new_password": "x" * 257},
    {"current_password": PASSWORD, "new_password": NEW_PASSWORD, "email": "attacker@example.com"},
], ids=["empty", "no-new", "no-current", "blank-current", "blank-new", "number", "null", "long-current",
        "long-new", "extra-field"])
def test_malformed_requests_are_422_and_change_nothing(client, body):
    user_id = make_user()
    headers = session_for(engine, user_id)
    response = client.post(CHANGE, json=body, headers=headers)
    assert response.status_code == 422 and "set-cookie" not in response.headers
    assert_nothing_changed(user_id, [headers])


def test_a_cross_site_request_is_refused_before_anything_runs():
    user_id = make_user()
    headers = session_for(engine, user_id)
    foreign = TestClient(app, base_url=APP_ORIGIN,
                         headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"})
    response = change(foreign, headers)
    assert response.status_code == 403 and response.json()["detail"]["code"] == "request_origin_rejected"
    assert_nothing_changed(user_id, [headers])


# --- The existing password policy (D-08, D-21) ----------------------------------------------

@pytest.mark.parametrize("new_password", [
    "eleven-char",                      # too short
    "a-long-passphrase " * 7 + "xyz",   # 129 characters: too long
    "password12345",                    # common (blocklist)
    "aaaaaaaaaaaaaaaa",                 # trivial
    "Wolvstreet 2026!",                 # contextual: the brand
    "person@example.com1",              # contextual: the email address
    "Test Person 1234",                 # contextual: the name
], ids=["short", "long", "common", "trivial", "brand", "email", "name"])
def test_new_password_is_judged_by_the_existing_credential_policy(client, new_password):
    user_id = make_user()
    headers = session_for(engine, user_id)
    with pytest.raises(PasswordRejected) as expected:
        assess_new_password(new_password, email=EMAIL, full_name="Test Person")
    response = change(client, headers, new=new_password)
    assert response.status_code == 422
    assert response.json() == {"detail": {"code": "password_rejected", "message": str(expected.value)}}
    assert_nothing_changed(user_id, [headers])


@pytest.mark.parametrize("new_password", ["glacier-moth", "quartz-lantern-" * 8 + "glimmers"],
                         ids=["12-characters", "128-characters"])
def test_valid_passwords_at_the_length_bounds_are_accepted(client, new_password):
    assert len(new_password) in (12, 128)
    user_id = make_user()
    assert change(client, session_for(engine, user_id), new=new_password).status_code == 204
    assert login(client, EMAIL, new_password).status_code == 204


def test_the_new_password_is_normalised_nfkc_before_policy_and_storage(client):
    """U+FB03 (LATIN SMALL LIGATURE FFI) is three characters in NFKC: the
    ten-character input is a twelve-character credential, and its plain
    spelling signs in."""
    user_id = make_user()
    typed = "ﬃne-quartz"
    assert len(typed) == 10
    assert change(client, session_for(engine, user_id), new=typed).status_code == 204
    assert login(client, EMAIL, "ffine-quartz").status_code == 204


def test_a_breached_new_password_is_refused(client, monkeypatch):
    class Breached:
        def check(self, password):
            return BreachStatus.BREACHED if password == NEW_PASSWORD else BreachStatus.NOT_FOUND

    monkeypatch.setattr(credentials, "default_breach_checker", Breached)
    user_id = make_user()
    headers = session_for(engine, user_id)
    response = change(client, headers)
    assert response.status_code == 422 and "data breach" in response.json()["detail"]["message"]
    assert_nothing_changed(user_id, [headers])


def test_an_unavailable_breach_service_does_not_block_the_change(client, monkeypatch):
    class Unavailable:
        def check(self, password):
            return BreachStatus.UNAVAILABLE

    monkeypatch.setattr(credentials, "default_breach_checker", Unavailable)
    make_user()
    assert change(client, sign_in(client, EMAIL, PASSWORD)).status_code == 204


def test_the_current_password_is_verified_before_the_new_one_is_judged(client):
    """A wrong current password reveals nothing about the new one."""
    user_id = make_user()
    response = change(client, session_for(engine, user_id), current="not-the-password", new="short")
    assert response.status_code == 403


# --- Current-password throttle -----------------------------------------------------------------

def test_repeated_wrong_current_passwords_are_throttled_before_argon2id(client, limit, argon2_calls):
    user_id = make_user()
    headers = session_for(engine, user_id)
    for _ in range(limit):
        assert change(client, headers, current="not-the-password").status_code == 403
    assert len(argon2_calls) == limit

    response = change(client, headers)  # even the right password, once over the limit
    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "password_change_throttled"
    assert 0 < int(response.headers["retry-after"]) <= 600
    assert len(argon2_calls) == limit  # refused before verification
    assert_nothing_changed(user_id, [headers])


def test_the_throttle_is_per_identity_across_its_sessions(client, limit):
    user_id, other_id = make_user(), make_user("other@example.com")
    sessions = [session_for(engine, user_id) for _ in range(limit + 1)]
    for headers in sessions[:limit]:
        assert change(client, headers, current="not-the-password").status_code == 403
    assert change(client, sessions[limit]).status_code == 429  # a fresh session does not reset it
    assert change(client, session_for(engine, other_id)).status_code == 204  # another identity is unaffected


def test_the_throttle_window_ends(client, limit, monkeypatch):
    clock = {"now": utc_now_naive()}
    monkeypatch.setattr(login_throttle, "utc_now_naive", lambda: clock["now"])
    user_id = make_user()
    headers = session_for(engine, user_id)
    for _ in range(limit):
        change(client, headers, current="not-the-password")
    assert change(client, headers).status_code == 429
    clock["now"] += timedelta(seconds=601)
    assert change(client, headers).status_code == 204


def test_the_counter_is_a_keyed_digest_committed_independently_of_the_change(client, limit, monkeypatch):
    user_id = make_user()
    headers = session_for(engine, user_id)
    key = password_change_throttle_key(get_settings(), user_id=user_id)
    assert str(user_id) not in key and len(key) == 64

    def counter():
        with Session(engine) as session:
            row = session.get(LoginThrottle, key)
            return row.attempts if row else 0

    assert change(client, headers, current="not-the-password").status_code == 403
    assert counter() == 1  # committed although the attempt failed

    real = identity_service.create_session

    def failing_create_session(*args, **kwargs):
        real(*args, **kwargs)  # the credential, revocations and session are staged ...
        raise RuntimeError("password change transaction failed")  # ... then the transaction fails

    monkeypatch.setattr(identity_service, "create_session", failing_create_session)
    response = change(app_client(raise_server_exceptions=False), headers)
    assert response.status_code == 500 and SESSION_COOKIE_NAME not in response.headers.get("set-cookie", "")
    assert counter() == 2  # survived the rollback of the change ...
    assert_nothing_changed(user_id, [headers])  # ... which left no credential, revocation or session behind
    assert len(sessions_of(user_id)) == 1


def test_a_successful_change_after_failed_attempts_is_complete(client, limit):
    user_id = make_user()
    headers = session_for(engine, user_id)
    assert change(client, headers, current="not-the-password").status_code == 403
    response = change(client, headers)
    assert response.status_code == 204
    [survivor] = active_sessions(user_id)
    assert survivor.token_hash == session_token_digest(response.cookies[SESSION_COOKIE_NAME])


# --- Re-checks on the serialization anchor (D-36) --------------------------------------------

def prepared_change(user_id):
    with Session(engine) as session:
        return prepare_password_change(session, user_id, PASSWORD, NEW_PASSWORD)


def current_session_id(user_id):
    [row] = active_sessions(user_id)
    return row.id


def apply(prepared, session_id):
    with Session(engine) as session:
        try:
            issued = apply_password_change(session, prepared, current_session_id=session_id)
            session.commit()
            return issued
        except PasswordChangeRefused:
            session.rollback()
            return None


def test_a_change_whose_session_ended_after_verification_is_refused():
    """A logout (or any revocation) of the changing session that commits
    after the current password was verified wins: nothing is changed and no
    session is created."""
    user_id = make_user()
    session_for(engine, user_id)
    session_id = current_session_id(user_id)
    prepared = prepared_change(user_id)
    with Session(engine) as session:
        revoke_session(session, session_id, SessionRevocationReason.LOGOUT)
        session.commit()
    assert apply(prepared, session_id) is None
    assert verify_password(PASSWORD, identity(user_id).hashed_password)
    [row] = sessions_of(user_id)
    assert row.revoked_reason == "LOGOUT"


def test_a_change_after_a_concurrent_password_change_is_refused():
    user_id = make_user()
    session_for(engine, user_id), session_for(engine, user_id)
    first_id, second_id = (row.id for row in sessions_of(user_id))
    first, second = prepared_change(user_id), prepared_change(user_id)
    assert apply(first, first_id) is not None
    assert apply(second, second_id) is None  # the credential it verified is no longer the stored one
    assert len(active_sessions(user_id)) == 1


def test_a_change_after_a_concurrent_suspension_is_refused():
    user_id = make_user()
    session_for(engine, user_id)
    session_id = current_session_id(user_id)
    prepared = prepared_change(user_id)
    with Session(engine) as session:
        suspend_identity(session, user_id)
        session.commit()
    assert apply(prepared, session_id) is None
    assert identity(user_id).status == AccountStatus.SUSPENDED
    assert verify_password(PASSWORD, identity(user_id).hashed_password)
    assert active_sessions(user_id) == []
