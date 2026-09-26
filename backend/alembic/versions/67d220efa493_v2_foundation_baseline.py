"""WOLVSTREET V2 foundation baseline

Revision ID: 67d220efa493
Revises:
Create Date: 2026-09-26

Root of the active V2 migration lineage (Phase 2 Task 10, pre-production
clean-slate reset). It creates only the retained identity foundation:

* ``useraccount`` — the single canonical identity (UUID key, unique
  lower-case email, password hash, account status, timestamps);
* ``userrole`` — platform role grants (composite key ``user_id`` + ``role``);
* the ``accountstatus`` and ``identityrole`` enum types.

The previous 20-revision legacy lineage (root ``f38950098cb3`` -> head
``b8d3e6f1a2c5``) and its frozen snapshot ``bootstrap_e12a4b6c8d90.sql``
are not part of this lineage; they survive in Git history only. Databases
built from that lineage are recreated from empty, not upgraded (see
docs/WOLVSTREET_PreProduction_Clean_Slate_Decisions.md, D3).

From this baseline on, migrations are additive and reviewed; applied
revisions are not edited.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "67d220efa493"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


ACCOUNT_STATUSES = ("ACTIVE", "DISABLED")
IDENTITY_ROLES = ("MEMBER", "STAFF", "MENTOR", "ADMIN")


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names()) - {"alembic_version"}
    if existing:
        # A database built from the retired legacy lineage (or by hand) must be
        # recreated, not adopted: its tables would silently survive the reset.
        raise RuntimeError(
            "Refusing V2 baseline: application tables already exist "
            f"({', '.join(sorted(existing))}). Recreate the database from empty."
        )

    op.create_table(
        "useraccount",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("hashed_password", sa.String(), nullable=False),
        sa.Column("full_name", sa.String(), nullable=False),
        sa.Column("status", sa.Enum(*ACCOUNT_STATUSES, name="accountstatus"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("email = lower(email)", name="ck_useraccount_email_lowercase"),
        sa.PrimaryKeyConstraint("id", name="useraccount_pkey"),
    )
    op.create_index("ix_useraccount_email", "useraccount", ["email"], unique=True)

    op.create_table(
        "userrole",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.Enum(*IDENTITY_ROLES, name="identityrole"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["useraccount.id"], name="fk_userrole_user_id_useraccount"),
        sa.PrimaryKeyConstraint("user_id", "role", name="pk_userrole"),
    )
    op.create_index("ix_userrole_role", "userrole", ["role"])


def downgrade() -> None:
    op.drop_index("ix_userrole_role", table_name="userrole")
    op.drop_table("userrole")
    op.drop_index("ix_useraccount_email", table_name="useraccount")
    op.drop_table("useraccount")
    if op.get_bind().dialect.name == "postgresql":
        sa.Enum(name="identityrole").drop(op.get_bind(), checkfirst=True)
        sa.Enum(name="accountstatus").drop(op.get_bind(), checkfirst=True)
