"""Browser-session helpers for API tests (Phase 03B).

The API is driven as a same-origin browser on the application host
(APP_ORIGIN, tests/conftest.py): requests carry ``Origin`` and
``Sec-Fetch-Site: same-origin`` and go to that host, so the Origin / Fetch
Metadata guard and the host-authority check pass. Sessions are either created
by the real login route (``sign_in``) or directly through the session service
(``session_for``) when a test is about something else.
"""
import uuid
from datetime import datetime
from typing import Optional

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import get_settings
from app.core.session_cookie import SESSION_COOKIE_NAME
from app.models import UserAccount
from app.services.auth_sessions import create_session

APP_ORIGIN = get_settings().APP_ORIGIN
SAME_ORIGIN = {"Origin": APP_ORIGIN, "Sec-Fetch-Site": "same-origin"}
LOGIN = "/api/v1/auth/login"
LOGOUT = "/api/v1/auth/logout"
ME = "/api/v1/auth/me"

# The browser error contract's generic answers (Issue #94), written out
# literally so a change to the wire format fails here.
INVALID_CREDENTIALS = {"detail": {"code": "invalid_credentials", "message": "Incorrect email or password."}}
AUTHENTICATION_REQUIRED = {"detail": {"code": "authentication_required", "message": "Authentication required."}}


def app_client(application: Optional[FastAPI] = None, **kwargs) -> TestClient:
    """A browser on the application origin. Its cookie jar keeps what login
    sets (the base URL is HTTPS, so the Secure cookie is stored)."""
    from app.main import app
    return TestClient(application or app, base_url=APP_ORIGIN, headers=SAME_ORIGIN, **kwargs)


def cookie(token: str) -> dict:
    return {"Cookie": f"{SESSION_COOKIE_NAME}={token}"}


def session_for(engine, user_id: uuid.UUID, *, now: Optional[datetime] = None) -> dict:
    """Cookie headers for a new session of ``user_id``, created as login
    would after verifying the password."""
    with Session(engine) as session:
        verified_hash = session.get(UserAccount, user_id).hashed_password
        issued = create_session(session, user_id=user_id, verified_password_hash=verified_hash, now=now)
        session.commit()
    return cookie(issued.token)


def login(client: TestClient, email: str, password: str, **kwargs):
    return client.post(LOGIN, json={"email": email, "password": password}, **kwargs)


def sign_in(client: TestClient, email: str, password: str) -> dict:
    """Log in through the API and return the session cookie as explicit
    headers, leaving the client's cookie jar empty so later requests carry
    only what the test passes."""
    response = login(client, email, password)
    assert response.status_code == 204, response.text
    token = response.cookies.get(SESSION_COOKIE_NAME)
    assert token
    client.cookies.clear()
    return cookie(token)
