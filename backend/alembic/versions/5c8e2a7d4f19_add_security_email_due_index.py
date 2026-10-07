"""Index the security-email worker's scan for due intents

Revision ID: 5c8e2a7d4f19
Revises: fbf22b5d1b4c
Create Date: 2026-10-07

V2 pending-registration lifecycle, slice 2: the security-email worker
(docs/WOLVSTREET_Security_Email_Delivery_Processing_Protocol_Discussion.md
§14, P-5). The worker repeatedly looks for PENDING intents whose
``next_attempt_at`` has passed, oldest first. A partial index on
``next_attempt_at`` over PENDING rows serves exactly that scan and stays as
small as the unsent work. No column, constraint or data changes.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "5c8e2a7d4f19"
down_revision: Union[str, None] = "fbf22b5d1b4c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UNSENT = sa.text("state = 'PENDING'")


def upgrade() -> None:
    op.create_index("ix_security_email_intent_due", "security_email_intent", ["next_attempt_at"],
                    postgresql_where=_UNSENT, sqlite_where=_UNSENT)


def downgrade() -> None:
    op.drop_index("ix_security_email_intent_due", table_name="security_email_intent")
