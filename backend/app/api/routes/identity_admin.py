"""ADMIN identity lifecycle API (G-3A, Issue #140; architecture §5.4, §5.6, §8.1).

An ADMIN finds an identity by its exact address, reads it, and suspends or
restores it. Deactivation is not offered (D1), nor any action on an identity
that holds ADMIN (D2) or on the acting ADMIN itself (D3). Every route is
ADMIN-only (``get_current_admin``); state-changing ones are POST and have
passed the Origin / Fetch Metadata guard (D-44). Answers carry the session
cookie's ``Cache-Control: no-store``.

The services decide (app/services/identity.py): the transition, its session
and reset-proof revocation, and the guards, all in one transaction under the
identity row locks, with the acting identity and the request's session
re-checked there. A refused action changes nothing. A stale or repeated
action is 409 ``identity_invalid_transition``, never a silent success (D6).

A committed action writes one structured log line with the actor's and the
target's ids and the states, never an address or secret (D5). It is an
application log, not a durable audit trail.
"""
import logging
import uuid
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.core.api_errors import AUTHENTICATION_REQUIRED, FORBIDDEN, coded
from app.core.deps import current_session, get_current_admin, get_session
from app.models import AccountStatus, UserAccount
from app.schemas.auth import CodedError
from app.schemas.identity_admin import AdminIdentity, IdentityLookupRequest
from app.services.auth_sessions import ResolvedSession
from app.services.identity import (
    ActingIdentityNotActive,
    ActingIdentityNotAdmin,
    AdminLifecycleRefused,
    AdminTargetRefused,
    IdentityNotFound,
    IdentityTransitionError,
    SelfTargetRefused,
    admin_restore_identity,
    admin_suspend_identity,
    find_user_by_email,
    roles_of,
)

router = APIRouter(prefix="/admin/identities", tags=["identity-admin"])
logger = logging.getLogger("wolvstreet.identity_admin")

_IDENTITY_NOT_FOUND = coded("identity_not_found", "Identity not found.")
_INVALID_TRANSITION = coded("identity_invalid_transition",
                            "The identity is not in a state this action applies to. Reload it and try again.")
_SELF_TARGET = coded("identity_self_target", "You cannot change your own account's status.")
_ADMIN_TARGET = coded("identity_admin_target", "This action is not available for an administrator's account.")

_READ_RESPONSES = {
    401: {"model": CodedError, "description": "`authentication_required`"},
    403: {"model": CodedError, "description": "`forbidden` (not an ADMIN), or `request_origin_rejected`"},
    404: {"model": CodedError, "description": "`identity_not_found`"},
}
_ACTION_RESPONSES = {
    **_READ_RESPONSES,
    401: {"model": CodedError, "description": "`authentication_required`, also when the acting identity stopped "
                                              "being ACTIVE, or the request's session was revoked, before the "
                                              "action applied (nothing changed)"},
    403: {"model": CodedError, "description": "`forbidden` (not an ADMIN, also when ADMIN was removed before the "
                                              "action applied; nothing changed), or `request_origin_rejected`"},
    409: {"model": CodedError, "description": "`identity_invalid_transition` (the identity is not in the action's "
                                              "source state: stale or repeated), `identity_self_target` or "
                                              "`identity_admin_target`; nothing changed"},
}

# (refusal, HTTP status, detail)
_REFUSALS: tuple[tuple[type[Exception], int, dict], ...] = (
    (ActingIdentityNotActive, status.HTTP_401_UNAUTHORIZED, AUTHENTICATION_REQUIRED),
    (ActingIdentityNotAdmin, status.HTTP_403_FORBIDDEN, FORBIDDEN),
    (IdentityNotFound, status.HTTP_404_NOT_FOUND, _IDENTITY_NOT_FOUND),
    (SelfTargetRefused, status.HTTP_409_CONFLICT, _SELF_TARGET),
    (AdminTargetRefused, status.HTTP_409_CONFLICT, _ADMIN_TARGET),
    (IdentityTransitionError, status.HTTP_409_CONFLICT, _INVALID_TRANSITION),
)


def _admin_identity(session: Session, user: UserAccount) -> AdminIdentity:
    return AdminIdentity(
        id=user.id, email=user.email, full_name=user.full_name, status=user.status,
        roles=sorted(roles_of(session, user.id), key=lambda role: role.value),
        email_verified_at=user.email_verified_at, created_at=user.created_at, updated_at=user.updated_at,
    )


@router.post("/lookup", response_model=AdminIdentity, responses=_READ_RESPONSES)
def lookup_identity(payload: IdentityLookupRequest, admin: UserAccount = Depends(get_current_admin),
                    session: Session = Depends(get_session)) -> AdminIdentity:
    """The identity with exactly this address (trimmed, case-insensitive), in
    any state. POST so the address never appears in a URL or access log."""
    user = find_user_by_email(session, payload.email)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_IDENTITY_NOT_FOUND)
    return _admin_identity(session, user)


@router.get("/{identity_id}", response_model=AdminIdentity, responses=_READ_RESPONSES)
def read_identity(identity_id: uuid.UUID, admin: UserAccount = Depends(get_current_admin),
                  session: Session = Depends(get_session)) -> AdminIdentity:
    user = session.get(UserAccount, identity_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_IDENTITY_NOT_FOUND)
    return _admin_identity(session, user)


def _act(session: Session, resolved: ResolvedSession, identity_id: uuid.UUID, action: str, apply: Callable,
         source: AccountStatus, target: AccountStatus) -> AdminIdentity:
    actor_id = resolved.user.id
    try:
        user = apply(session, actor_id=actor_id, actor_session_id=resolved.auth_session.id, target_id=identity_id)
        session.commit()
    except (AdminLifecycleRefused, IdentityTransitionError) as exc:
        session.rollback()
        for refusal, status_code, detail in _REFUSALS:
            if isinstance(exc, refusal):
                raise HTTPException(status_code=status_code, detail=detail) from None
        raise
    logger.info("identity.lifecycle action=%s actor=%s target=%s from=%s to=%s",
                action, actor_id, identity_id, source.value, target.value)
    session.refresh(user)
    return _admin_identity(session, user)


@router.post("/{identity_id}/suspend", response_model=AdminIdentity, responses=_ACTION_RESPONSES)
def suspend(identity_id: uuid.UUID, admin: UserAccount = Depends(get_current_admin),
            resolved: ResolvedSession = Depends(current_session),
            session: Session = Depends(get_session)) -> AdminIdentity:
    """ACTIVE -> SUSPENDED. Every session of the identity is revoked and every
    outstanding password-reset link invalidated, in the same transaction.
    Roles, consent and product participation are unchanged."""
    return _act(session, resolved, identity_id, "suspend", admin_suspend_identity,
                AccountStatus.ACTIVE, AccountStatus.SUSPENDED)


@router.post("/{identity_id}/restore", response_model=AdminIdentity, responses=_ACTION_RESPONSES)
def restore(identity_id: uuid.UUID, admin: UserAccount = Depends(get_current_admin),
            resolved: ResolvedSession = Depends(current_session),
            session: Session = Depends(get_session)) -> AdminIdentity:
    """SUSPENDED -> ACTIVE. Revoked sessions stay revoked and no reset link
    returns: the person signs in again."""
    return _act(session, resolved, identity_id, "restore", admin_restore_identity,
                AccountStatus.SUSPENDED, AccountStatus.ACTIVE)
