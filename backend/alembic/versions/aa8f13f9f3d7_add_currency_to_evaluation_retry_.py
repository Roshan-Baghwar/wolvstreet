"""add currency to evaluation retry payments

Revision ID: aa8f13f9f3d7
Revises: ee3f6002202e
Create Date: 2026-08-16 09:12:11.927351

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "aa8f13f9f3d7"
down_revision: Union[str, None] = "ee3f6002202e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "evaluationretrypayment",
        sa.Column(
            "currency",
            sa.String(),
            nullable=False,
            server_default="INR",
        ),
    )

    op.alter_column(
        "evaluationretrypayment",
        "currency",
        server_default=None,
    )


def downgrade() -> None:
    op.drop_column(
        "evaluationretrypayment",
        "currency",
    )