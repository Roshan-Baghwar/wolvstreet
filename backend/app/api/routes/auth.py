import logging
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlmodel import Session

from app.core.deps import get_current_user, get_session
from app.core.security import create_access_token
from app.models import UserAccount
from app.schemas.auth import (
    CurrentUserResponse,
    EmailVerificationRequest,
    EmailVerificationResponse,
    LoginRequest,
    RegistrationAcceptedResponse,
    RegistrationRequest,
    TokenResponse,
)
from app.services.identity import EmailVerificationFailed, RegistrationError, authenticate, register_account, verify_email

router = APIRouter(prefix="/auth", tags=["auth"])

# Public registration creates a PENDING_VERIFICATION identity only; it grants no
# role and no Academy/Lab/Floor/Mind participation. Administrators are
# still provisioned by app/scripts/create_admin.py, never through the API.
#
# Login is identity-only: any active, email-verified account may obtain a
# token. What that token may do is decided by role checks (app/core/deps.py)
# and by product domains. Logout is client-side: tokens are stateless and expire.


@router.post("/register", response_model=RegistrationAcceptedResponse, status_code=status.HTTP_202_ACCEPTED)
def register(payload: RegistrationRequest, session: Session = Depends(get_session)) -> RegistrationAcceptedResponse:
    """The response is the same whether or not the address already has an
    account, so it cannot be used to discover accounts."""
    try:
        # The returned verification token is the hand-off point for the future
        # email-delivery task. It is never returned, logged or stored in plaintext.
        register_account(session, email=payload.email, password=payload.password, full_name=payload.full_name)
        session.commit()
    except RegistrationError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))
    except IntegrityError:
        # A concurrent registration claimed the address first: answer as for any existing address.
        session.rollback()
    return RegistrationAcceptedResponse()


@router.post("/verify-email", response_model=EmailVerificationResponse)
def confirm_email(payload: EmailVerificationRequest, session: Session = Depends(get_session)) -> EmailVerificationResponse:
    try:
        verify_email(session, payload.token)
        session.commit()
    except EmailVerificationFailed:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification token")
    return EmailVerificationResponse()


def _login(email: str, password: str, session: Session) -> TokenResponse:
    user = authenticate(session, email, password)
    if user is None:
        logging.getLogger("wolvstreet.auth").warning("Login rejected")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    try:
        # Persists a credential upgrade (bcrypt -> Argon2id) staged by authenticate.
        session.commit()
    except SQLAlchemyError:
        session.rollback()  # the upgrade is retried on the next sign-in
        logging.getLogger("wolvstreet.auth").warning("Credential upgrade not persisted")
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
