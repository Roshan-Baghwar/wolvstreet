"""add Academy billing purpose and purpose-aware order constraints

Revision ID: 7b2d4f6a8c03
Revises: 6a1c3e5f7b92
Create Date: 2026-09-11
"""
from alembic import context, op
import sqlalchemy as sa


revision = "7b2d4f6a8c03"
down_revision = "6a1c3e5f7b92"
branch_labels = None
depends_on = None


def _create_validation_function() -> None:
    op.execute("""
    CREATE OR REPLACE FUNCTION billing_order_validate_purpose() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE enrollment_product producttype;
    DECLARE enrollment_fee numeric;
    BEGIN
      SELECT p.type, e.fee_amount INTO enrollment_product, enrollment_fee
      FROM enrollment e JOIN product p ON p.id = e.product_id
      WHERE e.id = NEW.enrollment_id;
      IF enrollment_product IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '23503', MESSAGE = 'Billing order enrollment is unavailable';
      END IF;
      IF NEW.purpose = 'ACADEMY_COURSE_FEE' THEN
        IF enrollment_product <> 'ACADEMY' OR NEW.amount <> enrollment_fee THEN
          RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'Academy order requires matching Academy enrollment fee';
        END IF;
      ELSIF enrollment_product <> 'LAB' THEN
        RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'Lab order requires Lab enrollment';
      END IF;
      RETURN NEW;
    END; $$
    """)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        with context.get_context().autocommit_block():
            op.execute("ALTER TYPE billingorderpurpose ADD VALUE IF NOT EXISTS 'ACADEMY_COURSE_FEE'")

    with op.batch_alter_table("billingorder") as batch:
        batch.drop_constraint("ck_billingorder_lab_amount", type_="check")
        batch.drop_constraint("ck_billingorder_lab_currency", type_="check")
        batch.create_check_constraint(
            "ck_billingorder_purpose_amount",
            "purpose = 'ACADEMY_COURSE_FEE' OR amount = 4999.00",
        )
        batch.create_check_constraint("ck_billingorder_currency_inr", "currency = 'INR'")
        batch.create_check_constraint(
            "ck_billingorder_academy_shape",
            "purpose <> 'ACADEMY_COURSE_FEE' OR "
            "(subscription_id IS NULL AND service_period_start IS NULL AND service_period_end IS NULL)",
        )
        batch.alter_column("created_by_admin_id", existing_type=sa.Uuid(), nullable=True)
    op.create_index(
        "uq_billingorder_academy_course_fee_current", "billingorder", ["enrollment_id"], unique=True,
        postgresql_where=sa.text("purpose = 'ACADEMY_COURSE_FEE' AND status IN ('PENDING','PAID')"),
        sqlite_where=sa.text("purpose = 'ACADEMY_COURSE_FEE' AND status IN ('PENDING','PAID')"),
    )
    if bind.dialect.name == "postgresql":
        _create_validation_function()
        op.execute("CREATE TRIGGER trg_billingorder_validate_purpose BEFORE INSERT OR UPDATE OF enrollment_id, purpose, amount ON billingorder FOR EACH ROW EXECUTE FUNCTION billing_order_validate_purpose()")
        op.execute("""
        CREATE FUNCTION billing_order_financial_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF OLD.status = 'PAID' AND NEW.status <> 'PAID' THEN
            RAISE EXCEPTION USING ERRCODE = '55000', MESSAGE = 'Paid billing order status is immutable';
          END IF;
          IF (OLD.provider_link_id IS NOT NULL OR OLD.status = 'PAID') AND
             (NEW.enrollment_id <> OLD.enrollment_id OR NEW.purpose <> OLD.purpose OR
              NEW.amount <> OLD.amount OR NEW.currency <> OLD.currency) THEN
            RAISE EXCEPTION USING ERRCODE = '55000', MESSAGE = 'Billing order financial identity is immutable';
          END IF;
          RETURN NEW;
        END; $$
        """)
        op.execute("CREATE TRIGGER trg_billingorder_financial_guard BEFORE UPDATE ON billingorder FOR EACH ROW EXECUTE FUNCTION billing_order_financial_guard()")


def downgrade() -> None:
    bind = op.get_bind()
    academy_rows = bind.execute(sa.text(
        "SELECT count(*) FROM billingorder WHERE purpose = 'ACADEMY_COURSE_FEE'"
    )).scalar_one()
    null_creators = bind.execute(sa.text(
        "SELECT count(*) FROM billingorder WHERE created_by_admin_id IS NULL"
    )).scalar_one()
    if academy_rows or null_creators:
        raise RuntimeError(
            "Refusing downgrade: Academy billing or system-reconciled order history cannot be preserved at the prior revision."
        )
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_billingorder_financial_guard ON billingorder")
        op.execute("DROP TRIGGER IF EXISTS trg_billingorder_validate_purpose ON billingorder")
        op.execute("DROP FUNCTION IF EXISTS billing_order_financial_guard()")
        op.execute("DROP FUNCTION IF EXISTS billing_order_validate_purpose()")
    op.drop_index("uq_billingorder_academy_course_fee_current", table_name="billingorder")
    with op.batch_alter_table("billingorder") as batch:
        batch.drop_constraint("ck_billingorder_academy_shape", type_="check")
        batch.drop_constraint("ck_billingorder_currency_inr", type_="check")
        batch.drop_constraint("ck_billingorder_purpose_amount", type_="check")
        batch.create_check_constraint("ck_billingorder_lab_amount", "amount = 4999.00")
        batch.create_check_constraint("ck_billingorder_lab_currency", "currency = 'INR'")
        batch.alter_column("created_by_admin_id", existing_type=sa.Uuid(), nullable=False)
    if bind.dialect.name == "postgresql":
        op.drop_index("uq_billingorder_pending_initial", table_name="billingorder")
        op.drop_index("uq_billingorder_pending_renewal", table_name="billingorder")
        op.execute("CREATE TYPE billingorderpurpose_without_academy AS ENUM ('LAB_INITIAL_MEMBERSHIP','LAB_MEMBERSHIP_RENEWAL')")
        op.execute("ALTER TABLE billingorder ALTER COLUMN purpose TYPE billingorderpurpose_without_academy USING purpose::text::billingorderpurpose_without_academy")
        op.execute("DROP TYPE billingorderpurpose")
        op.execute("ALTER TYPE billingorderpurpose_without_academy RENAME TO billingorderpurpose")
        op.create_index("uq_billingorder_pending_initial", "billingorder", ["enrollment_id"], unique=True,
            postgresql_where=sa.text("purpose = 'LAB_INITIAL_MEMBERSHIP' AND status = 'PENDING'"))
        op.create_index("uq_billingorder_pending_renewal", "billingorder", ["subscription_id"], unique=True,
            postgresql_where=sa.text("purpose = 'LAB_MEMBERSHIP_RENEWAL' AND status = 'PENDING'"))
