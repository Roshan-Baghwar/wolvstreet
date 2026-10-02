"""Server-side Layer 1 sessions (Phase 03A, activated in 03B): token,
creation, validity, renewal, revocation, lifecycle interaction, cleanup and
the cookie contract.

These tests drive the service directly; the HTTP contract is in
test_auth.py. Concurrency is covered against real PostgreSQL in
test_postgres_auth_sessions.py and test_postgres_auth_cutover.py.
"""
import ast
import base64
import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine as sa_create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select
from starlette.responses import Response

from app.core.session_cookie import SESSION_COOKIE_NAME, clear_session_cookie, set_session_cookie
from app.models import AccountStatus, AuthSession, IdentityRole, SessionRevocationReason, UserAccount, UserRole
from app.services import auth_sessions
from app.services.auth_sessions import (
    ADMIN_SESSION_IDLE_TIMEOUT,
    SESSION_ABSOLUTE_LIFETIME,
    SESSION_IDLE_TIMEOUT,
    SESSION_RENEWAL_INTERVAL,
    SESSION_RETENTION,
    SessionNotCreated,
    create_session,
    delete_stale_sessions,
    generate_session_token,
    idle_timeout_for,
    is_well_formed_session_token,
    lock_identity,
    renew_session,
    renewal_due,
    resolve_session,
    revoke_all_sessions,
    revoke_session,
    session_token_digest,
)
from app.services.credentials import set_password
from app.services.identity import (
    IdentityTransitionError,
    deactivate_identity,
    grant_role,
    restore_identity,
    revoke_role,
    suspend_identity,
)
from tests.identity_helpers import user_account


BACKEND = Path(__file__).resolve().parents[1]
HASH = "$argon2id$v=19$m=19456,t=2,p=1$stored-credential"
T0 = datetime(2026, 10, 2, 9, 0, 0)

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield


@pytest.fixture
def db():
    with Session(engine) as session:
        yield session


def make_user(*roles, email="person@example.com", **fields) -> uuid.UUID:
    with Session(engine) as session:
        user = user_account(*roles, email=email, hashed_password=HASH, full_name="Person", **fields)
        session.add(user)
        session.commit()
        return user.id


def login(user_id, now=T0, verified_hash=HASH):
    with Session(engine) as session:
        issued = create_session(session, user_id=user_id, verified_password_hash=verified_hash, now=now)
        session.commit()
        return issued


def stored(session_id) -> AuthSession:
    with Session(engine) as session:
        return session.get(AuthSession, session_id)


def resolves(token, now) -> bool:
    with Session(engine) as session:
        return resolve_session(session, token, now=now) is not None


class StatementCounter:
    def __init__(self, bind):
        self.statements = []
        self.bind = bind

    def __enter__(self):
        event.listen(self.bind, "before_cursor_execute", self._record)
        return self.statements

    def __exit__(self, *exc):
        event.remove(self.bind, "before_cursor_execute", self._record)

    def _record(self, conn, cursor, statement, *args):
        self.statements.append(statement)


# --- Token ----------------------------------------------------------------------

def test_tokens_are_256_bit_unpadded_base64url_secrets():
    tokens = {generate_session_token() for _ in range(2000)}
    assert len(tokens) == 2000
    for token in list(tokens)[:200]:
        assert len(token) == 43 and is_well_formed_session_token(token)
        assert set(token) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")
        raw = base64.urlsafe_b64decode(token + "=")
        assert len(raw) == 32 and base64.urlsafe_b64encode(raw).rstrip(b"=").decode() == token


@pytest.mark.parametrize("token", [
    None, 42, b"x" * 43, "", "A" * 42, "A" * 44, "A" * 42 + "=", "A" * 41 + "==", "A" * 42 + "B",  # B: non-canonical
    "+" + "A" * 42, "/" + "A" * 42, " " + "A" * 42, "A" * 42 + "\n", "é" + "A" * 42, "A" * 1_000_000,
    "A" * 21 + "." + "A" * 21,
], ids=lambda token: f"{type(token).__name__}-{len(token) if hasattr(token, '__len__') else token}")
def test_malformed_tokens_are_rejected(token):
    assert not is_well_formed_session_token(token)
    with pytest.raises((ValueError, TypeError)):
        session_token_digest(token)


def test_the_digest_is_deterministic_lowercase_hex_sha256():
    token = generate_session_token()
    digest = session_token_digest(token)
    assert digest == session_token_digest(token) == hashlib.sha256(token.encode()).hexdigest()
    assert len(digest) == 64 and digest == digest.lower()
    assert session_token_digest(generate_session_token()) != digest


# --- Creation -------------------------------------------------------------------

def test_creation_stores_only_the_digest_with_fixed_lifetimes():
    user_id = make_user()
    issued = login(user_id)
    row = stored(issued.session_id)
    assert row.user_id == issued.user_id == user_id
    assert row.token_hash == session_token_digest(issued.token)
    assert row.created_at == row.last_seen_at == T0
    assert row.absolute_expires_at == issued.absolute_expires_at == T0 + timedelta(days=90)
    assert row.revoked_at is None and row.revoked_reason is None
    assert issued.token not in repr(issued)
    with engine.connect() as connection:
        values = [str(value) for row in connection.exec_driver_sql("SELECT * FROM auth_session") for value in row]
    assert not any(issued.token in value for value in values)


def test_each_login_creates_an_independent_session():
    user_id = make_user()
    first, second = login(user_id), login(user_id)
    assert first.token != second.token and first.session_id != second.session_id
    assert resolves(first.token, T0) and resolves(second.token, T0)


@pytest.mark.parametrize("fields", [
    {"email_verified_at": None},                                   # PENDING_VERIFICATION
    {"status": AccountStatus.SUSPENDED},
    {"status": AccountStatus.DEACTIVATED},
])
def test_no_session_for_an_identity_that_cannot_authenticate(fields):
    user_id = make_user(**fields)
    with pytest.raises(SessionNotCreated):
        login(user_id)
    assert stored_sessions() == []


def test_no_session_when_the_credential_changed_after_verification():
    user_id = make_user()
    with pytest.raises(SessionNotCreated):
        login(user_id, verified_hash=HASH + "-before-the-change")
    with pytest.raises(SessionNotCreated):
        login(uuid.uuid4())
    assert stored_sessions() == []


def test_creation_rereads_the_identity_instead_of_trusting_loaded_state(db):
    user_id = make_user()
    loaded = db.get(UserAccount, user_id)  # held in this session's identity map
    with Session(engine) as other:
        other.get(UserAccount, user_id).status = AccountStatus.SUSPENDED
        other.commit()
    assert loaded.status == AccountStatus.ACTIVE  # stale in memory
    with pytest.raises(SessionNotCreated):
        create_session(db, user_id=user_id, verified_password_hash=HASH, now=T0)


def test_timestamps_must_be_naive_utc():
    user_id = make_user()
    with pytest.raises(ValueError):
        login(user_id, now=datetime.now(timezone.utc))


def stored_sessions():
    with Session(engine) as session:
        return session.exec(select(AuthSession)).all()


# --- Resolution -----------------------------------------------------------------

def test_a_valid_session_resolves_to_its_identity(db):
    user_id = make_user(IdentityRole.STAFF)
    issued = login(user_id)
    resolved = resolve_session(db, issued.token, now=T0 + timedelta(minutes=1))
    assert resolved.user.id == user_id and resolved.auth_session.id == issued.session_id


def test_resolution_reads_session_identity_and_roles_in_one_statement(db):
    """One statement = one READ COMMITTED snapshot: the session's revocation
    state and the roles it is judged with cannot come from different moments
    (D-36; raced for real in test_postgres_auth_sessions.py)."""
    issued = login(make_user(IdentityRole.STAFF, IdentityRole.MENTOR))
    with StatementCounter(engine) as statements:
        resolved = resolve_session(db, issued.token, now=T0)
        assert resolved.roles == {IdentityRole.STAFF, IdentityRole.MENTOR} == resolved.user.roles
    assert len(statements) == 1


def test_resolved_roles_do_not_follow_a_later_reload():
    """After a commit expires the loaded identity, user.roles would reload
    from a newer snapshot; the resolution's own role snapshot does not."""
    user_id = make_user()
    issued = login(user_id)
    with Session(engine) as request:
        resolved = resolve_session(request, issued.token, now=T0)
        with Session(engine) as admin:
            grant_role(admin, admin.get(UserAccount, user_id), IdentityRole.ADMIN, now=T0)
            admin.commit()
        request.commit()  # expires resolved.user
        assert resolved.roles == frozenset()
        assert IdentityRole.ADMIN in resolved.user.roles  # the reload sees the later grant
    assert not resolves(issued.token, T0)


def test_unknown_and_malformed_tokens_do_not_resolve(db):
    login(make_user())
    assert resolve_session(db, generate_session_token(), now=T0) is None
    with StatementCounter(engine) as statements:
        for token in (None, "", "x" * 44, "A" * 42 + "B", "A" * 1_000_000):
            assert resolve_session(db, token, now=T0) is None
    assert statements == []  # refused before any database access


def test_revoked_sessions_do_not_resolve(db):
    issued = login(make_user())
    revoke_session(db, issued.session_id, SessionRevocationReason.LOGOUT, now=T0)
    db.commit()
    assert not resolves(issued.token, T0)


def test_absolute_expiry_is_final_even_for_continuous_activity():
    issued = login(make_user())
    for day in range(1, 90):  # active every day
        now = T0 + timedelta(days=day)
        assert resolves(issued.token, now)
        with Session(engine) as session:
            renew_session(session, issued.session_id, now=now)
            session.commit()
    end = T0 + SESSION_ABSOLUTE_LIFETIME
    assert resolves(issued.token, end - timedelta(seconds=1))
    assert not resolves(issued.token, end)
    assert stored(issued.session_id).absolute_expires_at == end


def test_normal_idle_timeout_is_thirty_days():
    issued = login(make_user(IdentityRole.STAFF, IdentityRole.MENTOR))
    assert idle_timeout_for({IdentityRole.STAFF, IdentityRole.MENTOR}) == SESSION_IDLE_TIMEOUT == timedelta(days=30)
    assert resolves(issued.token, T0 + timedelta(days=30) - timedelta(seconds=1))
    assert not resolves(issued.token, T0 + timedelta(days=30))


def test_admin_idle_timeout_is_twelve_hours():
    issued = login(make_user(IdentityRole.ADMIN))
    assert idle_timeout_for({IdentityRole.ADMIN, IdentityRole.STAFF}) == ADMIN_SESSION_IDLE_TIMEOUT == timedelta(hours=12)
    assert resolves(issued.token, T0 + timedelta(hours=12) - timedelta(seconds=1))
    assert not resolves(issued.token, T0 + timedelta(hours=12))


def test_idle_timeout_follows_the_current_roles_not_the_roles_at_login():
    user_id = make_user()
    issued = login(user_id)
    with Session(engine) as session:  # bypasses grant_role, which would also revoke
        session.add(UserRole(user_id=user_id, role=IdentityRole.ADMIN))
        session.commit()
    assert not resolves(issued.token, T0 + timedelta(hours=13))


@pytest.mark.parametrize("status", [AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED])
def test_identity_state_is_read_on_every_resolution(status):
    user_id = make_user()
    issued = login(user_id)
    with Session(engine) as session:  # state change without revocation: still refused
        session.get(UserAccount, user_id).status = status
        session.commit()
    assert not resolves(issued.token, T0)


def test_an_unverified_identity_has_no_valid_session(db):
    user_id = make_user(email_verified_at=None)
    token = generate_session_token()
    db.add(AuthSession(user_id=user_id, token_hash=session_token_digest(token), created_at=T0, last_seen_at=T0,
                       absolute_expires_at=T0 + SESSION_ABSOLUTE_LIFETIME))
    db.commit()
    assert not resolves(token, T0)


def test_a_database_failure_is_an_error_not_an_invalid_session(tmp_path):
    broken = sa_create_engine(f"sqlite:///{tmp_path / 'missing' / 'db.sqlite'}")
    with Session(broken) as session:
        with pytest.raises(OperationalError):
            resolve_session(session, generate_session_token(), now=T0)


# --- Renewal --------------------------------------------------------------------

def test_no_renewal_write_within_five_minutes(db):
    issued = login(make_user())
    almost = T0 + SESSION_RENEWAL_INTERVAL - timedelta(microseconds=1)
    assert not renewal_due(stored(issued.session_id), now=almost)
    assert renew_session(db, issued.session_id, now=almost) is False
    db.commit()
    assert stored(issued.session_id).last_seen_at == T0


def test_renewal_at_and_after_the_boundary(db):
    issued = login(make_user())
    boundary = T0 + SESSION_RENEWAL_INTERVAL
    assert renewal_due(stored(issued.session_id), now=boundary)
    assert renew_session(db, issued.session_id, now=boundary) is True
    db.commit()
    assert stored(issued.session_id).last_seen_at == boundary
    assert renew_session(db, issued.session_id, now=boundary + timedelta(minutes=1)) is False
    later = boundary + timedelta(hours=3)
    assert renew_session(db, issued.session_id, now=later) is True
    db.commit()
    row = stored(issued.session_id)
    assert row.last_seen_at == later and row.absolute_expires_at == T0 + SESSION_ABSOLUTE_LIFETIME


def test_renewal_keeps_last_seen_monotonic(db):
    issued = login(make_user())
    assert renew_session(db, issued.session_id, now=T0 + timedelta(hours=1))
    db.commit()
    assert not renew_session(db, issued.session_id, now=T0 + timedelta(minutes=30))
    db.commit()
    assert stored(issued.session_id).last_seen_at == T0 + timedelta(hours=1)


def test_renewal_extends_idle_but_never_the_absolute_lifetime(db):
    issued = login(make_user())
    late = T0 + SESSION_ABSOLUTE_LIFETIME - timedelta(minutes=1)
    assert renew_session(db, issued.session_id, now=late)
    db.commit()
    assert stored(issued.session_id).absolute_expires_at == T0 + SESSION_ABSOLUTE_LIFETIME
    assert not renew_session(db, issued.session_id, now=T0 + SESSION_ABSOLUTE_LIFETIME + timedelta(minutes=10))
    assert not resolves(issued.token, T0 + SESSION_ABSOLUTE_LIFETIME)


def test_a_revoked_session_cannot_be_renewed(db):
    issued = login(make_user())
    revoke_session(db, issued.session_id, SessionRevocationReason.LOGOUT, now=T0 + timedelta(minutes=1))
    db.commit()
    assert renew_session(db, issued.session_id, now=T0 + timedelta(hours=1)) is False
    db.commit()
    row = stored(issued.session_id)
    assert row.revoked_reason == "LOGOUT" and row.last_seen_at == T0


# --- Revocation -----------------------------------------------------------------

def test_revoking_one_session_is_terminal_and_idempotent(db):
    user_id = make_user()
    first, second = login(user_id), login(user_id)
    assert revoke_session(db, first.session_id, SessionRevocationReason.LOGOUT, now=T0 + timedelta(minutes=1))
    assert not revoke_session(db, first.session_id, SessionRevocationReason.SIGN_OUT_ALL, now=T0 + timedelta(minutes=2))
    db.commit()
    row = stored(first.session_id)
    assert (row.revoked_at, row.revoked_reason) == (T0 + timedelta(minutes=1), "LOGOUT")
    assert stored(second.session_id).revoked_at is None and resolves(second.token, T0)


def test_revoke_all_revokes_only_that_identitys_unrevoked_sessions(db):
    user_id, other_id = make_user(), make_user(email="other@example.com")
    sessions = [login(user_id) for _ in range(3)]
    other = login(other_id)
    revoke_session(db, sessions[0].session_id, SessionRevocationReason.LOGOUT, now=T0 + timedelta(minutes=1))
    assert revoke_all_sessions(db, user_id, SessionRevocationReason.SIGN_OUT_ALL, now=T0 + timedelta(minutes=2)) == 2
    assert revoke_all_sessions(db, user_id, SessionRevocationReason.SIGN_OUT_ALL, now=T0 + timedelta(minutes=3)) == 0
    db.commit()
    assert [stored(issued.session_id).revoked_reason for issued in sessions] == ["LOGOUT", "SIGN_OUT_ALL", "SIGN_OUT_ALL"]
    assert not any(resolves(issued.token, T0 + timedelta(minutes=4)) for issued in sessions)
    assert resolves(other.token, T0 + timedelta(minutes=4))


def test_revocation_reasons_are_exactly_the_architectures_operations(db):
    assert [reason.value for reason in SessionRevocationReason] == [
        "LOGOUT", "SIGN_OUT_ALL", "PASSWORD_RESET", "PASSWORD_CHANGE", "SUSPENDED", "DEACTIVATED", "PRIVILEGE_CHANGE"]
    user_id = make_user()
    for reason in SessionRevocationReason:
        issued = login(user_id)
        assert revoke_session(db, issued.session_id, reason, now=T0)
        db.commit()
        assert stored(issued.session_id).revoked_reason == reason.value
    with pytest.raises(ValueError):
        revoke_session(db, login(user_id).session_id, "SUPERSEDED", now=T0)


# --- Identity operations that invalidate authentication --------------------------

def test_suspension_revokes_and_restoration_does_not_revive(db):
    user_id = make_user()
    issued = login(user_id)
    suspend_identity(db, user_id, now=T0 + timedelta(minutes=1))
    db.commit()
    assert stored(issued.session_id).revoked_reason == "SUSPENDED"
    with pytest.raises(SessionNotCreated):
        login(user_id, now=T0 + timedelta(minutes=2))
    restore_identity(db, user_id)
    db.commit()
    assert not resolves(issued.token, T0 + timedelta(minutes=3))  # the old session stays revoked
    fresh = login(user_id, now=T0 + timedelta(minutes=3))      # a new sign-in works
    assert resolves(fresh.token, T0 + timedelta(minutes=4))


def test_deactivation_revokes_every_session(db):
    user_id = make_user()
    sessions = [login(user_id), login(user_id)]
    deactivate_identity(db, user_id, now=T0 + timedelta(minutes=1))
    db.commit()
    assert {stored(issued.session_id).revoked_reason for issued in sessions} == {"DEACTIVATED"}
    with pytest.raises(SessionNotCreated):
        login(user_id, now=T0 + timedelta(minutes=2))


@pytest.mark.parametrize("operation, status", [
    (suspend_identity, AccountStatus.SUSPENDED), (suspend_identity, AccountStatus.DEACTIVATED),
    (deactivate_identity, AccountStatus.SUSPENDED), (deactivate_identity, AccountStatus.DEACTIVATED),
    (restore_identity, AccountStatus.ACTIVE), (restore_identity, AccountStatus.DEACTIVATED),
])
def test_undefined_lifecycle_transitions_are_refused(db, operation, status):
    user_id = make_user(status=status)
    with pytest.raises(IdentityTransitionError):
        operation(db, user_id)
    with pytest.raises(LookupError):
        operation(db, uuid.uuid4())


@pytest.mark.parametrize("change", ["grant", "remove"])
def test_admin_grant_or_removal_revokes_every_session(db, change):
    user_id = make_user(*([IdentityRole.ADMIN] if change == "remove" else []))
    issued = login(user_id)
    user = db.get(UserAccount, user_id)
    if change == "grant":
        grant_role(db, user, IdentityRole.ADMIN, now=T0 + timedelta(minutes=1))
    else:
        revoke_role(db, user, IdentityRole.ADMIN, now=T0 + timedelta(minutes=1))
    db.commit()
    assert stored(issued.session_id).revoked_reason == "PRIVILEGE_CHANGE"
    assert resolves(login(user_id, now=T0 + timedelta(minutes=2)).token, T0 + timedelta(minutes=3))


def test_other_role_changes_and_no_op_admin_changes_keep_sessions(db):
    user_id = make_user(IdentityRole.ADMIN)
    issued = login(user_id)
    user = db.get(UserAccount, user_id)
    grant_role(db, user, IdentityRole.ADMIN)   # already held
    grant_role(db, user, IdentityRole.STAFF)
    revoke_role(db, user, IdentityRole.MENTOR)  # not held
    revoke_role(db, user, IdentityRole.STAFF)
    db.commit()
    assert stored(issued.session_id).revoked_at is None and resolves(issued.token, T0)


def test_password_change_primitives_revoke_all_and_issue_one_new_session(db):
    """D-29: change = revoke ALL sessions (the current one included) and
    create one new session for the browser that made the change, atomically."""
    user_id = make_user()
    current, elsewhere = login(user_id), login(user_id)
    user = lock_identity(db, user_id)
    set_password(user, "a-brand-new-passphrase")
    db.add(user)
    revoked = revoke_all_sessions(db, user_id, SessionRevocationReason.PASSWORD_CHANGE, now=T0 + timedelta(minutes=1))
    replacement = create_session(db, user_id=user_id, verified_password_hash=user.hashed_password,
                                 now=T0 + timedelta(minutes=1))
    db.commit()
    assert revoked == 2
    assert {stored(s.session_id).revoked_reason for s in (current, elsewhere)} == {"PASSWORD_CHANGE"}
    active = [row for row in stored_sessions() if row.revoked_at is None]
    assert [row.id for row in active] == [replacement.session_id]
    assert resolves(replacement.token, T0 + timedelta(minutes=2))
    with pytest.raises(SessionNotCreated):  # the old credential no longer creates sessions
        login(user_id, now=T0 + timedelta(minutes=2))


def test_password_reset_primitives_revoke_all_and_sign_nobody_in(db):
    user_id = make_user()
    issued = login(user_id)
    user = lock_identity(db, user_id)
    set_password(user, "a-recovered-passphrase")
    db.add(user)
    revoke_all_sessions(db, user_id, SessionRevocationReason.PASSWORD_RESET, now=T0 + timedelta(minutes=1))
    db.commit()
    assert stored(issued.session_id).revoked_reason == "PASSWORD_RESET"
    assert [row for row in stored_sessions() if row.revoked_at is None] == []


# --- Cleanup --------------------------------------------------------------------

def test_cleanup_deletes_only_sessions_ended_more_than_thirty_days_ago(db):
    user_id = make_user()
    now = T0 + timedelta(days=200)

    def session(created, last_seen=None, revoked=None):
        row = AuthSession(user_id=user_id, token_hash=session_token_digest(generate_session_token()),
                          created_at=created, last_seen_at=last_seen or created,
                          absolute_expires_at=created + SESSION_ABSOLUTE_LIFETIME,
                          revoked_at=revoked, revoked_reason="LOGOUT" if revoked else None)
        db.add(row)
        return row

    gone = [
        session(now - timedelta(days=45), revoked=now - SESSION_RETENTION - timedelta(seconds=1)),
        session(now - SESSION_ABSOLUTE_LIFETIME - SESSION_RETENTION - timedelta(seconds=1),
                last_seen=now - SESSION_ABSOLUTE_LIFETIME - SESSION_RETENTION),  # absolute expiry + 30 d passed
        session(now - timedelta(days=61), last_seen=now - SESSION_IDLE_TIMEOUT - SESSION_RETENTION - timedelta(seconds=1)),
    ]
    kept = [
        session(now - timedelta(days=5)),                                                  # live
        session(now - timedelta(days=45), revoked=now - SESSION_RETENTION + timedelta(hours=1)),
        session(now - SESSION_ABSOLUTE_LIFETIME - timedelta(days=29),
                last_seen=now - SESSION_IDLE_TIMEOUT - timedelta(days=29)),                # ended 29 days ago
        session(now - timedelta(days=59), last_seen=now - timedelta(days=59)),             # idle-ended 29 days ago
    ]
    db.commit()
    gone_ids, kept_ids = {row.id for row in gone}, {row.id for row in kept}
    assert delete_stale_sessions(db, now=now, limit=2) == 2
    db.commit()
    assert delete_stale_sessions(db, now=now, limit=2) == 1
    db.commit()
    assert delete_stale_sessions(db, now=now) == 0
    assert {row.id for row in stored_sessions()} == kept_ids and not gone_ids & kept_ids
    with pytest.raises(ValueError):
        delete_stale_sessions(db, now=now, limit=0)


def test_validity_never_depends_on_cleanup():
    issued = login(make_user())
    later = T0 + SESSION_ABSOLUTE_LIFETIME + timedelta(days=1)
    assert not resolves(issued.token, later)  # expired, though cleanup has not run
    assert stored(issued.session_id) is not None


# --- Cookie contract ---------------------------------------------------------------

def test_the_session_cookie_is_host_only_strict_and_not_refreshed():
    response = Response()
    token = generate_session_token()
    set_session_cookie(response, token, absolute_expires_at=T0 + SESSION_ABSOLUTE_LIFETIME, now=T0)
    [header] = response.headers.getlist("set-cookie")
    attributes = [part.strip() for part in header.split(";")]
    assert attributes[0] == f"{SESSION_COOKIE_NAME}={token}" and SESSION_COOKIE_NAME == "__Host-wolvstreet_session"
    assert {"Secure", "HttpOnly", "Path=/", "SameSite=strict", f"Max-Age={90 * 24 * 3600}"} == set(attributes[1:])
    assert "domain" not in header.lower()

    cleared = Response()
    clear_session_cookie(cleared)
    [header] = cleared.headers.getlist("set-cookie")
    assert header.startswith(f'{SESSION_COOKIE_NAME}=""') and "Max-Age=0" in header and "domain" not in header.lower()
    assert {"Secure", "HttpOnly", "Path=/", "SameSite=strict"} <= {part.strip() for part in header.split(";")}


# --- Phase 03B activation -------------------------------------------------------

def test_session_authentication_is_the_request_pipeline():
    """03B activates the 03A infrastructure: the dependency layer resolves
    sessions, the auth routes issue and clear the cookie, and no other
    authentication mechanism exists."""
    def imported(path):
        return {node.module for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                if isinstance(node, ast.ImportFrom) and node.module}

    assert "app.services.auth_sessions" in imported(BACKEND / "app" / "core" / "deps.py")
    assert {"app.services.auth_sessions", "app.core.session_cookie"} <= imported(BACKEND / "app" / "api" / "routes" / "auth.py")
    from app.core import deps
    assert "token" in deps.current_session.__code__.co_varnames
    assert auth_sessions.__doc__ and "The only Layer 1 browser authentication" in auth_sessions.__doc__


def test_revoking_by_token_works_for_any_unrevoked_session_and_only_once():
    user_id = make_user()
    issued = login(user_id)
    with Session(engine) as session:
        assert auth_sessions.revoke_session_by_token(session, issued.token, SessionRevocationReason.LOGOUT,
                                                     now=T0 + SESSION_ABSOLUTE_LIFETIME + timedelta(days=1))
        assert not auth_sessions.revoke_session_by_token(session, issued.token, SessionRevocationReason.SIGN_OUT_ALL)
        for token in ("malformed", None, generate_session_token()):
            assert not auth_sessions.revoke_session_by_token(session, token, SessionRevocationReason.LOGOUT)
        session.commit()
    assert stored(issued.session_id).revoked_reason == "LOGOUT"  # even though it had already expired
