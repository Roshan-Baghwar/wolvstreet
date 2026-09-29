import uuid
from typing import Callable, Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session, create_engine

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.models import IdentityRole, UserAccount

settings = get_settings()
engine = create_engine(settings.DATABASE_URL, echo=False, pool_pre_ping=True)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token")


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


# Request pipeline: authentication -> active UserAccount -> platform role
# -> domain access. This module owns the first three steps only:
#
#   get_current_user        who is this? (valid token, ACTIVE, verified) 401
#   require_role(r)         holds platform role r                         403
#   require_any_role(*rs)   holds at least one of rs                      403
#   get_current_admin       holds ADMIN                                   403
#
# Roles are platform-level and not hierarchical (ADMIN does not imply STAFF
# or MENTOR). None of them means membership of a product: Academy, Lab,
# Floor and Mind access is decided by each domain's own access module
# (layered after these dependencies), never here. See
# docs/authorization-boundaries.md.


def get_current_user(
    token: str = Depends(oauth2_scheme),
    session: Session = Depends(get_session),
) -> UserAccount:
    """Resolve the bearer token to an active, email-verified identity, or 401."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    subject = decode_access_token(token)
    if subject is None:
        raise unauthorized
    try:
        user_id = uuid.UUID(subject)
    except ValueError:
        raise unauthorized
    user = session.get(UserAccount, user_id)
    if user is None or not user.can_authenticate:
        raise unauthorized
    return user


require_authenticated_user = get_current_user


def _forbidden() -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this resource.")


def require_any_role(*roles: IdentityRole) -> Callable[..., UserAccount]:
    """Dependency factory: the authenticated user must hold at least one of ``roles``."""
    if not roles:
        raise ValueError("require_any_role needs at least one role.")
    allowed = frozenset(roles)

    def dependency(user: UserAccount = Depends(get_current_user)) -> UserAccount:
        if allowed.isdisjoint(user.roles):
            raise _forbidden()
        return user

    dependency.__name__ = "require_any_role_" + "_".join(sorted(role.value for role in allowed))
    return dependency


def require_role(role: IdentityRole) -> Callable[..., UserAccount]:
    """Dependency factory: the authenticated user must hold ``role``."""
    return require_any_role(role)


def get_current_admin(user: UserAccount = Depends(get_current_user)) -> UserAccount:
    """Administrative access: an authenticated user holding the ADMIN role."""
    if IdentityRole.ADMIN not in user.roles:
        raise _forbidden()
    return user
