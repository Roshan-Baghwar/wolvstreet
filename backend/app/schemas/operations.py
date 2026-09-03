import uuid
from datetime import date, datetime, time
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import AcademySessionStatus


class SessionTimingState(str, Enum):
    UPCOMING = "upcoming"
    IN_PROGRESS = "in_progress"
    ENDED = "ended"


class AttendanceAggregateState(str, Enum):
    NOT_STARTED = "not_started"
    PARTIAL = "partial"
    COMPLETE = "complete"
    NO_ROSTER = "no_roster"
    NOT_APPLICABLE = "not_applicable"


class OperationsSessionResponse(BaseModel):
    id: uuid.UUID
    title: str
    cohort_id: uuid.UUID
    cohort_name: str
    cohort_city: str
    session_date: date
    start_time: time
    end_time: time
    status: AcademySessionStatus
    notes: Optional[str] = None
    timing_state: SessionTimingState
    expected_roster_count: int
    recorded_attendance_count: int
    missing_active_count: int
    attendance_state: AttendanceAggregateState
    attendance_due: bool


class OperationsSummaryCounts(BaseModel):
    sessions_today: int
    remaining_today: int
    in_progress: int
    attendance_due: int
    attendance_complete_today: int
    active_cohorts_today: int


class OperationsSummaryResponse(BaseModel):
    as_of: datetime
    counts: OperationsSummaryCounts
    in_progress_sessions: list[OperationsSessionResponse]
    attendance_due_sessions: list[OperationsSessionResponse]
    today_sessions: list[OperationsSessionResponse]
    upcoming_sessions: list[OperationsSessionResponse]


class OperationsSessionPageResponse(BaseModel):
    items: list[OperationsSessionResponse]
    total: int
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
