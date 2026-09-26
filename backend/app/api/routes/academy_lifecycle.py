from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.core.deps import get_current_admin, get_session
from app.models import UserAccount
from app.schemas.academy_lifecycle import (
    AcademyLifecycleResponse,
    AcademyLegacyTermRequest,
    AcademyReconciliationResponse,
    AcademyWithdrawalRequest,
)
from app.services.academy_lifecycle import (
    lifecycle_projection,
    reconcile_legacy_academy_term,
    reconcile_academy_terms,
    withdraw_academy,
)


router = APIRouter(tags=["academy lifecycle"])


@router.get("/enrollments/{enrollment_id}/academy-lifecycle", response_model=AcademyLifecycleResponse)
def get_academy_lifecycle(enrollment_id: UUID, session: Session = Depends(get_session),
                          _admin: UserAccount = Depends(get_current_admin)):
    return lifecycle_projection(session, enrollment_id)


@router.post("/enrollments/{enrollment_id}/withdraw", response_model=AcademyLifecycleResponse)
def withdraw_academy_enrollment(enrollment_id: UUID, payload: AcademyWithdrawalRequest,
                                session: Session = Depends(get_session),
                                admin: UserAccount = Depends(get_current_admin)):
    withdraw_academy(session, enrollment_id, payload.reason, actor_admin_id=admin.id if admin else None)
    session.commit()
    return lifecycle_projection(session, enrollment_id)


@router.post("/enrollments/{enrollment_id}/academy-lifecycle/reconcile-term", response_model=AcademyLifecycleResponse)
def reconcile_legacy_term(enrollment_id: UUID, payload: AcademyLegacyTermRequest,
                          session: Session = Depends(get_session),
                          admin: UserAccount = Depends(get_current_admin)):
    reconcile_legacy_academy_term(session, enrollment_id, scheduled_start=payload.scheduled_start,
        scheduled_end=payload.scheduled_end, reason=payload.reason,
        actor_admin_id=admin.id if admin else None)
    session.commit()
    return lifecycle_projection(session, enrollment_id)


@router.post("/admin/academy-lifecycle/reconcile", response_model=AcademyReconciliationResponse)
def reconcile_academy_lifecycle(
    apply: bool = Query(default=False),
    enrollment_id: UUID | None = None,
    cohort_id: UUID | None = None,
    due_before: datetime | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    session: Session = Depends(get_session),
    admin: UserAccount = Depends(get_current_admin),
):
    report = reconcile_academy_terms(session, apply=apply, enrollment_id=enrollment_id,
        cohort_id=cohort_id, due_before=due_before, limit=limit, actor_admin_id=admin.id if admin else None)
    return AcademyReconciliationResponse(apply=apply, **report.__dict__)
