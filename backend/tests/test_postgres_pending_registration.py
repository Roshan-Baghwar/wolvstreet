"""V2 pending-registration lifecycle races against real PostgreSQL (opt-in,
like the other test_postgres_*.py modules): registration vs registration,
restart vs restart, restart vs verification, verification vs verification,
and identity + intent atomicity (D-36, D-39, D-51, D-52.2, D-53).

Ordering is made deterministic as in test_postgres_auth_cutover.py: one
transaction holds the identity lock open, the other runs in a thread, and the
test waits until PostgreSQL reports the thread's backend waiting on a lock
before the first commits.

The restart abuse control (D-49, D-50, D-52.5, D-53) is relaxed for the tests
about restart semantics and set explicitly where it is under test.

Set WOLVS_TEST_POSTGRES_URL (see test_postgres_migrations.py); otherwise every
test here is skipped.
"""
import os
import uuid
from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.passwords import verify_password
from app.core.time import utc_now_naive
from app.models import AccountStatus, EmailVerificationToken, LegalConsent, SecurityEmailIntent, UserAccount
from app.services.identity import (
    EmailVerificationFailed,
    RegistrationOutcome,
    apply_email_verification,
    apply_registration,
    prepare_email_verification,
    prepare_registration,
)
from tests.auth_helpers import app_client, login
from tests.identity_helpers import issue_verification_token
from tests.test_postgres_auth_cutover import WAIT, engine, executor, http, wait_until_something_blocks  # noqa: F401


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES_URL,
                                reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL pending-registration tests.")

CANDIDATE_A, CANDIDATE_B, CANDIDATE_C = "candidate-alpha-phrase", "candidate-bravo-phrase", "candidate-charlie-phrase"
TERMS, PRIVACY = "terms-test-1", "privacy-test-1"  # tests/conftest.py


@pytest.fixture(autouse=True)
def abuse_control(monkeypatch):
    """Returns a setter; by default restarts may follow each other freely."""
    settings = get_settings()

    def configure(cooldown=0, budget=1000):
        monkeypatch.setattr(settings, "EMAIL_VERIFICATION_COOLDOWN_SECONDS", cooldown)
        monkeypatch.setattr(settings, "EMAIL_VERIFICATION_BUDGET", budget)

    configure()
    return configure


def prepared(email, password):
    return prepare_registration(email=email, password=password, full_name="Pending Person",
                                accepted_terms_of_service_version=TERMS, accepted_privacy_policy_version=PRIVACY)


def register(engine, email, password, now=None) -> RegistrationOutcome:
    with Session(engine) as session:
        outcome = apply_registration(session, prepared(email, password), now=now)
        session.commit()
        return outcome


def registered(engine, password=CANDIDATE_A, now=None) -> tuple[uuid.UUID, str]:
    email = f"{uuid.uuid4().hex}@example.com"
    assert register(engine, email, password, now=now) == RegistrationOutcome.CREATED
    return identity(engine, email).id, email


def identity(engine, email) -> UserAccount:
    with Session(engine) as session:
        user = session.exec(select(UserAccount).where(UserAccount.email == email)).one()
        session.expunge(user)
        return user


def token(engine, user_id) -> str:
    with Session(engine) as session:
        plaintext = issue_verification_token(session, user_id)
        session.commit()
        return plaintext


def intent_states(engine, user_id) -> list[str]:
    with Session(engine) as session:
        return sorted(session.exec(select(SecurityEmailIntent.state).where(SecurityEmailIntent.user_id == user_id)).all())


def tokens_of(engine, user_id) -> list[EmailVerificationToken]:
    with Session(engine) as session:
        return session.exec(select(EmailVerificationToken).where(EmailVerificationToken.user_id == user_id)).all()


def verified(engine, plaintext, password):
    """Both proofs checked outside any transaction, as the route does."""
    with Session(engine) as session:
        return prepare_email_verification(session, plaintext, password)


def verify_http(client, plaintext, password):
    return client.post("/api/v1/auth/verify-email", json={"token": plaintext, "password": password})


# --- Registration vs registration ----------------------------------------------------

def test_concurrent_registrations_of_a_new_address_create_exactly_one_identity(engine, executor, http,
                                                                             abuse_control):
    """With the configured abuse control: one registration creates the
    identity; each loser of the insert race is applied again, finds it, and
    is a restart inside the cooldown -- refused, changing nothing. All six
    get the same answer."""
    abuse_control(cooldown=60, budget=5)
    email = f"{uuid.uuid4().hex}@example.com"
    passwords = [f"{CANDIDATE_A}-{n}" for n in range(6)]

    def submit(password):
        return http().post("/api/v1/auth/register", json={
            "email": email, "password": password, "full_name": "Racer",
            "accepted_terms_of_service_version": TERMS, "accepted_privacy_policy_version": PRIVACY})

    responses = list(executor.map(submit, passwords))
    assert [response.status_code for response in responses] == [202] * 6
    assert len({response.text for response in responses}) == 1
    with Session(engine) as session:
        [user] = session.exec(select(UserAccount).where(UserAccount.email == email)).all()
        consents = session.exec(select(LegalConsent).where(LegalConsent.user_id == user.id)).all()
    assert user.status == AccountStatus.PENDING_VERIFICATION
    assert intent_states(engine, user.id) == ["PENDING"] and len(consents) == 2
    [current] = [password for password in passwords if verify_password(password, user.hashed_password)]
    plaintext = token(engine, user.id)
    for password in passwords:
        if password != current:
            assert verify_http(http(), plaintext, password).status_code == 400
    assert verify_http(http(), plaintext, current).status_code == 200


# --- Restart vs restart --------------------------------------------------------------

def test_concurrent_restarts_serialize_on_the_identity(engine, executor):
    user_id, email = registered(engine)
    holder = Session(engine)
    try:
        assert apply_registration(holder, prepared(email, CANDIDATE_B)) == RegistrationOutcome.RESTARTED
        second = executor.submit(register, engine, email, CANDIDATE_C)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert second.result(timeout=WAIT) == RegistrationOutcome.RESTARTED
    user = identity(engine, email)
    assert verify_password(CANDIDATE_C, user.hashed_password)
    assert intent_states(engine, user_id) == ["CANCELLED", "CANCELLED", "PENDING"]
    with Session(engine) as session:
        assert len(session.exec(select(LegalConsent).where(LegalConsent.user_id == user_id)).all()) == 6


# --- Restart abuse control under concurrency ------------------------------------------

def test_concurrent_restarts_at_the_budget_boundary_admit_exactly_the_budget(engine, executor, abuse_control):
    """Budget 3 with no cooldown: the registration used one unit, so of eight
    simultaneous restarts exactly two are admitted, whatever the
    interleaving -- each is decided under the identity lock against the
    intents committed before it."""
    abuse_control(cooldown=0, budget=3)
    user_id, email = registered(engine)
    passwords = [f"{CANDIDATE_B}-{n}" for n in range(8)]
    outcomes = list(executor.map(lambda password: register(engine, email, password), passwords))
    assert sorted(outcome.value for outcome in outcomes) == ["refused"] * 6 + ["restarted"] * 2
    assert intent_states(engine, user_id) == ["CANCELLED", "CANCELLED", "PENDING"]
    with Session(engine) as session:
        assert len(session.exec(select(LegalConsent).where(LegalConsent.user_id == user_id)).all()) == 6
    admitted = [password for password, outcome in zip(passwords, outcomes) if outcome == RegistrationOutcome.RESTARTED]
    assert sum(verify_password(password, identity(engine, email).hashed_password) for password in admitted) == 1


@pytest.mark.parametrize("limit", ["cooldown", "budget"])
def test_a_restart_waiting_on_the_lock_is_judged_after_the_holder_commits(engine, executor, abuse_control, limit):
    """Two restarts cannot both pass one gate: the second waits for the
    first's identity lock, then sees its committed intent and is refused --
    by the cooldown, or by the budget it used up."""
    if limit == "cooldown":
        abuse_control(cooldown=60, budget=1000)
        user_id, email = registered(engine, now=utc_now_naive() - timedelta(minutes=2))
    else:
        abuse_control(cooldown=0, budget=2)
        user_id, email = registered(engine)
    holder = Session(engine)
    try:
        assert apply_registration(holder, prepared(email, CANDIDATE_B)) == RegistrationOutcome.RESTARTED
        second = executor.submit(register, engine, email, CANDIDATE_C)
        wait_until_something_blocks(engine)  # it is waiting for the lock, not already decided
        holder.commit()
    finally:
        holder.close()
    assert second.result(timeout=WAIT) == RegistrationOutcome.REFUSED
    assert verify_password(CANDIDATE_B, identity(engine, email).hashed_password)
    assert intent_states(engine, user_id) == ["CANCELLED", "PENDING"]


# --- Restart vs verification ---------------------------------------------------------

def test_a_verification_waiting_on_a_restart_cannot_activate_with_the_superseded_credential(engine, executor, http):
    """Token A and candidate A are verified (outside any lock) before the
    restart commits; the final transition waits for the restart and refuses."""
    user_id, email = registered(engine)
    plaintext = token(engine, user_id)
    holder = Session(engine)
    try:
        apply_registration(holder, prepared(email, CANDIDATE_B))
        attempt = executor.submit(verify_http, http(), plaintext, CANDIDATE_A)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    response = attempt.result(timeout=WAIT)
    assert response.status_code == 400
    user = identity(engine, email)
    assert user.status == AccountStatus.PENDING_VERIFICATION and user.email_verified_at is None
    assert verify_password(CANDIDATE_B, user.hashed_password)
    assert tokens_of(engine, user_id) == []  # proof A is gone
    assert verify_http(http(), plaintext, CANDIDATE_B).status_code == 400


def test_a_prepared_verification_never_survives_a_restart_committed_meanwhile(engine, executor):
    user_id, email = registered(engine)
    proof = verified(engine, token(engine, user_id), CANDIDATE_A)
    holder = Session(engine)
    try:
        apply_registration(holder, prepared(email, CANDIDATE_B))

        def finish():
            with Session(engine) as session:
                apply_email_verification(session, proof)
                session.commit()

        attempt = executor.submit(finish)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    with pytest.raises(EmailVerificationFailed):
        attempt.result(timeout=WAIT)
    assert identity(engine, email).status == AccountStatus.PENDING_VERIFICATION


def test_a_restart_waiting_on_a_verification_changes_nothing(engine, executor):
    """Verification commits first: the identity is ACTIVE, so the waiting
    registration is not a restart and changes no credential."""
    user_id, email = registered(engine)
    proof = verified(engine, token(engine, user_id), CANDIDATE_A)
    holder = Session(engine)
    try:
        apply_email_verification(holder, proof)
        restart = executor.submit(register, engine, email, CANDIDATE_B)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    assert restart.result(timeout=WAIT) == RegistrationOutcome.UNCHANGED
    user = identity(engine, email)
    assert user.status == AccountStatus.ACTIVE and verify_password(CANDIDATE_A, user.hashed_password)
    assert intent_states(engine, user_id) == ["CANCELLED"]


# --- Verification vs verification ----------------------------------------------------

def test_concurrent_verifications_of_one_token_activate_exactly_once(engine, executor):
    user_id, email = registered(engine)
    plaintext = token(engine, user_id)
    first, second = verified(engine, plaintext, CANDIDATE_A), verified(engine, plaintext, CANDIDATE_A)
    holder = Session(engine)
    try:
        apply_email_verification(holder, first)

        def replay():
            with Session(engine) as session:
                apply_email_verification(session, second)
                session.commit()

        attempt = executor.submit(replay)
        wait_until_something_blocks(engine)
        holder.commit()
    finally:
        holder.close()
    with pytest.raises(EmailVerificationFailed):
        attempt.result(timeout=WAIT)
    [row] = tokens_of(engine, user_id)
    assert row.consumed_at == identity(engine, email).email_verified_at


def test_simultaneous_http_verifications_succeed_once(engine, executor, http):
    user_id, email = registered(engine)
    plaintext = token(engine, user_id)
    responses = list(executor.map(lambda _: verify_http(http(), plaintext, CANDIDATE_A), range(6)))
    assert sorted(response.status_code for response in responses) == [200] + [400] * 5
    assert identity(engine, email).status == AccountStatus.ACTIVE


# --- The two-proof matrix over HTTP ----------------------------------------------------

def test_proofs_never_cross_a_restart_over_http(engine, http):
    user_id, email = registered(engine, CANDIDATE_A)
    token_a = token(engine, user_id)
    assert register(engine, email, CANDIDATE_B) == RegistrationOutcome.RESTARTED
    token_b = token(engine, user_id)
    for plaintext, password in ((token_a, CANDIDATE_A), (token_a, CANDIDATE_B), (token_b, CANDIDATE_A),
                                (token_b, "an-entirely-wrong-phrase")):
        assert verify_http(http(), plaintext, password).status_code == 400
        assert identity(engine, email).status == AccountStatus.PENDING_VERIFICATION
    assert verify_http(http(), token_b, CANDIDATE_B).status_code == 200
    assert verify_http(http(), token_b, CANDIDATE_B).status_code == 400  # replay
    assert login(http(), email, CANDIDATE_B).status_code == 204
    assert login(http(), email, CANDIDATE_A).status_code == 401


# --- Identity + intent atomicity -----------------------------------------------------

@pytest.mark.parametrize("restart", [False, True])
def test_identity_and_intent_commit_or_roll_back_together(engine, http, monkeypatch, restart):
    """PostgreSQL itself refuses the intent (a send deadline equal to its
    creation time violates ck_security_email_intent_send_deadline): the
    identity change, consent and token invalidation roll back with it."""
    if restart:
        user_id, email = registered(engine)
        token(engine, user_id)
    else:
        email = f"{uuid.uuid4().hex}@example.com"

    def snapshot():
        with Session(engine) as session:
            user = session.exec(select(UserAccount).where(UserAccount.email == email)).first()
            if user is None:
                return None
            rows = [session.exec(select(model).where(model.user_id == user.id)).all()
                    for model in (SecurityEmailIntent, EmailVerificationToken, LegalConsent)]
            return user.model_dump(), [[row.model_dump() for row in table] for table in rows]

    before = snapshot()
    http()  # installs the session override
    monkeypatch.setattr(get_settings(), "SECURITY_EMAIL_SEND_DEADLINE_SECONDS", 0)
    client = app_client(raise_server_exceptions=False, client=("198.51.100.200", 40000))
    response = client.post("/api/v1/auth/register", json={
        "email": email, "password": CANDIDATE_B, "full_name": "Other",
        "accepted_terms_of_service_version": TERMS, "accepted_privacy_policy_version": PRIVACY})
    assert response.status_code == 500 and "ck_security_email_intent" not in response.text
    assert snapshot() == before
