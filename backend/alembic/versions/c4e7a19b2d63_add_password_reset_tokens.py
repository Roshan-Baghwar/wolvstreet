"""Add password reset tokens and the PASSWORD_RESET security-email purpose

Revision ID: c4e7a19b2d63
Revises: 91f916993193
Create Date: 2026-10-13

G-2A, the backend slice of password reset (architecture D-10, D-52;
Issue #136). Additive:

* ``password_reset_token`` -- single-use reset secrets, stored only as
  lowercase hex SHA-256 digests (64 characters, CHECKed as in
  ``auth_session``), each belonging to one identity and to the
  password-reset intent whose processing generated it (its issuance).
  Rows are deleted with their identity or intent (ON DELETE CASCADE).
  Separate from ``email_verification_token`` (Q1), so a token of one
  purpose can never be accepted for the other;
* ``ck_security_email_intent_purpose`` is replaced to allow
  ``PASSWORD_RESET``.

Nothing is added to ``useraccount``. Downgrade deletes every PASSWORD_RESET
intent first (their tokens cascade), restores the previous CHECK and drops
the table.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c4e7a19b2d63"
down_revision: Union[str, None] = "91f916993193"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_PURPOSE_CHECK = "ck_security_email_intent_purpose"


def upgrade() -> None:
    op.drop_constraint(_PURPOSE_CHECK, "security_email_intent", type_="check")
    op.create_check_constraint(_PURPOSE_CHECK, "security_email_intent",
                               "purpose IN ('EMAIL_VERIFICATION', 'PASSWORD_RESET')")
    op.create_table(
        "password_reset_token",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("intent_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_password_reset_token_token_hash"),
        sa.ForeignKeyConstraint(["user_id"], ["useraccount.id"], ondelete="CASCADE",
                                name="fk_password_reset_token_user_id_useraccount"),
        sa.ForeignKeyConstraint(["intent_id"], ["security_email_intent.id"], ondelete="CASCADE",
                                name="fk_password_reset_token_intent_id_security_email_intent"),
        sa.CheckConstraint("length(token_hash) = 64 AND ltrim(token_hash, '0123456789abcdef') = ''",
                           name="ck_password_reset_token_token_hash_sha256_hex"),
        sa.CheckConstraint("expires_at > created_at", name="ck_password_reset_token_expiry"),
    )
    op.create_index("ix_password_reset_token_user_id", "password_reset_token", ["user_id"])
    op.create_index("ix_password_reset_token_intent_id", "password_reset_token", ["intent_id"])


def downgrade() -> None:
    op.execute("DELETE FROM security_email_intent WHERE purpose = 'PASSWORD_RESET'")  # tokens cascade
    op.drop_index("ix_password_reset_token_intent_id", table_name="password_reset_token")
    op.drop_index("ix_password_reset_token_user_id", table_name="password_reset_token")
    op.drop_table("password_reset_token")
    op.drop_constraint(_PURPOSE_CHECK, "security_email_intent", type_="check")
    op.create_check_constraint(_PURPOSE_CHECK, "security_email_intent", "purpose IN ('EMAIL_VERIFICATION')")
