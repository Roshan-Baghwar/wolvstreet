"""Add identity email verification for public account acquisition

Revision ID: 3ae223a8368d
Revises: 15cfe65f434a
Create Date: 2026-09-28

Additive identity revision (resolves the engineering side of Academy OQ-1;
see docs/identity-and-authentication.md):

* ``useraccount.email_verified_at`` — when the account's email address was
  verified; NULL means unverified, and an unverified account cannot sign in.
  Account status (``accountstatus``: ACTIVE/DISABLED) is unchanged.
* ``email_verification_token`` — single-use verification secrets, stored only
  as SHA-256 digests, each belonging to exactly one account and expiring at
  ``expires_at``. Rows are deleted with their account.

Every account that exists before this revision was provisioned by an operator
(there was no public registration), so the upgrade marks them verified as of
their creation. No triggers or functions: the identity service owns the rules.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "3ae223a8368d"
down_revision: Union[str, None] = "15cfe65f434a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("useraccount", sa.Column("email_verified_at", sa.DateTime(), nullable=True))
    op.execute("UPDATE useraccount SET email_verified_at = created_at")

    op.create_table(
        "email_verification_token",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_email_verification_token_token_hash"),
        sa.ForeignKeyConstraint(["user_id"], ["useraccount.id"], ondelete="CASCADE",
                                name="fk_email_verification_token_user_id_useraccount"),
        sa.CheckConstraint("expires_at > created_at", name="ck_email_verification_token_expiry"),
    )
    op.create_index("ix_email_verification_token_user_id", "email_verification_token", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_email_verification_token_user_id", table_name="email_verification_token")
    op.drop_table("email_verification_token")
    op.drop_column("useraccount", "email_verified_at")
