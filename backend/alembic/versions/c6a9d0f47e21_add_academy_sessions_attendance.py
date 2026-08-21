"""add academy sessions and attendance

Revision ID: c6a9d0f47e21
Revises: d4e8a2c71b90
Create Date: 2026-08-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c6a9d0f47e21"
down_revision: Union[str, None] = "d4e8a2c71b90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    session_status = postgresql.ENUM(
        "SCHEDULED", "COMPLETED", "CANCELLED", name="academysessionstatus"
    )
    attendance_status = postgresql.ENUM(
        "PRESENT", "ABSENT", "LATE", "EXCUSED", name="attendancestatus"
    )
    session_status.create(bind, checkfirst=True)
    attendance_status.create(bind, checkfirst=True)

    op.create_table(
        "academysession",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("cohort_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("status", postgresql.ENUM(
            "SCHEDULED", "COMPLETED", "CANCELLED",
            name="academysessionstatus", create_type=False,
        ), nullable=False),
        sa.Column("notes", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["cohort_id"], ["cohort.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_academysession_cohort_id", "academysession", ["cohort_id"])
    op.create_index("ix_academysession_session_date", "academysession", ["session_date"])

    op.create_table(
        "attendance",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("academy_session_id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("status", postgresql.ENUM(
            "PRESENT", "ABSENT", "LATE", "EXCUSED",
            name="attendancestatus", create_type=False,
        ), nullable=False),
        sa.Column("checked_in_at", sa.DateTime(), nullable=True),
        sa.Column("notes", sa.String(), nullable=True),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["academy_session_id"], ["academysession.id"]),
        sa.ForeignKeyConstraint(["enrollment_id"], ["enrollment.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "academy_session_id", "enrollment_id",
            name="uq_attendance_session_enrollment",
        ),
    )
    op.create_index("ix_attendance_academy_session_id", "attendance", ["academy_session_id"])
    op.create_index("ix_attendance_enrollment_id", "attendance", ["enrollment_id"])


def downgrade() -> None:
    op.drop_index("ix_attendance_enrollment_id", table_name="attendance")
    op.drop_index("ix_attendance_academy_session_id", table_name="attendance")
    op.drop_table("attendance")
    op.drop_index("ix_academysession_session_date", table_name="academysession")
    op.drop_index("ix_academysession_cohort_id", table_name="academysession")
    op.drop_table("academysession")
    postgresql.ENUM(name="attendancestatus").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="academysessionstatus").drop(op.get_bind(), checkfirst=True)
