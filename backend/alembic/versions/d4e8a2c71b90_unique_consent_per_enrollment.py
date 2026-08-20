"""enforce one consent document type per enrollment

Revision ID: d4e8a2c71b90
Revises: b7c4d2e91a6f
Create Date: 2026-08-20

"""

from typing import Sequence, Union

from alembic import op


revision: str = "d4e8a2c71b90"
down_revision: Union[str, None] = "b7c4d2e91a6f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


CONSTRAINT_NAME = "uq_legalconsent_enrollment_document_type"


def upgrade() -> None:
    op.create_unique_constraint(
        CONSTRAINT_NAME,
        "legalconsent",
        ["enrollment_id", "document_type"],
    )


def downgrade() -> None:
    op.drop_constraint(
        CONSTRAINT_NAME,
        "legalconsent",
        type_="unique",
    )
