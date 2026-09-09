import uuid
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator

from app.models.enums import AppointmentMode, AppointmentStatus


def _require_offset(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Appointment timestamps must include an explicit UTC offset.")
    return value


def _validate_timezone_name(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("timezone must be a valid IANA timezone name.") from None
    return value


class AppointmentScheduleRequest(BaseModel):
    scheduled_at: datetime = Field(
        description="Future appointment instant with an explicit UTC offset."
    )
    timezone: str = Field(
        default="Asia/Kolkata",
        max_length=64,
        description="IANA timezone used only for human display.",
    )
    duration_minutes: int = Field(default=30, ge=15, le=240)
    mode: AppointmentMode
    location: Optional[str] = Field(
        default=None,
        max_length=1000,
        description="Centre, phone, or video joining instructions; no link is generated.",
    )
    internal_notes: Optional[str] = Field(
        default=None, max_length=4000, description="Admin-only notes."
    )

    _offset_required = field_validator("scheduled_at")(_require_offset)
    _timezone_valid = field_validator("timezone")(_validate_timezone_name)


class AppointmentStatusUpdateRequest(BaseModel):
    status: AppointmentStatus = Field(
        description="Terminal status. Rescheduling uses the dedicated reschedule endpoint."
    )


class AdmissionAppointmentResponse(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID
    lead_name: str
    lead_email: str
    lead_phone: str
    scheduled_at: datetime = Field(
        description="Appointment instant emitted in UTC; use timezone for local display."
    )
    timezone: str
    duration_minutes: int
    mode: AppointmentMode
    location: Optional[str] = None
    status: AppointmentStatus
    internal_notes: Optional[str] = None
    rescheduled_from_id: Optional[uuid.UUID] = None
    created_by_admin_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    @field_validator("scheduled_at", "created_at", "updated_at", mode="before")
    @classmethod
    def mark_stored_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class AdmissionAppointmentPageResponse(BaseModel):
    items: list[AdmissionAppointmentResponse]
    total: int
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)
