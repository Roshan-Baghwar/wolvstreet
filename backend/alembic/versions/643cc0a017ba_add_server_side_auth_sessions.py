"""Add server-side Layer 1 authentication sessions

Revision ID: 643cc0a017ba
Revises: 38eeed05f0b0
Create Date: 2026-10-02

Phase 03A of the Layer 1 authentication implementation
(docs/WOLVSTREET_Layer1_Authentication_Identity_Architecture.md §7; D-04,
D-16, D-35 to D-39). Additive: one new table, no change to existing rows. The
table is inert until Phase 03B activates session authentication.

* ``auth_session`` -- one row per server-managed browser session. Only the
  lowercase hex SHA-256 digest of the 256-bit session token is stored
  (``token_hash``, unique, and constrained to 64 hex digits so a raw token
  cannot be stored). ``revoked_at`` and ``revoked_reason`` are set together;
  the reason is a constrained VARCHAR, not an enum type. Rows are deleted with
  their identity.
* Indexes: the unique token digest (lookup), ``user_id`` over unrevoked rows
  only (revoke-all and per-identity operations), ``absolute_expires_at``
  (cleanup).

No triggers or functions. Downgrade drops the table and every session in it
(every identity then signs in again).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "643cc0a017ba"
down_revision: Union[str, None] = "38eeed05f0b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


REVOCATION_REASONS = ("LOGOUT", "SIGN_OUT_ALL", "PASSWORD_RESET", "PASSWORD_CHANGE", "SUSPENDED", "DEACTIVATED",
                      "PRIVILEGE_CHANGE")


def upgrade() -> None:
    op.create_table(
        "auth_session",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_reason", sa.String(length=32), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_auth_session_token_hash"),
        sa.ForeignKeyConstraint(["user_id"], ["useraccount.id"], ondelete="CASCADE",
                                name="fk_auth_session_user_id_useraccount"),
        sa.CheckConstraint("length(token_hash) = 64 AND ltrim(token_hash, '0123456789abcdef') = ''",
                           name="ck_auth_session_token_hash_sha256_hex"),
        sa.CheckConstraint("absolute_expires_at > created_at", name="ck_auth_session_absolute_expiry"),
        sa.CheckConstraint("last_seen_at >= created_at AND last_seen_at <= absolute_expires_at",
                           name="ck_auth_session_last_seen_at"),
        sa.CheckConstraint("(revoked_at IS NULL) = (revoked_reason IS NULL)", name="ck_auth_session_revocation"),
        sa.CheckConstraint("revoked_at IS NULL OR revoked_at >= created_at", name="ck_auth_session_revoked_at"),
        sa.CheckConstraint("revoked_reason IN (" + ", ".join(f"'{reason}'" for reason in REVOCATION_REASONS) + ")",
                           name="ck_auth_session_revoked_reason"),
    )
    op.create_index("ix_auth_session_user_id_active", "auth_session", ["user_id"],
                    postgresql_where=sa.text("revoked_at IS NULL"), sqlite_where=sa.text("revoked_at IS NULL"))
    op.create_index("ix_auth_session_absolute_expires_at", "auth_session", ["absolute_expires_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_session_absolute_expires_at", table_name="auth_session")
    op.drop_index("ix_auth_session_user_id_active", table_name="auth_session")
    op.drop_table("auth_session")
