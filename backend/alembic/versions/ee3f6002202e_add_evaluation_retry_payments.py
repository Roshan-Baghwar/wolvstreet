"""add evaluation retry payments

Revision ID: ee3f6002202e
Revises: ace43ae7ce2c
Create Date: 2026-08-16 07:05:33.264206
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "ee3f6002202e"
down_revision: Union[str, None] = "ace43ae7ce2c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    # ---------------------------------------------------------
    # Create evaluationretrypaymentstatus exactly once.
    # ---------------------------------------------------------
    retry_payment_status = postgresql.ENUM(
        "PENDING",
        "PAID",
        "FAILED",
        "REFUNDED",
        name="evaluationretrypaymentstatus",
    )

    retry_payment_status.create(bind, checkfirst=True)

    # ---------------------------------------------------------
    # paymentsource already exists.
    # ---------------------------------------------------------
    payment_source = postgresql.ENUM(
        "MANUAL",
        "GATEWAY_LINK",
        name="paymentsource",
        create_type=False,
    )

    # ---------------------------------------------------------
    # Use create_type=False here because the enum was already
    # created explicitly above.
    # ---------------------------------------------------------
    retry_payment_status_column = postgresql.ENUM(
        "PENDING",
        "PAID",
        "FAILED",
        "REFUNDED",
        name="evaluationretrypaymentstatus",
        create_type=False,
    )

    op.create_table(
        "evaluationretrypayment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("retry_of_cycle_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(), nullable=False),

        sa.Column(
            "status",
            retry_payment_status_column,
            nullable=False,
        ),

        sa.Column(
            "source",
            payment_source,
            nullable=False,
        ),

        sa.Column("gateway_ref", sa.String(), nullable=True),
        sa.Column("gateway_order_id", sa.String(), nullable=True),
        sa.Column("gateway_payment_id", sa.String(), nullable=True),
        sa.Column("paid_at", sa.DateTime(), nullable=True),

        sa.ForeignKeyConstraint(
            ["enrollment_id"],
            ["enrollment.id"],
        ),
        sa.ForeignKeyConstraint(
            ["retry_of_cycle_id"],
            ["evaluationcycle.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_evaluationretrypayment_enrollment_id",
        "evaluationretrypayment",
        ["enrollment_id"],
        unique=False,
    )

    op.create_index(
        "ix_evaluationretrypayment_retry_of_cycle_id",
        "evaluationretrypayment",
        ["retry_of_cycle_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_evaluationretrypayment_retry_of_cycle_id",
        table_name="evaluationretrypayment",
    )

    op.drop_index(
        "ix_evaluationretrypayment_enrollment_id",
        table_name="evaluationretrypayment",
    )

    op.drop_table("evaluationretrypayment")

    retry_payment_status = postgresql.ENUM(
        "PENDING",
        "PAID",
        "FAILED",
        "REFUNDED",
        name="evaluationretrypaymentstatus",
        create_type=False,
    )

    retry_payment_status.drop(op.get_bind(), checkfirst=True)