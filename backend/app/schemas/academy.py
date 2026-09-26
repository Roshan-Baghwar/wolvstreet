import uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class StudentCreateRequest(BaseModel):
    full_name: str
    email: EmailStr
    phone: str


class StudentResponse(BaseModel):
    """A legacy Academy participant record.

    ``id`` (``student_id`` elsewhere) is a transitional Academy-domain
    identifier, not the WOLVSTREET identity. ``user_id`` is the linked
    canonical ``UserAccount`` id, or null while unreconciled.
    """

    id: uuid.UUID
    full_name: str
    email: EmailStr
    phone: str
    created_at: datetime
    user_id: Optional[uuid.UUID] = None


class CohortCreateRequest(BaseModel):
    name: str
    city: str
    start_date: date
    end_date: date
    capacity: Optional[int] = Field(default=None, gt=0)

    @field_validator("name", "city")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class CohortUpdateRequest(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    capacity: Optional[int] = Field(default=None, gt=0)

    @field_validator("name", "city")
    @classmethod
    def validate_non_blank(cls, value: Optional[str]) -> str:
        if value is None:
            raise ValueError("must not be null")
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_required_date(cls, value: Optional[date]) -> date:
        if value is None:
            raise ValueError("must not be null")
        return value


class CohortResponse(BaseModel):
    id: uuid.UUID
    name: str
    city: str
    start_date: date
    end_date: date
    capacity: Optional[int] = None


class CohortSummaryResponse(BaseModel):
    cohort_id: uuid.UUID
    enrollment_count: int
    active_enrollment_count: int
    capacity: Optional[int] = None
    remaining_capacity: Optional[int] = None
