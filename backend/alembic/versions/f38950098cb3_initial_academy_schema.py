"""initial academy schema

Revision ID: f38950098cb3
Revises:
Create Date: 2026-08-15 16:38:11.719499

This root revision was originally generated empty because the first tables had
already been created outside Alembic. It now creates that original schema so a
genuinely empty PostgreSQL database can be built with ``alembic upgrade head``.

The objects below are exactly the schema that the next revision
(``ace43ae7ce2c``) and its successors expect to find. They are derived from the
frozen snapshot ``alembic/bootstrap_e12a4b6c8d90.sql`` with the effects of
revisions ``ace43ae7ce2c`` through ``e12a4b6c8d90`` removed. Databases that are
already migrated have this revision recorded as applied, so Alembic never
re-runs it for them.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'f38950098cb3'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Enum label sets as they existed at the frozen snapshot. Later revisions add
# labels with ``ADD VALUE IF NOT EXISTS`` (for example LAB, EXPIRED and new
# consent document types). Enum types first created by later revisions
# (academysessionstatus, attendancestatus, evaluationretrypaymentstatus) are
# deliberately absent here.
ENUMS = {
    "enrollmentstatus": ("PENDING", "ACTIVE", "COMPLETED", "WITHDRAWN"),
    "producttype": ("ACADEMY", "WOLVS_FLOOR"),
    "billingcycle": ("ONE_TIME", "MONTHLY"),
    "subscriptionstatus": ("ACTIVE", "PAST_DUE", "CANCELLED"),
    "leadstatus": (
        "NEW", "ASSIGNED", "CONTACTED", "FOLLOW_UP", "INTERESTED",
        "VISIT_SCHEDULED", "CONVERTED", "NOT_INTERESTED", "UNREACHABLE", "CLOSED",
    ),
    "consentdocumenttype": ("ENROLLMENT_AGREEMENT", "RISK_DISCLOSURE", "EVALUATION_TERMS"),
    "paymentstatus": ("PENDING", "PAID", "FAILED", "REFUNDED"),
    "paymentsource": ("MANUAL", "GATEWAY_LINK"),
    "evaluationphase": ("WOLVS_PRE_EVALUATION", "WOLVS_FINAL_EVALUATION"),
    "evaluationstatus": ("NOT_STARTED", "IN_PROGRESS", "PASSED", "FAILED"),
}

TABLES = (
    "reward", "evaluationattempt", "payment", "legalconsent", "subscription",
    "enrollment", "lead", "product", "adminuser", "cohort", "student",
)


def _enum(name: str) -> postgresql.ENUM:
    return postgresql.ENUM(*ENUMS[name], name=name, create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    if existing.intersection(TABLES):
        raise RuntimeError(
            "Refusing to create the initial schema: application tables already exist "
            "without Alembic history. Do not stamp or re-migrate such a database; "
            "see docs/academy-database-provisioning.md."
        )

    for name, labels in ENUMS.items():
        postgresql.ENUM(*labels, name=name).create(bind, checkfirst=False)

    op.create_table(
        "student",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("phone", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_student_email", "student", ["email"], unique=True)

    op.create_table(
        "cohort",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("city", sa.String(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "adminuser",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("hashed_password", sa.String(), nullable=False),
        sa.Column("full_name", sa.String(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_adminuser_email", "adminuser", ["email"], unique=True)

    op.create_table(
        "product",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("type", _enum("producttype"), nullable=False),
        sa.Column("price", sa.Numeric(), nullable=False),
        sa.Column("billing_cycle", _enum("billingcycle"), nullable=False),
        sa.Column("duration_months", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "lead",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("phone", sa.String(), nullable=False),
        sa.Column("interested_in", _enum("producttype"), nullable=True),
        sa.Column("message", sa.String(), nullable=True),
        sa.Column("status", _enum("leadstatus"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lead_email", "lead", ["email"], unique=False)

    op.create_table(
        "enrollment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("cohort_id", sa.Uuid(), nullable=True),
        sa.Column("status", _enum("enrollmentstatus"), nullable=False),
        sa.Column("fee_amount", sa.Numeric(), nullable=False),
        sa.Column("enrolled_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["student.id"]),
        sa.ForeignKeyConstraint(["product_id"], ["product.id"]),
        sa.ForeignKeyConstraint(["cohort_id"], ["cohort.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_enrollment_product_id", "enrollment", ["product_id"], unique=False)
    op.create_index("ix_enrollment_cohort_id", "enrollment", ["cohort_id"], unique=False)
    op.create_index("ix_enrollment_student_id", "enrollment", ["student_id"], unique=False)

    op.create_table(
        "subscription",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("status", _enum("subscriptionstatus"), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("next_billing_date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["enrollment_id"], ["enrollment.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_subscription_enrollment_id", "subscription", ["enrollment_id"], unique=True)

    # document_url is NOT NULL here; 9f2c4b7a1d30 relaxes it and adds the
    # stored-document columns. d4e8a2c71b90 adds the per-type unique constraint.
    op.create_table(
        "legalconsent",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("document_type", _enum("consentdocumenttype"), nullable=False),
        sa.Column("document_url", sa.String(), nullable=False),
        sa.Column("signed_at", sa.DateTime(), nullable=False),
        sa.Column("ip_address", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(["enrollment_id"], ["enrollment.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_legalconsent_enrollment_id", "legalconsent", ["enrollment_id"], unique=False)

    op.create_table(
        "payment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(), nullable=False),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("status", _enum("paymentstatus"), nullable=False),
        sa.Column("source", _enum("paymentsource"), nullable=False),
        sa.Column("gateway_ref", sa.String(), nullable=True),
        sa.Column("gateway_order_id", sa.String(), nullable=True),
        sa.Column("gateway_payment_id", sa.String(), nullable=True),
        sa.Column("consent_warning", sa.Boolean(), nullable=False),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["enrollment_id"], ["enrollment.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_payment_enrollment_id", "payment", ["enrollment_id"], unique=False)

    # ace43ae7ce2c adds evaluation_cycle_id to both tables below and moves
    # reward from evaluation_attempt_id to evaluation_cycle_id.
    op.create_table(
        "evaluationattempt",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("phase", _enum("evaluationphase"), nullable=False),
        sa.Column("status", _enum("evaluationstatus"), nullable=False),
        sa.Column("account_provider", sa.String(), nullable=True),
        sa.Column("account_size", sa.Numeric(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("notes", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(["enrollment_id"], ["enrollment.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evaluationattempt_enrollment_id", "evaluationattempt", ["enrollment_id"], unique=False)

    op.create_table(
        "reward",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("evaluation_attempt_id", sa.Uuid(), nullable=False),
        sa.Column("amount_to_student", sa.Numeric(), nullable=False),
        sa.Column("amount_retained_by_wolvstreet", sa.Numeric(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=True),
        sa.Column("paid_to_student_at", sa.DateTime(), nullable=True),
        # PostgreSQL names this reward_evaluation_attempt_id_fkey, which
        # ace43ae7ce2c drops by name.
        sa.ForeignKeyConstraint(["evaluation_attempt_id"], ["evaluationattempt.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reward_evaluation_attempt_id", "reward", ["evaluation_attempt_id"], unique=True)


def downgrade() -> None:
    for table in TABLES:
        op.drop_table(table)
    bind = op.get_bind()
    for name in reversed(tuple(ENUMS)):
        postgresql.ENUM(name=name).drop(bind, checkfirst=True)
