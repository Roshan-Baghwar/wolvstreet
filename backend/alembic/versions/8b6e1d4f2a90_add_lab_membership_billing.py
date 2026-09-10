"""add Lab consent, billing orders, and membership periods

Revision ID: 8b6e1d4f2a90
Revises: 4a9f2c7d8e31
Create Date: 2026-09-10
"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "8b6e1d4f2a90"
down_revision: Union[str, None] = "4a9f2c7d8e31"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


purpose_enum = postgresql.ENUM(
    "LAB_INITIAL_MEMBERSHIP", "LAB_MEMBERSHIP_RENEWAL",
    name="billingorderpurpose", create_type=False,
)
status_enum = postgresql.ENUM(
    "PENDING", "PAID", "CANCELLED", "EXPIRED",
    name="billingorderstatus", create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        with context.get_context().autocommit_block():
            op.execute("ALTER TYPE consentdocumenttype ADD VALUE IF NOT EXISTS 'LAB_MEMBERSHIP_AGREEMENT'")
            op.execute("ALTER TYPE consentdocumenttype ADD VALUE IF NOT EXISTS 'LAB_RISK_ACKNOWLEDGEMENT'")
            op.execute("ALTER TYPE subscriptionstatus ADD VALUE IF NOT EXISTS 'EXPIRED'")
        purpose_enum.create(bind, checkfirst=True)
        status_enum.create(bind, checkfirst=True)

    op.add_column("subscription", sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("subscription", sa.Column("cancelled_at", sa.DateTime(), nullable=True))
    op.add_column("subscription", sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")))

    purpose_type = purpose_enum if bind.dialect.name == "postgresql" else sa.Enum(
        "LAB_INITIAL_MEMBERSHIP", "LAB_MEMBERSHIP_RENEWAL", name="billingorderpurpose"
    )
    status_type = status_enum if bind.dialect.name == "postgresql" else sa.Enum(
        "PENDING", "PAID", "CANCELLED", "EXPIRED", name="billingorderstatus"
    )
    op.create_table(
        "billingorder",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("subscription_id", sa.Uuid(), nullable=True),
        sa.Column("purpose", purpose_type, nullable=False),
        sa.Column("status", status_type, nullable=False),
        sa.Column("amount", sa.Numeric(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("service_period_start", sa.DateTime(), nullable=True),
        sa.Column("service_period_end", sa.DateTime(), nullable=True),
        sa.Column("due_at", sa.DateTime(), nullable=True),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(), nullable=True),
        sa.Column("provider_link_id", sa.String(), nullable=True),
        sa.Column("provider_link_url", sa.String(), nullable=True),
        sa.Column("reconciliation_reason", sa.String(), nullable=True),
        sa.Column("created_by_admin_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("amount = 4999.00", name="ck_billingorder_lab_amount"),
        sa.CheckConstraint("currency = 'INR'", name="ck_billingorder_lab_currency"),
        sa.CheckConstraint(
            "(service_period_start IS NULL AND service_period_end IS NULL) OR "
            "(service_period_start IS NOT NULL AND service_period_end > service_period_start)",
            name="ck_billingorder_service_period",
        ),
        sa.ForeignKeyConstraint(["created_by_admin_id"], ["adminuser.id"], name="fk_billingorder_created_by_admin"),
        sa.ForeignKeyConstraint(["enrollment_id"], ["enrollment.id"], name="fk_billingorder_enrollment"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscription.id"], name="fk_billingorder_subscription"),
        sa.PrimaryKeyConstraint("id", name="pk_billingorder"),
        sa.UniqueConstraint("provider_link_id", name="uq_billingorder_provider_link_id"),
    )
    op.create_index("ix_billingorder_enrollment_id", "billingorder", ["enrollment_id"])
    op.create_index("ix_billingorder_subscription_id", "billingorder", ["subscription_id"])
    op.create_index("ix_billingorder_purpose", "billingorder", ["purpose"])
    op.create_index("ix_billingorder_status", "billingorder", ["status"])
    op.create_index("ix_billingorder_enrollment_status", "billingorder", ["enrollment_id", "status"])
    op.create_index(
        "uq_billingorder_pending_initial", "billingorder", ["enrollment_id"], unique=True,
        postgresql_where=sa.text("purpose = 'LAB_INITIAL_MEMBERSHIP' AND status = 'PENDING'"),
        sqlite_where=sa.text("purpose = 'LAB_INITIAL_MEMBERSHIP' AND status = 'PENDING'"),
    )
    op.create_index(
        "uq_billingorder_pending_renewal", "billingorder", ["subscription_id"], unique=True,
        postgresql_where=sa.text("purpose = 'LAB_MEMBERSHIP_RENEWAL' AND status = 'PENDING'"),
        sqlite_where=sa.text("purpose = 'LAB_MEMBERSHIP_RENEWAL' AND status = 'PENDING'"),
    )

    op.create_table(
        "membershipperiod",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("subscription_id", sa.Uuid(), nullable=False),
        sa.Column("billing_order_id", sa.Uuid(), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("ends_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("ends_at > starts_at", name="ck_membershipperiod_positive_range"),
        sa.ForeignKeyConstraint(["billing_order_id"], ["billingorder.id"], name="fk_membershipperiod_billing_order"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscription.id"], name="fk_membershipperiod_subscription"),
        sa.PrimaryKeyConstraint("id", name="pk_membershipperiod"),
        sa.UniqueConstraint("billing_order_id", name="uq_membershipperiod_billing_order"),
        sa.UniqueConstraint("subscription_id", "starts_at", "ends_at", name="uq_membershipperiod_subscription_bounds"),
    )
    op.create_index("ix_membershipperiod_billing_order_id", "membershipperiod", ["billing_order_id"])
    op.create_index("ix_membershipperiod_subscription_id", "membershipperiod", ["subscription_id"])
    op.create_index("ix_membershipperiod_subscription_bounds", "membershipperiod", ["subscription_id", "starts_at", "ends_at"])

    with op.batch_alter_table("payment") as batch:
        batch.add_column(sa.Column("billing_order_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("recorded_by_admin_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key("fk_payment_billing_order", "billingorder", ["billing_order_id"], ["id"])
        batch.create_foreign_key("fk_payment_recorded_by_admin", "adminuser", ["recorded_by_admin_id"], ["id"])
        batch.create_index("ix_payment_billing_order_id", ["billing_order_id"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    financial_rows = bind.execute(sa.text(
        "SELECT (SELECT count(*) FROM billingorder) + (SELECT count(*) FROM membershipperiod)"
    )).scalar_one()
    lab_consents = bind.execute(sa.text(
        "SELECT (SELECT count(*) FROM legalconsent WHERE document_type IN "
        "('LAB_MEMBERSHIP_AGREEMENT','LAB_RISK_ACKNOWLEDGEMENT')) + "
        "(SELECT count(*) FROM consenttemplateversion WHERE document_type IN "
        "('LAB_MEMBERSHIP_AGREEMENT','LAB_RISK_ACKNOWLEDGEMENT'))"
    )).scalar_one()
    if financial_rows or lab_consents:
        raise RuntimeError(
            "Refusing downgrade: Lab billing, period, consent, or template history exists and cannot be discarded."
        )
    with op.batch_alter_table("payment") as batch:
        batch.drop_index("ix_payment_billing_order_id")
        batch.drop_constraint("fk_payment_recorded_by_admin", type_="foreignkey")
        batch.drop_constraint("fk_payment_billing_order", type_="foreignkey")
        batch.drop_column("recorded_by_admin_id")
        batch.drop_column("billing_order_id")
    op.drop_table("membershipperiod")
    op.drop_table("billingorder")
    with op.batch_alter_table("subscription") as batch:
        batch.drop_column("updated_at")
        batch.drop_column("cancelled_at")
        batch.drop_column("cancel_at_period_end")
    if bind.dialect.name == "postgresql":
        status_enum.drop(bind, checkfirst=True)
        purpose_enum.drop(bind, checkfirst=True)
        op.execute("CREATE TYPE consentdocumenttype_without_lab AS ENUM ('ENROLLMENT_AGREEMENT','RISK_DISCLOSURE','PROGRAMME_POLICIES','EVALUATION_TERMS')")
        op.execute("ALTER TABLE legalconsent ALTER COLUMN document_type TYPE consentdocumenttype_without_lab USING document_type::text::consentdocumenttype_without_lab")
        op.execute("ALTER TABLE consenttemplateversion ALTER COLUMN document_type TYPE consentdocumenttype_without_lab USING document_type::text::consentdocumenttype_without_lab")
        op.execute("DROP TYPE consentdocumenttype")
        op.execute("ALTER TYPE consentdocumenttype_without_lab RENAME TO consentdocumenttype")
        op.execute("CREATE TYPE subscriptionstatus_without_expired AS ENUM ('ACTIVE','PAST_DUE','CANCELLED')")
        op.execute("ALTER TABLE subscription ALTER COLUMN status TYPE subscriptionstatus_without_expired USING status::text::subscriptionstatus_without_expired")
        op.execute("DROP TYPE subscriptionstatus")
        op.execute("ALTER TYPE subscriptionstatus_without_expired RENAME TO subscriptionstatus")
