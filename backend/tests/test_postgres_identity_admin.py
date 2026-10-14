"""ADMIN identity lifecycle races against real PostgreSQL (G-3A, Issue #140;
opt-in, like the other test_postgres_*.py modules).

An action locks both identity rows in ascending id order -- the actor
FOR SHARE, the target FOR UPDATE -- and re-checks the actor under its lock
(app/services/identity.py). Covered here: two administrators acting on one
target, suspension against login in both orders, the actor losing ADMIN or
being suspended while its request is in flight, the target gaining ADMIN
while an action is in flight, and two administrators acting on each other
without deadlocking.

Ordering is made deterministic as in test_postgres_auth_cutover.py: one
transaction holds its locks open, the other runs in a thread, and the test
waits until PostgreSQL reports the thread's backend waiting on a lock before
the first commits.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os
import time

import pytest
from sqlmodel import Session, select

from app.models import AccountStatus, IdentityRole, SessionRevocationReason, UserAccount
from app.services.auth_sessions import lock_identity, revoke_all_sessions
from app.services.identity import (
    admin_suspend_identity,
    establish_session,
    grant_role,
    revoke_role,
    suspend_identity,
    verify_login,
)
from tests.auth_helpers import login, session_for
from tests.test_postgres_auth_cutover import (  # noqa: F401 -- fixtures
    PASSWORD,
    WAIT,
    blocked_backends,
    engine,
    executor,
    http,
    make_user,
    sessions_of,
    wait_until_something_blocks,
)


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL,
                                reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL identity admin tests.")

BASE = "/api/v1/admin/identities"


def status_of(engine, user_id) -> AccountStatus:
    with Session(engine) as session:
        return session.get(UserAccount, user_id).status


def admin(engine):
    admin_id, _ = make_user(engine, IdentityRole.ADMIN)
    return admin_id, session_for(engine, admin_id)


def session_of(engine, user_id):
    """The id of the identity's one session (``admin`` creates it)."""
    [row] = sessions_of(engine, user_id)
    return row.id


def act(http, user_id, headers, action="suspend"):
    return http().post(f"{BASE}/{user_id}/{action}", headers=headers)


def code(response) -> str:
    return response.json()["detail"]["code"]


def wait_until_blocked(engine, count) -> None:
    deadline = time.monotonic() + WAIT
    while time.monotonic() < deadline:
        if len(blocked_backends(engine)) >= count:
            return
        time.sleep(0.005)
    raise AssertionError(f"fewer than {count} backends ever waited on a lock")


# --- Two administrators, one target ---------------------------------------------------------

def test_a_second_admin_waits_for_the_first_and_gets_a_conflict(engine, executor, http):
    target, _ = make_user(engine)
    first, _ = admin(engine)
    _, second_headers = admin(engine)
    with Session(engine) as tx:
        admin_suspend_identity(tx, actor_id=first, actor_session_id=session_of(engine, first), target_id=target)
        future = executor.submit(act, http, target, second_headers)
        wait_until_something_blocks(engine)
        assert not future.done()
        tx.commit()
    response = future.result(timeout=WAIT)
    assert (response.status_code, code(response)) == (409, "identity_invalid_transition")
    assert status_of(engine, target) == AccountStatus.SUSPENDED


def test_simultaneous_admins_suspend_a_target_exactly_once(engine, executor, http):
    target, _ = make_user(engine)
    for _ in range(3):
        session_for(engine, target)
    headers = [admin(engine)[1] for _ in range(6)]
    responses = list(executor.map(lambda h: act(http, target, h), headers))
    assert sorted(response.status_code for response in responses) == [200] + [409] * 5
    assert {code(response) for response in responses if response.status_code == 409} == {"identity_invalid_transition"}
    assert status_of(engine, target) == AccountStatus.SUSPENDED
    assert {row.revoked_reason for row in sessions_of(engine, target)} == {SessionRevocationReason.SUSPENDED.value}


# --- Suspension against login -----------------------------------------------------------------

def test_a_login_waits_for_an_inflight_admin_suspension_and_gets_nothing(engine, executor, http):
    target, email = make_user(engine)
    admin_id, _ = admin(engine)
    with Session(engine) as tx:
        admin_suspend_identity(tx, actor_id=admin_id, actor_session_id=session_of(engine, admin_id),
                               target_id=target)
        future = executor.submit(lambda: login(http(), email, PASSWORD))
        wait_until_something_blocks(engine)
        tx.commit()
    response = future.result(timeout=WAIT)
    assert response.status_code == 401 and "set-cookie" not in response.headers
    assert sessions_of(engine, target) == []


def test_a_suspension_waits_for_an_inflight_login_and_revokes_its_session(engine, executor, http):
    target, email = make_user(engine)
    _, headers = admin(engine)
    with Session(engine) as login_tx:
        verified = verify_login(login_tx, email, PASSWORD)
        login_tx.commit()
        establish_session(login_tx, verified)  # holds the identity FOR SHARE, uncommitted
        future = executor.submit(act, http, target, headers)
        wait_until_something_blocks(engine)
        login_tx.commit()
    response = future.result(timeout=WAIT)
    assert (response.status_code, response.json()["status"]) == (200, "suspended")
    [row] = sessions_of(engine, target)
    assert row.revoked_reason == SessionRevocationReason.SUSPENDED.value


# --- The acting identity changes while its request is in flight ------------------------------

def test_an_admin_whose_role_is_removed_meanwhile_is_refused(engine, executor, http):
    """The request resolved its session with ADMIN; the removal commits while
    the action waits on the actor's row; the action re-reads and refuses.
    Removing ADMIN also revokes the actor's sessions (D-36), so the refusal
    is the session's 401, as the actor's next request would get."""
    target, _ = make_user(engine)
    admin_id, headers = admin(engine)
    with Session(engine) as tx:
        revoke_role(tx, tx.get(UserAccount, admin_id), IdentityRole.ADMIN)
        future = executor.submit(act, http, target, headers)
        wait_until_something_blocks(engine)
        tx.commit()
    response = future.result(timeout=WAIT)
    assert (response.status_code, code(response)) == (401, "authentication_required")
    assert status_of(engine, target) == AccountStatus.ACTIVE
    assert sessions_of(engine, target) == []


def test_an_admin_suspended_meanwhile_is_refused(engine, executor, http):
    target, _ = make_user(engine)
    admin_id, headers = admin(engine)
    with Session(engine) as tx:
        suspend_identity(tx, admin_id)
        future = executor.submit(act, http, target, headers)
        wait_until_something_blocks(engine)
        tx.commit()
    response = future.result(timeout=WAIT)
    assert (response.status_code, code(response)) == (401, "authentication_required")
    assert status_of(engine, target) == AccountStatus.ACTIVE


def test_an_admin_whose_password_is_reset_meanwhile_is_refused(engine, executor, http):
    """A reset (or change) of the actor's password revokes its sessions under
    the actor's row lock; the action waits for it and finds its own session
    revoked: a stolen admin session is cut off even mid-request."""
    target, _ = make_user(engine)
    admin_id, headers = admin(engine)
    with Session(engine) as tx:
        lock_identity(tx, admin_id)
        revoke_all_sessions(tx, admin_id, SessionRevocationReason.PASSWORD_RESET)
        future = executor.submit(act, http, target, headers)
        wait_until_something_blocks(engine)
        tx.commit()
    response = future.result(timeout=WAIT)
    assert (response.status_code, code(response)) == (401, "authentication_required")
    assert status_of(engine, target) == AccountStatus.ACTIVE


def test_the_acting_admins_own_inflight_login_does_not_block_the_action(engine, executor, http):
    """Login holds the actor FOR SHARE; so does the action: they coexist."""
    target, _ = make_user(engine)
    admin_id, headers = admin(engine)
    with Session(engine) as with_email:
        email = with_email.get(UserAccount, admin_id).email
    with Session(engine) as login_tx:
        verified = verify_login(login_tx, email, PASSWORD)
        login_tx.commit()
        establish_session(login_tx, verified)  # the actor FOR SHARE, uncommitted
        response = executor.submit(act, http, target, headers).result(timeout=WAIT)
        login_tx.commit()
    assert (response.status_code, response.json()["status"]) == (200, "suspended")


def test_a_target_granted_admin_meanwhile_is_refused(engine, executor, http):
    target, _ = make_user(engine)
    _, headers = admin(engine)
    with Session(engine) as tx:
        grant_role(tx, tx.get(UserAccount, target), IdentityRole.ADMIN)
        future = executor.submit(act, http, target, headers)
        wait_until_something_blocks(engine)
        tx.commit()
    response = future.result(timeout=WAIT)
    assert (response.status_code, code(response)) == (409, "identity_admin_target")
    assert status_of(engine, target) == AccountStatus.ACTIVE


# --- Lock order ---------------------------------------------------------------------------------

@pytest.mark.parametrize("repeat", range(3))
def test_two_admins_acting_on_each_other_queue_instead_of_deadlocking(engine, executor, http, repeat):
    """Both requests are released at once from behind a lock on the lower-id
    row. Each takes the lower-id row first, so one waits for the other; with
    any other order each would hold one row and wait for the other's
    (a deadlock PostgreSQL resolves by failing one request with a 500)."""
    (a, a_headers), (b, b_headers) = admin(engine), admin(engine)
    with Session(engine) as gate:
        gate.exec(select(UserAccount).where(UserAccount.id == min(a, b)).with_for_update()).one()
        futures = [executor.submit(act, http, b, a_headers), executor.submit(act, http, a, b_headers)]
        wait_until_blocked(engine, 2)
        gate.rollback()
    for future in futures:
        response = future.result(timeout=WAIT)
        assert (response.status_code, code(response)) == (409, "identity_admin_target")
    assert status_of(engine, a) == status_of(engine, b) == AccountStatus.ACTIVE

