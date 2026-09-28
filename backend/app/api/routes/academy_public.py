"""Public Academy API: no authentication (Academy spec §17, BR-8, BR-10).

Only public events (PUBLISHED, CANCELLED with its reason, COMPLETED) and their
PUBLISHED + PUBLIC resources are visible. DRAFT events and their sessions are
not found. Responses use the public schemas, which carry no join details,
attendee or registration data, counts, notes or actor ids.
"""
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.api.academy_support import academy_errors, public_event, public_event_summary
from app.core import academy_access
from app.core.deps import get_session
from app.models import AcademyEventStatus
from app.schemas.academy import PublicEvent, PublicEventSummary, PublicSession, ResourceView
from app.services import academy_events

router = APIRouter(prefix="/academy", tags=["academy"])

PublicStatus = Literal["published", "cancelled", "completed"]


@router.get("/events", response_model=list[PublicEventSummary])
def list_public_events(
    status: PublicStatus = Query(default="published"),
    session: Session = Depends(get_session),
) -> list[PublicEventSummary]:
    """Public events of one status (default: published), soonest first."""
    events = academy_events.list_events(session, statuses=(AcademyEventStatus(status),))
    summaries = [public_event_summary(session, event) for event in events]
    return sorted(summaries, key=lambda e: (e.starts_at is None, e.starts_at or e.published_at))


@router.get("/events/{slug}", response_model=PublicEvent)
def read_public_event(slug: str, session: Session = Depends(get_session)) -> PublicEvent:
    with academy_errors():
        event = academy_access.get_public_event_by_slug(session, slug)
    return public_event(session, event)


@router.get("/events/{slug}/sessions/{session_id}", response_model=PublicSession)
def read_public_session(slug: str, session_id: uuid.UUID, session: Session = Depends(get_session)) -> PublicSession:
    with academy_errors():
        event = academy_access.get_public_event_by_slug(session, slug)
        return PublicSession.model_validate(academy_access.get_public_session(session, event, session_id))


@router.get("/events/{slug}/resources", response_model=list[ResourceView])
def list_public_resources(slug: str, session: Session = Depends(get_session)) -> list[ResourceView]:
    with academy_errors():
        event = academy_access.get_public_event_by_slug(session, slug)
    return [ResourceView.model_validate(r) for r in academy_access.visible_resources(session, event)]
