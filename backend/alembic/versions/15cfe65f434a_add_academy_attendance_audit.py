"""Add the WOLVS Academy attendance correction audit

Revision ID: 15cfe65f434a
Revises: 36509b07b02c
Create Date: 2026-09-28

Additive revision (Phase 3 Task 07). It creates the append-only audit of
attendance corrections required by docs/WOLVS_Academy_Product_Specification.md
BR-30:

* ``academy_session_attendance_audit`` — one row per correction of an
  ``academy_session_attendance`` record: actor (``useraccount``), time, action
  and the status, method and notes before and after;
* the ``academyattendanceauditaction`` enum type.

The status and method columns reuse the existing ``academyattendancestatus``
and ``academyattendancemethod`` types, which this revision neither creates nor
drops. No triggers or functions: the services write the audit rows.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "15cfe65f434a"
down_revision: Union[str, None] = "36509b07b02c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


AUDIT_ACTION = sa.Enum("CORRECTED", name="academyattendanceauditaction")


def _existing_enum(*values: str, name: str) -> sa.Enum:
    """An enum type created by the Academy foundation revision."""
    return sa.Enum(*values, name=name).with_variant(
        postgresql.ENUM(*values, name=name, create_type=False), "postgresql"
    )


ATTENDANCE_STATUS = _existing_enum("ATTENDED", "PARTIAL", "ABSENT", name="academyattendancestatus")
ATTENDANCE_METHOD = _existing_enum("MANUAL", name="academyattendancemethod")


def upgrade() -> None:
    op.create_table(
        "academy_session_attendance_audit",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("attendance_id", sa.Uuid(), nullable=False),
        sa.Column("action", AUDIT_ACTION, nullable=False),
        sa.Column("changed_by_id", sa.Uuid(), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.Column("previous_status", ATTENDANCE_STATUS, nullable=False),
        sa.Column("new_status", ATTENDANCE_STATUS, nullable=False),
        sa.Column("previous_method", ATTENDANCE_METHOD, nullable=False),
        sa.Column("new_method", ATTENDANCE_METHOD, nullable=False),
        sa.Column("previous_notes", sa.String(length=500), nullable=True),
        sa.Column("new_notes", sa.String(length=500), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["attendance_id"], ["academy_session_attendance.id"],
                                name="fk_academy_session_attendance_audit_attendance_id"),
        sa.ForeignKeyConstraint(["changed_by_id"], ["useraccount.id"],
                                name="fk_academy_session_attendance_audit_changed_by_id_useraccount"),
    )
    op.create_index("ix_academy_session_attendance_audit_attendance_id_changed_at",
                    "academy_session_attendance_audit", ["attendance_id", "changed_at"])


def downgrade() -> None:
    op.drop_index("ix_academy_session_attendance_audit_attendance_id_changed_at",
                  table_name="academy_session_attendance_audit")
    op.drop_table("academy_session_attendance_audit")
    if op.get_bind().dialect.name == "postgresql":
        AUDIT_ACTION.drop(op.get_bind(), checkfirst=True)
