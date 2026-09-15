"""add admission appointments

Revision ID: f2a7c9d4e681
Revises: e12a4b6c8d90
Create Date: 2026-09-09
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "f2a7c9d4e681"
down_revision: Union[str, None] = "e12a4b6c8d90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


MODE_VALUES = ("OFFLINE", "PHONE", "VIDEO")
STATUS_VALUES = ("SCHEDULED", "COMPLETED", "CANCELLED", "NO_SHOW", "RESCHEDULED")


def upgrade() -> None:
    bind = op.get_bind()
    is_postgresql = bind.dialect.name == "postgresql"
    if is_postgresql:
        postgresql.ENUM(*MODE_VALUES, name="appointmentmode").create(bind, checkfirst=True)
        postgresql.ENUM(*STATUS_VALUES, name="appointmentstatus").create(bind, checkfirst=True)
        mode_type = postgresql.ENUM(
            *MODE_VALUES, name="appointmentmode", create_type=False
        )
        status_type = postgresql.ENUM(
            *STATUS_VALUES, name="appointmentstatus", create_type=False
        )
    else:
        mode_type = sa.Enum(*MODE_VALUES, name="appointmentmode", native_enum=False)
        status_type = sa.Enum(*STATUS_VALUES, name="appointmentstatus", native_enum=False)

    op.create_table(
        "admissionappointment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Uuid(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("mode", mode_type, nullable=False),
        sa.Column("location", sa.String(length=1000), nullable=True),
        sa.Column("status", status_type, nullable=False),
        sa.Column("internal_notes", sa.String(length=4000), nullable=True),
        sa.Column("rescheduled_from_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_admin_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "duration_minutes >= 15 AND duration_minutes <= 240",
            name="ck_admissionappointment_duration_minutes",
        ),
        sa.CheckConstraint(
            "rescheduled_from_id IS NULL OR rescheduled_from_id <> id",
            name="ck_admissionappointment_not_self_rescheduled",
        ),
        sa.ForeignKeyConstraint(
            ["lead_id"], ["lead.id"], name="fk_admissionappointment_lead_id_lead"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_admin_id"],
            ["adminuser.id"],
            name="fk_admissionappointment_created_by_admin_id_adminuser",
        ),
        sa.ForeignKeyConstraint(
            ["rescheduled_from_id"],
            ["admissionappointment.id"],
            name="fk_admissionappointment_rescheduled_from_id_self",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_admissionappointment"),
    )
    op.create_index(
        "ix_admissionappointment_lead_id", "admissionappointment", ["lead_id"]
    )
    op.create_index(
        "ix_admissionappointment_scheduled_at",
        "admissionappointment",
        ["scheduled_at"],
    )
    op.create_index(
        "ix_admissionappointment_status", "admissionappointment", ["status"]
    )
    op.create_index(
        "uq_admissionappointment_active_lead",
        "admissionappointment",
        ["lead_id"],
        unique=True,
        postgresql_where=sa.text("status = 'SCHEDULED'"),
        sqlite_where=sa.text("status = 'SCHEDULED'"),
    )
    op.create_index(
        "uq_admissionappointment_rescheduled_from",
        "admissionappointment",
        ["rescheduled_from_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_admissionappointment_rescheduled_from", table_name="admissionappointment"
    )
    op.drop_index(
        "uq_admissionappointment_active_lead", table_name="admissionappointment"
    )
    op.drop_index("ix_admissionappointment_status", table_name="admissionappointment")
    op.drop_index(
        "ix_admissionappointment_scheduled_at", table_name="admissionappointment"
    )
    op.drop_index("ix_admissionappointment_lead_id", table_name="admissionappointment")
    op.drop_table("admissionappointment")
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        postgresql.ENUM(name="appointmentstatus").drop(bind, checkfirst=True)
        postgresql.ENUM(name="appointmentmode").drop(bind, checkfirst=True)
