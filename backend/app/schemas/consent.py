import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.models.enums import ConsentDocumentType


class LegalConsentCreateRequest(BaseModel):
    document_type: ConsentDocumentType
    document_url: str
    ip_address: Optional[str] = None


class LegalConsentResponse(BaseModel):
    id: uuid.UUID
    enrollment_id: uuid.UUID
    document_type: ConsentDocumentType
    document_url: str
    signed_at: datetime
    ip_address: Optional[str] = None