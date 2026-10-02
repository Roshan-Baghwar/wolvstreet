"""Session races against real PostgreSQL (opt-in, like test_postgres_migrations.py).

Each race runs two transactions on two connections. Ordering is made
deterministic without sleeps: the first transaction does its work and stays
open; the second runs in a thread, and the test waits until PostgreSQL
reports that thread's backend waiting on a lock (``pg_stat_activity``)
before the first commits. Orderings where one side finishes before the other
starts use the same separate connections, sequentially.

The serialization anchor is the ``UserAccount`` row (D-36, D-39): session
creation holds it ``FOR SHARE`` from the re-read to commit; credential, state
and ADMIN-role changes lock it ``FOR UPDATE`` and revoke sessions in the same
transaction.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os
import queue
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import create_engine, event, text
from sqlmodel import Session, select

from app.core.passwords import hash_password, verify_password
from app.core.time import utc_now_naive
from app.models import AccountStatus, AuthSession, IdentityRole, SessionRevocationReason, UserAccount
from app.services.auth_sessions import (
    SESSION_RETENTION,
    SessionNotCreated,
    create_session,
    delete_stale_sessions,
    generate_session_token,
    lock_identity,
    renew_session,
    resolve_session,
    revoke_all_sessions,
    revoke_session,
    session_token_digest,
)
from app.services.identity import create_user, deactivate_identity, grant_role, restore_identity, revoke_role, suspend_identity
from tests.test_postgres_migrations import temporary_database, upgrade_head


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL session tests.")

PASSWORD = "an-original-passphrase"
NEW_HASH = hash_password("a-replacement-passphrase")  # hashed before any lock, as the protocol requires
WAIT = 15  # seconds; a test that has to wait this long has deadlocked


@pytest.fixture(scope="module")
def engine():
    with temporary_database() as url:
        upgrade_head(url)
        # lock_timeout turns an unexpected deadlock-by-design into a failure instead of a hang.
        engine = create_engine(url, connect_args={"options": f"-c lock_timeout={WAIT * 1000}"})
        yield engine
        engine.dispose()


@pytest.fixture(scope="module")
def executor():
    with ThreadPoolExecutor(max_workers=2) as pool:
        yield pool


def make_user(engine, *roles) -> uuid.UUID:
    with Session(engine) as session:
        user = create_user(session, email=f"{uuid.uuid4().hex}@example.com", password=PASSWORD,
                           full_name="Person", roles=roles)
        session.commit()
        return user.id


def verify_outside_any_transaction(engine, user_id) -> str:
    """Step 1 of login: read the credential, close the transaction, then run
    Argon2id with no transaction (and no lock) open. Returns the verified hash."""
    with Session(engine) as session:
        stored = session.get(UserAccount, user_id).hashed_password
    assert verify_password(PASSWORD, stored)
    return stored


def login(session, user_id, verified_hash):
    return create_session(session, user_id=user_id, verified_password_hash=verified_hash)


def sessions_of(engine, user_id) -> list[AuthSession]:
    with Session(engine) as session:
        return session.exec(select(AuthSession).where(AuthSession.user_id == user_id)).all()


def resolves(engine, token, now=None) -> bool:
    with Session(engine) as session:
        return resolve_session(session, token, now=now) is not None


def in_background(engine, executor, operation):
    """Run ``operation(session)`` in a thread, in its own transaction on its
    own connection, committing if it returns. Returns (future, backend pid)."""
    started = queue.Queue()

    def run():
        with Session(engine) as session:
            started.put(session.execute(text("SELECT pg_backend_pid()")).scalar_one())
            result = operation(session)
            session.commit()
            return result

    future = executor.submit(run)
    return future, started.get(timeout=WAIT)


def wait_until_blocked(engine, pid) -> None:
    """Return once backend ``pid`` is waiting on a lock (polls the server's
    own report; never a fixed sleep)."""
    deadline = time.monotonic() + WAIT
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        while time.monotonic() < deadline:
            waiting = connection.execute(
                text("SELECT wait_event_type FROM pg_stat_activity WHERE pid = :pid"), {"pid": pid}).scalar()
            if waiting == "Lock":
                return
            time.sleep(0.005)
    raise AssertionError(f"backend {pid} never waited on a lock")


# --- Operations that invalidate authentication -------------------------------------

def change_password(session, user_id):
    user = lock_identity(session, user_id)
    user.hashed_password = NEW_HASH
    session.add(user)
    revoke_all_sessions(session, user_id, SessionRevocationReason.PASSWORD_CHANGE)


def reset_password(session, user_id):
    user = lock_identity(session, user_id)
    user.hashed_password = NEW_HASH
    session.add(user)
    revoke_all_sessions(session, user_id, SessionRevocationReason.PASSWORD_RESET)


def suspend(session, user_id):
    suspend_identity(session, user_id)


def deactivate(session, user_id):
    deactivate_identity(session, user_id)


def grant_admin(session, user_id):
    grant_role(session, session.get(UserAccount, user_id), IdentityRole.ADMIN)


def remove_admin(session, user_id):
    revoke_role(session, session.get(UserAccount, user_id), IdentityRole.ADMIN)


# operation, roles the identity starts with, revocation reason, whether a
# login that starts *after* the operation committed may still succeed
OPERATIONS = {
    "password-change": (change_password, (), "PASSWORD_CHANGE", False),
    "password-reset": (reset_password, (), "PASSWORD_RESET", False),
    "suspension": (suspend, (), "SUSPENDED", False),
    "deactivation": (deactivate, (), "DEACTIVATED", False),
    "admin-grant": (grant_admin, (), "PRIVILEGE_CHANGE", True),
    "admin-removal": (remove_admin, (IdentityRole.ADMIN,), "PRIVILEGE_CHANGE", True),
}


@pytest.mark.parametrize("name", OPERATIONS)
def test_change_committed_between_verification_and_lock(engine, name):
    """Login verified the password; the change commits; login then locks and
    re-reads. A credential or state change refuses the session. An ADMIN
    change does not invalidate the credential, so the session is created --
    after the change, so it already reflects the new privilege."""
    operation, roles, reason, login_still_allowed = OPERATIONS[name]
    user_id = make_user(engine, *roles)
    with Session(engine) as session:
        earlier = login(session, user_id, verify_outside_any_transaction(engine, user_id))
        session.commit()
    verified = verify_outside_any_transaction(engine, user_id)

    with Session(engine) as session:
        operation(session, user_id)
        session.commit()

    with Session(engine) as session:
        if login_still_allowed:
            issued = login(session, user_id, verified)
            session.commit()
            assert resolves(engine, issued.token)
        else:
            with pytest.raises(SessionNotCreated):
                login(session, user_id, verified)
            session.rollback()
    by_id = {row.id: row for row in sessions_of(engine, user_id)}
    assert by_id[earlier.session_id].revoked_reason == reason
    assert not resolves(engine, earlier.token)
    assert len(by_id) == (2 if login_still_allowed else 1)


@pytest.mark.parametrize("name", OPERATIONS)
def test_change_waits_for_an_inflight_login_and_revokes_its_session(engine, executor, name):
    """Login holds the identity FOR SHARE and has inserted its session; the
    change blocks on the anchor until login commits, then revokes the new
    session in its own transaction."""
    operation, roles, reason, _ = OPERATIONS[name]
    user_id = make_user(engine, *roles)
    verified = verify_outside_any_transaction(engine, user_id)

    with Session(engine) as login_tx:
        issued = login(login_tx, user_id, verified)
        future, pid = in_background(engine, executor, lambda session: operation(session, user_id))
        wait_until_blocked(engine, pid)
        login_tx.commit()
    future.result(timeout=WAIT)

    [row] = sessions_of(engine, user_id)
    assert row.id == issued.session_id and row.revoked_reason == reason
    assert not resolves(engine, issued.token)


@pytest.mark.parametrize("name", OPERATIONS)
def test_login_waits_for_an_inflight_change_and_sees_its_result(engine, executor, name):
    """The change holds the identity FOR UPDATE; login's re-read blocks until
    the change commits, then decides on the committed state."""
    operation, roles, _, login_still_allowed = OPERATIONS[name]
    user_id = make_user(engine, *roles)
    verified = verify_outside_any_transaction(engine, user_id)

    def attempt_login(session):
        try:
            return login(session, user_id, verified)
        except SessionNotCreated:
            return None

    with Session(engine) as change_tx:
        operation(change_tx, user_id)
        future, pid = in_background(engine, executor, attempt_login)
        wait_until_blocked(engine, pid)
        change_tx.commit()
    issued = future.result(timeout=WAIT)

    if login_still_allowed:
        assert issued is not None and resolves(engine, issued.token)
    else:
        assert issued is None and sessions_of(engine, user_id) == []


def test_admin_role_changes_lock_the_anchor_even_though_roles_live_in_userrole(engine, executor):
    """UserRole rows are not the UserAccount row: without the explicit lock an
    ADMIN grant would not wait for an in-flight login at all."""
    user_id = make_user(engine)
    verified = verify_outside_any_transaction(engine, user_id)
    with Session(engine) as login_tx:
        login(login_tx, user_id, verified)
        future, pid = in_background(engine, executor, lambda session: grant_admin(session, user_id))
        wait_until_blocked(engine, pid)  # the grant is genuinely serialised behind the login
        assert not future.done()
        login_tx.commit()
    future.result(timeout=WAIT)
    with Session(engine) as session:
        assert session.get(UserAccount, user_id).roles == {IdentityRole.ADMIN}


# --- Resolution vs ADMIN change (D-36) -------------------------------------------------

def resolve_interleaved(engine, executor, token, now, interleave):
    """Resolve ``token`` on connection A, pausing A right after its first SQL
    statement -- the point where, under READ COMMITTED, any *further*
    statement of the resolution would see a newer snapshot -- run
    ``interleave()`` to completion (B commits), then let A finish.

    Returns None, or the roles A's result would authorise with: both the
    resolution's own snapshot and the loaded identity's roles, read before A's
    session closes."""
    reached, release = threading.Event(), threading.Event()
    thread = {}

    def pause_after_first_statement(conn, cursor, statement, parameters, context, executemany):
        if threading.get_ident() == thread.get("id") and not reached.is_set():
            reached.set()
            assert release.wait(WAIT), "connection A was never released"

    def resolve():
        thread["id"] = threading.get_ident()
        with Session(engine) as session:
            resolved = resolve_session(session, token, now=now)
            if resolved is None:
                return None
            return {"snapshot": resolved.roles, "user": frozenset(resolved.user.roles)}

    event.listen(engine, "after_cursor_execute", pause_after_first_statement)
    try:
        future = executor.submit(resolve)
        assert reached.wait(WAIT), "resolution issued no statement"
        try:
            interleave()
        finally:
            release.set()
        return future.result(timeout=WAIT)
    finally:
        event.remove(engine, "after_cursor_execute", pause_after_first_statement)


def commit(engine, operation, user_id):
    with Session(engine) as session:
        operation(session, user_id)
        session.commit()


def test_a_concurrent_admin_grant_never_upgrades_an_old_session(engine, executor):
    """D-36: granting ADMIN revokes existing sessions. A resolution that read
    the session before the grant committed may still succeed -- it is ordered
    before the grant -- but only with the roles of that moment, never with
    ADMIN taken from after the grant."""
    user_id, issued = fresh_session(engine)
    result = resolve_interleaved(engine, executor, issued.token, utc_now_naive(),
                                 lambda: commit(engine, grant_admin, user_id))
    assert result is None or (IdentityRole.ADMIN not in result["snapshot"] and IdentityRole.ADMIN not in result["user"])
    [row] = sessions_of(engine, user_id)
    assert row.revoked_reason == "PRIVILEGE_CHANGE" and not resolves(engine, issued.token)


def test_a_concurrent_admin_removal_never_revives_an_idle_expired_admin_session(engine, executor):
    """An ADMIN session idle for 13 hours is expired (12-hour ADMIN idle
    timeout). Removing ADMIN revokes it. Combining the session row from
    before the removal with the roles from after it would judge it by the
    30-day idle timeout and accept it."""
    user_id = make_user(engine, IdentityRole.ADMIN)
    now = utc_now_naive()
    with Session(engine) as session:
        issued = create_session(session, user_id=user_id, now=now - timedelta(hours=13),
                                verified_password_hash=verify_outside_any_transaction(engine, user_id))
        session.commit()
    assert not resolves(engine, issued.token, now=now)
    result = resolve_interleaved(engine, executor, issued.token, now, lambda: commit(engine, remove_admin, user_id))
    assert result is None
    [row] = sessions_of(engine, user_id)
    assert row.revoked_reason == "PRIVILEGE_CHANGE"


# --- Renewal races ------------------------------------------------------------------

def fresh_session(engine):
    user_id = make_user(engine)
    with Session(engine) as session:
        issued = login(session, user_id, verify_outside_any_transaction(engine, user_id))
        session.commit()
    return user_id, issued


REVOCATIONS = {
    "logout": lambda session, user_id, issued: revoke_session(session, issued.session_id, SessionRevocationReason.LOGOUT),
    "revoke-all": lambda session, user_id, issued: revoke_all_sessions(session, user_id,
                                                                        SessionRevocationReason.SIGN_OUT_ALL),
}


@pytest.mark.parametrize("name", REVOCATIONS)
def test_renewal_after_a_committed_revocation_cannot_resurrect(engine, executor, name):
    user_id, issued = fresh_session(engine)
    later = utc_now_naive() + timedelta(minutes=10)
    with Session(engine) as revoke_tx:
        REVOCATIONS[name](revoke_tx, user_id, issued)
        future, pid = in_background(engine, executor, lambda session: renew_session(session, issued.session_id, now=later))
        wait_until_blocked(engine, pid)
        revoke_tx.commit()
    assert future.result(timeout=WAIT) is False  # re-evaluated against the committed revocation
    [row] = sessions_of(engine, user_id)
    assert row.revoked_at is not None and row.last_seen_at == row.created_at
    assert not resolves(engine, issued.token, now=later)


@pytest.mark.parametrize("name", REVOCATIONS)
def test_revocation_after_an_inflight_renewal_still_revokes(engine, executor, name):
    user_id, issued = fresh_session(engine)
    later = utc_now_naive() + timedelta(minutes=10)
    with Session(engine) as renew_tx:
        assert renew_session(renew_tx, issued.session_id, now=later)
        future, pid = in_background(engine, executor, lambda session: REVOCATIONS[name](session, user_id, issued))
        wait_until_blocked(engine, pid)
        renew_tx.commit()
    assert future.result(timeout=WAIT) in (True, 1)
    [row] = sessions_of(engine, user_id)
    assert row.revoked_at is not None and row.last_seen_at == later
    assert not resolves(engine, issued.token, now=later)


def test_concurrent_renewals_write_once(engine, executor):
    user_id, issued = fresh_session(engine)
    first = utc_now_naive() + timedelta(minutes=10)
    second = first + timedelta(seconds=1)
    with Session(engine) as renew_tx:
        assert renew_session(renew_tx, issued.session_id, now=first)
        future, pid = in_background(engine, executor, lambda session: renew_session(session, issued.session_id, now=second))
        wait_until_blocked(engine, pid)
        renew_tx.commit()
    assert future.result(timeout=WAIT) is False
    [row] = sessions_of(engine, user_id)
    assert row.last_seen_at == first and row.revoked_at is None


# --- Lifecycle and cleanup -----------------------------------------------------------

def test_restoring_a_suspended_identity_does_not_revive_its_sessions(engine):
    user_id, issued = fresh_session(engine)
    with Session(engine) as session:
        suspend_identity(session, user_id)
        session.commit()
    with Session(engine) as session:
        restore_identity(session, user_id)
        session.commit()
    with Session(engine) as session:
        assert session.get(UserAccount, user_id).status == AccountStatus.ACTIVE
    assert not resolves(engine, issued.token)
    [row] = sessions_of(engine, user_id)
    assert row.revoked_reason == "SUSPENDED"
    with Session(engine) as session:
        fresh = login(session, user_id, verify_outside_any_transaction(engine, user_id))
        session.commit()
    assert resolves(engine, fresh.token)


def test_cleanup_skips_rows_another_transaction_holds(engine):
    user_id = make_user(engine)
    now = utc_now_naive()
    old = now - SESSION_RETENTION - timedelta(days=100)
    with Session(engine) as session:
        for _ in range(2):
            session.add(AuthSession(user_id=user_id, token_hash=session_token_digest(generate_session_token()),
                                    created_at=old, last_seen_at=old, absolute_expires_at=old + timedelta(days=90)))
        session.commit()
    held, free = sessions_of(engine, user_id)
    with Session(engine) as holder:
        holder.exec(select(AuthSession).where(AuthSession.id == held.id).with_for_update()).one()
        with Session(engine) as cleaner:
            removed = 0
            while batch := delete_stale_sessions(cleaner, now=now, limit=1):
                removed += batch
                cleaner.commit()
            cleaner.commit()
        assert [row.id for row in sessions_of(engine, user_id)] == [held.id]
        holder.rollback()
    with Session(engine) as cleaner:
        while delete_stale_sessions(cleaner, now=now):
            cleaner.commit()
        cleaner.commit()
    assert sessions_of(engine, user_id) == []
