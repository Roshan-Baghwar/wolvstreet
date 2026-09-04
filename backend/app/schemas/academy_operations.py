import uuid
from datetime import date, datetime, time
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.enums import AcademySessionStatus, AttendanceStatus, EnrollmentStatus


class AcademySessionCreateRequest(BaseModel):
    title: str
    session_date: date
    start_time: time
    end_time: time
    notes: Optional[str] = None


class AcademySessionResponse(BaseModel):
    id: uuid.UUID
    cohort_id: uuid.UUID
    title: str
    session_date: date
    start_time: time
    end_time: time
    status: AcademySessionStatus
    notes: Optional[str]
    created_at: datetime


class AcademySessionStatusUpdateRequest(BaseModel):
    status: AcademySessionStatus


class AttendanceCreateRequest(BaseModel):
    enrollment_id: uuid.UUID
    status: AttendanceStatus
    checked_in_at: Optional[datetime] = None
    notes: Optional[str] = None


class AttendanceUpdateRequest(BaseModel):
    status: Optional[AttendanceStatus] = None
    checked_in_at: Optional[datetime] = None
    notes: Optional[str] = None


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academy_session_id: uuid.UUID
    enrollment_id: uuid.UUID
    status: AttendanceStatus
    checked_in_at: Optional[datetime]
    notes: Optional[str]
    recorded_at: datetime


class SessionRosterRowResponse(BaseModel):
    enrollment_id: uuid.UUID
    student_id: uuid.UUID
    student_full_name: str
    student_email: str
    student_phone: str
    enrollment_status: EnrollmentStatus
    attendance: Optional[AttendanceResponse] = None


class StudentAttendanceSummaryResponse(BaseModel):
    total_recorded: int
    present: int
    late: int
    absent: int
    excused: int
    attendance_percentage: float


class StudentAttendanceRecordResponse(BaseModel):
    attendance_id: uuid.UUID
    student_id: uuid.UUID
    enrollment_id: uuid.UUID
    enrollment_status: EnrollmentStatus
    academy_session_id: uuid.UUID
    session_title: str
    session_date: date
    start_time: time
    end_time: time
    cohort_id: uuid.UUID
    cohort_name: str
    status: AttendanceStatus
    checked_in_at: Optional[datetime]
    notes: Optional[str]
    recorded_at: datetime


class StudentAttendanceHistoryResponse(BaseModel):
    summary: StudentAttendanceSummaryResponse
    records: list[StudentAttendanceRecordResponse]
