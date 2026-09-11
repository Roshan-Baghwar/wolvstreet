"""add Academy enrollment term and lifecycle audit

Revision ID: 6a1c3e5f7b92
Revises: 5c7d9e2a4b61
Create Date: 2026-09-10
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "6a1c3e5f7b92"
down_revision = "5c7d9e2a4b61"
branch_labels = None
depends_on = None


term_source = postgresql.ENUM(
    "COHORT", "ACTIVATION", "LEGACY_COHORT", "LEGACY_PAYMENT", "LEGACY_ADMIN",
    name="academytermsource", create_type=False,
)
event_type = postgresql.ENUM(
    "TERM_CREATED", "ACTIVATED", "COMPLETED", "WITHDRAWN", "LEGACY_TERM_RECONCILED",
    name="academylifecycleeventtype", create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        term_source.create(bind, checkfirst=True)
        event_type.create(bind, checkfirst=True)
    source_type = term_source if bind.dialect.name == "postgresql" else sa.Enum(
        "COHORT", "ACTIVATION", "LEGACY_COHORT", "LEGACY_PAYMENT", "LEGACY_ADMIN", name="academytermsource")
    lifecycle_event_type = event_type if bind.dialect.name == "postgresql" else sa.Enum(
        "TERM_CREATED", "ACTIVATED", "COMPLETED", "WITHDRAWN", "LEGACY_TERM_RECONCILED",
        name="academylifecycleeventtype")
    enrollment_status = postgresql.ENUM("PENDING", "ACTIVE", "COMPLETED", "WITHDRAWN", name="enrollmentstatus", create_type=False) if bind.dialect.name == "postgresql" else sa.Enum(
        "PENDING", "ACTIVE", "COMPLETED", "WITHDRAWN", name="enrollmentstatus")

    op.create_table(
        "academyenrollmentterm",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("source_cohort_id", sa.Uuid(), nullable=True),
        sa.Column("source", source_type, nullable=False),
        sa.Column("scheduled_start", sa.DateTime(), nullable=False),
        sa.Column("scheduled_end", sa.DateTime(), nullable=False),
        sa.Column("activated_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(), nullable=True),
        sa.Column("completion_reason", sa.String(length=500), nullable=True),
        sa.Column("withdrawal_reason", sa.String(length=500), nullable=True),
        sa.Column("withdrawal_admin_id", sa.Uuid(), nullable=True),
        sa.Column("reconciled_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("reconciliation_notes", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("scheduled_end > scheduled_start", name="ck_academyenrollmentterm_positive_range"),
        sa.CheckConstraint("length(coalesce(completion_reason, '')) <= 500", name="ck_academyenrollmentterm_completion_reason_length"),
        sa.CheckConstraint("length(coalesce(withdrawal_reason, '')) <= 500", name="ck_academyenrollmentterm_withdrawal_reason_length"),
        sa.CheckConstraint("length(coalesce(reconciliation_notes, '')) <= 1000", name="ck_academyenrollmentterm_notes_length"),
        sa.ForeignKeyConstraint(["enrollment_id"], ["enrollment.id"], name="fk_academyenrollmentterm_enrollment"),
        sa.ForeignKeyConstraint(["source_cohort_id"], ["cohort.id"], name="fk_academyenrollmentterm_cohort"),
        sa.ForeignKeyConstraint(["withdrawal_admin_id"], ["adminuser.id"], name="fk_academyenrollmentterm_withdrawal_admin"),
        sa.ForeignKeyConstraint(["reconciled_by_admin_id"], ["adminuser.id"], name="fk_academyenrollmentterm_reconciled_admin"),
        sa.PrimaryKeyConstraint("id", name="pk_academyenrollmentterm"),
        sa.UniqueConstraint("enrollment_id", name="uq_academyenrollmentterm_enrollment"),
    )
    op.create_index("ix_academyenrollmentterm_enrollment_id", "academyenrollmentterm", ["enrollment_id"])
    op.create_index("ix_academyenrollmentterm_source_cohort_id", "academyenrollmentterm", ["source_cohort_id"])
    op.create_index("ix_academyenrollmentterm_end", "academyenrollmentterm", ["scheduled_end"])

    op.create_table(
        "academylifecycleevent",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("term_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", lifecycle_event_type, nullable=False),
        sa.Column("actor_admin_id", sa.Uuid(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("previous_status", enrollment_status, nullable=True),
        sa.Column("new_status", enrollment_status, nullable=True),
        sa.Column("metadata_json", sa.String(length=4000), nullable=True),
        sa.Column("system_generated", sa.Boolean(), nullable=False),
        sa.CheckConstraint("length(coalesce(metadata_json, '')) <= 4000", name="ck_academylifecycleevent_metadata_length"),
        sa.ForeignKeyConstraint(["enrollment_id"], ["enrollment.id"], name="fk_academylifecycleevent_enrollment"),
        sa.ForeignKeyConstraint(["term_id"], ["academyenrollmentterm.id"], name="fk_academylifecycleevent_term"),
        sa.ForeignKeyConstraint(["actor_admin_id"], ["adminuser.id"], name="fk_academylifecycleevent_actor"),
        sa.PrimaryKeyConstraint("id", name="pk_academylifecycleevent"),
    )
    op.create_index("ix_academylifecycleevent_enrollment_id", "academylifecycleevent", ["enrollment_id"])
    op.create_index("ix_academylifecycleevent_term_id", "academylifecycleevent", ["term_id"])
    op.create_index("ix_academylifecycleevent_enrollment_time", "academylifecycleevent", ["enrollment_id", "occurred_at"])

    if bind.dialect.name == "postgresql":
        op.execute("""
        CREATE FUNCTION academy_term_validate_enrollment() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF NOT EXISTS (
            SELECT 1 FROM enrollment e JOIN product p ON p.id = e.product_id
            WHERE e.id = NEW.enrollment_id AND p.type = 'ACADEMY'
          ) THEN
            RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'Academy term requires an Academy enrollment';
          END IF;
          RETURN NEW;
        END; $$
        """)
        op.execute("CREATE TRIGGER trg_academyenrollmentterm_validate BEFORE INSERT OR UPDATE OF enrollment_id ON academyenrollmentterm FOR EACH ROW EXECUTE FUNCTION academy_term_validate_enrollment()")
        op.execute("""
        CREATE FUNCTION academy_lifecycle_history_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          RAISE EXCEPTION USING ERRCODE = '55000', MESSAGE = 'Academy lifecycle history is append-only';
        END; $$
        """)
        op.execute("CREATE TRIGGER trg_academylifecycleevent_append_only BEFORE UPDATE OR DELETE ON academylifecycleevent FOR EACH ROW EXECUTE FUNCTION academy_lifecycle_history_guard()")
        op.execute("CREATE TRIGGER trg_academyenrollmentterm_no_delete BEFORE DELETE ON academyenrollmentterm FOR EACH ROW EXECUTE FUNCTION academy_lifecycle_history_guard()")


def downgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT (SELECT count(*) FROM academyenrollmentterm) + (SELECT count(*) FROM academylifecycleevent)")).scalar_one()
    if rows:
        raise RuntimeError("Refusing downgrade: Academy lifecycle history exists and cannot be discarded safely.")
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_academyenrollmentterm_no_delete ON academyenrollmentterm")
        op.execute("DROP TRIGGER IF EXISTS trg_academylifecycleevent_append_only ON academylifecycleevent")
        op.execute("DROP TRIGGER IF EXISTS trg_academyenrollmentterm_validate ON academyenrollmentterm")
        op.execute("DROP FUNCTION IF EXISTS academy_lifecycle_history_guard()")
        op.execute("DROP FUNCTION IF EXISTS academy_term_validate_enrollment()")
    op.drop_table("academylifecycleevent")
    op.drop_table("academyenrollmentterm")
    if bind.dialect.name == "postgresql":
        event_type.drop(bind, checkfirst=True)
        term_source.drop(bind, checkfirst=True)
