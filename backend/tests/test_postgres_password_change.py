"""Phase 03C races against real PostgreSQL (opt-in, like the other
test_postgres_*.py modules): authenticated password change on the
serialization anchor (D-29, D-36, D-39) and its current-password throttle
(D-41 pattern).

Ordering is made deterministic as in test_postgres_auth_cutover.py: one
transaction holds the identity lock open, the other runs in a thread, and the
test waits until PostgreSQL reports the thread's backend waiting on a lock
before the first commits.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os

import pytest
from sqlmodel import Session

from app.core.config import get_settings
from app.core.passwords import verify_password
from app.core.session_cookie import SESSION_COOKIE_NAME
from app.models import LoginThrottle, UserAccount
from app.services.auth_sessions import SessionNotCreated, session_token_digest
from app.services.identity import apply_password_change, establish_session, prepare_password_change, verify_login
from app.services.login_throttle import password_change_throttle_key, record_password_change_attempt
from tests.auth_helpers import cookie, login, session_for
from tests.test_postgres_auth_cutover import (  # noqa: F401 -- fixtures
    PASSWORD,
    WAIT,
    engine,
    executor,
    http,
    make_user,
    old_session,
    sessions_of,
    wait_until_something_blocks,
)


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL password change tests.")

NEW_PASSWORD = "lantern-orchard-gravel"
CHANGE = "/api/v1/auth/change-password"


def change(client, headers, current=PASSWORD, new=NEW_PASSWORD):
    return client.post(CHANGE, json={"current_password": current, "new_password": new}, headers=headers)


def active(engine, user_id):
    return [row for row in sessions_of(engine, user_id) if row.revoked_at is None]


def stored_hash(engine, user_id) -> str:
    with Session(engine) as session:
        return session.get(UserAccount, user_id).hashed_password


def session_id_of(engine, user_id, headers: dict):
    digest = session_token_digest(headers["Cookie"].split("=", 1)[1])
    return next(row.id for row in sessions_of(engine, user_id) if row.token_hash == digest)


def hold_password_change(engine, user_id, session_id, new_password="an-other-new-passphrase"):
    """A password change staged on the anchor and left uncommitted: the
    caller's transaction holds the identity FOR UPDATE."""
    tx = Session(engine)
    prepared = prepare_password_change(tx, user_id, PASSWORD, new_password)
    issued = apply_password_change(tx, prepared, current_session_id=session_id)
    return tx, issued


def test_http_password_change_revokes_every_session_and_keeps_exactly_one(engine, http):
    user_id, _ = make_user(engine)
    browsers = [old_session(engine, user_id) for _ in range(3)]
    response = change(http(), browsers[0])
    assert response.status_code == 204
    new_headers = cookie(response.cookies[SESSION_COOKIE_NAME])
    [survivor] = active(engine, user_id)
    assert len(sessions_of(engine, user_id)) == 4
    assert http().get("/api/v1/auth/me", headers=new_headers).status_code == 200
    assert all(http().get("/api/v1/auth/me", headers=old).status_code == 401 for old in browsers)
    assert {row.revoked_reason for row in sessions_of(engine, user_id) if row.id != survivor.id} == {"PASSWORD_CHANGE"}


def test_a_login_waits_for_an_inflight_password_change_and_is_refused(engine, executor, http):
    """Password change vs session creation: the login's FOR SHARE re-read
    waits for the change's FOR UPDATE, then sees a different credential."""
    user_id, email = make_user(engine)
    old_session(engine, user_id)
    [current] = sessions_of(engine, user_id)
    tx, issued = hold_password_change(engine, user_id, current.id)
    try:
        future = executor.submit(lambda: login(http(), email, PASSWORD))  # the old password, verified before the lock
        wait_until_something_blocks(engine)
        tx.commit()
    finally:
        tx.close()
    response = future.result(timeout=WAIT)
    assert response.status_code == 401 and "set-cookie" not in response.headers
    assert [row.id for row in active(engine, user_id)] == [issued.session_id]


def test_a_password_change_waits_for_an_inflight_login_then_revokes_its_session(engine, executor, http):
    """Session creation first: the change waits for the login's share lock,
    then revokes the session the login created. Exactly one survives."""
    user_id, email = make_user(engine)
    headers = old_session(engine, user_id)
    with Session(engine) as login_tx:
        verified = verify_login(login_tx, email, PASSWORD)
        establish_session(login_tx, verified)  # FOR SHARE held, session inserted, not committed
        future = executor.submit(lambda: change(http(), headers))
        wait_until_something_blocks(engine)
        login_tx.commit()
    response = future.result(timeout=WAIT)
    assert response.status_code == 204
    [survivor] = active(engine, user_id)
    assert len(sessions_of(engine, user_id)) == 3  # the old one, the login's, and the change's
    assert http().get("/api/v1/auth/me", headers=cookie(response.cookies[SESSION_COOKIE_NAME])).status_code == 200


def test_concurrent_password_changes_leave_one_credential_and_one_session(engine, executor, http):
    """The second change (from another browser) verified the old credential
    before the lock; once the first commits, its re-check refuses it. Fresh
    sessions, so the second request's renewal does not wait first."""
    user_id, _ = make_user(engine)
    first_browser, second_browser = session_for(engine, user_id), session_for(engine, user_id)
    tx, issued = hold_password_change(engine, user_id, session_id_of(engine, user_id, first_browser))
    try:
        future = executor.submit(lambda: change(http(), second_browser))
        wait_until_something_blocks(engine)
        tx.commit()
    finally:
        tx.close()
    response = future.result(timeout=WAIT)
    assert response.status_code == 401 and "set-cookie" not in response.headers
    assert [row.id for row in active(engine, user_id)] == [issued.session_id]
    assert verify_password("an-other-new-passphrase", stored_hash(engine, user_id))
    assert http().get("/api/v1/auth/me", headers=second_browser).status_code == 401


def test_a_request_on_another_session_after_the_change_is_unauthenticated(engine, executor, http):
    """Password change vs another authenticated session: a request resolved
    before the change committed is ordered before it; the session stays
    revoked and the next request is 401."""
    user_id, _ = make_user(engine)
    changing, other = old_session(engine, user_id), old_session(engine, user_id)
    tx, _ = hold_password_change(engine, user_id, session_id_of(engine, user_id, changing))
    try:
        future = executor.submit(lambda: http().get("/api/v1/auth/me", headers=other))
        wait_until_something_blocks(engine)  # its renewal waits for the revocation's row lock
        tx.commit()
    finally:
        tx.close()
    assert future.result(timeout=WAIT).status_code == 200
    assert http().get("/api/v1/auth/me", headers=other).status_code == 401
    assert http().get("/api/v1/auth/me", headers=changing).status_code == 401
    assert len(active(engine, user_id)) == 1


def test_the_throttle_and_verification_never_wait_for_the_identity_lock(engine, executor):
    user_id, _ = make_user(engine)
    old_session(engine, user_id)
    [current] = sessions_of(engine, user_id)
    tx, _ = hold_password_change(engine, user_id, current.id)
    try:
        def count_and_prepare():
            with Session(engine) as session:
                record_password_change_attempt(session, user_id=user_id)
                session.commit()
                return prepare_password_change(session, user_id, PASSWORD, NEW_PASSWORD)

        prepared = executor.submit(count_and_prepare).result(timeout=WAIT)  # no waiting on the lock
        assert prepared.user_id == user_id
    finally:
        tx.rollback()
        tx.close()


def test_concurrent_current_password_checks_never_lose_a_count(engine, executor):
    user_id, _ = make_user(engine)
    settings = get_settings().model_copy(update={"PASSWORD_CHANGE_THROTTLE_MAX_ATTEMPTS": 5})

    def attempt(_):
        with Session(engine) as session:
            decision = record_password_change_attempt(session, user_id=user_id, settings=settings)
            session.commit()
            return decision.allowed

    allowed = list(executor.map(attempt, range(16)))
    assert allowed.count(True) == 5  # exactly the limit got through, whatever the interleaving
    with Session(engine) as session:
        row = session.get(LoginThrottle, password_change_throttle_key(settings, user_id=user_id))
        assert row.attempts == 16


def test_a_session_created_with_the_old_credential_cannot_outlive_the_change(engine):
    """Directly at the service boundary: a login verified against the old
    credential, establishing after the change committed, is refused."""
    user_id, email = make_user(engine)
    old_session(engine, user_id)
    [current] = sessions_of(engine, user_id)
    with Session(engine) as session:
        verified = verify_login(session, email, PASSWORD)
    tx, _ = hold_password_change(engine, user_id, current.id)
    tx.commit()
    tx.close()
    with Session(engine) as session, pytest.raises(SessionNotCreated):
        establish_session(session, verified)
