import uuid
from typing import Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session, create_engine

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.models import AdminUser

settings = get_settings()
engine = create_engine(settings.DATABASE_URL, echo=False, pool_pre_ping=True)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token")


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


def get_current_admin(
    token: str = Depends(oauth2_scheme),
    session: Session = Depends(get_session),
) -> AdminUser:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    subject = decode_access_token(token)
    if subject is None:
        raise unauthorized
    try:
        admin_id = uuid.UUID(subject)
    except ValueError:
        raise unauthorized
    admin = session.get(AdminUser, admin_id)
    if admin is None or not admin.is_active:
        raise unauthorized
    return admin
