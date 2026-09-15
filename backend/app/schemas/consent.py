import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    ConsentArtifactSecurityStatus, ConsentAuditEventType, ConsentDocumentType, ConsentIntegrityStatus,
    ConsentStatus, ConsentTemplateStatus,
)


class LegalConsentCreateRequest(BaseModel):
    document_type: ConsentDocumentType
    document_url: str
    ip_address: Optional[str] = None


class LegalConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    enrollment_id: uuid.UUID
    document_type: ConsentDocumentType
    template_version_id: Optional[uuid.UUID] = None
    status: ConsentStatus
    submitted_by_admin_id: Optional[uuid.UUID] = None
    verified_by_admin_id: Optional[uuid.UUID] = None
    verified_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    is_legacy_accepted: bool
    document_url: Optional[str] = None
    document_original_name: Optional[str] = None
    document_content_type: Optional[str] = None
    document_size_bytes: Optional[int] = None
    has_stored_document: bool
    signed_at: datetime
    ip_address: Optional[str] = None
    artifact_security_status: Optional[ConsentArtifactSecurityStatus] = None
    artifact_security_reason_code: Optional[str] = None
    artifact_security_reason: Optional[str] = None
    artifact_security_checked_at: Optional[datetime] = None


class ConsentTemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    document_type: ConsentDocumentType
    title: str
    version: str
    status: ConsentTemplateStatus
    effective_date: Optional[datetime]
    original_name: Optional[str]
    content_type: Optional[str]
    size_bytes: Optional[int]
    sha256: Optional[str]
    created_by_admin_id: Optional[uuid.UUID]
    created_at: datetime
    published_by_admin_id: Optional[uuid.UUID]
    published_at: Optional[datetime]
    retired_by_admin_id: Optional[uuid.UUID]
    retired_at: Optional[datetime]
    is_legacy_placeholder: bool
    deprecated_for_new_use: bool = False
    security_status: ConsentArtifactSecurityStatus
    security_reason_code: Optional[str]
    security_reason: Optional[str] = None
    security_checked_at: Optional[datetime]


class ConsentArtifactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    consent_id: uuid.UUID
    original_name: str
    media_type: str
    size_bytes: int
    sha256: Optional[str]
    integrity_status: ConsentIntegrityStatus
    uploaded_by_admin_id: Optional[uuid.UUID]
    uploaded_at: datetime
    reconciled_at: Optional[datetime]
    security_status: ConsentArtifactSecurityStatus
    security_reason_code: Optional[str]
    security_reason: Optional[str] = None
    security_checked_at: Optional[datetime]


class ConsentAuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    consent_id: uuid.UUID
    event_type: ConsentAuditEventType
    actor_admin_id: Optional[uuid.UUID]
    occurred_at: datetime
    previous_status: Optional[ConsentStatus]
    new_status: Optional[ConsentStatus]
    metadata_json: Optional[str]
    system_generated: bool


class ConsentReviewRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=1000)
