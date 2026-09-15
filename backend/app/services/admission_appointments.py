from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.time import utc_now_naive
from app.models import AdmissionAppointment, Lead
from app.models.enums import AppointmentStatus
from app.schemas.admission_appointment import AppointmentScheduleRequest


def normalize_appointment_time(value: datetime) -> datetime:
    """Convert an offset-bearing client instant to the naive-UTC storage contract."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Appointment timestamps must include an explicit UTC offset.",
        )
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _future_appointment_time(value: datetime) -> datetime:
    normalized = normalize_appointment_time(value)
    if normalized <= utc_now_naive():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Appointment time must be in the future.",
        )
    return normalized


def _appointment_from_payload(
    *,
    lead_id: UUID,
    admin_id: UUID,
    payload: AppointmentScheduleRequest,
    rescheduled_from_id: UUID | None = None,
) -> AdmissionAppointment:
    return AdmissionAppointment(
        lead_id=lead_id,
        scheduled_at=_future_appointment_time(payload.scheduled_at),
        timezone=payload.timezone,
        duration_minutes=payload.duration_minutes,
        mode=payload.mode,
        location=payload.location,
        internal_notes=payload.internal_notes,
        rescheduled_from_id=rescheduled_from_id,
        created_by_admin_id=admin_id,
    )


def schedule_appointment(
    session: Session,
    *,
    lead_id: UUID,
    admin_id: UUID,
    payload: AppointmentScheduleRequest,
) -> AdmissionAppointment:
    lead = session.exec(select(Lead).where(Lead.id == lead_id).with_for_update()).first()
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    active = session.exec(
        select(AdmissionAppointment.id).where(
            AdmissionAppointment.lead_id == lead_id,
            AdmissionAppointment.status == AppointmentStatus.SCHEDULED,
        )
    ).first()
    if active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Lead already has an active scheduled appointment.",
        )

    appointment = _appointment_from_payload(
        lead_id=lead_id, admin_id=admin_id, payload=payload
    )
    session.add(appointment)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Lead already has an active scheduled appointment.",
        ) from exc
    session.refresh(appointment)
    return appointment


def transition_appointment(
    session: Session,
    *,
    appointment_id: UUID,
    target: AppointmentStatus,
) -> AdmissionAppointment:
    appointment = session.exec(
        select(AdmissionAppointment)
        .where(AdmissionAppointment.id == appointment_id)
        .with_for_update()
    ).first()
    if appointment is None:
        raise HTTPException(status_code=404, detail="Admission appointment not found.")
    allowed = {
        AppointmentStatus.COMPLETED,
        AppointmentStatus.CANCELLED,
        AppointmentStatus.NO_SHOW,
    }
    if target not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Use the dedicated reschedule operation for scheduling changes.",
        )
    if appointment.status != AppointmentStatus.SCHEDULED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A {appointment.status.value} appointment cannot transition to {target.value}.",
        )
    appointment.status = target
    appointment.updated_at = utc_now_naive()
    session.add(appointment)
    session.commit()
    session.refresh(appointment)
    return appointment


def reschedule_appointment(
    session: Session,
    *,
    appointment_id: UUID,
    admin_id: UUID,
    payload: AppointmentScheduleRequest,
) -> AdmissionAppointment:
    original = session.exec(
        select(AdmissionAppointment)
        .where(AdmissionAppointment.id == appointment_id)
        .with_for_update()
    ).first()
    if original is None:
        raise HTTPException(status_code=404, detail="Admission appointment not found.")
    if original.status != AppointmentStatus.SCHEDULED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A {original.status.value} appointment cannot be rescheduled.",
        )

    replacement = _appointment_from_payload(
        lead_id=original.lead_id,
        admin_id=admin_id,
        payload=payload,
        rescheduled_from_id=original.id,
    )
    original.status = AppointmentStatus.RESCHEDULED
    original.updated_at = utc_now_naive()
    session.add(original)
    try:
        session.flush()
        session.add(replacement)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Appointment was already rescheduled or the lead has another active appointment.",
        ) from exc
    session.refresh(replacement)
    return replacement
