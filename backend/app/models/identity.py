import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, UniqueConstraint, text
from sqlmodel import Field, Relationship, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import (
    AccountStatus,
    IdentityRole,
    LegalDocumentType,
    SecurityEmailFailureClass,
    SecurityEmailIntentState,
    SecurityEmailPurpose,
    SessionRevocationReason,
)


class UserAccount(SQLModel, table=True):
    """The single Layer 1 WOLVSTREET identity, with its v1 profile.

    One table, two concepts (architecture D-13):

    * **Identity** -- how the person authenticates: ``email`` (the
      authentication identifier), ``hashed_password`` (the credential),
      ``status`` (lifecycle state) and ``email_verified_at`` (verification
      state), plus timestamps.
    * **Profile** -- information about the person that authentication never
      relies on. In v1 that is only ``full_name``.

    Participation (Academy, Lab, Floor, Mind) is deliberately not stored here;
    each environment owns its own relationship to a user. Authorisation roles
    live in ``UserRole``; accepted Terms and Privacy versions in
    ``LegalConsent``. Identities are created by app/scripts/create_admin.py or
    app/services/identity.py (including public registration).

    The database holds the durable link between lifecycle and verification
    state: a PENDING_VERIFICATION identity has no verified address and an
    ACTIVE one has. Lifecycle transitions themselves are application rules.
    """

    __table_args__ = (
        CheckConstraint("email = lower(email)", name="ck_useraccount_email_lowercase"),
        CheckConstraint(
            "(status <> 'PENDING_VERIFICATION' OR email_verified_at IS NULL) "
            "AND (status <> 'ACTIVE' OR email_verified_at IS NOT NULL)",
            name="ck_useraccount_status_email_verification",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    # Identity
    email: str = Field(index=True, unique=True)
    hashed_password: str
    status: AccountStatus = Field(default=AccountStatus.PENDING_VERIFICATION)
    email_verified_at: datetime | None = None
    # Profile
    full_name: str
    created_at: datetime = Field(default_factory=utc_now_naive)
    updated_at: datetime = Field(default_factory=utc_now_naive, sa_column_kwargs={"onupdate": utc_now_naive})

    role_grants: list["UserRole"] = Relationship(
        back_populates="user", sa_relationship_kwargs={"lazy": "selectin", "cascade": "all, delete-orphan"},
    )

    @property
    def roles(self) -> set[IdentityRole]:
        return {grant.role for grant in self.role_grants}

    @property
    def is_active(self) -> bool:
        return self.status == AccountStatus.ACTIVE

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def can_authenticate(self) -> bool:
        """Only an ACTIVE identity (whose email address is therefore verified) may sign in or use a token."""
        return self.is_active and self.email_verified


class UserRole(SQLModel, table=True):
    """One authorisation role held by a user; a user may hold several."""

    __table_args__ = (Index("ix_userrole_role", "role"),)

    user_id: uuid.UUID = Field(foreign_key="useraccount.id", primary_key=True)
    role: IdentityRole = Field(primary_key=True)
    created_at: datetime = Field(default_factory=utc_now_naive)

    user: UserAccount = Relationship(back_populates="role_grants")


def _one_of(column: str, values) -> str:
    return f"{column} IN (" + ", ".join(f"'{value.value}'" for value in values) + ")"


_UNSENT_INTENT = text("state = 'PENDING'")


class SecurityEmailIntent(SQLModel, table=True):
    """A durable, committed decision to send one security email (architecture
    D-51, D-52): the PostgreSQL outbox row.

    It is committed in the same transaction as the identity change or request
    that calls for it (registration, registration restart, resend, password
    reset request), so the identity state and
    the intent to email it exist together or not at all. The email is sent
    later and asynchronously by the security-email worker
    (``app/services/security_email_worker.py``), which re-checks the intent's
    validity at send time (D-52.2), generates the token, commits only its
    digest and then hands the plaintext to the provider (D-52.1, D-52.3).
    While ``PENDING``, ``next_attempt_at`` is the earliest time the intent may
    be claimed and, during a claimed attempt, that attempt's lease;
    ``attempt_count`` counts committed attempts (one token each) and is the
    worker's fencing value (delivery protocol P-3, P-5, P-6).

    Deliberately holds no token, token digest, URL, email body, recipient
    address or provider response (D-52.6): the recipient is resolved from the
    identity at send time, and nothing about the candidate credential is
    stored here (D-53). ``PENDING`` is the only unsent state, and at most one
    ``PENDING`` intent exists per identity and purpose
    (``uq_security_email_intent_unsent``). Terminal rows, cancelled ones
    included, are kept: each purpose's budget (D-50, D-52.5) counts committed
    intents. Rows are deleted with their identity, so no unsent
    intent outlives it.
    """

    __tablename__ = "security_email_intent"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["useraccount.id"], ondelete="CASCADE",
                             name="fk_security_email_intent_user_id_useraccount"),
        CheckConstraint(_one_of("purpose", SecurityEmailPurpose), name="ck_security_email_intent_purpose"),
        CheckConstraint(_one_of("state", SecurityEmailIntentState), name="ck_security_email_intent_state"),
        CheckConstraint("failure_class IS NULL OR " + _one_of("failure_class", SecurityEmailFailureClass),
                        name="ck_security_email_intent_failure_class"),
        CheckConstraint("send_deadline > created_at", name="ck_security_email_intent_send_deadline"),
        CheckConstraint("attempt_count >= 0", name="ck_security_email_intent_attempt_count"),
        # Unsent work has a schedule, finished work a finish time, and only FAILED work a classification.
        CheckConstraint("(state = 'PENDING') = (finished_at IS NULL) "
                        "AND (state = 'PENDING') = (next_attempt_at IS NOT NULL) "
                        "AND (state = 'FAILED') = (failure_class IS NOT NULL)",
                        name="ck_security_email_intent_lifecycle"),
        CheckConstraint("finished_at IS NULL OR finished_at >= created_at",
                        name="ck_security_email_intent_finished_at"),
        Index("uq_security_email_intent_unsent", "user_id", "purpose", unique=True,
              postgresql_where=_UNSENT_INTENT, sqlite_where=_UNSENT_INTENT),
        Index("ix_security_email_intent_user_id_purpose_created_at", "user_id", "purpose", "created_at"),
        # The security-email worker's scan for due work (delivery protocol P-5).
        Index("ix_security_email_intent_due", "next_attempt_at",
              postgresql_where=_UNSENT_INTENT, sqlite_where=_UNSENT_INTENT),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID
    purpose: str = Field(max_length=32)              # a SecurityEmailPurpose value
    state: str = Field(max_length=16)                # a SecurityEmailIntentState value
    created_at: datetime
    send_deadline: datetime                          # no email is sent after this (D-52.2)
    attempt_count: int = 0                           # committed attempts = tokens ever generated (P-3); the fence
    next_attempt_at: datetime | None = None          # earliest next claim, or the live attempt's lease; NULL once finished
    finished_at: datetime | None = None              # when it became SENT, FAILED or CANCELLED
    failure_class: str | None = Field(default=None, max_length=32)  # a SecurityEmailFailureClass; FAILED only


class EmailVerificationToken(SQLModel, table=True):
    """A single-use proof of control of one identity's email address.

    Tokens are generated at asynchronous send time by the security-email
    worker (D-52.1), never in the registration transaction, and each belongs
    to the verification-email intent whose processing generated it: the
    tokens of one intent form one issuance (D-52.3). Only the SHA-256 digest
    of the (high-entropy, random) secret is stored; the plaintext exists only
    in memory on its way to the email provider. A token is usable while
    ``consumed_at`` is NULL and ``expires_at`` is in the future.

    A token alone never activates an identity: verification also proves the
    identity's current candidate credential (D-53). A registration restart
    and a successful verification delete the identity's unconsumed tokens in
    the same transaction (D-52.2). Rows are deleted with their identity or
    intent and may be purged once consumed or expired.
    """

    __tablename__ = "email_verification_token"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_email_verification_token_token_hash"),
        ForeignKeyConstraint(["user_id"], ["useraccount.id"], ondelete="CASCADE",
                             name="fk_email_verification_token_user_id_useraccount"),
        ForeignKeyConstraint(["intent_id"], ["security_email_intent.id"], ondelete="CASCADE",
                             name="fk_email_verification_token_intent_id_security_email_intent"),
        CheckConstraint("expires_at > created_at", name="ck_email_verification_token_expiry"),
        Index("ix_email_verification_token_user_id", "user_id"),
        Index("ix_email_verification_token_intent_id", "intent_id"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID
    intent_id: uuid.UUID                     # the issuance (verification-email intent) it belongs to
    token_hash: str = Field(max_length=64)   # hex SHA-256 of the secret
    created_at: datetime = Field(default_factory=utc_now_naive)
    expires_at: datetime
    consumed_at: datetime | None = None


class PasswordResetToken(SQLModel, table=True):
    """A single-use proof that the holder controls an ACTIVE identity's
    mailbox, allowing one password reset (architecture D-10, D-52).

    Separate from ``EmailVerificationToken`` (Issue #136, Q1): a verification
    token can never be presented as a reset token, or the reverse, because
    each flow reads only its own table. Generated at asynchronous send time by
    the security-email worker (D-52.1); each belongs to the password-reset
    intent whose processing generated it, and the tokens of one intent form
    one issuance (D-52.3). When a newer issuance commits its first token, the
    identity's earlier issuances' unconsumed tokens are deleted in that same
    transaction (newest wins; no D-48 overlap). Only the SHA-256 digest is
    stored. A token is usable while ``consumed_at`` is NULL, ``expires_at`` is
    in the future and its identity is ACTIVE and verified.

    A successful reset, an authenticated password change, a suspension and a
    deactivation delete the identity's unconsumed reset tokens in their own
    transaction (D-52.2). Rows are deleted with their identity or intent.
    """

    __tablename__ = "password_reset_token"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_password_reset_token_token_hash"),
        ForeignKeyConstraint(["user_id"], ["useraccount.id"], ondelete="CASCADE",
                             name="fk_password_reset_token_user_id_useraccount"),
        ForeignKeyConstraint(["intent_id"], ["security_email_intent.id"], ondelete="CASCADE",
                             name="fk_password_reset_token_intent_id_security_email_intent"),
        # 64 lowercase hex digits: a raw token can never be stored.
        CheckConstraint("length(token_hash) = 64 AND ltrim(token_hash, '0123456789abcdef') = ''",
                        name="ck_password_reset_token_token_hash_sha256_hex"),
        CheckConstraint("expires_at > created_at", name="ck_password_reset_token_expiry"),
        Index("ix_password_reset_token_user_id", "user_id"),
        Index("ix_password_reset_token_intent_id", "intent_id"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID
    intent_id: uuid.UUID                     # the issuance (password-reset intent) it belongs to
    token_hash: str = Field(max_length=64)   # hex SHA-256 of the secret
    created_at: datetime
    expires_at: datetime
    consumed_at: datetime | None = None


_ACTIVE_SESSION = text("revoked_at IS NULL")


class AuthSession(SQLModel, table=True):
    """One server-managed Layer 1 browser session (architecture §7, D-04).

    The bearer secret is a 256-bit random token that only the browser holds;
    the row stores its lowercase hex SHA-256 digest (``token_hash``), never the
    token. Validity is decided on every use from this row *and* the identity's
    current state and roles (app/services/auth_sessions.py); nothing about the
    identity is copied into the session.

    ``created_at`` is when password authentication succeeded. ``last_seen_at``
    is a lower bound on the latest authenticated activity, advanced at most
    every five minutes (D-37). ``absolute_expires_at`` is fixed at creation and
    never extended. ``revoked_at``/``revoked_reason`` are set together, once:
    revocation is terminal. Rows are kept after revocation or expiry as
    operational records until cleanup (D-38) deletes them; they are deleted
    with their identity.
    """

    __tablename__ = "auth_session"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_auth_session_token_hash"),
        ForeignKeyConstraint(["user_id"], ["useraccount.id"], ondelete="CASCADE",
                             name="fk_auth_session_user_id_useraccount"),
        # 64 lowercase hex digits: a raw token (43 base64url characters) can never be stored.
        CheckConstraint("length(token_hash) = 64 AND ltrim(token_hash, '0123456789abcdef') = ''",
                        name="ck_auth_session_token_hash_sha256_hex"),
        CheckConstraint("absolute_expires_at > created_at", name="ck_auth_session_absolute_expiry"),
        CheckConstraint("last_seen_at >= created_at AND last_seen_at <= absolute_expires_at",
                        name="ck_auth_session_last_seen_at"),
        CheckConstraint("(revoked_at IS NULL) = (revoked_reason IS NULL)", name="ck_auth_session_revocation"),
        CheckConstraint("revoked_at IS NULL OR revoked_at >= created_at", name="ck_auth_session_revoked_at"),
        CheckConstraint(
            "revoked_reason IN (" + ", ".join(f"'{reason.value}'" for reason in SessionRevocationReason) + ")",
            name="ck_auth_session_revoked_reason",
        ),
        Index("ix_auth_session_user_id_active", "user_id",
              postgresql_where=_ACTIVE_SESSION, sqlite_where=_ACTIVE_SESSION),
        Index("ix_auth_session_absolute_expires_at", "absolute_expires_at"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID
    token_hash: str = Field(max_length=64)   # hex SHA-256 of the session token
    created_at: datetime
    last_seen_at: datetime
    absolute_expires_at: datetime
    revoked_at: datetime | None = None
    revoked_reason: str | None = Field(default=None, max_length=32)  # a SessionRevocationReason value


class LoginThrottle(SQLModel, table=True):
    """One login abuse-control counter (architecture D-41): attempts in the
    current fixed window for one throttle key.

    ``key_hash`` is the lowercase hex HMAC-SHA256 of the key (client IP, or
    client IP + normalised login identifier) under ``LOGIN_THROTTLE_SECRET``:
    no email address or IP is stored. A counter is written in its own short
    transaction, committed before the password is verified, so a failed
    verification can never roll it back. It never locks an account: a window
    ends, and the next attempt starts a new one. Rows are disposable once their
    window has ended (app/services/login_throttle.py).
    """

    __tablename__ = "login_throttle"
    __table_args__ = (
        CheckConstraint("length(key_hash) = 64 AND ltrim(key_hash, '0123456789abcdef') = ''",
                        name="ck_login_throttle_key_hash_hmac_hex"),
        CheckConstraint("attempts >= 1", name="ck_login_throttle_attempts_positive"),
        Index("ix_login_throttle_window_started_at", "window_started_at"),
    )

    key_hash: str = Field(primary_key=True, max_length=64)
    window_started_at: datetime
    attempts: int


class LegalConsent(SQLModel, table=True):
    """One acceptance of one version of a legal document by one identity.

    Append-only (architecture D-20): a row is written when an identity accepts
    a document version and is never updated by the application.
    There is no "current consent" flag; an identity's accepted version of a
    document is its latest row for that ``document_type``, and accepting a
    new version adds a row. ``document_version`` is the stable identifier of
    the published version. No IP address or user agent is recorded.

    Rows are not deleted with their identity (no ON DELETE CASCADE). The one
    exception is D-17 pending cleanup
    (``delete_expired_pending_identity`` in app/services/identity.py), which
    deletes the rows of an abandoned, never-activated PENDING_VERIFICATION
    identity in the same transaction as the identity: consent recorded before
    email ownership was proven belongs to no proven subject. Removing an
    identity that ever became ACTIVE is a retention decision, which is
    deferred.
    """

    __tablename__ = "legal_consent"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["useraccount.id"], name="fk_legal_consent_user_id_useraccount"),
        CheckConstraint("trim(document_version) <> ''", name="ck_legal_consent_document_version_not_blank"),
        Index("ix_legal_consent_user_id_document_type_accepted_at", "user_id", "document_type", "accepted_at"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID
    document_type: LegalDocumentType
    document_version: str = Field(max_length=64)
    accepted_at: datetime = Field(default_factory=utc_now_naive)
