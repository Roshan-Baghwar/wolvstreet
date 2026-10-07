"""Add the security-email intent outbox and bind verification tokens to it

Revision ID: fbf22b5d1b4c
Revises: d27a193d68ca
Create Date: 2026-10-07

V2 pending-registration lifecycle, slice 1
(docs/WOLVSTREET_Layer1_Authentication_Identity_Architecture.md §6.8-§6.10;
D-51, D-52, D-53). Registration and registration restart commit the identity
change together with a durable verification-email intent; tokens are
generated later, at send time, by the security-email worker (D-52.1).

* ``security_email_intent`` -- the PostgreSQL-backed outbox (D-51): identity,
  purpose, lifecycle state (PENDING / SENT / FAILED / CANCELLED, D-52.4), send
  deadline (D-52.2), attempt and next-attempt scheduling, coarse failure class
  (D-52.6). No token, URL, email body, recipient address or credential
  material. Purpose and state are constrained VARCHARs (as
  ``auth_session.revoked_reason``), not PostgreSQL enums. At most one PENDING
  intent per identity and purpose (partial unique index). Deleted with the
  identity (ON DELETE CASCADE), so no unsent intent outlives it.
* ``email_verification_token.intent_id`` -- the issuance (D-52.3) a token
  belongs to; NOT NULL, ON DELETE CASCADE. Existing token rows are deleted
  first: they were generated synchronously by the pre-D-53 registration, and
  their plaintext was discarded by the route and never delivered, so no one
  can hold one (the identities stay PENDING_VERIFICATION and are unaffected).

No triggers or functions. Downgrade drops the column and the table; tokens
keep their remaining columns, and the intents are lost (none was ever sent,
since no worker exists).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "fbf22b5d1b4c"
down_revision: Union[str, None] = "d27a193d68ca"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UNSENT = sa.text("state = 'PENDING'")


def upgrade() -> None:
    op.create_table(
        "security_email_intent",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("send_deadline", sa.DateTime(), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("failure_class", sa.String(length=32), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["useraccount.id"], ondelete="CASCADE",
                                name="fk_security_email_intent_user_id_useraccount"),
        sa.CheckConstraint("purpose IN ('EMAIL_VERIFICATION')", name="ck_security_email_intent_purpose"),
        sa.CheckConstraint("state IN ('PENDING', 'SENT', 'FAILED', 'CANCELLED')",
                           name="ck_security_email_intent_state"),
        sa.CheckConstraint("failure_class IS NULL OR failure_class IN ('PERMANENT', 'RETRIES_EXHAUSTED')",
                           name="ck_security_email_intent_failure_class"),
        sa.CheckConstraint("send_deadline > created_at", name="ck_security_email_intent_send_deadline"),
        sa.CheckConstraint("attempt_count >= 0", name="ck_security_email_intent_attempt_count"),
        sa.CheckConstraint("(state = 'PENDING') = (finished_at IS NULL) "
                           "AND (state = 'PENDING') = (next_attempt_at IS NOT NULL) "
                           "AND (state = 'FAILED') = (failure_class IS NOT NULL)",
                           name="ck_security_email_intent_lifecycle"),
        sa.CheckConstraint("finished_at IS NULL OR finished_at >= created_at",
                           name="ck_security_email_intent_finished_at"),
    )
    op.create_index("uq_security_email_intent_unsent", "security_email_intent", ["user_id", "purpose"],
                    unique=True, postgresql_where=_UNSENT, sqlite_where=_UNSENT)
    op.create_index("ix_security_email_intent_user_id_purpose_created_at", "security_email_intent",
                    ["user_id", "purpose", "created_at"])

    op.execute("DELETE FROM email_verification_token")
    op.add_column("email_verification_token", sa.Column("intent_id", sa.Uuid(), nullable=False))
    op.create_foreign_key("fk_email_verification_token_intent_id_security_email_intent",
                          "email_verification_token", "security_email_intent", ["intent_id"], ["id"],
                          ondelete="CASCADE")
    op.create_index("ix_email_verification_token_intent_id", "email_verification_token", ["intent_id"])


def downgrade() -> None:
    op.drop_index("ix_email_verification_token_intent_id", table_name="email_verification_token")
    op.drop_constraint("fk_email_verification_token_intent_id_security_email_intent", "email_verification_token",
                       type_="foreignkey")
    op.drop_column("email_verification_token", "intent_id")
    op.drop_index("ix_security_email_intent_user_id_purpose_created_at", table_name="security_email_intent")
    op.drop_index("uq_security_email_intent_unsent", table_name="security_email_intent")
    op.drop_table("security_email_intent")
