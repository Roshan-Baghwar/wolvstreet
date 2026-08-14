import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr

from app.models.enums import LeadStatus, ProductType


class LeadCreateRequest(BaseModel):
    full_name: str
    email: EmailStr
    phone: str
    interested_in: Optional[ProductType] = None
    message: Optional[str] = None


class LeadResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: EmailStr
    phone: str
    interested_in: Optional[ProductType] = None
    message: Optional[str] = None
    status: LeadStatus
    created_at: datetime


class LeadStatusUpdateRequest(BaseModel):
    status: LeadStatus