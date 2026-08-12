from typing import List

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.models import AdminUser, Cohort
from app.schemas.academy import CohortCreateRequest, CohortResponse

router = APIRouter(prefix="/cohorts", tags=["cohorts"])


@router.post("", response_model=CohortResponse, status_code=201)
def create_cohort(
    payload: CohortCreateRequest,
    session: Session = Depends(get_session),
    _admin: AdminUser = Depends(get_current_admin),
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
    _admin: AdminUser = Depends(get_current_admin),
) -> List[Cohort]:
    return list(session.exec(select(Cohort).order_by(Cohort.start_date.desc())))