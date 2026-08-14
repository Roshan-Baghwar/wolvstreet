from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Lead
from app.schemas.lead import LeadCreateRequest, LeadResponse, LeadStatusUpdateRequest

router = APIRouter(prefix="/leads", tags=["leads"])


@router.post("", response_model=LeadResponse, status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreateRequest,
    session: Session = Depends(get_session),
) -> Lead:
    """Public — no admin auth. This is what the landing page's 'Join
    WOLVSTREET' form calls directly."""
    lead = Lead(
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        interested_in=payload.interested_in,
        message=payload.message,
    )
    session.add(lead)
    session.commit()
    session.refresh(lead)
    return lead


@router.get("", response_model=List[LeadResponse])
def list_leads(
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> List[Lead]:
    query = select(Lead).order_by(Lead.created_at.desc())
    return list(session.exec(query))


@router.patch("/{lead_id}/status", response_model=LeadResponse)
def update_lead_status(
    lead_id: UUID,
    payload: LeadStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
) -> Lead:
    lead = session.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    lead.status = payload.status
    session.add(lead)
    session.commit()
    session.refresh(lead)
    return lead