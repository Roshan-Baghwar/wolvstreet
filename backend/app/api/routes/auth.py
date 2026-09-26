import logging
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session

from app.core.deps import get_current_user, get_session
from app.core.security import create_access_token
from app.models import UserAccount
from app.schemas.auth import CurrentUserResponse, LoginRequest, TokenResponse
from app.services.identity import authenticate

router = APIRouter(prefix="/auth", tags=["auth"])

# Deliberately no POST /auth/register here. Accounts are provisioned via
# app/scripts/create_admin.py (or app/services/identity.py), run by someone
# who already has server access — not exposed as a public API endpoint.
#
# Login is identity-only: any active account may obtain a token. What that
# token may do is decided by role checks (app/core/deps.py) and, later, by
# product domains. Logout is client-side: tokens are stateless and expire.


def _login(email: str, password: str, session: Session) -> TokenResponse:
    user = authenticate(session, email, password)
    if user is None:
        logging.getLogger("wolvstreet.auth").warning("Login rejected")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    return TokenResponse(access_token=create_access_token(subject=str(user.id)))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, session: Session = Depends(get_session)) -> TokenResponse:
    return _login(payload.email, payload.password, session)


@router.post("/token", response_model=TokenResponse)
def oauth2_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(get_session),
) -> TokenResponse:
    return _login(form_data.username, form_data.password, session)


@router.get("/me", response_model=CurrentUserResponse)
def read_current_user(current_user: UserAccount = Depends(get_current_user)) -> CurrentUserResponse:
    return CurrentUserResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        status=current_user.status,
        roles=sorted(current_user.roles, key=lambda role: role.value),
    )
