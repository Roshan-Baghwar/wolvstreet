"""D-17 pending-identity cleanup on SQLite (Layer 1 D-17, D-20 clarification,
D-52.6, D-53; delivery protocol §14, case 14).

``delete_expired_pending_identities`` removes a PENDING_VERIFICATION identity
once ``now`` reaches ``created_at`` + 7 days, with its consent and role rows
(deleted explicitly) and its intents, tokens and sessions (database
cascades), one identity per transaction. Nothing after registration moves the
deadline; identities that ever became ACTIVE are never touched. Foreign keys
are enforced here so the cascades and an unexpected dependent row behave as
on PostgreSQL. Row-locking races run against real PostgreSQL in
test_postgres_pending_cleanup.py.
"""
import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.config import get_settings
from app.models import (
    AccountStatus,
    AuthSession,
    EmailVerificationToken,
    IdentityRole,
    LegalConsent,
    LoginThrottle,
    SecurityEmailIntent,
    UserAccount,
    UserRole,
)
from app.models.academy import AcademyParticipant
from app.services import security_email_worker as worker
from app.services.identity import (
    PENDING_IDENTITY_LIFETIME,
    EmailVerificationFailed,
    RegistrationOutcome,
    ResendOutcome,
    apply_email_verification,
    apply_registration,
    apply_verification_resend,
    create_user,
    deactivate_identity,
    delete_expired_pending_identities,
    delete_expired_pending_identity,
    expired_pending_identities,
    pending_cleanup_deadline,
    prepare_email_verification,
    prepare_registration,
    suspend_identity,
)
from app.services.security_email_worker import ProcessResult, process_intent
from tests.security_email_helpers import NEW_PASSWORD, PASSWORD, PRIVACY, TERMS, RecordingProvider

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@event.listens_for(engine, "connect")
def enforce_foreign_keys(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")


EMAIL = "pending.person@example.com"
T0 = datetime(2026, 10, 1, 9, 0)
DEADLINE = T0 + PENDING_IDENTITY_LIFETIME
SECOND, MINUTE, DAY = timedelta(seconds=1), timedelta(minutes=1), timedelta(days=1)
settings = get_settings()


@pytest.fixture(autouse=True)
def database(monkeypatch):
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(worker.random, "uniform", lambda low, high: high)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", 1000)


# --- Helpers ---------------------------------------------------------------------------

def register(email=EMAIL, password=PASSWORD, now=T0) -> RegistrationOutcome:
    prepared = prepare_registration(email=email, password=password, full_name="Pending Person",
                                    accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)
    with Session(engine) as session:
        outcome = apply_registration(session, prepared, now=now)
        session.commit()
        return outcome


def account(email=EMAIL):
    with Session(engine) as session:
        user = session.exec(select(UserAccount).where(UserAccount.email == email)).first()
        if user is not None:
            session.expunge(user)
        return user


def rows(model, user_id) -> list:
    with Session(engine) as session:
        return list(session.exec(select(model).where(model.user_id == user_id)).all())


def cleanup(now, limit=100) -> int:
    return delete_expired_pending_identities(engine, now=now, limit=limit)


def unsent_intent(user_id) -> SecurityEmailIntent:
    [intent] = [row for row in rows(SecurityEmailIntent, user_id) if row.state == "PENDING"]
    return intent


def send(user_id, now) -> str:
    """The worker sends the identity's unsent intent at ``now``; returns the emailed token."""
    provider = RecordingProvider()
    assert process_intent(engine, provider, unsent_intent(user_id).id, user_id, now=now) == ProcessResult.SENT
    return provider.tokens[-1]


def fresh_intent(now) -> None:
    """A resend at ``now``: the registration's intent is long past its send
    deadline by then, so it is finished and a new one committed (B')."""
    with Session(engine) as session:
        assert apply_verification_resend(session, EMAIL, now=now) == ResendOutcome.QUEUED
        session.commit()


def verify(token, now, password=PASSWORD):
    with Session(engine) as session:
        prepared = prepare_email_verification(session, token, password, now=now)
    with Session(engine) as session:
        apply_email_verification(session, prepared, now=now)
        session.commit()


def everything_of(user_id) -> dict:
    return {model.__name__: len(rows(model, user_id))
            for model in (LegalConsent, UserRole, SecurityEmailIntent, EmailVerificationToken, AuthSession)}


GONE = {"LegalConsent": 0, "UserRole": 0, "SecurityEmailIntent": 0, "EmailVerificationToken": 0, "AuthSession": 0}


# --- Eligibility and the 7-day boundary ----------------------------------------------------------

def test_the_deadline_is_seven_days_after_registration():
    register()
    assert pending_cleanup_deadline(account()) == DEADLINE == T0 + timedelta(days=7)


def test_a_pending_identity_is_kept_until_the_exact_deadline_and_removed_at_it():
    register()
    assert cleanup(DEADLINE - SECOND) == 0 and account() is not None
    assert cleanup(DEADLINE) == 1 and account() is None


def test_candidate_discovery_matches_the_predicate_oldest_first_and_is_bounded():
    for offset, email in enumerate(["c@example.com", "a@example.com", "b@example.com"]):
        register(email, now=T0 + offset * MINUTE)
    register("young@example.com", now=T0 + DAY)
    with Session(engine) as session:
        ids = expired_pending_identities(session, now=DEADLINE + 2 * MINUTE, limit=2)
        with pytest.raises(ValueError):
            expired_pending_identities(session, now=DEADLINE, limit=0)
    assert ids == [account("c@example.com").id, account("a@example.com").id]
    assert cleanup(DEADLINE + 2 * MINUTE, limit=2) == 2
    assert [account(e) is None for e in ("c@example.com", "a@example.com", "b@example.com", "young@example.com")] \
        == [True, True, False, False]


@pytest.mark.parametrize("make", ["active", "suspended", "deactivated", "verified_by_link"])
def test_an_identity_that_ever_became_active_is_never_removed_and_keeps_its_consent(make):
    if make == "verified_by_link":
        register()
        verify(send(account().id, T0 + MINUTE), T0 + 2 * MINUTE)
    else:
        with Session(engine) as session:
            user = create_user(session, email=EMAIL, password=PASSWORD, full_name="Operator Made")
            user.created_at = T0
            session.add(user)
            session.flush()
            session.add(LegalConsent(user_id=user.id, document_type="TERMS_OF_SERVICE", document_version=TERMS))
            session.flush()
            if make == "suspended":
                suspend_identity(session, user.id)
            elif make == "deactivated":
                deactivate_identity(session, user.id)
            session.commit()
    user = account()
    before = everything_of(user.id)
    assert before["LegalConsent"] >= 1
    assert cleanup(DEADLINE + 365 * DAY) == 0
    with Session(engine) as session:
        assert delete_expired_pending_identity(session, user.id, now=DEADLINE + 365 * DAY) is False
    assert account().status == user.status and everything_of(user.id) == before


# --- What is removed ---------------------------------------------------------------------------

def test_cleanup_removes_consent_roles_intents_tokens_and_sessions_but_not_throttles():
    register()
    user_id = account().id
    send(user_id, T0 + MINUTE)  # a SENT intent and its token
    with Session(engine) as session:  # a PENDING intent of a resend
        assert apply_verification_resend(session, EMAIL, now=T0 + 2 * MINUTE) == ResendOutcome.QUEUED
        session.commit()
    with Session(engine) as session:  # rows a pending identity should never have
        session.add(UserRole(user_id=user_id, role=IdentityRole.ADMIN))
        session.add(AuthSession(user_id=user_id, token_hash="a" * 64, created_at=T0, last_seen_at=T0,
                                absolute_expires_at=T0 + 90 * DAY))
        session.add(LoginThrottle(key_hash="b" * 64, window_started_at=T0, attempts=1))
        session.commit()
    before = everything_of(user_id)
    assert before == {"LegalConsent": 2, "UserRole": 1, "SecurityEmailIntent": 2,
                      "EmailVerificationToken": 1, "AuthSession": 1}
    assert cleanup(DEADLINE) == 1
    assert account() is None and everything_of(user_id) == GONE
    with Session(engine) as session:
        assert len(session.exec(select(LoginThrottle)).all()) == 1  # independent (D-41)


def test_a_pending_identity_without_recorded_consent_is_removed_too():
    with Session(engine) as session:  # e.g. one created before consent was captured
        user = create_user(session, email=EMAIL, password=PASSWORD, full_name="Legacy", email_verified=False)
        user.created_at = T0
        session.commit()
    assert cleanup(DEADLINE) == 1 and account() is None


def test_the_emailed_token_of_a_removed_identity_verifies_nothing():
    register()
    token = send(account().id, T0 + MINUTE)
    assert cleanup(DEADLINE) == 1
    with pytest.raises(EmailVerificationFailed):
        verify(token, DEADLINE + MINUTE)


# --- Nothing after registration moves the deadline (D-53) ---------------------------------------

def test_restarts_resends_retries_and_tokens_never_extend_the_pending_lifetime():
    register()
    user_id = account().id
    send(user_id, T0 + MINUTE)
    assert register(password=NEW_PASSWORD, now=T0 + 6 * DAY) == RegistrationOutcome.RESTARTED
    send(user_id, T0 + 6 * DAY + MINUTE)
    with Session(engine) as session:
        assert apply_verification_resend(session, EMAIL, now=DEADLINE - MINUTE) == ResendOutcome.QUEUED
        session.commit()
    user = account()
    assert user.created_at == T0 and pending_cleanup_deadline(user) == DEADLINE
    assert cleanup(DEADLINE) == 1 and everything_of(user_id) == GONE


def test_eligible_is_not_invalid_verification_before_cleanup_runs_activates_and_wins():
    register()
    fresh_intent(DEADLINE - 2 * MINUTE)
    token = send(account().id, DEADLINE - MINUTE)
    verify(token, DEADLINE + MINUTE)  # past the deadline, before any cleanup pass
    assert cleanup(DEADLINE + DAY) == 0 and account().status == AccountStatus.ACTIVE


def test_registering_again_after_cleanup_creates_a_new_identity_with_a_new_deadline():
    register()
    old_id = account().id
    assert cleanup(DEADLINE) == 1
    assert register(now=DEADLINE + MINUTE) == RegistrationOutcome.CREATED
    user = account()
    assert user.id != old_id and pending_cleanup_deadline(user) == DEADLINE + MINUTE + PENDING_IDENTITY_LIFETIME


# --- Worker: an attempt in flight while cleanup runs --------------------------------------------

def test_cleanup_during_a_provider_call_leaves_nothing_for_t2_and_resurrects_nothing():
    register()
    user_id = account().id
    fresh_intent(DEADLINE - 2 * MINUTE)
    intent_id = unsent_intent(user_id).id
    removed = []
    provider = RecordingProvider(on_send=lambda _message: removed.append(cleanup(DEADLINE)))
    assert process_intent(engine, provider, intent_id, user_id, now=DEADLINE - MINUTE) == ProcessResult.NO_CHANGE
    assert removed == [1] and len(provider.sent) == 1  # T1 committed, the email went out, T2 found nothing
    assert account() is None and everything_of(user_id) == GONE
    with pytest.raises(EmailVerificationFailed):
        verify(provider.tokens[0], DEADLINE + MINUTE)


def test_the_worker_sends_nothing_for_an_intent_of_a_removed_identity():
    register()
    user_id = account().id
    intent_id = unsent_intent(user_id).id
    assert cleanup(DEADLINE) == 1
    provider = RecordingProvider()
    assert process_intent(engine, provider, intent_id, user_id, now=DEADLINE + MINUTE) == ProcessResult.SKIPPED
    assert provider.sent == []


# --- Idempotency, rollback and isolation of failures --------------------------------------------

def test_cleanup_is_repeatable_and_a_vanished_identity_is_skipped():
    register()
    user_id = account().id
    assert cleanup(DEADLINE) == 1
    assert cleanup(DEADLINE) == 0
    with Session(engine) as session:
        assert delete_expired_pending_identity(session, user_id, now=DEADLINE) is False
        assert delete_expired_pending_identity(session, uuid.uuid4(), now=DEADLINE) is False


def test_a_cleanup_transaction_rolled_back_before_commit_changes_nothing():
    register()
    user_id = account().id
    before = everything_of(user_id)
    with Session(engine) as session:
        assert delete_expired_pending_identity(session, user_id, now=DEADLINE) is True
        session.rollback()
    assert account() is not None and everything_of(user_id) == before
    assert cleanup(DEADLINE) == 1  # and a later pass completes it


def test_an_unexpected_dependent_row_rolls_back_only_that_identity(caplog):
    for offset, email in enumerate(["first@example.com", "blocked@example.com", "last@example.com"]):
        register(email, now=T0 + offset * MINUTE)
    blocked = account("blocked@example.com")
    with Session(engine) as session:  # a pending identity should never participate in a product
        session.add(AcademyParticipant(user_id=blocked.id))
        session.commit()
    before = everything_of(blocked.id)
    assert cleanup(DEADLINE + DAY) == 2
    assert account("first@example.com") is None and account("last@example.com") is None
    assert account("blocked@example.com") is not None and everything_of(blocked.id) == before  # nothing partial
    assert f"identity.pending_cleanup_failed user={blocked.id} error=IntegrityError" in caplog.text
    assert cleanup(DEADLINE + DAY) == 0  # it stays until someone looks at it; nothing else is held up
