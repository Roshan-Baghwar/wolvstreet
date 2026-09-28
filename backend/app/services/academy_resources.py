"""WOLVS Academy event and session resources.

Implements docs/WOLVS_Academy_Product_Specification.md §11 (BR-33, BR-34) and
the resource part of the event editing rules (§7.4):

    DRAFT ──publish──▶ PUBLISHED
      │                    │
      └──────archive───────┴──▶ ARCHIVED ──restore──▶ DRAFT

A resource belongs to one event and optionally to one session of that same
event. V1 resources are external HTTP(S) links (OQ-11); Academy stores no
files. ``visibility`` (PUBLIC or REGISTRANTS) is persisted here and enforced
by the access layer, not by this module. ``sort_order`` is an explicit display
position, ascending; ties fall back to creation order.

ARCHIVED is "hidden but retained" and not terminal (§14): an archived resource
is not edited or published directly, it is restored to DRAFT first. A
CANCELLED event is read-only (§7.4), so its resources are not changed; a
COMPLETED event still takes resources (e.g. a recording added afterwards).

Every function stages its changes on the caller's ``Session``; the caller
commits (or rolls back). Actor and time are derived here, never supplied as
field values (§14).
"""
import uuid
from urllib.parse import urlsplit

from sqlmodel import Session, select

from app.models import (
    AcademyEvent,
    AcademyEventStatus,
    AcademyResource,
    AcademyResourceStatus,
    AcademyResourceType,
    AcademyResourceVisibility,
)
from app.services.academy_events import AcademyServiceError, get_event, get_event_session

TITLE_MAX_LENGTH = 200
URL_SCHEMES = ("http", "https")
_UNCHANGED = object()


class ResourceNotFound(AcademyServiceError):
    pass


class InvalidResourceRequest(AcademyServiceError):
    """A title, type, visibility, URL or sort order outside what §11.3 allows."""


class ResourceEventMismatch(AcademyServiceError):
    """The session belongs to a different event than the resource (BR-33)."""


class InvalidResourceTransition(AcademyServiceError):
    pass


class EventResourcesReadOnly(AcademyServiceError):
    """The event is CANCELLED, so its resources are read-only (§7.4)."""


# --- Validation -----------------------------------------------------------------------------------

def _title(title: str | None) -> str:
    cleaned = (title or "").strip()
    if not cleaned:
        raise InvalidResourceRequest("A resource title is required.")
    if len(cleaned) > TITLE_MAX_LENGTH:
        raise InvalidResourceRequest(f"A resource title must be at most {TITLE_MAX_LENGTH} characters.")
    return cleaned


def _description(description: str | None) -> str | None:
    return (description or "").strip() or None


def _resource_type(resource_type) -> AcademyResourceType:
    try:
        return AcademyResourceType(resource_type)
    except ValueError:
        raise InvalidResourceRequest(f"Unknown resource type {resource_type!r}.") from None


def _visibility(visibility) -> AcademyResourceVisibility:
    try:
        return AcademyResourceVisibility(visibility)
    except ValueError:
        raise InvalidResourceRequest(f"Unknown resource visibility {visibility!r}.") from None


def _url(url: str | None) -> str:
    """An absolute http(s) URL with a host; the scheme is normalised to lower
    case, matching the database check."""
    cleaned = (url or "").strip()
    try:
        parts = urlsplit(cleaned)
    except ValueError:
        raise InvalidResourceRequest("The resource URL is not a valid URL.") from None
    if parts.scheme.lower() not in URL_SCHEMES or not parts.netloc or any(c.isspace() for c in cleaned):
        raise InvalidResourceRequest("A resource must link to an http:// or https:// URL.")
    return parts.scheme.lower() + cleaned[len(parts.scheme):]


def _sort_order(sort_order) -> int:
    if isinstance(sort_order, bool) or not isinstance(sort_order, int):
        raise InvalidResourceRequest("A resource sort order must be an integer.")
    return sort_order


# --- Lookups --------------------------------------------------------------------------------------

def get_resource(db: Session, resource_id: uuid.UUID) -> AcademyResource:
    resource = db.get(AcademyResource, resource_id)
    if resource is None:
        raise ResourceNotFound(f"Academy resource {resource_id} does not exist.")
    return resource


def list_event_resources(db: Session, event_id: uuid.UUID) -> list[AcademyResource]:
    """Every resource of the event (event- and session-level, any status and
    visibility), in display order."""
    event = get_event(db, event_id)
    return list(db.exec(
        select(AcademyResource)
        .where(AcademyResource.event_id == event.id)
        .order_by(AcademyResource.sort_order, AcademyResource.created_at, AcademyResource.id)
    ))


def _require_editable_event(event: AcademyEvent) -> None:
    if event.status == AcademyEventStatus.CANCELLED:
        raise EventResourcesReadOnly("The resources of a cancelled event cannot be changed.")


def _require_session_of_event(db: Session, event: AcademyEvent, session_id: uuid.UUID | None) -> None:
    if session_id is None:
        return
    if get_event_session(db, session_id).event_id != event.id:
        raise ResourceEventMismatch("The session does not belong to the resource's event.")


def _require_status(resource: AcademyResource, allowed: tuple[AcademyResourceStatus, ...], action: str) -> None:
    if resource.status not in allowed:
        raise InvalidResourceTransition(f"Cannot {action} a resource that is {resource.status.value}.")


def _editable_resource(db: Session, resource_id: uuid.UUID) -> tuple[AcademyEvent, AcademyResource]:
    resource = get_resource(db, resource_id)
    event = get_event(db, resource.event_id)
    _require_editable_event(event)
    return event, resource


# --- Creation and editing -------------------------------------------------------------------------

def create_resource(
    db: Session,
    event_id: uuid.UUID,
    *,
    actor_id: uuid.UUID,
    title: str,
    resource_type: AcademyResourceType,
    visibility: AcademyResourceVisibility,
    url: str,
    session_id: uuid.UUID | None = None,
    description: str | None = None,
    sort_order: int = 0,
) -> AcademyResource:
    """Attach a DRAFT resource to the event, or to one of its sessions."""
    event = get_event(db, event_id)
    _require_editable_event(event)
    _require_session_of_event(db, event, session_id)

    resource = AcademyResource(
        event_id=event.id, session_id=session_id, title=_title(title), description=_description(description),
        resource_type=_resource_type(resource_type), visibility=_visibility(visibility), url=_url(url),
        sort_order=_sort_order(sort_order), status=AcademyResourceStatus.DRAFT, created_by_id=actor_id,
    )
    db.add(resource)
    return resource


def update_resource(
    db: Session,
    resource_id: uuid.UUID,
    *,
    title=_UNCHANGED,
    description=_UNCHANGED,
    resource_type=_UNCHANGED,
    visibility=_UNCHANGED,
    url=_UNCHANGED,
    sort_order=_UNCHANGED,
    session_id=_UNCHANGED,
) -> AcademyResource:
    """Edit a DRAFT or PUBLISHED resource in place; omitted fields are kept.
    ``session_id=None`` makes it event-level; the event itself never changes.
    Status changes only through publish / archive / restore."""
    event, resource = _editable_resource(db, resource_id)
    _require_status(resource, (AcademyResourceStatus.DRAFT, AcademyResourceStatus.PUBLISHED), "edit")

    if session_id is not _UNCHANGED:
        _require_session_of_event(db, event, session_id)
        resource.session_id = session_id
    if title is not _UNCHANGED:
        resource.title = _title(title)
    if description is not _UNCHANGED:
        resource.description = _description(description)
    if resource_type is not _UNCHANGED:
        resource.resource_type = _resource_type(resource_type)
    if visibility is not _UNCHANGED:
        resource.visibility = _visibility(visibility)
    if url is not _UNCHANGED:
        resource.url = _url(url)
    if sort_order is not _UNCHANGED:
        resource.sort_order = _sort_order(sort_order)
    db.add(resource)
    return resource


# --- Lifecycle ------------------------------------------------------------------------------------

def _transition(
    db: Session,
    resource_id: uuid.UUID,
    allowed: tuple[AcademyResourceStatus, ...],
    target: AcademyResourceStatus,
    action: str,
) -> AcademyResource:
    _, resource = _editable_resource(db, resource_id)
    _require_status(resource, allowed, action)
    resource.status = target
    db.add(resource)
    return resource


def publish_resource(db: Session, resource_id: uuid.UUID) -> AcademyResource:
    """DRAFT → PUBLISHED. Who then sees it follows its visibility (§11.4)."""
    return _transition(db, resource_id, (AcademyResourceStatus.DRAFT,), AcademyResourceStatus.PUBLISHED, "publish")


def archive_resource(db: Session, resource_id: uuid.UUID) -> AcademyResource:
    """DRAFT / PUBLISHED → ARCHIVED: hidden from everyone but admins, retained."""
    return _transition(db, resource_id, (AcademyResourceStatus.DRAFT, AcademyResourceStatus.PUBLISHED),
                       AcademyResourceStatus.ARCHIVED, "archive")


def restore_resource(db: Session, resource_id: uuid.UUID) -> AcademyResource:
    """ARCHIVED → DRAFT; it must be published again explicitly."""
    return _transition(db, resource_id, (AcademyResourceStatus.ARCHIVED,), AcademyResourceStatus.DRAFT, "restore")
