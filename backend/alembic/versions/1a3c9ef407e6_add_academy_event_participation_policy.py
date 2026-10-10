"""Add participation-policy coverage to Academy events

Revision ID: 1a3c9ef407e6
Revises: 5c8e2a7d4f19
Create Date: 2026-10-10

OQ-4 Backend Slice B (Issue #106; docs/WOLVS_Academy_Product_Specification.md
§9.9.2). Additive:

* the ``academyparticipationpolicy`` enum type, one label
  (ACADEMY_PARTICIPATION, the V1 shared policy);
* ``academy_event.participation_policy``, nullable with no server default.
  NULL means the event is not cleared for registration under any policy.
  Existing events are not backfilled, so they all stay NULL;
* ``ck_academy_event_participation_policy_online``: a covered event is ONLINE,
  because the V1 shared policy covers online-only events. Physical and hybrid
  events stay valid, uncovered.

Registration behaviour is unchanged by this revision; enforcing coverage at
registration is a later slice. Downgrade drops the constraint, the column and
the type.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "1a3c9ef407e6"
down_revision: Union[str, None] = "5c8e2a7d4f19"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


PARTICIPATION_POLICY = sa.Enum("ACADEMY_PARTICIPATION", name="academyparticipationpolicy")
ONLINE_ONLY = "ck_academy_event_participation_policy_online"


def upgrade() -> None:
    PARTICIPATION_POLICY.create(op.get_bind(), checkfirst=True)
    op.add_column("academy_event", sa.Column("participation_policy", PARTICIPATION_POLICY, nullable=True))
    op.create_check_constraint(ONLINE_ONLY, "academy_event",
                               "participation_policy IS NULL OR delivery_mode = 'ONLINE'")


def downgrade() -> None:
    op.drop_constraint(ONLINE_ONLY, "academy_event", type_="check")
    op.drop_column("academy_event", "participation_policy")
    PARTICIPATION_POLICY.drop(op.get_bind(), checkfirst=True)
