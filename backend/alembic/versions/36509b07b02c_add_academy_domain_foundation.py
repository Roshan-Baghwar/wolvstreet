"""Add the WOLVS Academy V2 domain foundation

Revision ID: 36509b07b02c
Revises: 67d220efa493
Create Date: 2026-09-28

Additive revision on the V2 foundation baseline (Phase 3 Task 01). It creates
the Academy persistence foundation from docs/WOLVS_Academy_Product_Specification.md:

* ``academy_participant`` — Academy participation, one per ``useraccount``;
* ``academy_event`` and ``academy_event_session`` — events and their sessions;
* ``academy_registration`` — event-level, one per (event, participant);
* ``academy_session_attendance`` — one per (session, registration), with
  composite keys keeping session and registration inside the same event;
* ``academy_resource`` — external-link resources on an event or one of its
  sessions;
* their thirteen ``academy*`` enum types.

No triggers or functions: cross-row rules (capacity, registration windows,
attendance only for confirmed registrations) are enforced by the services.
Nothing from the retired legacy Academy model is recreated.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "36509b07b02c"
down_revision: Union[str, None] = "67d220efa493"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


PARTICIPANT_STATUS = sa.Enum("ACTIVE", "SUSPENDED", name="academyparticipantstatus")
EVENT_TYPE = sa.Enum("OPEN_SESSION", "WORKSHOP", "WEEKEND_BOOTCAMP", "INTENSIVE_BOOTCAMP", "OTHER_PROGRAMME",
                     name="academyeventtype")
EVENT_STATUS = sa.Enum("DRAFT", "PUBLISHED", "CANCELLED", "COMPLETED", name="academyeventstatus")
DELIVERY_MODE = sa.Enum("ONLINE", "PHYSICAL", "HYBRID", name="academydeliverymode")
SESSION_STATUS = sa.Enum("SCHEDULED", "COMPLETED", "CANCELLED", name="academysessionstatus")
REGISTRATION_STATUS = sa.Enum("CONFIRMED", "WAITLISTED", "CANCELLED", name="academyregistrationstatus")
REGISTRATION_SOURCE = sa.Enum("SELF_SERVICE", "ADMIN", name="academyregistrationsource")
REGISTRATION_ACTOR = sa.Enum("PARTICIPANT", "ADMIN", name="academyregistrationactor")
ATTENDANCE_STATUS = sa.Enum("ATTENDED", "PARTIAL", "ABSENT", name="academyattendancestatus")
ATTENDANCE_METHOD = sa.Enum("MANUAL", name="academyattendancemethod")
RESOURCE_TYPE = sa.Enum("DOCUMENT", "PRESENTATION", "RECORDING", "WORKSHEET", "EXERCISE", "REFERENCE", "LINK",
                        name="academyresourcetype")
RESOURCE_VISIBILITY = sa.Enum("PUBLIC", "REGISTRANTS", name="academyresourcevisibility")
RESOURCE_STATUS = sa.Enum("DRAFT", "PUBLISHED", "ARCHIVED", name="academyresourcestatus")

ENUMS = (
    PARTICIPANT_STATUS, EVENT_TYPE, EVENT_STATUS, DELIVERY_MODE, SESSION_STATUS, REGISTRATION_STATUS,
    REGISTRATION_SOURCE, REGISTRATION_ACTOR, ATTENDANCE_STATUS, ATTENDANCE_METHOD, RESOURCE_TYPE,
    RESOURCE_VISIBILITY, RESOURCE_STATUS,
)


def upgrade() -> None:
    op.create_table(
        "academy_participant",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("status", PARTICIPANT_STATUS, nullable=False),
        sa.Column("suspended_at", sa.DateTime(), nullable=True),
        sa.Column("suspended_reason", sa.String(length=500), nullable=True),
        sa.Column("suspended_by_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_academy_participant_user_id"),
        sa.ForeignKeyConstraint(["user_id"], ["useraccount.id"], name="fk_academy_participant_user_id_useraccount"),
        sa.ForeignKeyConstraint(["suspended_by_id"], ["useraccount.id"],
                                name="fk_academy_participant_suspended_by_id_useraccount"),
        sa.CheckConstraint(
            "status <> 'SUSPENDED' OR (suspended_at IS NOT NULL AND suspended_reason IS NOT NULL "
            "AND suspended_by_id IS NOT NULL)",
            name="ck_academy_participant_suspension",
        ),
    )

    op.create_table(
        "academy_event",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=200), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.String(length=500), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("event_type", EVENT_TYPE, nullable=False),
        sa.Column("status", EVENT_STATUS, nullable=False),
        sa.Column("delivery_mode", DELIVERY_MODE, nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=True),
        sa.Column("waitlist_enabled", sa.Boolean(), nullable=False),
        sa.Column("registration_opens_at", sa.DateTime(), nullable=True),
        sa.Column("registration_closes_at", sa.DateTime(), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("cancellation_reason", sa.String(length=500), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("updated_by_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_academy_event_slug"),
        sa.ForeignKeyConstraint(["created_by_id"], ["useraccount.id"], name="fk_academy_event_created_by_id_useraccount"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["useraccount.id"], name="fk_academy_event_updated_by_id_useraccount"),
        sa.CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_academy_event_capacity_positive"),
        sa.CheckConstraint(
            "registration_opens_at IS NULL OR registration_closes_at IS NULL "
            "OR registration_closes_at > registration_opens_at",
            name="ck_academy_event_registration_window",
        ),
        sa.CheckConstraint("status = 'DRAFT' OR published_at IS NOT NULL", name="ck_academy_event_published_at"),
        sa.CheckConstraint(
            "status <> 'CANCELLED' OR (cancelled_at IS NOT NULL AND cancellation_reason IS NOT NULL)",
            name="ck_academy_event_cancellation",
        ),
        sa.CheckConstraint("status <> 'COMPLETED' OR completed_at IS NOT NULL", name="ck_academy_event_completed_at"),
    )
    op.create_index("ix_academy_event_status", "academy_event", ["status"])

    op.create_table(
        "academy_event_session",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sequence", sa.Integer(), nullable=True),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("ends_at", sa.DateTime(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=True),
        sa.Column("delivery_mode", DELIVERY_MODE, nullable=False),
        sa.Column("venue_name", sa.String(length=200), nullable=True),
        sa.Column("venue_address", sa.String(length=500), nullable=True),
        sa.Column("join_url", sa.String(), nullable=True),
        sa.Column("join_instructions", sa.Text(), nullable=True),
        sa.Column("status", SESSION_STATUS, nullable=False),
        sa.Column("cancellation_reason", sa.String(length=500), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("updated_by_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "event_id", name="uq_academy_event_session_id_event_id"),
        sa.ForeignKeyConstraint(["event_id"], ["academy_event.id"], ondelete="CASCADE",
                                name="fk_academy_event_session_event_id_academy_event"),
        sa.ForeignKeyConstraint(["created_by_id"], ["useraccount.id"],
                                name="fk_academy_event_session_created_by_id_useraccount"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["useraccount.id"],
                                name="fk_academy_event_session_updated_by_id_useraccount"),
        sa.CheckConstraint("ends_at > starts_at", name="ck_academy_event_session_time_order"),
        sa.CheckConstraint(
            "status <> 'CANCELLED' OR cancellation_reason IS NOT NULL",
            name="ck_academy_event_session_cancellation",
        ),
    )
    op.create_index("ix_academy_event_session_event_id_starts_at", "academy_event_session", ["event_id", "starts_at"])

    op.create_table(
        "academy_registration",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("participant_id", sa.Uuid(), nullable=False),
        sa.Column("status", REGISTRATION_STATUS, nullable=False),
        sa.Column("source", REGISTRATION_SOURCE, nullable=False),
        sa.Column("registered_at", sa.DateTime(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("waitlisted_at", sa.DateTime(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(), nullable=True),
        sa.Column("cancelled_by", REGISTRATION_ACTOR, nullable=True),
        sa.Column("cancelled_by_id", sa.Uuid(), nullable=True),
        sa.Column("cancellation_reason", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", "participant_id", name="uq_academy_registration_event_id_participant_id"),
        sa.UniqueConstraint("id", "event_id", name="uq_academy_registration_id_event_id"),
        sa.ForeignKeyConstraint(["event_id"], ["academy_event.id"], name="fk_academy_registration_event_id_academy_event"),
        sa.ForeignKeyConstraint(["participant_id"], ["academy_participant.id"],
                                name="fk_academy_registration_participant_id_academy_participant"),
        sa.ForeignKeyConstraint(["cancelled_by_id"], ["useraccount.id"],
                                name="fk_academy_registration_cancelled_by_id_useraccount"),
        sa.CheckConstraint("status <> 'CONFIRMED' OR confirmed_at IS NOT NULL",
                           name="ck_academy_registration_confirmed_at"),
        sa.CheckConstraint("status <> 'WAITLISTED' OR waitlisted_at IS NOT NULL",
                           name="ck_academy_registration_waitlisted_at"),
        sa.CheckConstraint(
            "status <> 'CANCELLED' OR (cancelled_at IS NOT NULL AND cancelled_by IS NOT NULL)",
            name="ck_academy_registration_cancellation",
        ),
        sa.CheckConstraint(
            "cancelled_by <> 'ADMIN' OR (cancelled_by_id IS NOT NULL AND cancellation_reason IS NOT NULL)",
            name="ck_academy_registration_admin_cancellation",
        ),
    )
    op.create_index("ix_academy_registration_participant_id", "academy_registration", ["participant_id"])
    op.create_index("ix_academy_registration_event_id_status", "academy_registration", ["event_id", "status"])

    op.create_table(
        "academy_session_attendance",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("registration_id", sa.Uuid(), nullable=False),
        sa.Column("status", ATTENDANCE_STATUS, nullable=False),
        sa.Column("method", ATTENDANCE_METHOD, nullable=False),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("recorded_by_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "registration_id",
                            name="uq_academy_session_attendance_session_id_registration_id"),
        sa.ForeignKeyConstraint(["session_id", "event_id"],
                                ["academy_event_session.id", "academy_event_session.event_id"],
                                name="fk_academy_session_attendance_session_academy_event_session"),
        sa.ForeignKeyConstraint(["registration_id", "event_id"],
                                ["academy_registration.id", "academy_registration.event_id"],
                                name="fk_academy_session_attendance_registration_academy_registration"),
        sa.ForeignKeyConstraint(["recorded_by_id"], ["useraccount.id"],
                                name="fk_academy_session_attendance_recorded_by_id_useraccount"),
    )
    op.create_index("ix_academy_session_attendance_registration_id", "academy_session_attendance", ["registration_id"])

    op.create_table(
        "academy_resource",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("resource_type", RESOURCE_TYPE, nullable=False),
        sa.Column("visibility", RESOURCE_VISIBILITY, nullable=False),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("status", RESOURCE_STATUS, nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["event_id"], ["academy_event.id"], ondelete="CASCADE",
                                name="fk_academy_resource_event_id_academy_event"),
        sa.ForeignKeyConstraint(["session_id", "event_id"],
                                ["academy_event_session.id", "academy_event_session.event_id"],
                                ondelete="CASCADE", name="fk_academy_resource_session_academy_event_session"),
        sa.ForeignKeyConstraint(["created_by_id"], ["useraccount.id"], name="fk_academy_resource_created_by_id_useraccount"),
        sa.CheckConstraint("url LIKE 'https://%' OR url LIKE 'http://%'", name="ck_academy_resource_url_scheme"),
    )
    op.create_index("ix_academy_resource_event_id", "academy_resource", ["event_id"])
    op.create_index("ix_academy_resource_session_id", "academy_resource", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_academy_resource_session_id", table_name="academy_resource")
    op.drop_index("ix_academy_resource_event_id", table_name="academy_resource")
    op.drop_table("academy_resource")
    op.drop_index("ix_academy_session_attendance_registration_id", table_name="academy_session_attendance")
    op.drop_table("academy_session_attendance")
    op.drop_index("ix_academy_registration_event_id_status", table_name="academy_registration")
    op.drop_index("ix_academy_registration_participant_id", table_name="academy_registration")
    op.drop_table("academy_registration")
    op.drop_index("ix_academy_event_session_event_id_starts_at", table_name="academy_event_session")
    op.drop_table("academy_event_session")
    op.drop_index("ix_academy_event_status", table_name="academy_event")
    op.drop_table("academy_event")
    op.drop_table("academy_participant")
    if op.get_bind().dialect.name == "postgresql":
        for enum in ENUMS:
            enum.drop(op.get_bind(), checkfirst=True)
