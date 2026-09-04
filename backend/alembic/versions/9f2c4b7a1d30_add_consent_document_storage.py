"""add private consent document storage metadata

Revision ID: 9f2c4b7a1d30
Revises: c6a9d0f47e21
Create Date: 2026-09-03
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9f2c4b7a1d30"
down_revision: Union[str, None] = "c6a9d0f47e21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("legalconsent", "document_url", existing_type=sa.String(), nullable=True)
    op.add_column("legalconsent", sa.Column("document_storage_key", sa.String(), nullable=True))
    op.add_column("legalconsent", sa.Column("document_original_name", sa.String(), nullable=True))
    op.add_column("legalconsent", sa.Column("document_content_type", sa.String(), nullable=True))
    op.add_column("legalconsent", sa.Column("document_size_bytes", sa.Integer(), nullable=True))
    op.create_unique_constraint(
        "uq_legalconsent_document_storage_key",
        "legalconsent",
        ["document_storage_key"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_legalconsent_document_storage_key", "legalconsent", type_="unique")
    op.drop_column("legalconsent", "document_size_bytes")
    op.drop_column("legalconsent", "document_content_type")
    op.drop_column("legalconsent", "document_original_name")
    op.drop_column("legalconsent", "document_storage_key")
    op.alter_column("legalconsent", "document_url", existing_type=sa.String(), nullable=False)
