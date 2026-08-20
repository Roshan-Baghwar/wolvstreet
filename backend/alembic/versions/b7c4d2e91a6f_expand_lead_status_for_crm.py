"""expand lead status for CRM

Revision ID: b7c4d2e91a6f
Revises: aa8f13f9f3d7
Create Date: 2026-08-19

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c4d2e91a6f"
down_revision: Union[str, None] = "aa8f13f9f3d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NEW_LEAD_STATUS_NAMES = (
    "ASSIGNED",
    "FOLLOW_UP",
    "INTERESTED",
    "VISIT_SCHEDULED",
    "NOT_INTERESTED",
    "UNREACHABLE",
)


def upgrade() -> None:
    bind = op.get_bind()

    if bind.dialect.name != "postgresql":
        return

    lead_status_exists = bind.execute(
        sa.text("SELECT to_regtype('leadstatus') IS NOT NULL")
    ).scalar()

    if not lead_status_exists:
        return

    for status_name in NEW_LEAD_STATUS_NAMES:
        op.execute(
            sa.text(
                f"ALTER TYPE leadstatus ADD VALUE IF NOT EXISTS '{status_name}'"
            )
        )


def downgrade() -> None:
    # PostgreSQL cannot safely remove enum labels in place. Keeping the added
    # labels is backward-compatible with the previous application version.
    pass
