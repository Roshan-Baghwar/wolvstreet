from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AcademySession, UserAccount, Cohort, Enrollment, EnrollmentStatus
from app.models import EvaluationCycle, EvaluationRetryPayment
from app.schemas.academy import (
    CohortCreateRequest,
    CohortResponse,
    CohortSummaryResponse,
    CohortUpdateRequest,
)

router = APIRouter(prefix="/cohorts", tags=["cohorts"])


@router.post("", response_model=CohortResponse, status_code=201)
def create_cohort(
    payload: CohortCreateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Cohort:
    cohort = Cohort(
        name=payload.name,
        city=payload.city,
        start_date=payload.start_date,
        end_date=payload.end_date,
        capacity=payload.capacity,
    )
    session.add(cohort)
    session.commit()
    session.refresh(cohort)
    return cohort


@router.get("", response_model=List[CohortResponse])
def list_cohorts(
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> List[Cohort]:
    return list(session.exec(select(Cohort).order_by(Cohort.start_date.desc())))


@router.get("/management/summaries", response_model=List[CohortSummaryResponse])
def list_cohort_summaries(
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> List[CohortSummaryResponse]:
    cohorts = list(session.exec(select(Cohort)))
    counts = {
        cohort_id: (int(total or 0), int(active or 0))
        for cohort_id, total, active in session.exec(
            select(
                Enrollment.cohort_id,
                func.count(Enrollment.id),
                func.sum(case((Enrollment.status == EnrollmentStatus.ACTIVE, 1), else_=0)),
            )
            .where(Enrollment.cohort_id.is_not(None))
            .group_by(Enrollment.cohort_id)
        ).all()
    }
    return [
        CohortSummaryResponse(
            cohort_id=cohort.id,
            enrollment_count=counts.get(cohort.id, (0, 0))[0],
            active_enrollment_count=counts.get(cohort.id, (0, 0))[1],
            capacity=cohort.capacity,
            remaining_capacity=(
                max(cohort.capacity - counts.get(cohort.id, (0, 0))[0], 0)
                if cohort.capacity is not None else None
            ),
        )
        for cohort in cohorts
    ]


def _get_cohort(session: Session, cohort_id: UUID) -> Cohort:
    cohort = session.get(Cohort, cohort_id)
    if cohort is None:
        raise HTTPException(status_code=404, detail="Cohort not found.")
    return cohort


@router.get("/{cohort_id}", response_model=CohortResponse)
def get_cohort(
    cohort_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Cohort:
    return _get_cohort(session, cohort_id)


@router.patch("/{cohort_id}", response_model=CohortResponse)
def update_cohort(
    cohort_id: UUID,
    payload: CohortUpdateRequest,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> Cohort:
    cohort = _get_cohort(session, cohort_id)
    changes = payload.model_dump(exclude_unset=True)
    start_date = changes.get("start_date", cohort.start_date)
    end_date = changes.get("end_date", cohort.end_date)
    if end_date < start_date:
        raise HTTPException(status_code=400, detail="end_date must be on or after start_date.")

    if start_date != cohort.start_date or end_date != cohort.end_date:
        list(session.exec(select(Enrollment).where(Enrollment.cohort_id == cohort_id).order_by(Enrollment.id).with_for_update()))
        for model in (EvaluationCycle, EvaluationRetryPayment):
            if session.exec(select(model.id).join(Enrollment, Enrollment.id == model.enrollment_id).where(Enrollment.cohort_id == cohort_id)).first():
                raise HTTPException(409, "Cohort dates cannot change after evaluation participation has been recorded.")

    earliest_session, latest_session = session.exec(
        select(
            func.min(AcademySession.session_date),
            func.max(AcademySession.session_date),
        ).where(AcademySession.cohort_id == cohort_id)
    ).one()
    if (
        (earliest_session is not None and earliest_session < start_date)
        or (latest_session is not None and latest_session > end_date)
    ):
        raise HTTPException(
            status_code=400,
            detail="Cohort date range must include all existing session dates.",
        )

    for field, value in changes.items():
        setattr(cohort, field, value)
    session.add(cohort)
    session.commit()
    session.refresh(cohort)
    return cohort


@router.get("/{cohort_id}/summary", response_model=CohortSummaryResponse)
def get_cohort_summary(
    cohort_id: UUID,
    session: Session = Depends(get_session),
    _admin: UserAccount = Depends(get_current_admin),
) -> CohortSummaryResponse:
    cohort = _get_cohort(session, cohort_id)
    enrollment_count, active_enrollment_count = session.exec(
        select(
            func.count(Enrollment.id),
            func.sum(case((Enrollment.status == EnrollmentStatus.ACTIVE, 1), else_=0)),
        ).where(Enrollment.cohort_id == cohort_id)
    ).one()
    enrollment_count = int(enrollment_count or 0)
    active_enrollment_count = int(active_enrollment_count or 0)
    return CohortSummaryResponse(
        cohort_id=cohort.id,
        enrollment_count=enrollment_count,
        active_enrollment_count=active_enrollment_count,
        capacity=cohort.capacity,
        remaining_capacity=(
            max(cohort.capacity - enrollment_count, 0)
            if cohort.capacity is not None
            else None
        ),
    )
