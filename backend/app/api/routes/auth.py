from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.core.deps import get_current_admin, get_session
from app.core.security import create_access_token, verify_password
from app.models import AdminUser
from app.schemas.auth import AdminProfileResponse, LoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])

# Deliberately no POST /auth/register here. Admin accounts are created via
# the seed script (app/scripts/create_admin.py), run by someone who already
# has server access — not exposed as a public API endpoint.


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, session: Session = Depends(get_session)) -> TokenResponse:
    admin = session.exec(select(AdminUser).where(AdminUser.email == payload.email)).first()
    if admin is None or not admin.is_active or not verify_password(payload.password, admin.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    token = create_access_token(subject=str(admin.id))
    return TokenResponse(access_token=token)


@router.get("/me", response_model=AdminProfileResponse)
def read_current_admin(current_admin: AdminUser = Depends(get_current_admin)) -> AdminProfileResponse:
    return AdminProfileResponse(email=current_admin.email, full_name=current_admin.full_name)