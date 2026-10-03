"""Public account acquisition: self-registration and email verification.

Tokens are obtained through the identity service (``register_account`` /
``issue_email_verification_token``), never from the API, which does not
return them.
"""
import hashlib
from datetime import timedelta

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, func, select

from app.core.deps import get_session
from app.core.passwords import verify_password
from app.core.time import utc_now_naive
from app.main import app
from app.models import AcademyParticipant, AccountStatus, AuthSession, EmailVerificationToken, IdentityRole, UserAccount, UserRole
from app.services.auth_sessions import SessionNotCreated
from app.services import identity
from app.services.identity import (
    EMAIL_VERIFICATION_TTL,
    EmailVerificationFailed,
    EmailVerificationRequired,
    create_user,
    issue_email_verification_token,
    register_account,
    verify_email,
    verify_login,
)
from tests.auth_helpers import app_client, cookie, session_for


PASSWORD = "a-long-enough-passphrase"
REGISTER, VERIFY, LOGIN = "/api/v1/auth/register", "/api/v1/auth/verify-email", "/api/v1/auth/login"
ACCEPTED = {"verification_required": True,
            "detail": "Registration received. Verify your email address before signing in."}
REJECTED_LOGIN = {"detail": "Incorrect email or password"}
EMAIL_VERIFICATION_REQUIRED = "email_verification_required"  # D-45: correct password, pending identity
REJECTED_TOKEN = {"detail": "Invalid or expired verification token"}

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


def register(client, email="new.person@example.com", password=PASSWORD, full_name="New Person", **extra):
    return client.post(REGISTER, json={"email": email, "password": password, "full_name": full_name, **extra})


def register_with_token(email="new.person@example.com", password=PASSWORD) -> str:
    """Service-level registration, which is how the (future) notification step receives the token."""
    with Session(engine) as session:
        token = register_account(session, email=email, password=password, full_name="New Person").verification_token
        session.commit()
    assert token
    return token


def login(client, email="new.person@example.com", password=PASSWORD):
    response = client.post(LOGIN, json={"email": email, "password": password})
    client.cookies.clear()  # tests pass the session cookie explicitly
    return response


def session_cookie(response) -> dict:
    assert response.status_code == 204, response.text
    return cookie(response.cookies["__Host-wolvstreet_session"])


def account(email="new.person@example.com") -> UserAccount:
    with Session(engine) as session:
        user = session.exec(select(UserAccount).where(UserAccount.email == email)).one()
        session.expunge(user)
        return user


def count(model) -> int:
    with Session(engine) as session:
        return session.exec(select(func.count()).select_from(model)).one()


def token_rows() -> list[EmailVerificationToken]:
    with Session(engine) as session:
        return session.exec(select(EmailVerificationToken)).all()


# --- Registration -----------------------------------------------------------------


def test_registration_creates_a_pending_identity_without_roles(client):
    response = register(client)
    assert response.status_code == 202
    assert response.json() == ACCEPTED
    user = account()
    assert user.status == AccountStatus.PENDING_VERIFICATION and not user.is_active
    assert user.email_verified_at is None and not user.can_authenticate
    assert user.roles == set()
    assert user.full_name == "New Person"
    assert verify_password(PASSWORD, user.hashed_password) and user.hashed_password != PASSWORD
    [token] = token_rows()
    assert token.user_id == user.id and token.consumed_at is None
    assert token.expires_at - token.created_at == EMAIL_VERIFICATION_TTL == timedelta(hours=24)


def test_registration_normalises_the_email_like_every_identity(client):
    assert register(client, email="New.Person@EXAMPLE.com").status_code == 202
    assert account("new.person@example.com").email == "new.person@example.com"
    with Session(engine) as session:
        token = issue_email_verification_token(session, account())
        session.commit()
    assert client.post(VERIFY, json={"token": token}).status_code == 200
    assert login(client, email="NEW.PERSON@example.COM").status_code == 204


@pytest.mark.parametrize("existing", ["new.person@example.com", "NEW.Person@Example.com"])
def test_duplicate_email_is_answered_identically_and_changes_nothing(client, existing):
    with Session(engine) as session:
        create_user(session, email="new.person@example.com", password="original-password", full_name="Original",
                    roles=[IdentityRole.ADMIN])
        session.commit()
    before = account()
    response = register(client, email=existing, full_name="Intruder")
    assert response.status_code == 202 and response.json() == ACCEPTED  # no account enumeration
    after = account()
    assert count(UserAccount) == 1 and token_rows() == []
    assert (after.hashed_password, after.full_name, after.email_verified_at) == \
        (before.hashed_password, before.full_name, before.email_verified_at)
    assert login(client, password="original-password").status_code == 204
    assert login(client).json() == REJECTED_LOGIN


def test_duplicate_email_is_unique_even_when_a_concurrent_registration_wins(client, monkeypatch):
    """The pre-check can race; the database uniqueness constraint still holds
    and the loser gets the ordinary answer."""
    assert register(client).status_code == 202
    monkeypatch.setattr(identity, "find_user_by_email", lambda session, email: None)
    response = register(client, full_name="Second")
    assert response.status_code == 202 and response.json() == ACCEPTED
    assert count(UserAccount) == 1 and len(token_rows()) == 1
    assert account().full_name == "New Person"


@pytest.mark.parametrize("password, message", [
    ("short-pass1", "Password must be at least 12 characters."),
    ("é" * 64 + "x" * 65, "Password must be at most 128 characters."),  # 129 characters
    (" " * 12, "This password is too common or easy to guess. Choose a different one."),
    ("New.Person@Example.com", "Password must not be based on WOLVSTREET, your email address or your name."),
])
def test_passwords_outside_the_policy_are_rejected(client, password, message):
    response = register(client, password=password)
    assert response.status_code == 422
    assert response.json() == {"detail": message}
    assert count(UserAccount) == 0 and token_rows() == []


def test_minimum_policy_passwords_are_accepted(client):
    assert register(client, password="tulip-orbit7").status_code == 202  # 12 characters
    # 128 characters and well over bcrypt's old 72-byte limit: accepted, not truncated.
    assert register(client, email="long@example.com", password="é" * 64 + "tulip-orbit7" * 5 + "q" * 4).status_code == 202


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": PASSWORD, "full_name": "X"},
    {"email": "someone@example.invalid", "password": PASSWORD, "full_name": "X"},
    {"email": "x@example.com", "password": PASSWORD, "full_name": ""},
    {"email": "x@example.com", "password": PASSWORD, "full_name": "   "},
    {"email": "x@example.com", "password": PASSWORD},
    {"email": "x@example.com", "password": "p" * 257, "full_name": "X"},
])
def test_malformed_registrations_are_rejected_without_creating_anything(client, body):
    assert client.post(REGISTER, json=body).status_code == 422
    assert count(UserAccount) == 0 and token_rows() == []


@pytest.mark.parametrize("extra", [{"roles": ["admin"]}, {"status": "active"}, {"email_verified_at": "2026-01-01T00:00:00"}])
def test_registration_cannot_request_roles_status_or_verification(client, extra):
    assert register(client, **extra).status_code == 422
    assert count(UserAccount) == 0


def test_registration_and_verification_grant_no_privileged_role_or_product_membership(client):
    register(client)
    assert account().roles == set()
    with Session(engine) as session:
        token = issue_email_verification_token(session, account())
        session.commit()
    assert client.post(VERIFY, json={"token": token}).status_code == 200
    assert account().roles == set()
    with Session(engine) as session:
        assert session.exec(select(UserRole.role)).all() == []
    assert count(AcademyParticipant) == 0
    tables = {table for table in inspect(engine).get_table_names()
              if table not in {"useraccount", "userrole", "email_verification_token"}}
    with engine.connect() as connection:  # no product (Academy, ...) table gained a row
        assert {table: connection.execute(text(f'SELECT count(*) FROM "{table}"')).scalar_one() for table in tables} == \
            dict.fromkeys(tables, 0)


# --- Authentication before and after verification ---------------------------------


def test_an_unverified_account_cannot_authenticate_by_any_route(client):
    """D-45: the correct password on a PENDING_VERIFICATION identity is told
    to verify its email; no session is created. A wrong password stays the
    generic failure."""
    register(client)
    pending = login(client)
    assert pending.status_code == 403 and pending.json()["detail"]["code"] == EMAIL_VERIFICATION_REQUIRED
    assert "set-cookie" not in pending.headers
    assert login(client, password="not-the-password").json() == REJECTED_LOGIN
    with Session(engine) as session:
        with pytest.raises(EmailVerificationRequired):
            verify_login(session, "new.person@example.com", PASSWORD)
        assert session.exec(select(func.count()).select_from(AuthSession)).one() == 0
    with pytest.raises(SessionNotCreated):  # not even the session service will create one
        session_for(engine, account().id)


def test_verification_consumes_the_token_and_allows_sign_in(client):
    token = register_with_token()
    response = client.post(VERIFY, json={"token": token})
    assert response.status_code == 200
    assert response.json() == {"email_verified": True}
    user = account()
    assert user.email_verified_at is not None and user.can_authenticate
    assert user.status == AccountStatus.ACTIVE
    [row] = token_rows()
    assert row.consumed_at == user.email_verified_at
    me = client.get("/api/v1/auth/me", headers=session_cookie(login(client)))
    assert me.json() == {"id": str(user.id), "email": "new.person@example.com", "full_name": "New Person",
                         "status": "active", "roles": []}


def test_a_deactivated_account_cannot_authenticate_even_after_verification(client):
    token = register_with_token()
    assert client.post(VERIFY, json={"token": token}).status_code == 200
    signed_in = session_cookie(login(client))
    with Session(engine) as session:
        session.get(UserAccount, account().id).status = AccountStatus.DEACTIVATED
        session.commit()
    assert login(client).json() == REJECTED_LOGIN
    assert client.get("/api/v1/auth/me", headers=signed_in).status_code == 401


def test_verifying_a_deactivated_account_does_not_enable_it(client):
    token = register_with_token()
    with Session(engine) as session:
        session.get(UserAccount, account().id).status = AccountStatus.DEACTIVATED
        session.commit()
    assert client.post(VERIFY, json={"token": token}).status_code == 200
    assert account().status == AccountStatus.DEACTIVATED and account().email_verified
    assert login(client).json() == REJECTED_LOGIN


# --- Token failures -----------------------------------------------------------------


def test_expired_tokens_fail_safely(client):
    register(client)
    with Session(engine) as session:
        expired = issue_email_verification_token(session, account(), now=utc_now_naive() - EMAIL_VERIFICATION_TTL)
        session.commit()
    response = client.post(VERIFY, json={"token": expired})
    assert response.status_code == 400 and response.json() == REJECTED_TOKEN
    assert account().email_verified_at is None and token_rows()[0].consumed_at is None
    assert login(client).json()["detail"]["code"] == EMAIL_VERIFICATION_REQUIRED


@pytest.mark.parametrize("token, status_code", [("not-a-real-token", 400), ("x" * 128, 400), ("", 422), ("x" * 129, 422)])
def test_invalid_tokens_fail_safely(client, token, status_code):
    register(client)
    response = client.post(VERIFY, json={"token": token})
    assert response.status_code == status_code
    if status_code == 400:
        assert response.json() == REJECTED_TOKEN
    assert account().email_verified_at is None


def test_a_consumed_token_cannot_be_replayed(client):
    token = register_with_token()
    assert client.post(VERIFY, json={"token": token}).status_code == 200
    verified_at = account().email_verified_at
    replay = client.post(VERIFY, json={"token": token})
    assert replay.status_code == 400 and replay.json() == REJECTED_TOKEN
    assert account().email_verified_at == verified_at
    with Session(engine) as session:
        with pytest.raises(EmailVerificationFailed):
            verify_email(session, token)


def test_a_token_verifies_only_the_account_it_was_issued_for(client):
    first = register_with_token("first@example.com")
    register_with_token("second@example.com")
    assert client.post(VERIFY, json={"token": first, "email": "second@example.com"}).status_code == 422
    assert client.post(VERIFY, json={"token": first}).status_code == 200
    assert account("first@example.com").email_verified
    assert not account("second@example.com").email_verified
    assert login(client, "second@example.com").json()["detail"]["code"] == EMAIL_VERIFICATION_REQUIRED
    assert login(client, "first@example.com").status_code == 204


def test_issuing_a_new_token_withdraws_the_previous_one(client):
    old = register_with_token()
    with Session(engine) as session:
        new = issue_email_verification_token(session, account())
        session.commit()
    assert client.post(VERIFY, json={"token": old}).json() == REJECTED_TOKEN
    assert client.post(VERIFY, json={"token": new}).status_code == 200


# --- Secrets and transactions -------------------------------------------------------


def test_the_verification_secret_is_stored_only_as_a_digest(client):
    token = register_with_token()
    [row] = token_rows()
    assert row.token_hash == hashlib.sha256(token.encode()).hexdigest() != token
    assert len(token) >= 43  # 32 random bytes, URL-safe base64
    with engine.connect() as connection:
        for table in inspect(engine).get_table_names():
            for values in connection.execute(text(f'SELECT * FROM "{table}"')):
                assert not any(token in str(value) for value in values), table


def test_the_verification_secret_is_never_returned_or_logged(client, monkeypatch, caplog):
    secret = "known-verification-secret-for-this-test-only"
    monkeypatch.setattr(identity.secrets, "token_urlsafe", lambda nbytes: secret)
    caplog.set_level("DEBUG")
    response = register(client)
    assert response.status_code == 202 and response.json() == ACCEPTED
    assert secret not in response.text and secret not in str(response.headers)
    verified = client.post(VERIFY, json={"token": secret})
    assert verified.status_code == 200 and secret not in verified.text
    assert secret not in caplog.text and PASSWORD not in caplog.text
    assert "hashed_password" not in response.text and str(account().id) not in response.text


def test_a_failed_registration_leaves_no_partial_identity(client, monkeypatch):
    def fail(session, user, **kwargs):
        raise RuntimeError("token store unavailable")

    monkeypatch.setattr(identity, "issue_email_verification_token", fail)
    response = register(client)
    assert response.status_code == 500
    assert "token store" not in response.text
    assert count(UserAccount) == 0 and count(UserRole) == 0 and token_rows() == []

    monkeypatch.undo()
    with Session(engine) as session:  # a staged registration that is rolled back leaves nothing either
        register_account(session, email="staged@example.com", password=PASSWORD, full_name="Staged")
        session.flush()
        session.rollback()
    assert count(UserAccount) == 0 and count(UserRole) == 0 and token_rows() == []
    assert register(client).status_code == 202 and count(UserAccount) == 1


def test_a_failed_verification_writes_nothing(client):
    register(client)
    with Session(engine) as session:
        expired = issue_email_verification_token(session, account(), now=utc_now_naive() - timedelta(days=2))
        session.commit()
        with pytest.raises(EmailVerificationFailed):
            verify_email(session, expired)
        assert not session.dirty and not session.new
