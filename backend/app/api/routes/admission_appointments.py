from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.core.time import utc_now_naive
from app.models import AdmissionAppointment, UserAccount, Lead
from app.models.enums import AppointmentMode, AppointmentStatus
from app.schemas.admission_appointment import (
    AdmissionAppointmentPageResponse,
    AdmissionAppointmentResponse,
    AppointmentScheduleRequest,
    AppointmentStatusUpdateRequest,
)
from app.services.admission_appointments import (
    normalize_appointment_time,
    reschedule_appointment,
    schedule_appointment,
    transition_appointment,
)


router = APIRouter(prefix="/admin", tags=["admission appointments"])


def _response(appointment: AdmissionAppointment, lead: Lead) -> AdmissionAppointmentResponse:
    return AdmissionAppointmentResponse.model_validate(
        {
            **appointment.model_dump(),
            "lead_name": lead.full_name,
            "lead_email": lead.email,
            "lead_phone": lead.phone,
        }
    )


def _appointment_and_lead(session: Session, appointment_id: UUID):
    row = session.exec(
        select(AdmissionAppointment, Lead)
        .join(Lead, Lead.id == AdmissionAppointment.lead_id)
        .where(AdmissionAppointment.id == appointment_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Admission appointment not found.")
    return row


@router.post(
    "/leads/{lead_id}/appointments",
    response_model=AdmissionAppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule an admission appointment",
)
def create_admission_appointment(
    lead_id: UUID,
    payload: AppointmentScheduleRequest,
    session: Session = Depends(get_session),
    admin: UserAccount = Depends(get_current_admin),
) -> AdmissionAppointmentResponse:
    appointment = schedule_appointment(
        session, lead_id=lead_id, admin_id=admin.id, payload=payload
    )
    lead = session.get(Lead, lead_id)
    return _response(appointment, lead)


@router.get(
    "/appointments",
    response_model=AdmissionAppointmentPageResponse,
    summary="List admission appointments",
)
def list_admission_appointments(
    lead_id: Optional[UUID] = None,
    appointment_status: Optional[AppointmentStatus] = Query(default=None, alias="status"),
    mode: Optional[AppointmentMode] = None,
    scheduled_from: Optional[datetime] = None,
    scheduled_to: Optional[datetime] = None,
    upcoming: Optional[bool] = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> AdmissionAppointmentPageResponse:
    conditions = []
    if lead_id is not None:
        conditions.append(AdmissionAppointment.lead_id == lead_id)
    if appointment_status is not None:
        conditions.append(AdmissionAppointment.status == appointment_status)
    if mode is not None:
        conditions.append(AdmissionAppointment.mode == mode)
    if scheduled_from is not None:
        conditions.append(
            AdmissionAppointment.scheduled_at >= normalize_appointment_time(scheduled_from)
        )
    if scheduled_to is not None:
        conditions.append(
            AdmissionAppointment.scheduled_at <= normalize_appointment_time(scheduled_to)
        )
    if scheduled_from is not None and scheduled_to is not None:
        if normalize_appointment_time(scheduled_from) > normalize_appointment_time(scheduled_to):
            raise HTTPException(status_code=422, detail="scheduled_from must not exceed scheduled_to.")
    if upcoming is not None:
        comparison = AdmissionAppointment.scheduled_at >= utc_now_naive()
        conditions.append(comparison if upcoming else ~comparison)

    statement = select(AdmissionAppointment, Lead).join(
        Lead, Lead.id == AdmissionAppointment.lead_id
    )
    if conditions:
        statement = statement.where(*conditions)
    total = int(
        session.exec(select(func.count()).select_from(statement.subquery())).one()
    )
    rows = session.exec(
        statement.order_by(
            AdmissionAppointment.scheduled_at,
            AdmissionAppointment.id,
        ).offset(offset).limit(limit)
    ).all()
    return AdmissionAppointmentPageResponse(
        items=[_response(appointment, lead) for appointment, lead in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/appointments/{appointment_id}",
    response_model=AdmissionAppointmentResponse,
    summary="Get an admission appointment",
)
def get_admission_appointment(
    appointment_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> AdmissionAppointmentResponse:
    appointment, lead = _appointment_and_lead(session, appointment_id)
    return _response(appointment, lead)


@router.get(
    "/leads/{lead_id}/appointments",
    response_model=AdmissionAppointmentPageResponse,
    summary="List a lead's complete appointment history",
)
def list_lead_appointment_history(
    lead_id: UUID,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> AdmissionAppointmentPageResponse:
    lead = session.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    base = select(AdmissionAppointment).where(AdmissionAppointment.lead_id == lead_id)
    total = int(session.exec(select(func.count()).select_from(base.subquery())).one())
    appointments = session.exec(
        base.order_by(AdmissionAppointment.created_at, AdmissionAppointment.id)
        .offset(offset)
        .limit(limit)
    ).all()
    return AdmissionAppointmentPageResponse(
        items=[_response(appointment, lead) for appointment in appointments],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/appointments/{appointment_id}/status",
    response_model=AdmissionAppointmentResponse,
    summary="Complete, cancel, or mark an appointment as no-show",
)
def update_admission_appointment_status(
    appointment_id: UUID,
    payload: AppointmentStatusUpdateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> AdmissionAppointmentResponse:
    appointment = transition_appointment(
        session, appointment_id=appointment_id, target=payload.status
    )
    lead = session.get(Lead, appointment.lead_id)
    return _response(appointment, lead)


@router.post(
    "/appointments/{appointment_id}/reschedule",
    response_model=AdmissionAppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Append a replacement appointment without rewriting history",
)
def reschedule_admission_appointment(
    appointment_id: UUID,
    payload: AppointmentScheduleRequest,
    session: Session = Depends(get_session),
    admin: UserAccount = Depends(get_current_admin),
) -> AdmissionAppointmentResponse:
    replacement = reschedule_appointment(
        session, appointment_id=appointment_id, admin_id=admin.id, payload=payload
    )
    lead = session.get(Lead, replacement.lead_id)
    return _response(replacement, lead)
