"""add WOLVS Lab product type

Revision ID: 4a9f2c7d8e31
Revises: d7e4a9c2f5b1
Create Date: 2026-09-10
"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


revision: str = "4a9f2c7d8e31"
down_revision: Union[str, None] = "d7e4a9c2f5b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    with context.get_context().autocommit_block():
        op.execute("ALTER TYPE producttype ADD VALUE IF NOT EXISTS 'LAB'")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    if context.is_offline_mode():
        raise RuntimeError("Offline downgrade is unsafe because persisted LAB rows cannot be checked.")
    lab_rows = bind.execute(sa.text(
        "SELECT (SELECT count(*) FROM product WHERE type = 'LAB') + "
        "(SELECT count(*) FROM lead WHERE interested_in = 'LAB')"
    )).scalar_one()
    if lab_rows:
        raise RuntimeError(
            "Refusing downgrade: Product or Lead rows still use ProductType LAB. "
            "Preserve or migrate those rows before removing the enum label."
        )
    op.execute("CREATE TYPE producttype_without_lab AS ENUM ('ACADEMY', 'WOLVS_FLOOR')")
    op.execute("ALTER TABLE product ALTER COLUMN type TYPE producttype_without_lab USING type::text::producttype_without_lab")
    op.execute("ALTER TABLE lead ALTER COLUMN interested_in TYPE producttype_without_lab USING interested_in::text::producttype_without_lab")
    op.execute("DROP TYPE producttype")
    op.execute("ALTER TYPE producttype_without_lab RENAME TO producttype")
