import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

from app.core.time import utc_now_naive
from app.models.enums import AccountStatus, IdentityRole


class UserAccount(SQLModel, table=True):
    """The single WOLVSTREET identity: who someone is and how they sign in.

    Product participation (Academy, Lab, Floor, Mind) is deliberately not
    stored here; each product domain owns its own relationship to a user.
    Authorisation roles live in ``UserRole``. There is no public signup
    endpoint — accounts are provisioned by app/scripts/create_admin.py or
    app/services/identity.py.
    """

    __table_args__ = (
        CheckConstraint("email = lower(email)", name="ck_useraccount_email_lowercase"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    email: str = Field(index=True, unique=True)
    hashed_password: str
    full_name: str
    status: AccountStatus = Field(default=AccountStatus.ACTIVE)
    email_verified_at: datetime | None = None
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
        """Only an ACTIVE account with a verified email address may sign in or use a token."""
        return self.is_active and self.email_verified


class UserRole(SQLModel, table=True):
    """One authorisation role held by a user; a user may hold several."""

    __table_args__ = (Index("ix_userrole_role", "role"),)

    user_id: uuid.UUID = Field(foreign_key="useraccount.id", primary_key=True)
    role: IdentityRole = Field(primary_key=True)
    created_at: datetime = Field(default_factory=utc_now_naive)

    user: UserAccount = Relationship(back_populates="role_grants")


class EmailVerificationToken(SQLModel, table=True):
    """A single-use proof-of-ownership secret for one account's email address.

    Only the SHA-256 digest of the (high-entropy, random) secret is stored; the
    plaintext exists only in memory when it is issued. A token is usable while
    ``consumed_at`` is NULL and ``expires_at`` is in the future. Verifying an
    address grants no role and no product access. Rows are disposable: they
    are deleted with their account and may be purged once consumed or expired.
    """

    __tablename__ = "email_verification_token"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_email_verification_token_token_hash"),
        ForeignKeyConstraint(["user_id"], ["useraccount.id"], ondelete="CASCADE",
                             name="fk_email_verification_token_user_id_useraccount"),
        CheckConstraint("expires_at > created_at", name="ck_email_verification_token_expiry"),
        Index("ix_email_verification_token_user_id", "user_id"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID
    token_hash: str = Field(max_length=64)   # hex SHA-256 of the secret
    created_at: datetime = Field(default_factory=utc_now_naive)
    expires_at: datetime
    consumed_at: datetime | None = None
