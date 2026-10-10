"""WOLVS Academy V2 persistence foundation.

Participants -> Events -> Sessions -> Registrations -> Attendance -> Resources,
as defined in docs/WOLVS_Academy_Product_Specification.md (§7–§12), plus the
append-only audit of attendance corrections (BR-30).

Academy owns participation, never identity: an ``AcademyParticipant`` points at
the canonical ``UserAccount`` and stores no name, email, password or role.
Nothing here references Lab, Floor or any other product.

The database enforces the structural invariants (ownership, one registration
per participant per event, one attendance record per session per registration,
attendance and resources staying inside their event, lifecycle timestamps).
Rules that depend on other rows or on the clock — capacity, registration
windows, "attendance only for CONFIRMED registrations" and the lifecycle
transitions themselves — belong to the Academy services.
"""
import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, Text, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

from app.core.time import utc_now_naive


class AcademyParticipantStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"      # Academy-level restriction; UserAccount.status is untouched


class AcademyEventType(str, Enum):
    """Classification for discovery and reporting; drives no behaviour in V1."""

    OPEN_SESSION = "open_session"
    WORKSHOP = "workshop"
    WEEKEND_BOOTCAMP = "weekend_bootcamp"
    INTENSIVE_BOOTCAMP = "intensive_bootcamp"
    OTHER_PROGRAMME = "other_programme"


class AcademyEventStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    CANCELLED = "cancelled"      # terminal
    COMPLETED = "completed"      # terminal


class AcademyDeliveryMode(str, Enum):
    ONLINE = "online"
    PHYSICAL = "physical"
    HYBRID = "hybrid"


class AcademyParticipationPolicy(str, Enum):
    """The participation policy an event is covered by (OQ-4, Academy spec
    §9.9.2). V1 has one shared policy, for eligible free, online-only
    educational events; an uncovered event stores NULL."""

    ACADEMY_PARTICIPATION = "academy_participation"


class AcademySessionStatus(str, Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"      # terminal
    CANCELLED = "cancelled"      # terminal


class AcademyRegistrationStatus(str, Enum):
    CONFIRMED = "confirmed"      # counts against capacity
    WAITLISTED = "waitlisted"
    CANCELLED = "cancelled"      # re-registration re-activates the same row


class AcademyRegistrationSource(str, Enum):
    SELF_SERVICE = "self_service"
    ADMIN = "admin"


class AcademyRegistrationActor(str, Enum):
    PARTICIPANT = "participant"
    ADMIN = "admin"


class AcademyAttendanceStatus(str, Enum):
    ATTENDED = "attended"
    PARTIAL = "partial"
    ABSENT = "absent"


class AcademyAttendanceMethod(str, Enum):
    """How attendance was captured. V1 records it manually; imported (video
    platform) and check-in capture are reserved future values (spec §10.2)."""

    MANUAL = "manual"


class AcademyAttendanceAuditAction(str, Enum):
    """What changed an attendance record. V1 audits corrections only; the first
    recording is the record's own ``recorded_by_id``/``recorded_at`` (BR-30)."""

    CORRECTED = "corrected"


class AcademyResourceType(str, Enum):
    DOCUMENT = "document"
    PRESENTATION = "presentation"
    RECORDING = "recording"
    WORKSHEET = "worksheet"
    EXERCISE = "exercise"
    REFERENCE = "reference"
    LINK = "link"


class AcademyResourceVisibility(str, Enum):
    PUBLIC = "public"
    REGISTRANTS = "registrants"  # CONFIRMED registrants and admins only


class AcademyResourceStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"        # hidden but retained


class AcademyParticipant(SQLModel, table=True):
    """"This identity participates in WOLVS Academy". Created by a first
    registration, never by account creation, role grants or other products."""

    __tablename__ = "academy_participant"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_academy_participant_user_id"),
        ForeignKeyConstraint(["user_id"], ["useraccount.id"], name="fk_academy_participant_user_id_useraccount"),
        ForeignKeyConstraint(["suspended_by_id"], ["useraccount.id"],
                             name="fk_academy_participant_suspended_by_id_useraccount"),
        CheckConstraint(
            "status <> 'SUSPENDED' OR (suspended_at IS NOT NULL AND suspended_reason IS NOT NULL "
            "AND suspended_by_id IS NOT NULL)",
            name="ck_academy_participant_suspension",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID
    status: AcademyParticipantStatus = Field(default=AcademyParticipantStatus.ACTIVE)
    suspended_at: datetime | None = None
    suspended_reason: str | None = Field(default=None, max_length=500)
    suspended_by_id: uuid.UUID | None = None
    created_at: datetime = Field(default_factory=utc_now_naive)   # the participant's join instant
    updated_at: datetime = Field(default_factory=utc_now_naive, sa_column_kwargs={"onupdate": utc_now_naive})


class AcademyEvent(SQLModel, table=True):
    """A published educational offering, made of one or more sessions."""

    __tablename__ = "academy_event"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_academy_event_slug"),
        ForeignKeyConstraint(["created_by_id"], ["useraccount.id"], name="fk_academy_event_created_by_id_useraccount"),
        ForeignKeyConstraint(["updated_by_id"], ["useraccount.id"], name="fk_academy_event_updated_by_id_useraccount"),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_academy_event_capacity_positive"),
        CheckConstraint(
            "registration_opens_at IS NULL OR registration_closes_at IS NULL "
            "OR registration_closes_at > registration_opens_at",
            name="ck_academy_event_registration_window",
        ),
        CheckConstraint("status = 'DRAFT' OR published_at IS NOT NULL", name="ck_academy_event_published_at"),
        CheckConstraint(
            "status <> 'CANCELLED' OR (cancelled_at IS NOT NULL AND cancellation_reason IS NOT NULL)",
            name="ck_academy_event_cancellation",
        ),
        CheckConstraint("status <> 'COMPLETED' OR completed_at IS NOT NULL", name="ck_academy_event_completed_at"),
        # V1 coverage is online-only (§9.9.2): defence in depth behind the service rule.
        CheckConstraint("participation_policy IS NULL OR delivery_mode = 'ONLINE'",
                        name="ck_academy_event_participation_policy_online"),
        Index("ix_academy_event_status", "status"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    slug: str = Field(max_length=200)
    title: str = Field(max_length=200)
    summary: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, sa_type=Text)
    event_type: AcademyEventType
    status: AcademyEventStatus = Field(default=AcademyEventStatus.DRAFT)
    delivery_mode: AcademyDeliveryMode
    capacity: int | None = None                  # NULL = unlimited; counts CONFIRMED registrations only
    waitlist_enabled: bool = False
    registration_opens_at: datetime | None = None
    registration_closes_at: datetime | None = None
    timezone: str = Field(max_length=64)         # IANA display timezone; instants are stored as naive UTC
    # NULL = not cleared for registration under any participation policy (§9.9.2).
    participation_policy: AcademyParticipationPolicy | None = None
    published_at: datetime | None = None
    cancelled_at: datetime | None = None
    completed_at: datetime | None = None
    cancellation_reason: str | None = Field(default=None, max_length=500)
    created_by_id: uuid.UUID
    updated_by_id: uuid.UUID
    created_at: datetime = Field(default_factory=utc_now_naive)
    updated_at: datetime = Field(default_factory=utc_now_naive, sa_column_kwargs={"onupdate": utc_now_naive})

    sessions: list["AcademyEventSession"] = Relationship(
        back_populates="event",
        # The database owns the delete cascade (and refuses it once registrations or attendance exist).
        sa_relationship_kwargs={"order_by": "AcademyEventSession.starts_at", "passive_deletes": True},
    )


class AcademyEventSession(SQLModel, table=True):
    """One scheduled occurrence of an event. It belongs to exactly one event
    for its whole life; deleting a (never-registered) event removes them."""

    __tablename__ = "academy_event_session"
    __table_args__ = (
        # Target of the composite keys that keep attendance and resources inside the session's event.
        UniqueConstraint("id", "event_id", name="uq_academy_event_session_id_event_id"),
        ForeignKeyConstraint(["event_id"], ["academy_event.id"], ondelete="CASCADE",
                             name="fk_academy_event_session_event_id_academy_event"),
        ForeignKeyConstraint(["created_by_id"], ["useraccount.id"],
                             name="fk_academy_event_session_created_by_id_useraccount"),
        ForeignKeyConstraint(["updated_by_id"], ["useraccount.id"],
                             name="fk_academy_event_session_updated_by_id_useraccount"),
        CheckConstraint("ends_at > starts_at", name="ck_academy_event_session_time_order"),
        CheckConstraint(
            "status <> 'CANCELLED' OR cancellation_reason IS NOT NULL",
            name="ck_academy_event_session_cancellation",
        ),
        Index("ix_academy_event_session_event_id_starts_at", "event_id", "starts_at"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    event_id: uuid.UUID
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, sa_type=Text)
    sequence: int | None = None                  # explicit ordering for ties; otherwise ordered by starts_at
    starts_at: datetime
    ends_at: datetime
    timezone: str | None = Field(default=None, max_length=64)   # NULL = the event's timezone
    delivery_mode: AcademyDeliveryMode
    venue_name: str | None = Field(default=None, max_length=200)
    venue_address: str | None = Field(default=None, max_length=500)
    join_url: str | None = None                  # CONFIRMED registrants and admins only
    join_instructions: str | None = Field(default=None, sa_type=Text)
    status: AcademySessionStatus = Field(default=AcademySessionStatus.SCHEDULED)
    cancellation_reason: str | None = Field(default=None, max_length=500)
    created_by_id: uuid.UUID
    updated_by_id: uuid.UUID
    created_at: datetime = Field(default_factory=utc_now_naive)
    updated_at: datetime = Field(default_factory=utc_now_naive, sa_column_kwargs={"onupdate": utc_now_naive})

    event: AcademyEvent = Relationship(back_populates="sessions")


class AcademyRegistration(SQLModel, table=True):
    """A participant's event-level registration. Exactly one row per
    (event, participant); re-registering re-activates it. Never hard-deleted."""

    __tablename__ = "academy_registration"
    __table_args__ = (
        UniqueConstraint("event_id", "participant_id", name="uq_academy_registration_event_id_participant_id"),
        UniqueConstraint("id", "event_id", name="uq_academy_registration_id_event_id"),
        ForeignKeyConstraint(["event_id"], ["academy_event.id"], name="fk_academy_registration_event_id_academy_event"),
        ForeignKeyConstraint(["participant_id"], ["academy_participant.id"],
                             name="fk_academy_registration_participant_id_academy_participant"),
        ForeignKeyConstraint(["cancelled_by_id"], ["useraccount.id"],
                             name="fk_academy_registration_cancelled_by_id_useraccount"),
        CheckConstraint("status <> 'CONFIRMED' OR confirmed_at IS NOT NULL",
                        name="ck_academy_registration_confirmed_at"),
        CheckConstraint("status <> 'WAITLISTED' OR waitlisted_at IS NOT NULL",
                        name="ck_academy_registration_waitlisted_at"),
        CheckConstraint(
            "status <> 'CANCELLED' OR (cancelled_at IS NOT NULL AND cancelled_by IS NOT NULL)",
            name="ck_academy_registration_cancellation",
        ),
        CheckConstraint(
            "cancelled_by <> 'ADMIN' OR (cancelled_by_id IS NOT NULL AND cancellation_reason IS NOT NULL)",
            name="ck_academy_registration_admin_cancellation",
        ),
        Index("ix_academy_registration_participant_id", "participant_id"),
        Index("ix_academy_registration_event_id_status", "event_id", "status"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    event_id: uuid.UUID
    participant_id: uuid.UUID
    status: AcademyRegistrationStatus
    source: AcademyRegistrationSource
    registered_at: datetime = Field(default_factory=utc_now_naive)
    confirmed_at: datetime | None = None         # when it last became CONFIRMED
    waitlisted_at: datetime | None = None        # when it last became WAITLISTED (FIFO promotion order)
    cancelled_at: datetime | None = None         # when it last became CANCELLED
    cancelled_by: AcademyRegistrationActor | None = None
    cancelled_by_id: uuid.UUID | None = None     # the administrator, when cancelled_by is ADMIN
    cancellation_reason: str | None = Field(default=None, max_length=500)
    created_at: datetime = Field(default_factory=utc_now_naive)
    updated_at: datetime = Field(default_factory=utc_now_naive, sa_column_kwargs={"onupdate": utc_now_naive})


class AcademyRegistrationAcknowledgement(SQLModel, table=True):
    """One participant's own acknowledgement of one published participation-
    policy version, recorded against a registration when that registration
    was created or re-activated (OQ-4, Academy spec §9.9.1, §9.9.7).

    Append-only by application convention: the services add rows and never
    update or delete them. That is not database-level tamper-proofing. A
    registration's current acknowledgement is its latest row. No IP address
    or user agent is recorded; the actor is the registration's participant."""

    __tablename__ = "academy_registration_acknowledgement"
    __table_args__ = (
        # No ON DELETE: registrations are never hard-deleted (BR-26), and evidence never goes with one.
        ForeignKeyConstraint(["registration_id"], ["academy_registration.id"],
                             name="fk_academy_registration_acknowledgement_registration_id"),
        # At least one non-whitespace character: rejects empty and whitespace-only
        # values, tabs and newlines included. PostgreSQL regex; the SQLite test
        # schema omits it (request validation rejects blank versions first).
        CheckConstraint("policy_version ~ '[^[:space:]]'",
                        name="ck_academy_registration_ack_policy_version_not_blank").ddl_if(dialect="postgresql"),
        Index("ix_academy_registration_ack_registration_id_acknowledged_at",
              "registration_id", "acknowledged_at"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    registration_id: uuid.UUID
    policy: AcademyParticipationPolicy
    policy_version: str = Field(max_length=64)
    acknowledged_at: datetime = Field(default_factory=utc_now_naive)

    # Orders the insert after a registration staged in the same flush.
    registration: AcademyRegistration = Relationship()


class AcademySessionAttendance(SQLModel, table=True):
    """Whether a registrant attended one session. No row means "not recorded",
    not "absent". ``event_id`` exists so the composite keys guarantee that the
    session and the registration belong to the same event."""

    __tablename__ = "academy_session_attendance"
    __table_args__ = (
        UniqueConstraint("session_id", "registration_id",
                         name="uq_academy_session_attendance_session_id_registration_id"),
        ForeignKeyConstraint(["session_id", "event_id"], ["academy_event_session.id", "academy_event_session.event_id"],
                             name="fk_academy_session_attendance_session_academy_event_session"),
        ForeignKeyConstraint(["registration_id", "event_id"],
                             ["academy_registration.id", "academy_registration.event_id"],
                             name="fk_academy_session_attendance_registration_academy_registration"),
        ForeignKeyConstraint(["recorded_by_id"], ["useraccount.id"],
                             name="fk_academy_session_attendance_recorded_by_id_useraccount"),
        Index("ix_academy_session_attendance_registration_id", "registration_id"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    event_id: uuid.UUID
    session_id: uuid.UUID
    registration_id: uuid.UUID
    status: AcademyAttendanceStatus
    method: AcademyAttendanceMethod = Field(default=AcademyAttendanceMethod.MANUAL)
    notes:str | None = Field(default=None, max_length=500)   # internal, admin-only
    recorded_by_id: uuid.UUID
    recorded_at: datetime = Field(default_factory=utc_now_naive)
    updated_at: datetime = Field(default_factory=utc_now_naive, sa_column_kwargs={"onupdate": utc_now_naive})


class AcademySessionAttendanceAudit(SQLModel, table=True):
    """One correction of an attendance record: who changed it, when, and its
    status, method and notes before and after. Append-only: the services add
    rows and never update or delete them."""

    __tablename__ = "academy_session_attendance_audit"
    __table_args__ = (
        ForeignKeyConstraint(["attendance_id"], ["academy_session_attendance.id"],
                             name="fk_academy_session_attendance_audit_attendance_id"),
        ForeignKeyConstraint(["changed_by_id"], ["useraccount.id"],
                             name="fk_academy_session_attendance_audit_changed_by_id_useraccount"),
        Index("ix_academy_session_attendance_audit_attendance_id_changed_at", "attendance_id", "changed_at"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    attendance_id: uuid.UUID
    action: AcademyAttendanceAuditAction
    changed_by_id: uuid.UUID
    changed_at: datetime = Field(default_factory=utc_now_naive)
    previous_status: AcademyAttendanceStatus
    new_status: AcademyAttendanceStatus
    previous_method: AcademyAttendanceMethod
    new_method: AcademyAttendanceMethod
    previous_notes: str | None = Field(default=None, max_length=500)
    new_notes: str | None = Field(default=None, max_length=500)


class AcademyResource(SQLModel, table=True):
    """Educational material attached to an event, optionally to one of its
    sessions. V1 resources are external links; Academy stores no files."""

    __tablename__ = "academy_resource"
    __table_args__ = (
        ForeignKeyConstraint(["event_id"], ["academy_event.id"], ondelete="CASCADE",
                             name="fk_academy_resource_event_id_academy_event"),
        # A session-scoped resource must belong to that session's event (no check when session_id is NULL).
        ForeignKeyConstraint(["session_id", "event_id"], ["academy_event_session.id", "academy_event_session.event_id"],
                             ondelete="CASCADE", name="fk_academy_resource_session_academy_event_session"),
        ForeignKeyConstraint(["created_by_id"], ["useraccount.id"], name="fk_academy_resource_created_by_id_useraccount"),
        CheckConstraint("url LIKE 'https://%' OR url LIKE 'http://%'", name="ck_academy_resource_url_scheme"),
        Index("ix_academy_resource_event_id", "event_id"),
        Index("ix_academy_resource_session_id", "session_id"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    event_id: uuid.UUID
    session_id: uuid.UUID | None = None
    title: str = Field(max_length=200)
    description: str | None = Field(default=None, sa_type=Text)
    resource_type: AcademyResourceType
    visibility: AcademyResourceVisibility
    url: str
    sort_order: int = 0
    status: AcademyResourceStatus = Field(default=AcademyResourceStatus.DRAFT)
    created_by_id: uuid.UUID
    created_at: datetime = Field(default_factory=utc_now_naive)
    updated_at: datetime = Field(default_factory=utc_now_naive, sa_column_kwargs={"onupdate": utc_now_naive})
