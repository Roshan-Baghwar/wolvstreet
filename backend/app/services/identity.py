"""Identity provisioning, public registration (with registration restart),
verification-email resend, credential-bound email verification,
credential verification, password reset and pending-identity cleanup.

This module knows about identities, credentials and roles only. It must not
decide Academy, Lab, Floor or Mind participation.
"""
import hashlib
import logging
import re
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Iterable, Optional

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import Engine, delete
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.time import utc_now_naive
from app.models import (
    AccountStatus,
    AuthSession,
    EmailVerificationToken,
    IdentityRole,
    LegalConsent,
    LegalDocumentType,
    PasswordResetToken,
    SecurityEmailIntent,
    SecurityEmailIntentState,
    SecurityEmailPurpose,
    SessionRevocationReason,
    UserAccount,
    UserRole,
)
from app.services.auth_sessions import (
    IssuedSession,
    create_session,
    idle_timeout_for,
    lock_identity,
    revoke_all_sessions,
    revoke_session,
)
from app.services.credentials import (
    PasswordRejected,
    assess_new_password,
    hash_new_password,
    set_password,
    stage_credential_upgrade,
    store_new_password,
    verify_credential,
)
from app.services.credentials.breach import BreachedPasswordChecker
from app.services.security_email import (
    cancel_unsent_intents,
    create_intent,
    finish_exhausted_intent,
    intent_allowed,
    intent_exhausted,
    verification_intent_allowed,
)


logger = logging.getLogger("app.identity")

_EMAIL = TypeAdapter(EmailStr)


def normalise_email(email: str) -> str:
    return email.strip().lower()


def validated_email(email: str) -> str:
    """Normalised, syntactically valid, deliverable-looking address; ValueError otherwise.

    Applied when provisioning identities. Stored rows are not re-validated on
    read: historical/verifier rows (e.g. ``@example.invalid``) must not break
    authentication or /auth/me.
    """
    return normalise_email(str(_EMAIL.validate_python(normalise_email(email))))


def find_user_by_email(session: Session, email: str) -> Optional[UserAccount]:
    return session.exec(select(UserAccount).where(UserAccount.email == normalise_email(email))).first()


def create_user(
    session: Session,
    *,
    email: str,
    password: str,
    full_name: str,
    roles: Iterable[IdentityRole] = (),
    email_verified: bool = True,
) -> UserAccount:
    """Stage a new identity (and any roles) on ``session``; the caller commits.

    No role is implied: an identity created without ``roles`` holds none, and
    ADMIN is only ever granted when explicitly requested. Identities
    provisioned by an operator are vouched for by that operator and start
    verified and ACTIVE; ``email_verified=False`` stages a bare
    PENDING_VERIFICATION identity (fixtures). Public registration does not use
    this: ``apply_registration`` also commits its consent and verification
    intent.

    ``password`` is hashed as given; callers accepting a user-chosen password
    run ``assess_new_password`` first.
    """
    user = UserAccount(email=validated_email(email), full_name=full_name.strip(),
                       status=AccountStatus.ACTIVE if email_verified else AccountStatus.PENDING_VERIFICATION,
                       email_verified_at=utc_now_naive() if email_verified else None)
    set_password(user, password)
    user.role_grants = [UserRole(role=role) for role in dict.fromkeys(roles)]
    session.add(user)
    return user


# --- Authentication-affecting changes --------------------------------------------
#
# Each of these locks the identity row (the authentication serialization
# anchor, D-36/D-39; app/services/auth_sessions.py) before changing it, and
# revokes the identity's sessions in the same transaction when the change
# invalidates them. They stage; the caller commits.

def _locked(session: Session, user_id) -> UserAccount:
    user = lock_identity(session, user_id)
    if user is None:
        raise LookupError("Identity not found.")
    return user


def grant_role(session: Session, user: UserAccount, role: IdentityRole, *, now: Optional[datetime] = None) -> None:
    """Grant ``role``. Granting ADMIN shortens the idle timeout and raises
    privilege, so it revokes every session: the identity signs in afresh (D-36)."""
    user = _locked(session, user.id)
    if role in user.roles:
        return
    user.role_grants.append(UserRole(role=role))
    session.add(user)
    if role == IdentityRole.ADMIN:
        revoke_all_sessions(session, user.id, SessionRevocationReason.PRIVILEGE_CHANGE, now=now)


def revoke_role(session: Session, user: UserAccount, role: IdentityRole, *, now: Optional[datetime] = None) -> None:
    """Remove ``role``. Removing ADMIN revokes every session (D-36)."""
    user = _locked(session, user.id)
    if role not in user.roles:
        return
    user.role_grants = [grant for grant in user.role_grants if grant.role != role]
    session.add(user)
    if role == IdentityRole.ADMIN:
        revoke_all_sessions(session, user.id, SessionRevocationReason.PRIVILEGE_CHANGE, now=now)


class IdentityTransitionError(ValueError):
    """The lifecycle transition is not defined from the identity's current state (§5.1)."""


def _transition(session: Session, user_id, source: AccountStatus, target: AccountStatus) -> UserAccount:
    user = _locked(session, user_id)
    if user.status != source:
        raise IdentityTransitionError(f"Only a {source.name} identity can become {target.name}.")
    user.status = target
    session.add(user)
    return user


def suspend_identity(session: Session, user_id, *, now: Optional[datetime] = None) -> UserAccount:
    """ACTIVE -> SUSPENDED, revoking every session and every outstanding
    password-reset proof in the same transaction (§5.4, D-52.2)."""
    user = _transition(session, user_id, AccountStatus.ACTIVE, AccountStatus.SUSPENDED)
    revoke_all_sessions(session, user.id, SessionRevocationReason.SUSPENDED, now=now)
    _invalidate_reset_proofs(session, user.id, now=now)
    return user


def deactivate_identity(session: Session, user_id, *, now: Optional[datetime] = None) -> UserAccount:
    """ACTIVE -> DEACTIVATED, revoking every session and every outstanding
    password-reset proof in the same transaction (§5.5, D-52.2)."""
    user = _transition(session, user_id, AccountStatus.ACTIVE, AccountStatus.DEACTIVATED)
    revoke_all_sessions(session, user.id, SessionRevocationReason.DEACTIVATED, now=now)
    _invalidate_reset_proofs(session, user.id, now=now)
    return user


def restore_identity(session: Session, user_id) -> UserAccount:
    """SUSPENDED -> ACTIVE. Revoked sessions stay revoked: the identity signs in again (§5.6)."""
    return _transition(session, user_id, AccountStatus.SUSPENDED, AccountStatus.ACTIVE)


# --- ADMIN identity lifecycle (G-3A, Issue #140) ---------------------------------
#
# An ADMIN suspends or restores another identity through the services above.
# Deactivation is not offered (Issue #140 D1). One transaction:
#
#   1. refuse a self-target before anything is locked or read;
#   2. lock both identity rows in ascending id order -- the actor FOR SHARE,
#      the target FOR UPDATE -- so two administrators acting on each other
#      queue instead of deadlocking;
#   3. re-check the actor: still ACTIVE, verified and holding ADMIN, and the
#      session the request came with still valid -- unrevoked, unexpired and
#      not idle past the timeout for the actor's current roles (the
#      request was authorized from an earlier snapshot; a concurrent
#      suspension, ADMIN removal, password change or reset of the actor locks
#      its row FOR UPDATE and revokes its sessions in that transaction, so it
#      has either committed and is seen here or waits for this commit);
#   4. refuse a target that holds ADMIN (D2: admin-on-admin is not offered);
#   5. apply the transition, which revokes sessions and reset proofs as above.
#
# Roles are read with an explicit query after the row lock, never from an
# already-loaded ``role_grants`` collection: the actor's was loaded when the
# request resolved its session. The caller commits.

class AdminLifecycleRefused(Exception):
    """An ADMIN lifecycle action refused before any change."""


class ActingIdentityNotActive(AdminLifecycleRefused):
    """The acting identity is gone, no longer ACTIVE or unverified, or the
    session the request came with has been revoked or has expired (absolute
    or idle)."""


class ActingIdentityNotAdmin(AdminLifecycleRefused):
    """The acting identity no longer holds ADMIN."""


class SelfTargetRefused(AdminLifecycleRefused):
    """An ADMIN may not change their own lifecycle state (D3)."""


class AdminTargetRefused(AdminLifecycleRefused):
    """The target holds ADMIN; admin-on-admin lifecycle actions are not offered (D2)."""


class IdentityNotFound(AdminLifecycleRefused, LookupError):
    """No identity has that id."""


def roles_of(session: Session, user_id: uuid.UUID) -> frozenset[IdentityRole]:
    """The identity's roles as currently stored, read by query."""
    return frozenset(session.exec(select(UserRole.role).where(UserRole.user_id == user_id)).all())


def _share_lock_identity(session: Session, user_id: uuid.UUID) -> Optional[UserAccount]:
    return session.exec(
        select(UserAccount).where(UserAccount.id == user_id)
        .with_for_update(read=True).execution_options(populate_existing=True)
    ).first()


def _acting_session_valid(session: Session, actor_id: uuid.UUID, actor_session_id: uuid.UUID,
                          actor_roles: frozenset[IdentityRole]) -> bool:
    """The request's session is still valid by the canonical rule
    (``session_is_valid``): unrevoked, before its absolute expiry, and before
    its idle deadline for the actor's roles as re-read under the lock."""
    auth_session = session.exec(
        select(AuthSession).where(AuthSession.id == actor_session_id).execution_options(populate_existing=True)
    ).first()
    now = utc_now_naive()
    return (auth_session is not None and auth_session.user_id == actor_id and auth_session.revoked_at is None
            and now < auth_session.absolute_expires_at
            and now < auth_session.last_seen_at + idle_timeout_for(actor_roles))


def _admin_lifecycle(session: Session, actor_id: uuid.UUID, actor_session_id: uuid.UUID, target_id: uuid.UUID,
                     apply) -> UserAccount:
    if actor_id == target_id:
        raise SelfTargetRefused()
    locked = {}
    for user_id in sorted((actor_id, target_id)):
        lock = lock_identity if user_id == target_id else _share_lock_identity
        locked[user_id] = lock(session, user_id)
    actor, target = locked[actor_id], locked[target_id]
    actor_roles = roles_of(session, actor_id)
    if (actor is None or actor.status != AccountStatus.ACTIVE or actor.email_verified_at is None
            or not _acting_session_valid(session, actor_id, actor_session_id, actor_roles)):
        raise ActingIdentityNotActive()
    if IdentityRole.ADMIN not in actor_roles:
        raise ActingIdentityNotAdmin()
    if target is None:
        raise IdentityNotFound()
    if IdentityRole.ADMIN in roles_of(session, target_id):
        raise AdminTargetRefused()
    return apply(target_id)


def admin_suspend_identity(session: Session, *, actor_id: uuid.UUID, actor_session_id: uuid.UUID,
                           target_id: uuid.UUID, now: Optional[datetime] = None) -> UserAccount:
    """``actor_id``, acting through its session ``actor_session_id``, suspends
    ``target_id`` (ACTIVE -> SUSPENDED); see above. Raises an
    ``AdminLifecycleRefused`` or ``IdentityTransitionError`` with nothing
    staged."""
    return _admin_lifecycle(session, actor_id, actor_session_id, target_id,
                            lambda user_id: suspend_identity(session, user_id, now=now))


def admin_restore_identity(session: Session, *, actor_id: uuid.UUID, actor_session_id: uuid.UUID,
                           target_id: uuid.UUID) -> UserAccount:
    """``actor_id`` restores ``target_id`` (SUSPENDED -> ACTIVE); no session
    or reset proof comes back. Raises as ``admin_suspend_identity``."""
    return _admin_lifecycle(session, actor_id, actor_session_id, target_id,
                            lambda user_id: restore_identity(session, user_id))


# --- Login (D-09, D-17, D-39, D-45) ---------------------------------------------
#
#   verify_login        read the identity, END the read transaction, then run
#                       Argon2id with no transaction or lock open
#   establish_session   one short transaction on the serialization anchor:
#                       stage any Argon2id parameter upgrade, re-read the
#                       identity FOR SHARE, insert the session; caller commits
#
# The login route counts the attempt (app/services/login_throttle.py) and
# commits that first, and sets the cookie only after establish_session's
# transaction has committed.


class LoginRefused(Exception):
    """Unknown identity, wrong password, or an identity that may not sign in
    (SUSPENDED, DEACTIVATED). Deliberately one error for every case, so the
    caller cannot tell them apart."""


class EmailVerificationRequired(Exception):
    """The password is correct, but the identity is PENDING_VERIFICATION (D-45).
    Only someone who knows the password learns this; no session is created."""


@dataclass(frozen=True)
class VerifiedLogin:
    """A password verified for an identity that may sign in, as of the read
    that preceded verification; ``establish_session`` re-checks it."""

    user_id: uuid.UUID
    verified_hash: str = field(repr=False)
    replacement_hash: Optional[str] = field(default=None, repr=False)


def verify_login(session: Session, email: str, password: str) -> VerifiedLogin:
    """Verify sign-in credentials. Raises ``LoginRefused`` or
    ``EmailVerificationRequired``; writes nothing.

    The identity is read and the read transaction ended *before* Argon2id runs,
    so no transaction is open while hashing. Ending it rolls back whatever is
    open on ``session``: call this with nothing uncommitted (the login route
    has already committed its throttle counters). A failure costs one Argon2id
    computation whether or not the account exists.
    """
    user = find_user_by_email(session, email)
    snapshot = None if user is None else (user.id, user.hashed_password, user.status, user.email_verified_at)
    session.rollback()  # ends the read; nothing is staged
    check = verify_credential(password, snapshot[1] if snapshot else None)
    if snapshot is None or not check.valid:
        raise LoginRefused()
    user_id, stored_hash, status, email_verified_at = snapshot
    if status == AccountStatus.PENDING_VERIFICATION:
        raise EmailVerificationRequired()
    if status != AccountStatus.ACTIVE or email_verified_at is None:
        raise LoginRefused()
    return VerifiedLogin(user_id=user_id, verified_hash=stored_hash, replacement_hash=check.replacement_hash)


def establish_session(session: Session, verified: VerifiedLogin, *, now: Optional[datetime] = None) -> IssuedSession:
    """Stage the new session for a verified login; the caller commits at once
    and only then hands the token to the browser (D-39).

    Raises ``SessionNotCreated`` if, since verification, the identity stopped
    being ACTIVE and verified or its credential changed.
    """
    credential = stage_credential_upgrade(session, verified.user_id, verified_hash=verified.verified_hash,
                                          replacement_hash=verified.replacement_hash)
    return create_session(session, user_id=verified.user_id, verified_password_hash=credential, now=now)


# --- Authenticated password change (D-10, D-29, D-36, D-39) ----------------------
#
#   prepare_password_change  read the identity, END the read transaction, then
#                            verify the current password, screen the new one
#                            (policy, breached passwords) and hash it -- with
#                            no transaction or lock open
#   apply_password_change    one short transaction on the serialization anchor:
#                            lock the identity FOR UPDATE, re-check it, store
#                            the credential, revoke EVERY session (the current
#                            one included) and create exactly one new session;
#                            caller commits
#
# The route counts the attempt first (record_password_change_attempt, committed
# on its own, D-41) and sets the new session's cookie only after
# apply_password_change's transaction has committed. Identity state, roles,
# participation and email verification are never touched.


class CurrentPasswordIncorrect(Exception):
    """The current password presented with a password change is wrong."""


class PasswordChangeRefused(Exception):
    """The identity no longer permits the change: it is gone, not ACTIVE,
    unverified, its credential or profile changed since the current password
    was verified, or the session making the change has ended meanwhile.
    Nothing is changed. Deliberately one error for every case."""


@dataclass(frozen=True)
class PreparedPasswordChange:
    """A verified current password and a screened, hashed new one, as of the
    read that preceded verification; ``apply_password_change`` re-checks it."""

    user_id: uuid.UUID
    email: str
    full_name: str
    verified_hash: str = field(repr=False)
    new_hash: str = field(repr=False)


def prepare_password_change(session: Session, user_id: uuid.UUID, current_password: str, new_password: str,
                            *, breach_checker: Optional[BreachedPasswordChecker] = None) -> PreparedPasswordChange:
    """Verify ``current_password`` and prepare ``new_password`` for the
    identity ``user_id``. Raises ``CurrentPasswordIncorrect``,
    ``PasswordRejected`` (policy, D-08/D-21) or ``PasswordChangeRefused``;
    writes nothing.

    As in ``verify_login``, the identity is read and the read transaction ended
    *before* any Argon2id computation or breached-password lookup, so nothing
    is open or locked meanwhile: call it with nothing uncommitted (the route has
    already committed its throttle counter).
    """
    user = session.exec(
        select(UserAccount).where(UserAccount.id == user_id).execution_options(populate_existing=True)
    ).first()
    snapshot = None if user is None else (user.hashed_password, user.status, user.email_verified_at,
                                          user.email, user.full_name)
    session.rollback()  # ends the read; nothing is staged
    check = verify_credential(current_password, snapshot[0] if snapshot else None)
    if snapshot is None or snapshot[1] != AccountStatus.ACTIVE or snapshot[2] is None:
        raise PasswordChangeRefused()
    if not check.valid:
        raise CurrentPasswordIncorrect()
    stored_hash, _, _, email, full_name = snapshot
    assess_new_password(new_password, email=email, full_name=full_name, breach_checker=breach_checker)
    return PreparedPasswordChange(user_id=user_id, email=email, full_name=full_name, verified_hash=stored_hash,
                                  new_hash=hash_new_password(new_password))


def apply_password_change(session: Session, prepared: PreparedPasswordChange, *, current_session_id: uuid.UUID,
                          now: Optional[datetime] = None) -> IssuedSession:
    """Stage the password change and the one session that survives it; the
    caller commits at once and only then hands the token to the browser (D-29).

    Locks the identity ``FOR UPDATE`` (D-36) and re-checks that it is still
    ACTIVE and verified, with the credential that was verified and the email
    and name the new password was screened against. Then revokes the session
    making the change -- which must still be unrevoked, so a concurrent logout
    or revocation wins -- and every other session (``PASSWORD_CHANGE``),
    invalidates every outstanding password-reset proof (D-52.2), stores the
    new credential and creates exactly one new session. Raises
    ``PasswordChangeRefused`` otherwise; the caller rolls back.
    """
    user = lock_identity(session, prepared.user_id)
    if (user is None or user.status != AccountStatus.ACTIVE or user.email_verified_at is None
            or not secrets.compare_digest(user.hashed_password.encode(), prepared.verified_hash.encode())
            or (user.email, user.full_name) != (prepared.email, prepared.full_name)):
        raise PasswordChangeRefused()
    if not revoke_session(session, current_session_id, SessionRevocationReason.PASSWORD_CHANGE, now=now):
        raise PasswordChangeRefused()
    revoke_all_sessions(session, user.id, SessionRevocationReason.PASSWORD_CHANGE, now=now)
    _invalidate_reset_proofs(session, user.id, now=now)
    store_new_password(user, prepared.new_hash)
    session.add(user)
    session.flush()
    return create_session(session, user_id=user.id, verified_password_hash=prepared.new_hash, now=now)


# --- Public registration (D-06, D-17, D-20, D-51, D-52, D-53) --------------------
#
#   prepare_registration  validate and normalise the request, check the legal
#                         consent, screen the candidate password (policy,
#                         breached passwords) and hash it -- no database
#                         access, so nothing is open or locked meanwhile
#   apply_registration    one short transaction on the serialization anchor
#                         (the identity row, locked FOR UPDATE when it exists):
#                           no identity            → new PENDING_VERIFICATION identity
#                           PENDING_VERIFICATION   → registration restart (D-53) if the
#                                                    verification-email abuse control
#                                                    allows it; otherwise nothing changes
#                           any other state        → nothing changes
#                         the first two also record the accepted Terms and
#                         Privacy versions and commit one verification-email
#                         intent with the identity change; caller commits
#
# A pending identity holds exactly one candidate credential: the ordinary
# ``hashed_password``. A restart replaces it, deletes the identity's
# unconsumed verification tokens, cancels its unsent verification intents and
# commits a new intent, all in that one transaction, and keeps ``created_at``
# -- the start of the 7-day pending lifetime (D-17) -- unchanged. A restart
# must first pass the per-identity verification-email abuse control (D-49
# cooldown, D-50 budget of committed intents, D-52.5), evaluated under the
# identity lock before anything changes; a refused restart changes nothing.
# The request-level limit (D-50) is applied by the route before
# ``prepare_registration`` validates or hashes anything. No token is
# generated here: the security-email worker generates it at send time
# (D-52.1). Every outcome costs the same (one screening, one Argon2id hash)
# and the route answers identically, so registration never reveals whether an
# address has an identity or in which state (§11.1 item 7). No role, no
# product participation and no session is ever created.

FULL_NAME_MAX_LENGTH = 200
PENDING_IDENTITY_LIFETIME = timedelta(days=7)  # D-17: then eligible for cleanup


class RegistrationError(ValueError):
    """The submitted registration details are not acceptable. The message is
    safe to show and ``code`` is stable (Issue #94): both describe the input
    and the published consent versions, never the state of any account."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


class RegistrationOutcome(str, Enum):
    """What ``apply_registration`` did. For the caller's tests and internal
    use only: the API answers identically in every case."""

    CREATED = "created"
    RESTARTED = "restarted"
    REFUSED = "refused"        # a restart refused by the verification-email abuse control; nothing changed
    UNCHANGED = "unchanged"


@dataclass(frozen=True)
class PreparedRegistration:
    """A validated registration with its screened, hashed candidate
    credential; the plaintext password is not kept."""

    email: str
    full_name: str
    terms_of_service_version: str
    privacy_policy_version: str
    candidate_hash: str = field(repr=False)


def prepare_registration(*, email: str, password: str, full_name: str, accepted_terms_of_service_version: str,
                         accepted_privacy_policy_version: str,
                         breach_checker: Optional[BreachedPasswordChecker] = None) -> PreparedRegistration:
    """Validate a registration request and hash its candidate credential.
    Raises ``RegistrationError``; touches no database.

    The accepted versions must be the currently published ones (D-20; none is
    published while the settings are empty). The candidate password is judged
    by the full password policy against this request's email and name.
    """
    try:
        email = validated_email(email)
    except (ValueError, ValidationError):
        raise RegistrationError("A valid email address is required.", "invalid_email")
    full_name = full_name.strip()
    if not full_name or len(full_name) > FULL_NAME_MAX_LENGTH:
        raise RegistrationError(f"Full name must be 1-{FULL_NAME_MAX_LENGTH} characters.", "invalid_full_name")
    settings = get_settings()
    published = (settings.TERMS_OF_SERVICE_VERSION, settings.PRIVACY_POLICY_VERSION)
    if not all(published) or (accepted_terms_of_service_version, accepted_privacy_policy_version) != published:
        raise RegistrationError("The current Terms of Service and Privacy Policy must be accepted.",
                                "consent_version_mismatch")
    try:
        assess_new_password(password, email=email, full_name=full_name, breach_checker=breach_checker)
    except PasswordRejected as exc:
        raise RegistrationError(str(exc), "password_rejected") from None
    return PreparedRegistration(email=email, full_name=full_name, terms_of_service_version=published[0],
                                privacy_policy_version=published[1], candidate_hash=hash_new_password(password))


def apply_registration(session: Session, prepared: PreparedRegistration, *,
                       now: Optional[datetime] = None) -> RegistrationOutcome:
    """Stage the registration on ``session``; the caller commits at once.

    A restart refused by the verification-email abuse control returns
    ``REFUSED`` having staged nothing. Everything it stages -- identity, candidate credential, consent records,
    token invalidation and intents -- commits or rolls back together. A new
    address that a concurrent registration claims first fails the flush with
    ``IntegrityError`` (the unique email); the caller rolls back and may apply
    again, which then finds that identity.
    """
    user = session.exec(
        select(UserAccount).where(UserAccount.email == prepared.email)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    now = now or utc_now_naive()  # read after any wait for the lock: later than what the lock holder committed
    if user is None:
        user = UserAccount(email=prepared.email, full_name=prepared.full_name, hashed_password=prepared.candidate_hash,
                           status=AccountStatus.PENDING_VERIFICATION, email_verified_at=None,
                           created_at=now, updated_at=now)
        session.add(user)
        session.flush()
        outcome = RegistrationOutcome.CREATED
    elif user.status == AccountStatus.PENDING_VERIFICATION:
        # Registration restart (D-53). The abuse control is decided first,
        # under the lock, so a refused restart changes nothing.
        if not verification_intent_allowed(session, user.id, now=now):
            return RegistrationOutcome.REFUSED
        # No proof issued for the old candidate credential survives, and the
        # pending lifetime is not extended.
        _invalidate_verification_proofs(session, user.id, now=now)
        store_new_password(user, prepared.candidate_hash)
        user.full_name = prepared.full_name
        session.add(user)
        outcome = RegistrationOutcome.RESTARTED
    else:
        return RegistrationOutcome.UNCHANGED
    session.add_all([
        LegalConsent(user_id=user.id, document_type=LegalDocumentType.TERMS_OF_SERVICE,
                     document_version=prepared.terms_of_service_version, accepted_at=now),
        LegalConsent(user_id=user.id, document_type=LegalDocumentType.PRIVACY_POLICY,
                     document_version=prepared.privacy_policy_version, accepted_at=now),
    ])
    create_intent(session, user.id, SecurityEmailPurpose.EMAIL_VERIFICATION, now=now)
    return outcome


def pending_cleanup_deadline(user: UserAccount) -> datetime:
    """When a PENDING_VERIFICATION identity becomes eligible for cleanup
    (D-17). Fixed at registration: a restart never moves it (D-53)."""
    return user.created_at + PENDING_IDENTITY_LIFETIME


def _invalidate_verification_proofs(session: Session, user_id: uuid.UUID, *, now: datetime,
                                    keep: Optional[uuid.UUID] = None) -> None:
    """Delete the identity's unconsumed verification tokens (except ``keep``)
    and cancel its unsent verification intents, in the caller's transaction
    (D-52.2). The caller holds the identity lock."""
    statement = delete(EmailVerificationToken).where(EmailVerificationToken.user_id == user_id,
                                                     EmailVerificationToken.consumed_at.is_(None))
    if keep is not None:
        statement = statement.where(EmailVerificationToken.id != keep)
    session.execute(statement.execution_options(synchronize_session=False))
    cancel_unsent_intents(session, user_id, SecurityEmailPurpose.EMAIL_VERIFICATION, now=now)


# --- Pending-identity cleanup (D-17, D-52.6, D-53) --------------------------------
#
#   expired_pending_identities         candidate ids, oldest first: a hint, not
#                                      a claim (nothing is locked)
#   delete_expired_pending_identity    one short transaction on the
#                                      serialization anchor: lock the identity
#                                      FOR UPDATE SKIP LOCKED, read ``now``,
#                                      re-check eligibility on the fresh row,
#                                      then delete its consent and role rows
#                                      and the identity; caller commits
#   delete_expired_pending_identities  one bounded pass, one transaction per
#                                      identity
#
# Eligible: PENDING_VERIFICATION, no verified address, and ``now`` at or past
# ``pending_cleanup_deadline`` -- anchored to the original ``created_at``,
# which nothing after registration writes, so restarts, resends, intents,
# tokens and worker retries never move it (D-53). Eligible is not invalid:
# until cleanup runs, the identity may still verify, and once ACTIVE it is
# never eligible again.
#
# The identity's LegalConsent rows are deleted with it: consent recorded for
# an abandoned, never-activated registration belongs to no proven subject
# (D-17 clarification of D-20). Only this function deletes consent, and only
# for an identity it has just re-checked as pending under the lock; consent of
# identities that ever became ACTIVE is untouched (retention deferred,
# §12.1). Role rows, which a pending identity should not have, are deleted
# too, since their foreign key does not cascade. The database cascades remove
# the identity's security-email intents, verification tokens and sessions
# (D-52.6: no unsent intent outlives its identity). A worker attempt in flight
# finds nothing afterwards: its T2 changes nothing and its emailed token no
# longer exists (delivery protocol §14, case 14). LoginThrottle rows are not
# tied to identities and are left to their own windows.
#
# Lock order is identity → intent → token (P-14): every flow that can compete
# locks the identity row first, so whichever commits first wins -- a waiting
# verification, resend or worker T1 then finds no identity, and a waiting
# registration finds none and creates a new one. An identity locked by
# another transaction is skipped and found again by a later pass. Cleanup
# correctness does not depend on when, or how often, a pass runs.

PENDING_CLEANUP_BATCH_SIZE = 100


def pending_cleanup_due(user: UserAccount, *, now: datetime) -> bool:
    """Whether ``user`` may be removed by pending cleanup at ``now`` (D-17)."""
    return (user.status == AccountStatus.PENDING_VERIFICATION and user.email_verified_at is None
            and now >= pending_cleanup_deadline(user))


def expired_pending_identities(session: Session, *, now: datetime,
                               limit: int = PENDING_CLEANUP_BATCH_SIZE) -> list[uuid.UUID]:
    """Ids of identities that look eligible for pending cleanup at ``now``,
    oldest first. A hint, not a claim: each is re-checked under its lock."""
    if limit <= 0:
        raise ValueError("limit must be positive.")
    return list(session.exec(
        select(UserAccount.id)
        .where(UserAccount.status == AccountStatus.PENDING_VERIFICATION, UserAccount.email_verified_at.is_(None),
               UserAccount.created_at <= now - PENDING_IDENTITY_LIFETIME)
        .order_by(UserAccount.created_at, UserAccount.id).limit(limit)
    ).all())


def delete_expired_pending_identity(session: Session, user_id: uuid.UUID, *,
                                    now: Optional[datetime] = None) -> bool:
    """Stage the removal of one pending identity whose cleanup deadline has
    passed; the caller commits at once. Returns False, having staged
    nothing, when the identity is gone, locked by another transaction or no
    longer eligible."""
    user = session.exec(
        select(UserAccount).where(UserAccount.id == user_id)
        .with_for_update(skip_locked=True).execution_options(populate_existing=True)
    ).first()
    now = now or utc_now_naive()  # read after the lock
    if user is None or not pending_cleanup_due(user, now=now):
        return False
    for table, column in ((LegalConsent, LegalConsent.user_id), (UserRole, UserRole.user_id),
                          (UserAccount, UserAccount.id)):
        session.execute(delete(table).where(column == user_id).execution_options(synchronize_session=False))
    session.expunge(user)
    return True


def delete_expired_pending_identities(engine: Engine, *, now: Optional[datetime] = None,
                                      limit: int = PENDING_CLEANUP_BATCH_SIZE) -> int:
    """One pending-cleanup pass: remove up to ``limit`` expired pending
    identities, each in its own transaction; returns how many. Repeat until
    it returns 0. An identity whose removal fails -- for example because an
    unexpected row still refers to it -- is rolled back alone and logged;
    the others are unaffected."""
    with Session(engine) as session:
        candidates = expired_pending_identities(session, now=now or utc_now_naive(), limit=limit)
    deleted = 0
    for user_id in candidates:
        try:
            with Session(engine) as session:
                if delete_expired_pending_identity(session, user_id, now=now):
                    session.commit()
                    deleted += 1
        except SQLAlchemyError as exc:
            logger.warning("identity.pending_cleanup_failed user=%s error=%s", user_id, type(exc).__name__)
    if deleted:
        logger.info("identity.pending_cleanup deleted=%d", deleted)
    return deleted


# --- Verification-email resend (D-48 to D-50, D-52, D-53) ------------------------
#
#   apply_verification_resend  one short transaction on the serialization
#                              anchor (the identity row, locked FOR UPDATE):
#     no identity, not PENDING_VERIFICATION, or no recorded consent (D-20)
#                                   → nothing changes
#     an unsent (PENDING) verification intent that can still send
#                                   → merge: nothing changes (D-52.2)
#     otherwise, if the abuse control (D-49 cooldown, D-50/D-52.5 budget)
#     refuses                       → nothing changes
#     otherwise                     → finish an exhausted unsent intent as P-12
#                                     would, then commit a new intent: a new
#                                     issuance, one budget unit; caller commits
#
# Resend is not restart (D-53): it never touches the candidate credential,
# name, consent, ``created_at`` (the pending deadline) or any token, and
# never cancels an intent that can still send. A merge leaves the intent
# exactly as it is -- in particular ``next_attempt_at``, which is also the
# worker's lease (P-5), is never moved earlier. An unsent intent is
# exhausted, and so not eligible for a merge (D-52.2), only when the
# worker's T1 would finish it (``intent_exhausted``: due, and past its send
# deadline or attempt limit); a live lease is never finished here. The new
# issuance's D-48 overlap starts only when the worker commits its first token
# (I-OVL, app/services/security_email_worker.py), never at the request. No
# token is generated, no provider is called and no session is created. The
# route answers every outcome identically, so resend never reveals whether
# an address has an identity or in which state (§11.1 item 7).


class ResendOutcome(str, Enum):
    """What ``apply_verification_resend`` did. For tests and internal use
    only: the API answers identically in every case."""

    QUEUED = "queued"              # a new verification intent (a new issuance) was committed
    MERGED = "merged"              # an unsent intent that can still send already covers it; nothing changed
    REFUSED = "refused"            # the verification-email abuse control refused; nothing changed
    NOT_ELIGIBLE = "not_eligible"  # no pending identity with recorded consent; nothing changed


def apply_verification_resend(session: Session, email: str, *, now: Optional[datetime] = None) -> ResendOutcome:
    """Stage a verification-email resend for ``email``; the caller commits at once.

    Locks the identity row ``FOR UPDATE`` (D-36), then its unsent
    verification intent (identity → intent, P-14), so it serialises with
    registration, restart, verification and the worker's T1, and waits for
    any T2 writing that intent. Everything it stages commits or rolls back
    together; every outcome but ``QUEUED`` stages nothing.
    """
    user = session.exec(
        select(UserAccount).where(UserAccount.email == normalise_email(email))
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    now = now or utc_now_naive()  # read after any wait for the lock
    if (user is None or user.status != AccountStatus.PENDING_VERIFICATION or user.email_verified_at is not None
            or not has_registration_consent(session, user.id)):
        return ResendOutcome.NOT_ELIGIBLE
    unsent = session.exec(
        select(SecurityEmailIntent)
        .where(SecurityEmailIntent.user_id == user.id,
               SecurityEmailIntent.purpose == SecurityEmailPurpose.EMAIL_VERIFICATION.value,
               SecurityEmailIntent.state == SecurityEmailIntentState.PENDING.value)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    if unsent is not None and not intent_exhausted(unsent, now=now):
        return ResendOutcome.MERGED
    if not verification_intent_allowed(session, user.id, now=now):
        return ResendOutcome.REFUSED
    if unsent is not None:
        # Finished first, so at most one intent is ever PENDING
        # (uq_security_email_intent_unsent). Its budget unit is not refunded.
        finish_exhausted_intent(unsent, now=now)
        session.add(unsent)
        session.flush()
    create_intent(session, user.id, SecurityEmailPurpose.EMAIL_VERIFICATION, now=now)
    return ResendOutcome.QUEUED


# --- Email verification: two proofs (D-07, D-18, D-36, D-39, D-52.2, D-53) --------
#
#   prepare_email_verification  read the token and its identity, END the read
#                               transaction, then verify the candidate
#                               credential with Argon2id -- with no
#                               transaction or lock open
#   apply_email_verification    one short transaction on the serialization
#                               anchor: lock the identity FOR UPDATE, re-check
#                               it is still PENDING_VERIFICATION with the
#                               credential that was verified, lock and
#                               re-check the token, consume it, activate the
#                               identity, delete its other unconsumed tokens
#                               and cancel its unsent verification intents;
#                               caller commits
#
# A token proves control of the mailbox; only the current candidate credential
# proves who registered. Neither activates alone. An identity without recorded
# Terms and Privacy acceptance (D-20) never completed a registration -- such
# as one created before consent was captured -- and is never activated; a
# registration restart records consent and makes it eligible. A restart replaces the
# credential and deletes the tokens under the same lock, so a proof issued
# before it can never activate after it. The route counts the attempt first
# (record_email_verification_attempt, committed on its own, D-41 pattern).
# No session is created: the identity signs in through normal login (D-18).


class EmailVerificationFailed(Exception):
    """Unknown, expired, consumed or superseded token; wrong or superseded
    candidate password; an identity that is not PENDING_VERIFICATION; or
    one without recorded Terms and Privacy acceptance (D-20).
    Deliberately one error for every case, so a caller cannot tell them apart."""


@dataclass(frozen=True)
class PreparedEmailVerification:
    """A token and candidate credential verified together, as of the read that
    preceded verification; ``apply_email_verification`` re-checks both."""

    token_id: uuid.UUID
    user_id: uuid.UUID
    verified_hash: str = field(repr=False)


_REGISTRATION_CONSENT = {LegalDocumentType.TERMS_OF_SERVICE, LegalDocumentType.PRIVACY_POLICY}


def has_registration_consent(session: Session, user_id: uuid.UUID) -> bool:
    """Whether the identity has recorded acceptance of both the Terms of
    Service and the Privacy Policy (D-20). Any recorded version counts:
    re-acceptance of changed documents is deferred (§9)."""
    accepted = session.exec(select(LegalConsent.document_type).where(LegalConsent.user_id == user_id)).all()
    return _REGISTRATION_CONSENT <= set(accepted)


def verification_token_digest(token: str) -> str:
    # The secret carries 256 bits of entropy, so an unsalted SHA-256 digest is
    # sufficient: it cannot be brute-forced back to the secret.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def prepare_email_verification(session: Session, token: str, password: str, *,
                               now: Optional[datetime] = None) -> PreparedEmailVerification:
    """Check ``token`` and verify ``password`` against its identity's current
    candidate credential. Raises ``EmailVerificationFailed``; writes nothing.

    The read transaction is ended *before* Argon2id runs, so nothing is open
    or locked while hashing: call it with nothing uncommitted (the route has
    already committed its throttle counter). Argon2id runs whatever the token,
    so a failure costs the same in every case.
    """
    now = now or utc_now_naive()
    row = session.exec(
        select(EmailVerificationToken, UserAccount)
        .join(UserAccount, UserAccount.id == EmailVerificationToken.user_id)
        .where(EmailVerificationToken.token_hash == verification_token_digest(token))
        .execution_options(populate_existing=True)
    ).first()
    snapshot = None
    if row is not None:
        record, user = row
        if (record.consumed_at is None and record.expires_at > now
                and user.status == AccountStatus.PENDING_VERIFICATION and user.email_verified_at is None):
            snapshot = (record.id, user.id, user.hashed_password)
    session.rollback()  # ends the read; nothing is staged
    check = verify_credential(password, snapshot[2] if snapshot else None)
    if snapshot is None or not check.valid:
        raise EmailVerificationFailed()
    return PreparedEmailVerification(token_id=snapshot[0], user_id=snapshot[1], verified_hash=snapshot[2])


def apply_email_verification(session: Session, prepared: PreparedEmailVerification, *,
                             now: Optional[datetime] = None) -> UserAccount:
    """Stage ``PENDING_VERIFICATION → ACTIVE``; the caller commits at once.

    Locks the identity ``FOR UPDATE`` (D-36) before the token, as a restart
    does, and re-checks under the lock that the identity is still
    PENDING_VERIFICATION with the candidate credential that was verified and
    recorded Terms and Privacy acceptance (D-20), and that the token is still
    its own, unconsumed and unexpired. A concurrent
    restart or verification therefore either commits first -- and this
    refuses -- or waits for this commit. Raises ``EmailVerificationFailed``
    otherwise; the caller rolls back. Grants no role and no product access.
    """
    user = lock_identity(session, prepared.user_id)
    now = now or utc_now_naive()  # read after any wait for the lock
    if (user is None or user.status != AccountStatus.PENDING_VERIFICATION or user.email_verified_at is not None
            or not secrets.compare_digest(user.hashed_password.encode(), prepared.verified_hash.encode())
            or not has_registration_consent(session, user.id)):
        raise EmailVerificationFailed()
    record = session.exec(
        select(EmailVerificationToken).where(EmailVerificationToken.id == prepared.token_id)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    if record is None or record.user_id != user.id or record.consumed_at is not None or record.expires_at <= now:
        raise EmailVerificationFailed()
    record.consumed_at = now
    session.add(record)
    _invalidate_verification_proofs(session, user.id, now=now, keep=record.id)
    user.email_verified_at = now
    user.status = AccountStatus.ACTIVE
    session.add(user)
    session.flush()
    return user


# --- Password reset (D-10, D-52; Issue #136) ---------------------------------------
#
#   apply_password_reset_request  one short transaction on the serialization
#                                 anchor (the identity row, locked FOR UPDATE):
#     no identity, or not ACTIVE and verified    → nothing changes
#     an unsent reset intent that can still send → merge: nothing changes
#     otherwise, if the per-identity cooldown or budget refuses
#                                                → nothing changes
#     otherwise                                  → finish an exhausted unsent
#                                                  intent as P-12 would, then
#                                                  commit a new reset intent;
#                                                  caller commits
#   prepare_password_reset        read the token and its identity, END the read
#                                 transaction, then screen and hash the new
#                                 password with nothing open or locked
#   apply_password_reset          one short transaction on the serialization
#                                 anchor: lock the identity FOR UPDATE, re-check
#                                 it, lock and re-check the token, consume it,
#                                 delete the identity's other unconsumed reset
#                                 tokens, cancel its unsent reset intents, store
#                                 the credential and revoke EVERY session;
#                                 caller commits
#
# The request never generates a token or sends anything: the security-email
# worker does, at send time (D-52.1), and its T1 re-checks that the identity
# is still ACTIVE. Every request outcome is answered identically by the route
# and none runs Argon2id. A reset never changes the identity's state, roles,
# verification or participation, never reactivates a SUSPENDED or
# DEACTIVATED identity, and creates no session: the person signs in with the
# new password (D-10). Lock order is identity → intent / token everywhere
# (P-14). A successful reset, an authenticated password change, a suspension
# and a deactivation invalidate outstanding reset proofs under the identity
# lock (``_invalidate_reset_proofs``, D-52.2), so a link that a worker
# delivered after losing that race is unusable.


class ResetRequestOutcome(str, Enum):
    """What ``apply_password_reset_request`` did. For tests and internal use
    only: the API answers identically in every case."""

    QUEUED = "queued"              # a new reset intent (a new issuance) was committed
    MERGED = "merged"              # an unsent reset intent that can still send covers it; nothing changed
    REFUSED = "refused"            # the per-identity cooldown or budget refused; nothing changed
    NOT_ELIGIBLE = "not_eligible"  # no ACTIVE, verified identity has the address; nothing changed


def apply_password_reset_request(session: Session, email: str, *,
                                 now: Optional[datetime] = None) -> ResetRequestOutcome:
    """Stage a password-reset request for ``email``; the caller commits at once.

    Locks the identity row ``FOR UPDATE`` (D-36), then its unsent reset
    intent (identity → intent, P-14). Every outcome but ``QUEUED`` stages
    nothing.
    """
    user = session.exec(
        select(UserAccount).where(UserAccount.email == normalise_email(email))
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    now = now or utc_now_naive()  # read after any wait for the lock
    if user is None or user.status != AccountStatus.ACTIVE or user.email_verified_at is None:
        return ResetRequestOutcome.NOT_ELIGIBLE
    unsent = session.exec(
        select(SecurityEmailIntent)
        .where(SecurityEmailIntent.user_id == user.id,
               SecurityEmailIntent.purpose == SecurityEmailPurpose.PASSWORD_RESET.value,
               SecurityEmailIntent.state == SecurityEmailIntentState.PENDING.value)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    if unsent is not None and not intent_exhausted(unsent, now=now):
        return ResetRequestOutcome.MERGED
    if not intent_allowed(session, user.id, SecurityEmailPurpose.PASSWORD_RESET, now=now):
        return ResetRequestOutcome.REFUSED
    if unsent is not None:
        # Finished first, so at most one intent is ever PENDING
        # (uq_security_email_intent_unsent). Its budget unit is not refunded.
        finish_exhausted_intent(unsent, now=now)
        session.add(unsent)
        session.flush()
    create_intent(session, user.id, SecurityEmailPurpose.PASSWORD_RESET, now=now)
    return ResetRequestOutcome.QUEUED


class PasswordResetFailed(Exception):
    """Malformed, unknown, expired, consumed or superseded token; a token
    that is not a reset token; an identity that is no longer ACTIVE and
    verified; or one that changed during the reset. Deliberately one error
    for every case, so a caller cannot tell them apart."""


@dataclass(frozen=True)
class PreparedPasswordReset:
    """A usable reset token and a screened, hashed new password, as of the
    read that preceded hashing; ``apply_password_reset`` re-checks it."""

    token_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    new_hash: str = field(repr=False)


# The worker's tokens are secrets.token_urlsafe(32): 43 base64url characters.
# Anything that is not 1-128 base64url characters -- however long -- is
# refused before hashing or database access, with the same failure. The
# length is checked first, so an oversized value costs nothing more.
RESET_TOKEN_MAX_LENGTH = 128
_RESET_TOKEN = re.compile(r"[A-Za-z0-9_-]+")


def prepare_password_reset(session: Session, token: str, new_password: str, *, now: Optional[datetime] = None,
                           breach_checker: Optional[BreachedPasswordChecker] = None) -> PreparedPasswordReset:
    """Check ``token`` and prepare ``new_password`` for its identity. Raises
    ``PasswordResetFailed`` (before any screening or hashing) or
    ``PasswordRejected`` (policy, D-08/D-21; the token stays usable); writes
    nothing.

    The token's row and identity are read and the read transaction ended
    *before* the breached-password lookup and Argon2id, so nothing is open or
    locked meanwhile: call it with nothing uncommitted (the route has already
    committed its throttle counter).
    """
    if not 0 < len(token) <= RESET_TOKEN_MAX_LENGTH or not _RESET_TOKEN.fullmatch(token):
        raise PasswordResetFailed()
    now = now or utc_now_naive()
    row = session.exec(
        select(PasswordResetToken, UserAccount)
        .join(UserAccount, UserAccount.id == PasswordResetToken.user_id)
        .where(PasswordResetToken.token_hash == verification_token_digest(token))
        .execution_options(populate_existing=True)
    ).first()
    snapshot = None
    if row is not None:
        record, user = row
        if (record.consumed_at is None and record.expires_at > now
                and user.status == AccountStatus.ACTIVE and user.email_verified_at is not None):
            snapshot = (record.id, user.id, user.email, user.full_name)
    session.rollback()  # ends the read; nothing is staged
    if snapshot is None:
        raise PasswordResetFailed()
    token_id, user_id, email, full_name = snapshot
    assess_new_password(new_password, email=email, full_name=full_name, breach_checker=breach_checker)
    return PreparedPasswordReset(token_id=token_id, user_id=user_id, email=email, full_name=full_name,
                                 new_hash=hash_new_password(new_password))


def apply_password_reset(session: Session, prepared: PreparedPasswordReset, *,
                         now: Optional[datetime] = None) -> UserAccount:
    """Stage the reset; the caller commits at once (D-10).

    Locks the identity ``FOR UPDATE`` (D-36) before the token, and re-checks
    under the lock that the identity is still ACTIVE and verified with the
    email and name the new password was screened against, and that the token
    is still its own, unconsumed and unexpired. A concurrent reset, password
    change, suspension or deactivation therefore either commits first -- and
    this refuses, because the token is consumed or deleted or the state
    changed -- or waits for this commit. Raises ``PasswordResetFailed``
    otherwise; the caller rolls back.

    Consumes the token, deletes the identity's other unconsumed reset tokens,
    cancels its unsent reset intents, stores the credential and revokes every
    session (``PASSWORD_RESET``). Creates no session and changes nothing else.
    """
    user = lock_identity(session, prepared.user_id)
    now = now or utc_now_naive()  # read after any wait for the lock
    if (user is None or user.status != AccountStatus.ACTIVE or user.email_verified_at is None
            or (user.email, user.full_name) != (prepared.email, prepared.full_name)):
        raise PasswordResetFailed()
    record = session.exec(
        select(PasswordResetToken).where(PasswordResetToken.id == prepared.token_id)
        .with_for_update().execution_options(populate_existing=True)
    ).first()
    if record is None or record.user_id != user.id or record.consumed_at is not None or record.expires_at <= now:
        raise PasswordResetFailed()
    record.consumed_at = now
    session.add(record)
    _invalidate_reset_proofs(session, user.id, now=now, keep=record.id)
    store_new_password(user, prepared.new_hash)
    session.add(user)
    revoke_all_sessions(session, user.id, SessionRevocationReason.PASSWORD_RESET, now=now)
    session.flush()
    return user


def _invalidate_reset_proofs(session: Session, user_id: uuid.UUID, *, now: Optional[datetime] = None,
                             keep: Optional[uuid.UUID] = None) -> None:
    """Delete the identity's unconsumed reset tokens (except ``keep``) and
    cancel its unsent reset intents, in the caller's transaction (D-52.2).
    The caller holds the identity lock."""
    statement = delete(PasswordResetToken).where(PasswordResetToken.user_id == user_id,
                                                 PasswordResetToken.consumed_at.is_(None))
    if keep is not None:
        statement = statement.where(PasswordResetToken.id != keep)
    session.execute(statement.execution_options(synchronize_session=False))
    cancel_unsent_intents(session, user_id, SecurityEmailPurpose.PASSWORD_RESET, now=now)
