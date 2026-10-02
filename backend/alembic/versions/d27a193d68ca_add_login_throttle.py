"""Add login abuse-control counters

Revision ID: d27a193d68ca
Revises: 643cc0a017ba
Create Date: 2026-10-02

Phase 03B of the Layer 1 authentication implementation (browser
authentication cutover; docs/WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md,
D-41). Additive: one new table, no change to existing rows.

* ``login_throttle`` -- one fixed-window attempt counter per throttle key.
  ``key_hash`` is the lowercase hex HMAC-SHA256 of the key (client IP, or
  client IP + normalised login identifier), constrained to 64 hex digits, so
  no email address or IP address is stored. Counters are written in their own
  short transaction before password verification.
* Index on ``window_started_at`` for cleanup of ended windows.

No triggers or functions. Downgrade drops the table: every counter restarts,
which is the same as every window ending.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d27a193d68ca"
down_revision: Union[str, None] = "643cc0a017ba"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "login_throttle",
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("window_started_at", sa.DateTime(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key_hash"),
        sa.CheckConstraint("length(key_hash) = 64 AND ltrim(key_hash, '0123456789abcdef') = ''",
                           name="ck_login_throttle_key_hash_hmac_hex"),
        sa.CheckConstraint("attempts >= 1", name="ck_login_throttle_attempts_positive"),
    )
    op.create_index("ix_login_throttle_window_started_at", "login_throttle", ["window_started_at"])


def downgrade() -> None:
    op.drop_index("ix_login_throttle_window_started_at", table_name="login_throttle")
    op.drop_table("login_throttle")
