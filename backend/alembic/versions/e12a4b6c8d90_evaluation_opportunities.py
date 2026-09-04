"""Add nullable Academy milestones while retaining all historical records.

Revision ID: e12a4b6c8d90
Revises: 9f2c4b7a1d30
"""
from alembic import op
import sqlalchemy as sa

revision = "e12a4b6c8d90"
down_revision = "9f2c4b7a1d30"
branch_labels = None
depends_on = None


def upgrade():
    # Do not infer months from cycle_number or timestamps. NULL keeps all
    # historical cycles/payments outside the new milestone uniqueness domain.
    for table, name in (("evaluationcycle", "uq_cycle_opportunity"),
                        ("evaluationretrypayment", "uq_payment_opportunity")):
        op.add_column(table, sa.Column("opportunity_number", sa.Integer(), nullable=True))
        op.create_index(name, table, ["enrollment_id", "opportunity_number"], unique=True)
    op.alter_column("evaluationretrypayment", "retry_of_cycle_id", existing_type=sa.Uuid(), nullable=True)


def downgrade():
    # Refuse a lossy downgrade once new payments lack a legacy source cycle.
    count = op.get_bind().execute(sa.text(
        "SELECT count(*) FROM evaluationretrypayment WHERE retry_of_cycle_id IS NULL"
    )).scalar_one()
    if count:
        raise RuntimeError("Cannot downgrade: milestone payments without retry sources exist; preserve/export them first.")
    op.alter_column("evaluationretrypayment", "retry_of_cycle_id", existing_type=sa.Uuid(), nullable=False)
    for table, name in (("evaluationcycle", "uq_cycle_opportunity"),
                        ("evaluationretrypayment", "uq_payment_opportunity")):
        op.drop_index(name, table_name=table)
        op.drop_column(table, "opportunity_number")
