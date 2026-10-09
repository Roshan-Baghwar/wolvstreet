"""The browser/backend authentication contract surface (Issue #94).

What a browser on the application host can rely on: consent-version
discovery, the verification link it receives by email, stable error codes
whose generic answers stay identical across causes, and validation errors
that never echo what was submitted.

Each code's individual paths are also pinned where their behaviour is
tested (test_auth.py, test_identity_registration.py, test_password_change.py,
test_verification_resend.py, test_login_throttle.py); this module asserts the
contract across them.
"""
from datetime import timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.config import get_settings
from app.core.deps import get_session
from app.core.time import utc_now_naive
from app.main import app
from app.models import AccountStatus, UserAccount
from app.services import identity as identity_service
from app.services.identity import RegistrationError, create_user, prepare_registration, suspend_identity
from app.services.security_email_delivery import build_verification_email, verification_link
from tests.auth_helpers import APP_ORIGIN, INVALID_CREDENTIALS, app_client, session_for
from tests.identity_helpers import issue_verification_token


TERMS_URL = "/api/v1/auth/registration-terms"
REGISTER, VERIFY, LOGIN, RESEND = ("/api/v1/auth/register", "/api/v1/auth/verify-email", "/api/v1/auth/login",
                                   "/api/v1/auth/resend-verification")
TERMS, PRIVACY = "terms-test-1", "privacy-test-1"  # tests/conftest.py
PASSWORD = "a-long-enough-passphrase"
SECRET = "do-not-echo-this-secret-value"
VERIFICATION_FAILED = {"detail": {"code": "verification_failed",
                                  "message": "Invalid or expired verification link, or incorrect password."}}

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database(monkeypatch):
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = override_get_session
    settings = get_settings()
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1000)
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return app_client()


def register(client, email="new.person@example.com", password=PASSWORD, full_name="New Person", **extra):
    body = {"email": email, "password": password, "full_name": full_name,
            "accepted_terms_of_service_version": TERMS, "accepted_privacy_policy_version": PRIVACY, **extra}
    return client.post(REGISTER, json=body)


def user_id_of(email):
    with Session(engine) as session:
        return session.exec(select(UserAccount.id).where(UserAccount.email == email)).one()


def token_for(email, **kwargs):
    with Session(engine) as session:
        token = issue_verification_token(session, user_id_of(email), **kwargs)
        session.commit()
        return token


# --- Consent-version discovery ----------------------------------------------------------

def test_registration_terms_are_the_published_versions_and_nothing_else(client):
    response = client.get(TERMS_URL)
    assert response.status_code == 200
    assert response.json() == {"terms_of_service_version": TERMS, "privacy_policy_version": PRIVACY}
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers


def test_the_discovered_versions_are_exactly_what_registration_accepts(client):
    versions = client.get(TERMS_URL).json()
    response = client.post(REGISTER, json={"email": "new.person@example.com", "password": PASSWORD,
                                           "full_name": "New Person",
                                           "accepted_terms_of_service_version": versions["terms_of_service_version"],
                                           "accepted_privacy_policy_version": versions["privacy_policy_version"]})
    assert response.status_code == 202


@pytest.mark.parametrize("unpublished", ["TERMS_OF_SERVICE_VERSION", "PRIVACY_POLICY_VERSION"])
def test_registration_terms_fail_closed_while_a_version_is_unpublished(client, monkeypatch, unpublished):
    monkeypatch.setattr(get_settings(), unpublished, "")
    response = client.get(TERMS_URL)
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "registration_unavailable",
                                          "message": "Registration is not available yet."}}
    assert response.headers["cache-control"] == "no-store"
    # Registration itself refuses too, with the input-only consent code.
    refused = register(client)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "consent_version_mismatch"


# --- The verification link --------------------------------------------------------------

def test_the_verification_link_is_the_application_route_with_the_token_in_the_fragment():
    assert verification_link("tok-en_1") == f"{APP_ORIGIN}/auth/verify#token=tok-en_1"
    message = build_verification_email("person@example.com", "tok-en_1")
    assert message.action_url == f"{APP_ORIGIN}/auth/verify#token=tok-en_1"
    assert f"{APP_ORIGIN}/auth/verify#token=tok-en_1\n" in message.text_body
    assert "/verify-email" not in message.text_body


# --- Stable codes -------------------------------------------------------------------------

@pytest.mark.parametrize("body, code", [
    ({"full_name": "   "}, "invalid_full_name"),
    ({"accepted_privacy_policy_version": "privacy-test-0"}, "consent_version_mismatch"),
    ({"password": "short-pass1"}, "password_rejected"),
])
def test_registration_refusals_carry_an_input_only_code(client, body, code):
    response = register(client, **body)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert set(detail) == {"code", "message"} and detail["code"] == code and detail["message"]


def test_an_address_the_schema_let_through_but_the_service_refuses_is_invalid_email():
    # The request schema validates addresses the same way, so over HTTP this
    # is defence in depth; the code is still part of the contract.
    with pytest.raises(RegistrationError) as refused:
        prepare_registration(email="someone@example.invalid", password=PASSWORD, full_name="New Person",
                             accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    assert refused.value.code == "invalid_email"


def test_an_unhandled_failure_is_a_coded_500(client):
    def failing():
        raise RuntimeError("database unavailable: postgresql://user:secret@host")
        yield  # pragma: no cover

    app.dependency_overrides[get_session] = failing
    response = client.post(RESEND, json={"email": "person@example.com"})
    assert response.status_code == 500
    assert response.json() == {"detail": {"code": "internal_error",
                                          "message": "An unexpected server error occurred. Please try again."}}
    assert "secret" not in response.text


# --- Generic answers are byte-identical across causes ----------------------------------------

def test_every_failed_sign_in_is_the_same_bytes(client, monkeypatch):
    with Session(engine) as session:
        for email, status in [("person@example.com", AccountStatus.ACTIVE), ("raced@example.com", AccountStatus.ACTIVE),
                              ("suspended@example.com", AccountStatus.SUSPENDED),
                              ("deactivated@example.com", AccountStatus.DEACTIVATED)]:
            user = create_user(session, email=email, password=PASSWORD, full_name="Test Person", email_verified=True)
            user.status = status
        create_user(session, email="pending@example.com", password=PASSWORD, full_name="Test Person",
                    email_verified=False)
        session.commit()
    attempts = {
        "unknown": ("nobody@example.com", PASSWORD),
        "wrong_password": ("person@example.com", "not-the-password"),
        "suspended": ("suspended@example.com", PASSWORD),
        "deactivated": ("deactivated@example.com", PASSWORD),
        "pending_wrong_password": ("pending@example.com", "not-the-password"),
    }
    bodies = {}
    for case, (email, password) in attempts.items():
        response = client.post(LOGIN, json={"email": email, "password": password})
        bodies[case] = (response.status_code, response.content)

    # The identity is suspended between Argon2id and the session transaction.
    real_verify = identity_service.verify_credential

    def verify_then_suspend(password, stored):
        check = real_verify(password, stored)
        with Session(engine) as other:
            suspend_identity(other, user_id_of("raced@example.com"))
            other.commit()
        return check

    monkeypatch.setattr(identity_service, "verify_credential", verify_then_suspend)
    response = client.post(LOGIN, json={"email": "raced@example.com", "password": PASSWORD})
    bodies["identity_changed_during_sign_in"] = (response.status_code, response.content)

    assert len(set(bodies.values())) == 1, bodies
    assert response.status_code == 401 and response.json() == INVALID_CREDENTIALS


def test_every_failed_verification_is_the_same_bytes(client):
    register(client, email="pending@example.com")
    register(client, email="active@example.com")
    used = token_for("active@example.com")
    assert client.post(VERIFY, json={"token": used, "password": PASSWORD}).status_code == 200
    attempts = {
        "unknown_token": ("not-a-token", PASSWORD),
        "wrong_password": (token_for("pending@example.com"), "not-the-password"),
        "expired_token": (token_for("pending@example.com", now=utc_now_naive() - timedelta(hours=1)), PASSWORD),
        "consumed_token": (used, PASSWORD),
    }
    bodies = {case: client.post(VERIFY, json={"token": token, "password": password})
              for case, (token, password) in attempts.items()}
    replaced = token_for("pending@example.com")
    assert register(client, email="pending@example.com", password="a-different-passphrase").status_code == 202
    bodies["superseded_by_restart"] = client.post(VERIFY, json={"token": replaced, "password": PASSWORD})
    assert {(r.status_code, r.content) for r in bodies.values()} == {
        (400, bodies["unknown_token"].content)}
    assert bodies["unknown_token"].json() == VERIFICATION_FAILED


def test_registration_and_resend_answers_do_not_depend_on_the_account(client):
    register(client, email="pending@example.com")
    register(client, email="active@example.com")
    client.post(VERIFY, json={"token": token_for("active@example.com"), "password": PASSWORD})
    registrations = {register(client, email=email).content
                     for email in ("new@example.com", "pending@example.com", "active@example.com")}
    resends = {client.post(RESEND, json={"email": email}).content
               for email in ("unknown@example.com", "pending@example.com", "active@example.com")}
    assert len(registrations) == 1 and len(resends) == 1


# --- Validation errors never echo the submission ----------------------------------------------

@pytest.mark.parametrize("path, body", [
    (REGISTER, {"email": "x@example.com", "full_name": "X", "password": SECRET * 20,
                "accepted_terms_of_service_version": TERMS, "accepted_privacy_policy_version": PRIVACY}),
    (REGISTER, {"email": "x@example.com", "full_name": "X", "password": "p",
                "accepted_terms_of_service_version": TERMS, "accepted_privacy_policy_version": PRIVACY,
                "roles": SECRET}),
    (VERIFY, {"token": "t", "password": SECRET * 50}),
    (LOGIN, {"email": "x@example.com", "password": SECRET * 50}),
    (RESEND, {"email": SECRET}),
])
def test_validation_errors_keep_their_list_shape_without_the_submitted_values(client, path, body):
    assert_sanitized_validation_error(client.post(path, json=body))


def test_an_authenticated_request_body_is_not_echoed_either(client):
    with Session(engine) as session:
        user = create_user(session, email="person@example.com", password=PASSWORD, full_name="Test Person",
                           email_verified=True)
        session.commit()
        user_id = user.id
    response = client.post("/api/v1/auth/change-password", headers=session_for(engine, user_id),
                           json={"current_password": SECRET, "new_password": SECRET * 20, "extra": SECRET})
    assert_sanitized_validation_error(response)


def assert_sanitized_validation_error(response):
    assert response.status_code == 422
    errors = response.json()["detail"]
    assert isinstance(errors, list) and errors
    for error in errors:
        assert set(error) == {"type", "loc", "msg"}
    assert SECRET not in response.text


def test_validation_errors_still_say_where_and_why(client):
    response = client.post(LOGIN, json={"email": "x@example.com", "password": SECRET * 50})
    assert response.json() == {"detail": [{"type": "string_too_long", "loc": ["body", "password"],
                                           "msg": "String should have at most 1024 characters"}]}
