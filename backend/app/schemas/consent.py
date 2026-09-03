import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.enums import ConsentDocumentType


class LegalConsentCreateRequest(BaseModel):
    document_type: ConsentDocumentType
    document_url: str
    ip_address: Optional[str] = None


class LegalConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    enrollment_id: uuid.UUID
    document_type: ConsentDocumentType
    document_url: Optional[str] = None
    document_original_name: Optional[str] = None
    document_content_type: Optional[str] = None
    document_size_bytes: Optional[int] = None
    has_stored_document: bool
    signed_at: datetime
    ip_address: Optional[str] = None
