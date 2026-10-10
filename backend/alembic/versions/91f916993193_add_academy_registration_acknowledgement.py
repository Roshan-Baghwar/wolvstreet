"""Add Academy registration acknowledgement evidence

Revision ID: 91f916993193
Revises: 1a3c9ef407e6
Create Date: 2026-10-10

OQ-4 Slice C (Issue #106; docs/WOLVS_Academy_Product_Specification.md §9.9.7).
Additive: ``academy_registration_acknowledgement``, one row per acknowledgement
of a published participation-policy version, recorded against a registration
when that registration is created or re-activated.

* ``registration_id`` references ``academy_registration`` with no ON DELETE:
  registrations are never hard-deleted, and evidence never goes with one;
* ``policy`` reuses the ``academyparticipationpolicy`` type, which revision
  1a3c9ef407e6 owns. This revision neither creates nor drops it;
* ``policy_version`` contains at least one non-whitespace character (a
  POSIX ``[[:space:]]`` regex CHECK, so tabs and newlines count as blank),
  at most 64 characters;
* ``acknowledged_at`` is set by the application (naive UTC), never by the
  client and without a database default;
* an index on (registration_id, acknowledged_at).

No IP address or user agent. Append-only is an application convention, not a
database guarantee: no trigger is created. Downgrade drops only this table.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "91f916993193"
down_revision: Union[str, None] = "1a3c9ef407e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


PARTICIPATION_POLICY = postgresql.ENUM("ACADEMY_PARTICIPATION", name="academyparticipationpolicy", create_type=False)


def upgrade() -> None:
    op.create_table(
        "academy_registration_acknowledgement",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("registration_id", sa.Uuid(), nullable=False),
        sa.Column("policy", PARTICIPATION_POLICY, nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["registration_id"], ["academy_registration.id"],
                                name="fk_academy_registration_acknowledgement_registration_id"),
        sa.CheckConstraint("policy_version ~ '[^[:space:]]'",
                           name="ck_academy_registration_ack_policy_version_not_blank"),
    )
    op.create_index("ix_academy_registration_ack_registration_id_acknowledged_at",
                    "academy_registration_acknowledgement", ["registration_id", "acknowledged_at"])


def downgrade() -> None:
    op.drop_index("ix_academy_registration_ack_registration_id_acknowledged_at",
                  table_name="academy_registration_acknowledgement")
    op.drop_table("academy_registration_acknowledgement")
