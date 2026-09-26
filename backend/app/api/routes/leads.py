from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import UserAccount, Lead, Student
from app.schemas.academy import StudentResponse
from app.models.enums import LeadStatus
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
    _admin: UserAccount = Depends(get_current_admin),
) -> List[Lead]:
    query = select(Lead).order_by(Lead.created_at.desc())
    return list(session.exec(query))


@router.patch("/{lead_id}/status", response_model=LeadResponse)
def update_lead_status(
    lead_id: UUID,
    payload: LeadStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Lead:
    lead = session.exec(select(Lead).where(Lead.id == lead_id).with_for_update()).first()
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    if payload.status == LeadStatus.CONVERTED:
        raise HTTPException(409, "Use Convert to Student to convert a lead.")
    if lead.status == LeadStatus.CONVERTED:
        raise HTTPException(409, "Converted leads cannot return to the prospect pipeline.")
    lead.status = payload.status
    session.add(lead)
    session.commit()
    session.refresh(lead)
    return lead


@router.post(
    "/{lead_id}/convert",
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED,
)
def convert_lead_to_student(
    lead_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Student:
    lead = session.exec(select(Lead).where(Lead.id == lead_id).with_for_update()).first()

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found.",
        )

    if lead.status == LeadStatus.CONVERTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Lead has already been converted.",
        )

    existing_student = session.exec(
        select(Student).where(Student.email == lead.email)
    ).first()

    if existing_student is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this email already exists.",
        )

    student = Student(
        full_name=lead.full_name,
        email=lead.email,
        phone=lead.phone,
    )

    session.add(student)

    lead.status = LeadStatus.CONVERTED
    session.add(lead)

    session.commit()
    session.refresh(student)

    return student