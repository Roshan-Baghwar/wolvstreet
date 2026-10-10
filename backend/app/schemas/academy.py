"""Academy API contract (Academy spec §16–§19).

Request models check shape only — required fields, lengths, enum values,
datetimes, URL form — and forbid unknown fields, so status, actors and
timestamps can never be supplied. Business rules stay in app/services.

Response models are split by audience. Public and participant models never
declare ``join_url``, ``join_instructions``, attendee data, registration counts,
internal notes or actor ids, so those cannot be serialised to them (§17).
Datetimes are naive UTC, the persistence convention (app/core/time.py);
aware request datetimes are converted to it.
"""
from datetime import datetime, timezone
from typing import Annotated, ClassVar, Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import (
    AcademyAttendanceMethod,
    AcademyAttendanceStatus,
    AcademyDeliveryMode,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipantStatus,
    AcademyParticipationPolicy,
    AcademyRegistrationActor,
    AcademyRegistrationSource,
    AcademyRegistrationStatus,
    AcademyResourceStatus,
    AcademyResourceType,
    AcademyResourceVisibility,
    AcademySessionStatus,
)


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _http_url(value: str) -> str:
    try:
        parts = urlsplit(value)
    except ValueError:
        raise ValueError("must be a valid URL") from None
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc or any(c.isspace() for c in value):
        raise ValueError("must be an absolute http:// or https:// URL")
    return value


UtcDatetime = Annotated[datetime, AfterValidator(_naive_utc)]
Slug = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200,
                                        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Text500 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Text200 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=20000)]
Timezone = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
def _not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be blank")
    return value


# Compared exactly with the published version (§9.9.4), so never stripped.
PolicyVersion = Annotated[str, StringConstraints(min_length=1, max_length=64), AfterValidator(_not_blank)]
HttpUrl = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048),
                    AfterValidator(_http_url)]
CapacityState = Literal["unlimited", "available", "waitlist", "full"]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Patch(_Request):
    """Partial update: only the fields sent change. Fields in ``NOT_NULLABLE``
    may be omitted but not sent as null."""

    NOT_NULLABLE: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def _reject_null_required_fields(self):
        nulls = sorted(f for f in self.NOT_NULLABLE & self.model_fields_set if getattr(self, f) is None)
        if nulls:
            raise ValueError(f"{', '.join(nulls)} cannot be null")
        return self

    def changes(self) -> dict:
        return self.model_dump(exclude_unset=True)


class _Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Requests: events and sessions ----------------------------------------------------------------

class EventCreate(_Request):
    slug: Slug
    title: Title
    summary: Text500 | None = None
    description: LongText | None = None
    event_type: AcademyEventType
    delivery_mode: AcademyDeliveryMode
    timezone: Timezone = "Asia/Kolkata"
    capacity: int | None = Field(default=None, gt=0)
    waitlist_enabled: bool = False
    registration_opens_at: UtcDatetime | None = None
    registration_closes_at: UtcDatetime | None = None
    participation_policy: AcademyParticipationPolicy | None = None   # §9.9.2; omitted = uncovered


class EventUpdate(_Patch):
    NOT_NULLABLE = frozenset({"slug", "title", "event_type", "delivery_mode", "timezone", "waitlist_enabled"})

    slug: Slug | None = None
    title: Title | None = None
    summary: Text500 | None = None
    description: LongText | None = None
    event_type: AcademyEventType | None = None
    delivery_mode: AcademyDeliveryMode | None = None
    timezone: Timezone | None = None
    capacity: int | None = Field(default=None, gt=0)
    waitlist_enabled: bool | None = None
    registration_opens_at: UtcDatetime | None = None
    registration_closes_at: UtcDatetime | None = None
    participation_policy: AcademyParticipationPolicy | None = None   # explicit null clears coverage


class CancelWithReason(_Request):
    reason: Reason


class SessionCreate(_Request):
    title: Title | None = None
    description: LongText | None = None
    sequence: int | None = None
    starts_at: UtcDatetime
    ends_at: UtcDatetime
    timezone: Timezone | None = None
    delivery_mode: AcademyDeliveryMode
    venue_name: Text200 | None = None
    venue_address: Text500 | None = None
    join_url: HttpUrl | None = None
    join_instructions: LongText | None = None


class SessionUpdate(_Patch):
    NOT_NULLABLE = frozenset({"starts_at", "ends_at", "delivery_mode"})

    title: Title | None = None
    description: LongText | None = None
    sequence: int | None = None
    starts_at: UtcDatetime | None = None
    ends_at: UtcDatetime | None = None
    timezone: Timezone | None = None
    delivery_mode: AcademyDeliveryMode | None = None
    venue_name: Text200 | None = None
    venue_address: Text500 | None = None
    join_url: HttpUrl | None = None
    join_instructions: LongText | None = None


# --- Requests: registrations, attendance, resources -----------------------------------------------

class RegistrationCreate(_Request):
    event_id: UUID
    # The participation-policy version the participant acknowledged (§9.9.4).
    participation_policy_version: PolicyVersion


class AdminRegistrationCreate(_Request):
    user_id: UUID


class OwnRegistrationCancel(_Request):
    reason: Text500 | None = None


class AttendanceRecord(_Request):
    """``notes`` omitted keeps the current note; ``null`` clears it."""

    status: AcademyAttendanceStatus
    notes: Text500 | None = None


class ResourceCreate(_Request):
    session_id: UUID | None = None
    title: Title
    description: LongText | None = None
    resource_type: AcademyResourceType
    visibility: AcademyResourceVisibility
    url: HttpUrl
    sort_order: int = 0


class ResourceUpdate(_Patch):
    NOT_NULLABLE = frozenset({"title", "resource_type", "visibility", "url", "sort_order"})

    session_id: UUID | None = None
    title: Title | None = None
    description: LongText | None = None
    resource_type: AcademyResourceType | None = None
    visibility: AcademyResourceVisibility | None = None
    url: HttpUrl | None = None
    sort_order: int | None = None


# --- Responses: public ----------------------------------------------------------------------------

class PublicSession(_Response):
    id: UUID
    event_id: UUID
    title: str | None
    description: str | None
    sequence: int | None
    starts_at: datetime
    ends_at: datetime
    timezone: str | None
    delivery_mode: AcademyDeliveryMode
    venue_name: str | None
    venue_address: str | None
    status: AcademySessionStatus
    cancellation_reason: str | None


class PublicEventSummary(_Response):
    id: UUID
    slug: str
    title: str
    summary: str | None
    event_type: AcademyEventType
    status: AcademyEventStatus
    delivery_mode: AcademyDeliveryMode
    timezone: str
    starts_at: datetime | None          # derived from the non-cancelled sessions (§8.5)
    ends_at: datetime | None
    registration_opens_at: datetime | None
    registration_closes_at: datetime | None
    registration_open: bool
    capacity_state: CapacityState
    # §9.9.2. null means the event is not registrable. registration_open is
    # true only with a published policy version and a PUBLISHED, covered,
    # ONLINE event inside its registration window (OQ-4 Slice C).
    participation_policy: AcademyParticipationPolicy | None
    published_at: datetime | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    completed_at: datetime | None


class PublicEvent(PublicEventSummary):
    description: str | None
    sessions: list[PublicSession]


class ParticipationPolicy(BaseModel):
    """The currently published participation-policy version (OQ-4, §9.9.4):
    an opaque identifier, exactly as configured, that a future registration
    will send back unchanged. Identifiers only; the wording is frontend
    content keyed by this version (§9.9.3)."""

    policy: Literal["academy_participation"]
    version: str


class ResourceView(_Response):
    """A published resource as a public visitor or participant sees it."""

    id: UUID
    event_id: UUID
    session_id: UUID | None
    title: str
    description: str | None
    resource_type: AcademyResourceType
    visibility: AcademyResourceVisibility
    url: str
    sort_order: int


# --- Responses: participant -----------------------------------------------------------------------

class RegistrationAcknowledgement(_Response):
    """A registration's current acknowledgement: the policy version the
    participant acknowledged, and when (§9.9.4)."""

    policy_version: str
    acknowledged_at: datetime


class MyRegistration(_Response):
    id: UUID
    event_id: UUID
    status: AcademyRegistrationStatus
    source: AcademyRegistrationSource
    registered_at: datetime
    confirmed_at: datetime | None
    waitlisted_at: datetime | None
    cancelled_at: datetime | None
    cancelled_by: AcademyRegistrationActor | None
    acknowledgement: RegistrationAcknowledgement | None
    event: PublicEventSummary


class MyRegistrations(BaseModel):
    upcoming: list[MyRegistration]
    past: list[MyRegistration]
    cancelled: list[MyRegistration]


class MyAttendance(BaseModel):
    id: UUID
    event_id: UUID
    session_id: UUID
    registration_id: UUID
    status: AcademyAttendanceStatus
    recorded_at: datetime
    updated_at: datetime
    event_slug: str
    event_title: str
    session_title: str | None
    session_starts_at: datetime


class MyRegistrationDetail(MyRegistration):
    event: PublicEvent
    attendance: list[MyAttendance]


class SessionJoinDetails(_Response):
    id: UUID
    event_id: UUID
    starts_at: datetime
    ends_at: datetime
    timezone: str | None
    delivery_mode: AcademyDeliveryMode
    join_url: str | None
    join_instructions: str | None


# --- Responses: admin -----------------------------------------------------------------------------

class AdminEvent(_Response):
    id: UUID
    slug: str
    title: str
    summary: str | None
    description: str | None
    event_type: AcademyEventType
    status: AcademyEventStatus
    delivery_mode: AcademyDeliveryMode
    capacity: int | None
    waitlist_enabled: bool
    registration_opens_at: datetime | None
    registration_closes_at: datetime | None
    timezone: str
    participation_policy: AcademyParticipationPolicy | None
    published_at: datetime | None
    cancelled_at: datetime | None
    completed_at: datetime | None
    cancellation_reason: str | None
    created_by_id: UUID
    updated_by_id: UUID
    created_at: datetime
    updated_at: datetime


class AdminSession(_Response):
    id: UUID
    event_id: UUID
    title: str | None
    description: str | None
    sequence: int | None
    starts_at: datetime
    ends_at: datetime
    timezone: str | None
    delivery_mode: AcademyDeliveryMode
    venue_name: str | None
    venue_address: str | None
    join_url: str | None
    join_instructions: str | None
    status: AcademySessionStatus
    cancellation_reason: str | None
    created_by_id: UUID
    updated_by_id: UUID
    created_at: datetime
    updated_at: datetime


class AdminRegistration(_Response):
    id: UUID
    event_id: UUID
    participant_id: UUID
    user_id: UUID
    user_email: str
    user_full_name: str
    participant_status: AcademyParticipantStatus
    status: AcademyRegistrationStatus
    source: AcademyRegistrationSource
    registered_at: datetime
    confirmed_at: datetime | None
    waitlisted_at: datetime | None
    cancelled_at: datetime | None
    cancelled_by: AcademyRegistrationActor | None
    cancelled_by_id: UUID | None
    cancellation_reason: str | None
    acknowledgement: RegistrationAcknowledgement | None
    created_at: datetime
    updated_at: datetime


class AdminAttendance(_Response):
    id: UUID
    event_id: UUID
    session_id: UUID
    registration_id: UUID
    status: AcademyAttendanceStatus
    method: AcademyAttendanceMethod
    notes: str | None
    recorded_by_id: UUID
    recorded_at: datetime
    updated_at: datetime


class AdminResource(_Response):
    id: UUID
    event_id: UUID
    session_id: UUID | None
    title: str
    description: str | None
    resource_type: AcademyResourceType
    visibility: AcademyResourceVisibility
    url: str
    sort_order: int
    status: AcademyResourceStatus
    created_by_id: UUID
    created_at: datetime
    updated_at: datetime


# --- Responses: admin reports (§18.7) -------------------------------------------------------------

class AdminEventRegistrationSummary(_Response):
    """``capacity`` and ``remaining_capacity`` are null for unlimited capacity,
    which is never ``is_full``."""

    event_id: UUID
    capacity: int | None
    waitlist_enabled: bool
    total: int
    confirmed: int
    waitlisted: int
    cancelled: int
    remaining_capacity: int | None
    is_full: bool


class AdminSessionAttendanceSummary(_Response):
    """Attendance of the event's CONFIRMED registrations for one session;
    ``not_recorded = confirmed_registrations - recorded``."""

    session_id: UUID
    event_id: UUID
    title: str | None
    sequence: int | None
    starts_at: datetime
    ends_at: datetime
    status: AcademySessionStatus
    confirmed_registrations: int
    recorded: int
    attended: int
    partial: int
    absent: int
    not_recorded: int


class AdminEventOperationalSummary(_Response):
    event_id: UUID
    slug: str
    title: str
    event_type: AcademyEventType
    status: AcademyEventStatus
    delivery_mode: AcademyDeliveryMode
    registrations: AdminEventRegistrationSummary
    session_count: int
    sessions: list[AdminSessionAttendanceSummary]
