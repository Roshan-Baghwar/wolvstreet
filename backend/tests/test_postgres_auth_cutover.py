"""Phase 03B races against real PostgreSQL (opt-in, like the other
test_postgres_*.py modules): the login throttle transaction boundary (D-41),
login and session use over HTTP against concurrent identity changes (D-36,
D-39), and renewal against revocation (D-35, D-37).

Ordering is made deterministic as in test_postgres_auth_sessions.py: one
transaction holds its locks open, the other runs in a thread, and the test
waits until PostgreSQL reports the thread's backend waiting on a lock before
the first commits.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import create_engine, delete, text
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.deps import get_session
from app.core.session_cookie import SESSION_COOKIE_NAME
from app.core.time import utc_now_naive
from app.main import app
from app.models import AccountStatus, AuthSession, IdentityRole, LoginThrottle, SessionRevocationReason, UserAccount
from app.services import identity as identity_service
from app.services.auth_sessions import SessionNotCreated, create_session, revoke_all_sessions
from app.services.identity import create_user, establish_session, grant_role, suspend_identity, verify_login
from app.services.login_throttle import login_throttle_counters, record_login_attempt, throttle_key_digest
from tests.auth_helpers import app_client, cookie, login
from tests.test_postgres_migrations import temporary_database, upgrade_head


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL cutover tests.")

PASSWORD = "an-original-passphrase"
WAIT = 15  # seconds; a test that has to wait this long has deadlocked


@pytest.fixture(scope="module")
def engine():
    with temporary_database() as url:
        upgrade_head(url)
        engine = create_engine(url, connect_args={"options": f"-c lock_timeout={WAIT * 1000}"})
        yield engine
        engine.dispose()


@pytest.fixture(scope="module")
def executor():
    with ThreadPoolExecutor(max_workers=8) as pool:
        yield pool


@pytest.fixture
def http(engine):
    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    # A distinct client address per call, so tests never share throttle counters.
    yield lambda ip=None: app_client(client=(ip or f"198.51.100.{uuid.uuid4().int % 250 + 1}", 40000))
    app.dependency_overrides.clear()


def make_user(engine, *roles) -> tuple[uuid.UUID, str]:
    email = f"{uuid.uuid4().hex}@example.com"
    with Session(engine) as session:
        user = create_user(session, email=email, password=PASSWORD, full_name="Person", roles=roles)
        session.commit()
        return user.id, email


def sessions_of(engine, user_id) -> list[AuthSession]:
    with Session(engine) as session:
        return session.exec(select(AuthSession).where(AuthSession.user_id == user_id)).all()


def counters(engine, keys) -> dict[str, int]:
    with Session(engine) as session:
        rows = session.exec(select(LoginThrottle).where(LoginThrottle.key_hash.in_(keys))).all()
        return {row.key_hash: row.attempts for row in rows}


def throttle_keys(ip: str, email: str) -> list[str]:
    return [key for key, _ in login_throttle_counters(get_settings(), client_ip=ip, identifier=email)]


def blocked_backends(engine) -> set[int]:
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        return set(connection.execute(text(
            "SELECT pid FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock'"
        )).scalars())


def wait_until_something_blocks(engine) -> None:
    """Return once some backend of the test database waits on a lock."""
    deadline = time.monotonic() + WAIT
    while time.monotonic() < deadline:
        if blocked_backends(engine):
            return
        time.sleep(0.005)
    raise AssertionError("no backend ever waited on a lock")


# --- The throttle transaction (D-41) -----------------------------------------------------

def test_concurrent_attempts_never_lose_a_count(engine, executor):
    ip, email = "203.0.113.50", f"{uuid.uuid4().hex}@example.com"
    settings = get_settings().model_copy(update={"LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER": 10,
                                                 "LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP": 1000})

    def attempt(_):
        with Session(engine) as session:
            decision = record_login_attempt(session, client_ip=ip, identifier=email, settings=settings)
            session.commit()
            return decision.allowed

    allowed = list(executor.map(attempt, range(24)))
    assert sorted(counters(engine, throttle_keys(ip, email)).values()) == [24, 24]
    assert allowed.count(True) == 10  # exactly the limit got through, whatever the interleaving


def test_throttled_ip_cannot_create_identifier_rows_for_distinct_emails(engine):
    """Once the IP budget is exhausted, arbitrary identifiers only touch the
    one IP counter. This remains true without relying on stale-row cleanup."""
    ip = "203.0.113.121"
    settings = get_settings().model_copy(update={
        "LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER": 1000,
        "LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP": 5,
    })
    with Session(engine) as session:
        # Isolate this test even if its fixed test IP was used by a prior run.
        session.execute(delete(LoginThrottle).where(LoginThrottle.key_hash.in_(
            [key for key, _ in login_throttle_counters(settings, client_ip=ip,
                                                        identifier="cleanup@example.test")]
        )))
        # Also delete any identifier keys left under this subject by a previous
        # interrupted run. The known test identifiers are deterministic below.
        emails = [f"cardinality-{index}@example.test" for index in range(205)]
        keys = [key for email in emails for key, _ in login_throttle_counters(
            settings, client_ip=ip, identifier=email)]
        session.execute(delete(LoginThrottle).where(LoginThrottle.key_hash.in_(keys)))
        session.commit()

    decisions = []
    for email in emails:
        with Session(engine) as session:
            decisions.append(record_login_attempt(session, client_ip=ip, identifier=email, settings=settings))
            session.commit()

    assert [decision.allowed for decision in decisions] == [True] * 5 + [False] * 200
    identifier_keys = {throttle_key_digest(get_settings().LOGIN_THROTTLE_SECRET,
                                           "login", "ip+identifier", ip, email) for email in emails}
    ip_key = throttle_key_digest(get_settings().LOGIN_THROTTLE_SECRET, "login", "ip", ip)
    with Session(engine) as session:
        rows = session.exec(select(LoginThrottle).where(LoginThrottle.key_hash.in_(identifier_keys | {ip_key}))).all()
        id_rows = [row for row in rows if row.key_hash in identifier_keys]
        ip_rows = [row for row in rows if row.key_hash == ip_key]
    assert len(id_rows) == 5
    assert len(ip_rows) == 1 and ip_rows[0].attempts == len(emails)


def test_concurrent_distinct_identifiers_cannot_cross_ip_gate_and_allocate_rows(engine, executor):
    ip = "203.0.113.122"
    count = 40
    emails = [f"parallel-cardinality-{index}@example.test" for index in range(count)]
    settings = get_settings().model_copy(update={
        "LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER": 1000,
        "LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP": 7,
    })
    keys = [key for email in emails for key, _ in login_throttle_counters(
        settings, client_ip=ip, identifier=email)]
    ip_key = throttle_key_digest(get_settings().LOGIN_THROTTLE_SECRET, "login", "ip", ip)
    with Session(engine) as session:
        session.execute(delete(LoginThrottle).where(LoginThrottle.key_hash.in_(set(keys) | {ip_key})))
        session.commit()

    def attempt(email):
        with Session(engine) as session:
            decision = record_login_attempt(session, client_ip=ip, identifier=email, settings=settings)
            session.commit()
            return decision

    decisions = list(executor.map(attempt, emails))
    assert sum(decision.allowed for decision in decisions) == 7
    assert all(not decision.allowed and decision.retry_after_seconds > 0
               for decision in decisions if not decision.allowed)
    identifier_keys = {throttle_key_digest(get_settings().LOGIN_THROTTLE_SECRET,
                                           "login", "ip+identifier", ip, email) for email in emails}
    with Session(engine) as session:
        rows = session.exec(select(LoginThrottle).where(LoginThrottle.key_hash.in_(identifier_keys | {ip_key}))).all()
    assert len([row for row in rows if row.key_hash in identifier_keys]) == 7
    ip_rows = [row for row in rows if row.key_hash == ip_key]
    assert len(ip_rows) == 1 and ip_rows[0].attempts == count


def test_identifier_limit_remains_effective_before_ip_limit(engine):
    ip = "203.0.113.123"
    settings = get_settings().model_copy(update={
        "LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IDENTIFIER": 2,
        "LOGIN_THROTTLE_MAX_ATTEMPTS_PER_IP": 10,
    })
    with Session(engine) as session:
        decisions = [record_login_attempt(session, client_ip=ip, identifier="same@example.test",
                                         settings=settings) for _ in range(4)]
        session.commit()
    assert [decision.allowed for decision in decisions] == [True, True, False, False]
    # Identifier refusal still consumes the IP budget, while another identity
    # remains independently eligible below the per-IP limit.
    with Session(engine) as session:
        decision = record_login_attempt(session, client_ip=ip, identifier="other@example.test",
                                        settings=settings)
        session.commit()
    assert decision.allowed
    with Session(engine) as session:
        assert session.exec(select(LoginThrottle).where(
            LoginThrottle.key_hash == throttle_key_digest(get_settings().LOGIN_THROTTLE_SECRET,
                                                          "login", "ip", ip)
        )).one().attempts == 5


def test_failed_logins_and_failed_session_transactions_never_roll_back_the_counter(engine, http, monkeypatch):
    user_id, email = make_user(engine)
    ip = "203.0.113.70"
    client = http(ip)
    assert login(client, email, "wrong password").status_code == 401
    assert sorted(counters(engine, throttle_keys(ip, email)).values()) == [1, 1]  # committed, though it failed

    def failing_create_session(*args, **kwargs):
        create_session(*args, **kwargs)  # stages the session, then the transaction fails
        raise RuntimeError("session transaction failed")

    monkeypatch.setattr(identity_service, "create_session", failing_create_session)
    response = login(client, email, PASSWORD)
    assert response.status_code == 500 and SESSION_COOKIE_NAME not in response.headers.get("set-cookie", "")
    assert sessions_of(engine, user_id) == []
    assert sorted(counters(engine, throttle_keys(ip, email)).values()) == [2, 2]  # survived the rollback


def test_throttle_and_argon2id_never_wait_for_the_identity_lock(engine, executor):
    """While another transaction holds the identity FOR UPDATE (a suspension
    in progress), counting the attempt and verifying the password both
    complete; only session creation waits, and then refuses."""
    user_id, email = make_user(engine)
    with Session(engine) as change_tx:
        suspend_identity(change_tx, user_id)  # locks the anchor, uncommitted

        def count_and_verify():
            with Session(engine) as session:
                record_login_attempt(session, client_ip="203.0.113.60", identifier=email)
                session.commit()
                return verify_login(session, email, PASSWORD)

        verified = executor.submit(count_and_verify).result(timeout=WAIT)  # no waiting on the lock
        assert verified.user_id == user_id

        def create():
            with Session(engine) as session:
                try:
                    establish_session(session, verified)
                    session.commit()
                    return "created"
                except SessionNotCreated:
                    return "refused"

        future = executor.submit(create)
        wait_until_something_blocks(engine)  # session creation is serialised behind the suspension
        assert not future.done()
        change_tx.commit()
    assert future.result(timeout=WAIT) == "refused"
    assert sessions_of(engine, user_id) == []


# --- Login and session use over HTTP against concurrent identity changes -----------------

def test_an_http_login_waits_for_an_inflight_suspension_and_gets_nothing(engine, executor, http):
    user_id, email = make_user(engine)
    with Session(engine) as change_tx:
        suspend_identity(change_tx, user_id)
        future = executor.submit(lambda: login(http(), email, PASSWORD))
        wait_until_something_blocks(engine)
        change_tx.commit()
    response = future.result(timeout=WAIT)
    assert response.status_code == 401 and "set-cookie" not in response.headers
    assert sessions_of(engine, user_id) == []


def test_an_http_login_waits_for_an_inflight_admin_grant_and_gets_the_new_privilege(engine, executor, http):
    user_id, email = make_user(engine)
    with Session(engine) as change_tx:
        grant_role(change_tx, change_tx.get(UserAccount, user_id), IdentityRole.ADMIN)
        future = executor.submit(lambda: login(http(), email, PASSWORD))
        wait_until_something_blocks(engine)
        change_tx.commit()
    response = future.result(timeout=WAIT)
    assert response.status_code == 204
    me = http().get("/api/v1/auth/me", headers=cookie(response.cookies[SESSION_COOKIE_NAME]))
    assert me.json()["roles"] == ["admin"]  # created after the grant committed, so it is not revoked


def test_a_suspension_waits_for_an_inflight_http_login_then_revokes_its_session(engine, executor, http, monkeypatch):
    """The login holds the anchor FOR SHARE from its re-read to its commit;
    a suspension starting in between waits, then revokes the new session."""
    user_id, email = make_user(engine)
    reached, release = threading.Event(), threading.Event()
    real_create = identity_service.create_session

    def pausing_create_session(*args, **kwargs):
        issued = real_create(*args, **kwargs)  # FOR SHARE held, session inserted, not committed
        reached.set()
        assert release.wait(WAIT)
        return issued

    monkeypatch.setattr(identity_service, "create_session", pausing_create_session)
    login_future = executor.submit(lambda: login(http(), email, PASSWORD))
    assert reached.wait(WAIT)

    def suspend():
        with Session(engine) as session:
            suspend_identity(session, user_id)
            session.commit()

    suspend_future = executor.submit(suspend)
    wait_until_something_blocks(engine)
    release.set()
    response = login_future.result(timeout=WAIT)
    suspend_future.result(timeout=WAIT)
    assert response.status_code == 204  # the login committed first ...
    [row] = sessions_of(engine, user_id)
    assert row.revoked_reason == "SUSPENDED"  # ... and the suspension then revoked its session
    assert http().get("/api/v1/auth/me", headers=cookie(response.cookies[SESSION_COOKIE_NAME])).status_code == 401


def test_concurrent_logins_of_one_identity_do_not_block_each_other(engine, executor, http):
    user_id, email = make_user(engine)
    responses = list(executor.map(lambda _: login(http(), email, PASSWORD), range(4)))
    assert [r.status_code for r in responses] == [204] * 4
    assert len(sessions_of(engine, user_id)) == 4
    assert len({r.cookies[SESSION_COOKIE_NAME] for r in responses}) == 4


# --- Renewal against revocation (accepted concurrency behaviour) --------------------------

def old_session(engine, user_id) -> dict:
    with Session(engine) as session:
        verified = session.get(UserAccount, user_id).hashed_password
        issued = create_session(session, user_id=user_id, verified_password_hash=verified,
                                now=utc_now_naive() - timedelta(hours=1))
        session.commit()
    return cookie(issued.token)


def test_a_request_racing_a_revocation_never_resurrects_the_session(engine, executor, http):
    """The request resolved the session before the revocation committed, so it
    is ordered before it and may complete (accepted behaviour: authorization
    is decided at resolution). Its renewal waits for the revocation's row lock,
    re-evaluates against the committed revocation and writes nothing: the
    session stays revoked, and the next request is 401."""
    user_id, _ = make_user(engine)
    headers = old_session(engine, user_id)
    [before] = sessions_of(engine, user_id)
    with Session(engine) as revoke_tx:
        revoke_all_sessions(revoke_tx, user_id, SessionRevocationReason.SIGN_OUT_ALL)
        future = executor.submit(lambda: http().get("/api/v1/auth/me", headers=headers))
        wait_until_something_blocks(engine)  # the renewal UPDATE waits for the revocation
        revoke_tx.commit()
    assert future.result(timeout=WAIT).status_code == 200
    [after] = sessions_of(engine, user_id)
    assert after.revoked_reason == "SIGN_OUT_ALL" and after.last_seen_at == before.last_seen_at
    assert http().get("/api/v1/auth/me", headers=headers).status_code == 401


def test_a_request_after_a_committed_suspension_is_unauthenticated(engine, http):
    user_id, _ = make_user(engine)
    headers = old_session(engine, user_id)
    with Session(engine) as session:
        suspend_identity(session, user_id)
        session.commit()
    with Session(engine) as session:
        assert session.get(UserAccount, user_id).status == AccountStatus.SUSPENDED
    assert http().get("/api/v1/auth/me", headers=headers).status_code == 401
