import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Index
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


class UserRole(SQLModel, table=True):
    """One authorisation role held by a user; a user may hold several."""

    __table_args__ = (Index("ix_userrole_role", "role"),)

    user_id: uuid.UUID = Field(foreign_key="useraccount.id", primary_key=True)
    role: IdentityRole = Field(primary_key=True)
    created_at: datetime = Field(default_factory=utc_now_naive)

    user: UserAccount = Relationship(back_populates="role_grants")
