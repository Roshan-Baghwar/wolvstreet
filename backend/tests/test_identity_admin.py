"""ADMIN identity lifecycle, the backend slice G-3A (Issue #140; architecture
§5.4, §5.6, §8.1), on SQLite.

An ADMIN looks an identity up by its exact address, reads it, and suspends
or restores it through ``/api/v1/admin/identities``. Suspension revokes every
session and every outstanding reset proof; restore revives neither. No role,
consent or product participation changes. Self-targets (D3) and targets
holding ADMIN (D2) are refused, a stale or repeated action is 409 (D6), and
deactivation is not offered (D1). The acting identity is re-checked inside
the action's transaction.

Row-locking races run against real PostgreSQL in
test_postgres_identity_admin.py.
"""
import logging
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import delete
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.api.routes import identity_admin as routes
from app.core.deps import get_session
from app.core.time import utc_now_naive
from app.main import app
from app.models import (
    AcademyParticipant,
    AccountStatus,
    AuthSession,
    IdentityRole,
    LegalConsent,
    LegalDocumentType,
    PasswordResetToken,
    SecurityEmailIntent,
    SessionRevocationReason,
    UserAccount,
    UserRole,
)
from app.services import identity as identity_service
from app.services.auth_sessions import (
    ADMIN_SESSION_IDLE_TIMEOUT,
    SESSION_ABSOLUTE_LIFETIME,
    create_session,
    revoke_all_sessions,
)
from app.services.identity import (
    ActingIdentityNotActive,
    ActingIdentityNotAdmin,
    AdminTargetRefused,
    IdentityNotFound,
    SelfTargetRefused,
    admin_restore_identity,
    admin_suspend_identity,
    apply_password_reset_request,
    create_user,
)
from app.services.security_email_worker import process_intent
from tests.auth_helpers import AUTHENTICATION_REQUIRED, APP_ORIGIN, ME, app_client, login, session_for
from tests.security_email_helpers import RecordingProvider

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
BASE = "/api/v1/admin/identities"
LOOKUP = f"{BASE}/lookup"
PASSWORD = "correct-horse-battery"
TARGET_EMAIL = "person@example.com"

FORBIDDEN = {"detail": {"code": "forbidden", "message": "You do not have access to this resource."}}
NOT_FOUND = {"detail": {"code": "identity_not_found", "message": "Identity not found."}}
INVALID_TRANSITION = {"detail": {"code": "identity_invalid_transition", "message": "The identity is not in a state "
                                 "this action applies to. Reload it and try again."}}
SELF_TARGET = {"detail": {"code": "identity_self_target",
                          "message": "You cannot change your own account's status."}}
ADMIN_TARGET = {"detail": {"code": "identity_admin_target",
                           "message": "This action is not available for an administrator's account."}}
IDENTITY_FIELDS = {"id", "email", "full_name", "status", "roles", "email_verified_at", "created_at", "updated_at"}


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


# --- Helpers ---------------------------------------------------------------------------

def make_user(email=TARGET_EMAIL, *roles, status=AccountStatus.ACTIVE) -> uuid.UUID:
    verified = status != AccountStatus.PENDING_VERIFICATION
    with Session(engine) as session:
        user = create_user(session, email=email, password=PASSWORD, full_name="Test Person", roles=roles,
                           email_verified=verified)
        user.status = status
        session.commit()
        return user.id


def make_admin(email="admin@example.com", *more_roles) -> tuple[uuid.UUID, dict]:
    admin_id = make_user(email, IdentityRole.ADMIN, *more_roles)
    return admin_id, session_for(engine, admin_id)


def session_id_for(user_id, now=None) -> uuid.UUID:
    """A new session of ``user_id``, as login creates it (at ``now``); its id."""
    with Session(engine) as session:
        verified_hash = session.get(UserAccount, user_id).hashed_password
        issued = create_session(session, user_id=user_id, verified_password_hash=verified_hash, now=now)
        session.commit()
        return issued.session_id


def account(user_id) -> UserAccount:
    with Session(engine) as session:
        user = session.get(UserAccount, user_id)
        session.expunge(user)
        return user


def roles(user_id) -> set[IdentityRole]:
    with Session(engine) as session:
        return set(session.exec(select(UserRole.role).where(UserRole.user_id == user_id)).all())


def sessions_of(user_id) -> list[AuthSession]:
    with Session(engine) as session:
        return list(session.exec(select(AuthSession).where(AuthSession.user_id == user_id)
                                 .order_by(AuthSession.created_at)).all())


def post(path, headers, **kwargs):
    return app_client().post(path, headers=headers, **kwargs)


def suspend(user_id, headers):
    return post(f"{BASE}/{user_id}/suspend", headers)


def restore(user_id, headers):
    return post(f"{BASE}/{user_id}/restore", headers)


def lookup(email, headers):
    return post(LOOKUP, headers, json={"email": email})


def me(headers) -> int:
    return app_client().get(ME, headers=headers).status_code


def issue_reset_proofs(email, user_id) -> None:
    """One sent reset link (a stored token) and one unsent reset request."""
    now = utc_now_naive()
    with Session(engine) as session:
        apply_password_reset_request(session, email, now=now - timedelta(minutes=5))
        session.commit()
    with Session(engine) as session:
        intent = session.exec(select(SecurityEmailIntent).where(SecurityEmailIntent.user_id == user_id)).one()
    process_intent(engine, RecordingProvider(), intent.id, user_id, now=now - timedelta(minutes=5))
    with Session(engine) as session:
        apply_password_reset_request(session, email, now=now)
        session.commit()


def reset_tokens(user_id) -> list[PasswordResetToken]:
    with Session(engine) as session:
        return list(session.exec(select(PasswordResetToken).where(PasswordResetToken.user_id == user_id)).all())


def intent_states(user_id) -> list[str]:
    with Session(engine) as session:
        return [row.state for row in session.exec(select(SecurityEmailIntent)
                                                  .where(SecurityEmailIntent.user_id == user_id)
                                                  .order_by(SecurityEmailIntent.created_at)).all()]


# --- Authorization -----------------------------------------------------------------------

def every_route(target_id):
    return [
        ("post", LOOKUP, {"json": {"email": TARGET_EMAIL}}),
        ("get", f"{BASE}/{target_id}", {}),
        ("post", f"{BASE}/{target_id}/suspend", {}),
        ("post", f"{BASE}/{target_id}/restore", {}),
    ]


def test_every_route_needs_a_session():
    target = make_user()
    for method, path, kwargs in every_route(target):
        response = getattr(app_client(), method)(path, **kwargs)
        assert (response.status_code, response.json()) == (401, AUTHENTICATION_REQUIRED), path
    assert account(target).status == AccountStatus.ACTIVE


@pytest.mark.parametrize("held", [(), (IdentityRole.STAFF,), (IdentityRole.MENTOR,),
                                  (IdentityRole.STAFF, IdentityRole.MENTOR)],
                         ids=["no_role", "staff", "mentor", "staff_and_mentor"])
def test_no_role_but_admin_reaches_any_route(held):
    """Roles are not hierarchical: STAFF and MENTOR gain nothing by implication."""
    target = make_user()
    headers = session_for(engine, make_user("operator@example.com", *held))
    for method, path, kwargs in every_route(target):
        response = getattr(app_client(), method)(path, headers=headers, **kwargs)
        assert (response.status_code, response.json()) == (403, FORBIDDEN), (held, path)
    assert account(target).status == AccountStatus.ACTIVE and len(sessions_of(target)) == 0


def test_an_admin_reaches_every_route():
    target = make_user()
    _, headers = make_admin()
    assert lookup(TARGET_EMAIL, headers).status_code == 200
    assert app_client().get(f"{BASE}/{target}", headers=headers).status_code == 200
    assert suspend(target, headers).status_code == 200
    assert restore(target, headers).status_code == 200


def test_cross_origin_actions_are_refused_before_routing():
    target = make_user()
    _, headers = make_admin()
    for origin in ({"Origin": "https://www.wolvstreet.test", "Sec-Fetch-Site": "same-site"},
                   {"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"}):
        response = app_client().post(f"{BASE}/{target}/suspend", headers={**headers, **origin})
        assert response.status_code == 403 and response.json()["detail"]["code"] == "request_origin_rejected"
    assert account(target).status == AccountStatus.ACTIVE


def test_no_get_changes_state_and_deactivation_is_not_offered():
    target = make_user()
    _, headers = make_admin()
    for action in ("suspend", "restore"):
        assert app_client().get(f"{BASE}/{target}/{action}", headers=headers).status_code == 405
    assert post(f"{BASE}/{target}/deactivate", headers).status_code == 404
    assert account(target).status == AccountStatus.ACTIVE


def test_answers_are_not_cacheable():
    target = make_user()
    _, headers = make_admin()
    for response in (lookup(TARGET_EMAIL, headers), app_client().get(f"{BASE}/{target}", headers=headers),
                     suspend(target, headers)):
        assert response.headers["Cache-Control"] == "no-store"


# --- Lookup and read ---------------------------------------------------------------------

def test_lookup_finds_exactly_one_identity_by_its_whole_address_in_any_case():
    target = make_user(TARGET_EMAIL, IdentityRole.STAFF)
    make_user("person@example.org")
    _, headers = make_admin()
    for spelling in (TARGET_EMAIL, "  Person@Example.COM  "):
        response = lookup(spelling, headers)
        assert response.status_code == 200
        body = response.json()
        assert set(body) == IDENTITY_FIELDS
        assert (body["id"], body["email"], body["status"], body["roles"]) == (str(target), TARGET_EMAIL,
                                                                              "active", ["staff"])
    for partial in ("person", "person@example", "@example.com", "erson@example.com", "person@example.co"):
        assert (lookup(partial, headers).status_code, lookup(partial, headers).json()) == (404, NOT_FOUND)


def test_lookup_finds_identities_in_every_state_including_unvalidatable_stored_addresses():
    _, headers = make_admin()
    for status in AccountStatus:
        email = f"{status.value}@example.com"
        user_id = make_user(email, status=status)
        body = lookup(email, headers).json()
        assert (body["id"], body["status"]) == (str(user_id), status.value)
    with Session(engine) as session:  # a historical row that would not pass validation today
        user = UserAccount(email="legacy@example.invalid", full_name="Legacy", hashed_password="x",
                           status=AccountStatus.DEACTIVATED, email_verified_at=utc_now_naive())
        session.add(user)
        session.commit()
    assert lookup("legacy@example.invalid", headers).json()["email"] == "legacy@example.invalid"


def test_lookup_request_shape():
    _, headers = make_admin()
    for body in ({}, {"email": ""}, {"email": "   "}, {"email": "x" * 321}, {"email": 5},
                 {"email": TARGET_EMAIL, "status": "suspended"}):
        assert post(LOOKUP, headers, json=body).status_code == 422, body
    assert post(LOOKUP, headers, params={"email": TARGET_EMAIL}).status_code == 422  # never in the URL


def test_read_by_id():
    target = make_user(TARGET_EMAIL, IdentityRole.MENTOR, IdentityRole.STAFF)
    _, headers = make_admin()
    body = app_client().get(f"{BASE}/{target}", headers=headers).json()
    assert set(body) == IDENTITY_FIELDS and body["roles"] == ["mentor", "staff"]
    unknown = app_client().get(f"{BASE}/{uuid.uuid4()}", headers=headers)
    assert (unknown.status_code, unknown.json()) == (404, NOT_FOUND)
    assert app_client().get(f"{BASE}/not-a-uuid", headers=headers).status_code == 422


def test_no_answer_carries_a_credential_or_session():
    target = make_user()
    session_for(engine, target)
    _, headers = make_admin()
    hashed = account(target).hashed_password
    for response in (lookup(TARGET_EMAIL, headers), app_client().get(f"{BASE}/{target}", headers=headers),
                     suspend(target, headers), restore(target, headers)):
        assert set(response.json()) == IDENTITY_FIELDS
        assert hashed not in response.text and "token" not in response.text and "password" not in response.text


# --- Suspend and restore -----------------------------------------------------------------

def test_suspension_revokes_every_session_and_reset_proof_and_changes_nothing_else():
    target = make_user(TARGET_EMAIL, IdentityRole.STAFF)
    with Session(engine) as session:
        session.add(AcademyParticipant(user_id=target))
        session.add(LegalConsent(user_id=target, document_type=LegalDocumentType.TERMS_OF_SERVICE,
                                 document_version="terms-test-1"))
        session.commit()
    browsers = [session_for(engine, target), session_for(engine, target)]
    issue_reset_proofs(TARGET_EMAIL, target)
    assert len(reset_tokens(target)) == 1 and intent_states(target) == ["SENT", "PENDING"]
    _, headers = make_admin()

    response = suspend(target, headers)

    assert response.status_code == 200
    assert (response.json()["id"], response.json()["status"]) == (str(target), "suspended")
    assert account(target).status == AccountStatus.SUSPENDED
    assert all(row.revoked_at is not None and row.revoked_reason == SessionRevocationReason.SUSPENDED.value
               for row in sessions_of(target)) and len(sessions_of(target)) == 2
    assert [me(browser) for browser in browsers] == [401, 401]
    assert reset_tokens(target) == [] and intent_states(target) == ["SENT", "CANCELLED"]
    assert roles(target) == {IdentityRole.STAFF} and response.json()["roles"] == ["staff"]
    with Session(engine) as session:
        participant = session.exec(select(AcademyParticipant).where(AcademyParticipant.user_id == target)).one()
        assert participant.status.value == "active"
        assert len(session.exec(select(LegalConsent).where(LegalConsent.user_id == target)).all()) == 1
    assert login(app_client(), TARGET_EMAIL, PASSWORD).status_code == 401


def test_restore_revives_no_session_and_no_reset_proof():
    target = make_user()
    browser = session_for(engine, target)
    issue_reset_proofs(TARGET_EMAIL, target)
    _, headers = make_admin()
    assert suspend(target, headers).status_code == 200
    revoked = [(row.id, row.revoked_at) for row in sessions_of(target)]

    response = restore(target, headers)

    assert (response.status_code, response.json()["status"]) == (200, "active")
    assert account(target).status == AccountStatus.ACTIVE
    assert [(row.id, row.revoked_at) for row in sessions_of(target)] == revoked
    assert me(browser) == 401
    assert reset_tokens(target) == [] and intent_states(target) == ["SENT", "CANCELLED"]
    assert login(app_client(), TARGET_EMAIL, PASSWORD).status_code == 204  # signs in afresh


# Every state × action pair: only ACTIVE→suspend and SUSPENDED→restore apply.
MATRIX = [
    (status, action, (status, action) in {(AccountStatus.ACTIVE, "suspend"), (AccountStatus.SUSPENDED, "restore")})
    for status in AccountStatus for action in ("suspend", "restore")
]


@pytest.mark.parametrize("status,action,applies", MATRIX,
                         ids=[f"{status.value}-{action}" for status, action, _ in MATRIX])
def test_the_status_action_matrix(status, action, applies):
    target = make_user(status=status)
    with Session(engine) as session:  # an unrevoked session row, whatever the state, to see it untouched
        session.add(AuthSession(user_id=target, token_hash="0" * 64, created_at=utc_now_naive(),
                                last_seen_at=utc_now_naive(), absolute_expires_at=utc_now_naive() + timedelta(days=1)))
        session.commit()
    _, headers = make_admin()
    response = post(f"{BASE}/{target}/{action}", headers)
    if applies:
        assert response.status_code == 200
    else:
        assert (response.status_code, response.json()) == (409, INVALID_TRANSITION)
        assert account(target).status == status
        assert [row.revoked_at for row in sessions_of(target)] == [None]


def test_a_repeated_action_is_a_conflict_not_a_silent_success():
    target = make_user()
    _, headers = make_admin()
    assert suspend(target, headers).status_code == 200
    assert (suspend(target, headers).status_code, suspend(target, headers).json()) == (409, INVALID_TRANSITION)
    assert restore(target, headers).status_code == 200
    assert (restore(target, headers).status_code, restore(target, headers).json()) == (409, INVALID_TRANSITION)


def test_an_unknown_target_is_not_found():
    _, headers = make_admin()
    for action in ("suspend", "restore"):
        response = post(f"{BASE}/{uuid.uuid4()}/{action}", headers)
        assert (response.status_code, response.json()) == (404, NOT_FOUND)
        assert post(f"{BASE}/not-a-uuid/{action}", headers).status_code == 422


# --- Guards -----------------------------------------------------------------------------

def test_an_admin_cannot_act_on_their_own_identity():
    admin_id, headers = make_admin()
    for action in ("suspend", "restore"):
        response = post(f"{BASE}/{admin_id}/{action}", headers)
        assert (response.status_code, response.json()) == (409, SELF_TARGET)
    assert account(admin_id).status == AccountStatus.ACTIVE and me(headers) == 200


@pytest.mark.parametrize("target_roles", [(IdentityRole.ADMIN,), (IdentityRole.ADMIN, IdentityRole.STAFF)],
                         ids=["admin", "admin_and_staff"])
def test_no_lifecycle_action_applies_to_an_identity_holding_admin(target_roles):
    active = make_user("other-admin@example.com", *target_roles)
    browser = session_for(engine, active)
    suspended = make_user("suspended-admin@example.com", *target_roles, status=AccountStatus.SUSPENDED)
    _, headers = make_admin()
    for target, action in ((active, "suspend"), (suspended, "restore"), (active, "restore"), (suspended, "suspend")):
        response = post(f"{BASE}/{target}/{action}", headers)
        assert (response.status_code, response.json()) == (409, ADMIN_TARGET), (target, action)
    assert (account(active).status, account(suspended).status) == (AccountStatus.ACTIVE, AccountStatus.SUSPENDED)
    assert me(browser) == 200


def interfering(monkeypatch, name, change):
    """Run ``change`` on the action's own transaction just before the service
    decides: a change that committed after the request was authorized."""
    real = getattr(routes, name)

    def wrapped(session, *, actor_id, target_id, **kwargs):
        change(session, actor_id)
        return real(session, actor_id=actor_id, target_id=target_id, **kwargs)

    monkeypatch.setattr(routes, name, wrapped)


def drop_admin(session, actor_id):
    session.execute(delete(UserRole).where(UserRole.user_id == actor_id, UserRole.role == IdentityRole.ADMIN))


def suspend_actor(session, actor_id):
    session.get(UserAccount, actor_id).status = AccountStatus.SUSPENDED
    session.flush()


def revoke_actor_sessions(session, actor_id):
    """What a password change or reset of the actor does, under its lock."""
    revoke_all_sessions(session, actor_id, SessionRevocationReason.PASSWORD_RESET)
    session.flush()


def idle_expire_actor_sessions(session, actor_id):
    """The actor's session goes idle past the ADMIN timeout while the action
    waits: it was valid when the request resolved it."""
    for row in session.exec(select(AuthSession).where(AuthSession.user_id == actor_id)).all():
        row.created_at = row.last_seen_at = utc_now_naive() - ADMIN_SESSION_IDLE_TIMEOUT - timedelta(seconds=1)
    session.flush()


@pytest.mark.parametrize("change,expected", [(drop_admin, (403, FORBIDDEN)),
                                             (suspend_actor, (401, AUTHENTICATION_REQUIRED)),
                                             (revoke_actor_sessions, (401, AUTHENTICATION_REQUIRED)),
                                             (idle_expire_actor_sessions, (401, AUTHENTICATION_REQUIRED))],
                         ids=["admin_removed", "actor_suspended", "actor_session_revoked",
                              "actor_session_idle_expired"])
@pytest.mark.parametrize("action", ["suspend", "restore"])
def test_the_acting_identity_is_rechecked_inside_the_action(monkeypatch, change, expected, action):
    """Authorization came from the request's session snapshot; the action
    re-reads the actor's state, roles and session under its lock and refuses."""
    target = make_user(status=AccountStatus.ACTIVE if action == "suspend" else AccountStatus.SUSPENDED)
    admin_id, headers = make_admin()
    before = account(target).status
    interfering(monkeypatch, f"admin_{action}_identity", change)
    response = post(f"{BASE}/{target}/{action}", headers)
    assert (response.status_code, response.json()) == expected
    assert account(target).status == before
    assert IdentityRole.ADMIN in roles(admin_id) and account(admin_id).status == AccountStatus.ACTIVE  # rolled back
    assert me(headers) == 200


# --- Service ------------------------------------------------------------------------------

@pytest.mark.parametrize("apply", [admin_suspend_identity, admin_restore_identity])
def test_service_refusals_stage_nothing(apply):
    admin_id = make_user("admin@example.com", IdentityRole.ADMIN)
    staff = make_user("staff@example.com", IdentityRole.STAFF)
    other_admin = make_user("other@example.com", IdentityRole.ADMIN)
    pending = make_user("pending@example.com", status=AccountStatus.PENDING_VERIFICATION)
    admin_session, staff_session, other_admin_session = (session_id_for(user) for user in (admin_id, staff,
                                                                                            other_admin))
    revoked = session_id_for(admin_id)
    expired = session_id_for(admin_id, now=utc_now_naive() - SESSION_ABSOLUTE_LIFETIME - timedelta(minutes=1))
    idle = session_id_for(admin_id, now=utc_now_naive() - ADMIN_SESSION_IDLE_TIMEOUT - timedelta(seconds=1))
    with Session(engine) as session:
        revoked_row = session.get(AuthSession, revoked)
        revoked_row.revoked_at, revoked_row.revoked_reason = utc_now_naive(), SessionRevocationReason.LOGOUT.value
        session.commit()
    target = make_user("target@example.com")
    for actor, actor_session, target_id, refusal in (
            (admin_id, admin_session, admin_id, SelfTargetRefused),
            (admin_id, admin_session, other_admin, AdminTargetRefused),
            (admin_id, admin_session, uuid.uuid4(), IdentityNotFound),
            (staff, staff_session, pending, ActingIdentityNotAdmin),
            (pending, uuid.uuid4(), staff, ActingIdentityNotActive),
            (uuid.uuid4(), admin_session, staff, ActingIdentityNotActive),
            (admin_id, revoked, target, ActingIdentityNotActive),
            (admin_id, expired, target, ActingIdentityNotActive),
            (admin_id, idle, target, ActingIdentityNotActive),                 # idle past the ADMIN timeout
            (admin_id, uuid.uuid4(), target, ActingIdentityNotActive),        # no such session
            (admin_id, other_admin_session, target, ActingIdentityNotActive),  # another identity's session
    ):
        with Session(engine) as session:
            with pytest.raises(refusal):
                apply(session, actor_id=actor, actor_session_id=actor_session, target_id=target_id)
            assert not session.new and not session.dirty and not session.deleted
    assert account(target).status == AccountStatus.ACTIVE


def test_the_idle_deadline_follows_the_actors_current_roles():
    """ADMIN's idle timeout (12 hours, D-16) applies: a session idle just
    under it acts; one idle just over it is refused with nothing changed."""
    admin_id = make_user("admin@example.com", IdentityRole.ADMIN)
    first, second = make_user("first@example.com"), make_user("second@example.com")
    fresh_enough = session_id_for(admin_id, now=utc_now_naive() - ADMIN_SESSION_IDLE_TIMEOUT + timedelta(minutes=1))
    too_idle = session_id_for(admin_id, now=utc_now_naive() - ADMIN_SESSION_IDLE_TIMEOUT - timedelta(minutes=1))
    with Session(engine) as session:
        admin_suspend_identity(session, actor_id=admin_id, actor_session_id=fresh_enough, target_id=first)
        session.commit()
    with Session(engine) as session, pytest.raises(ActingIdentityNotActive):
        admin_suspend_identity(session, actor_id=admin_id, actor_session_id=too_idle, target_id=second)
    assert (account(first).status, account(second).status) == (AccountStatus.SUSPENDED, AccountStatus.ACTIVE)


def test_both_identity_rows_are_locked_in_ascending_id_order(monkeypatch):
    """The documented lock order: whichever of actor and target has the lower
    id first; the actor FOR SHARE, the target FOR UPDATE."""
    taken = []
    real_update, real_share = identity_service.lock_identity, identity_service._share_lock_identity
    monkeypatch.setattr(identity_service, "lock_identity",
                        lambda session, user_id: taken.append(("update", user_id)) or real_update(session, user_id))
    monkeypatch.setattr(identity_service, "_share_lock_identity",
                        lambda session, user_id: taken.append(("share", user_id)) or real_share(session, user_id))
    admin_id = make_user("admin@example.com", IdentityRole.ADMIN)
    admin_session = session_id_for(admin_id)
    for index in range(6):  # targets on both sides of the actor's id
        target = make_user(f"target{index}@example.com")
        taken.clear()
        with Session(engine) as session:
            admin_suspend_identity(session, actor_id=admin_id, actor_session_id=admin_session, target_id=target)
            session.commit()
        first_two = taken[:2]
        assert [user_id for _, user_id in first_two] == sorted((admin_id, target))
        assert dict((user_id, mode) for mode, user_id in first_two) == {admin_id: "share", target: "update"}


# --- Log ----------------------------------------------------------------------------------

def test_a_committed_action_logs_ids_and_states_only(caplog):
    target = make_user()
    admin_id, headers = make_admin()
    with caplog.at_level(logging.INFO, logger="wolvstreet.identity_admin"):
        suspend(target, headers)
        restore(target, headers)
        suspend(admin_id, headers)  # refused: not logged
        restore(target, headers)    # refused: not logged
    lines = [record.getMessage() for record in caplog.records if record.name == "wolvstreet.identity_admin"]
    assert lines == [
        f"identity.lifecycle action=suspend actor={admin_id} target={target} from=active to=suspended",
        f"identity.lifecycle action=restore actor={admin_id} target={target} from=suspended to=active",
    ]
    assert not any("@" in record.getMessage() for record in caplog.records)


def test_a_failure_after_the_transition_is_staged_rolls_everything_back_and_logs_nothing(monkeypatch, caplog):
    """The status change, session revocation and reset-proof invalidation are
    one transaction: a failure part-way through leaves none of them, and the
    log line, written only after the commit, is never written."""
    target = make_user()
    browser = session_for(engine, target)
    issue_reset_proofs(TARGET_EMAIL, target)
    _, headers = make_admin()
    real = identity_service._invalidate_reset_proofs

    def failing(session, user_id, **kwargs):
        real(session, user_id, **kwargs)  # staged, then the transaction fails
        raise RuntimeError("database went away")

    monkeypatch.setattr(identity_service, "_invalidate_reset_proofs", failing)
    with caplog.at_level(logging.INFO, logger="wolvstreet.identity_admin"):
        response = suspend(target, headers)
    assert response.status_code == 500 and response.json()["detail"]["code"] == "internal_error"
    assert account(target).status == AccountStatus.ACTIVE and me(browser) == 200
    assert len(reset_tokens(target)) == 1 and intent_states(target) == ["SENT", "PENDING"]
    assert not [record for record in caplog.records if record.name == "wolvstreet.identity_admin"]
