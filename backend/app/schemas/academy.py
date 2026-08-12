import uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, EmailStr


class StudentCreateRequest(BaseModel):
    full_name: str
    email: EmailStr
    phone: str


class StudentResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: EmailStr
    phone: str
    created_at: datetime


class CohortCreateRequest(BaseModel):
    name: str
    city: str
    start_date: date
    end_date: date
    capacity: Optional[int] = None


class CohortResponse(BaseModel):
    id: uuid.UUID
    name: str
    city: str
    start_date: date
    end_date: date
    capacity: Optional[int] = None