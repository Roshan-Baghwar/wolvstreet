from typing import Callable, Generator, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyCookie
from sqlmodel import Session, create_engine

from app.core.api_errors import AUTHENTICATION_REQUIRED, FORBIDDEN
from app.core.config import get_settings
from app.core.request_security import is_application_host
from app.core.session_cookie import SESSION_COOKIE_NAME
from app.core.time import utc_now_naive
from app.models import IdentityRole, UserAccount
from app.services.auth_sessions import ResolvedSession, renew_session, renewal_due, resolve_session

settings = get_settings()
engine = create_engine(settings.DATABASE_URL, echo=False, pool_pre_ping=True)

# Documents the cookie in OpenAPI and reads it; absence is answered below.
session_cookie = APIKeyCookie(
    name=SESSION_COOKIE_NAME, auto_error=False, scheme_name="SessionCookie",
    description="Layer 1 browser session, set by POST /auth/login on the application origin. "
                "HttpOnly: browsers send it automatically on same-origin requests.",
)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


# Request pipeline: authentication -> active UserAccount -> platform role
# -> domain access. This module owns the first three steps only:
#
#   current_session         valid session cookie, ACTIVE, verified        401
#   get_current_user        its identity (for handlers and domain checks)  401
#   require_role(r)         holds platform role r                          403
#   require_any_role(*rs)   holds at least one of rs                       403
#   get_current_admin       holds ADMIN                                    403
#
# Roles are platform-level and not hierarchical (ADMIN does not imply STAFF
# or MENTOR). None of them means membership of a product: Academy, Lab,
# Floor and Mind access is decided by each domain's own access module
# (layered after these dependencies), never here. See
# docs/authorization-boundaries.md.
#
# Role checks use ResolvedSession.roles -- the roles read in the same
# statement that proved the session valid (D-36) -- never a later reload of
# UserAccount.roles.


def _unauthenticated() -> HTTPException:
    # Never clears the cookie: only explicit logout does (D-40). A 401 for an
    # older request must not destroy a cookie a newer login set in another tab.
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=AUTHENTICATION_REQUIRED)


def _commit_keeping_snapshot(db: Session) -> None:
    """Commit without expiring loaded objects, so the request keeps working
    with the identity exactly as resolved -- the snapshot its roles came from
    -- instead of lazily reloading a later state."""
    expire_on_commit = db.expire_on_commit
    db.expire_on_commit = False
    try:
        db.commit()
    finally:
        db.expire_on_commit = expire_on_commit


def current_session(
    request: Request,
    token: Optional[str] = Depends(session_cookie),
    db: Session = Depends(get_session),
) -> ResolvedSession:
    """The request's valid Layer 1 session, or 401.

    Only on the application host (D-40). A resolved session is authenticated
    activity (D-35) -- even if authorization then answers 403 -- so renewal
    (D-37: at most every five minutes, one conditional UPDATE) is committed
    here, in its own short transaction, before the handler runs.
    """
    if token is None or not is_application_host(request, settings.app_host):
        raise _unauthenticated()
    now = utc_now_naive()
    resolved = resolve_session(db, token, now=now)
    if resolved is None:
        raise _unauthenticated()
    if renewal_due(resolved.auth_session, now=now):
        renew_session(db, resolved.auth_session.id, now=now)
        _commit_keeping_snapshot(db)
    return resolved


def get_current_user(resolved: ResolvedSession = Depends(current_session)) -> UserAccount:
    """The authenticated identity. Authorize with ``ResolvedSession.roles``
    (the role dependencies below), not with this object's ``roles``."""
    return resolved.user


require_authenticated_user = get_current_user


def _forbidden() -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=FORBIDDEN)


def require_any_role(*roles: IdentityRole) -> Callable[..., UserAccount]:
    """Dependency factory: the authenticated user must hold at least one of ``roles``."""
    if not roles:
        raise ValueError("require_any_role needs at least one role.")
    allowed = frozenset(roles)

    def dependency(resolved: ResolvedSession = Depends(current_session)) -> UserAccount:
        if allowed.isdisjoint(resolved.roles):
            raise _forbidden()
        return resolved.user

    dependency.__name__ = "require_any_role_" + "_".join(sorted(role.value for role in allowed))
    return dependency


def require_role(role: IdentityRole) -> Callable[..., UserAccount]:
    """Dependency factory: the authenticated user must hold ``role``."""
    return require_any_role(role)


def get_current_admin(resolved: ResolvedSession = Depends(current_session)) -> UserAccount:
    """Administrative access: an authenticated user holding the ADMIN role."""
    if IdentityRole.ADMIN not in resolved.roles:
        raise _forbidden()
    return resolved.user
