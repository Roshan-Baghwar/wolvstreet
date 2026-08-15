"""initial academy schema

Revision ID: 0a55b208f889
Revises: f38950098cb3
Create Date: 2026-08-15 18:43:10.285451

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0a55b208f889"
down_revision: Union[str, None] = "f38950098cb3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
