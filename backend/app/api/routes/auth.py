import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core.client_ip import client_ip
from app.core.config import get_settings
from app.core.deps import current_session, get_session, session_cookie
from app.core.request_security import REQUEST_ORIGIN_REJECTED, is_application_host
from app.core.session_cookie import clear_session_cookie, set_session_cookie
from app.models import SessionRevocationReason
from app.schemas.auth import (
    CodedError,
    CurrentUserResponse,
    EmailVerificationRequest,
    EmailVerificationResponse,
    LoginRequest,
    MessageError,
    PasswordChangeRequest,
    RegistrationAcceptedResponse,
    RegistrationRequest,
)
from app.services.auth_sessions import ResolvedSession, SessionNotCreated, revoke_session_by_token
from app.services.credentials import PasswordRejected
from app.services.identity import (
    CurrentPasswordIncorrect,
    EmailVerificationFailed,
    EmailVerificationRequired,
    LoginRefused,
    PasswordChangeRefused,
    RegistrationError,
    apply_password_change,
    establish_session,
    normalise_email,
    prepare_password_change,
    register_account,
    verify_email,
    verify_login,
)
from app.services.login_throttle import record_login_attempt, record_password_change_attempt

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()
logger = logging.getLogger("wolvstreet.auth")

# Public registration creates a PENDING_VERIFICATION identity only; it grants no
# role and no Academy/Lab/Floor/Mind participation. Administrators are
# still provisioned by app/scripts/create_admin.py, never through the API.
#
# Login is identity-only: any active, email-verified account may obtain a
# session. What that session may do is decided by role checks
# (app/core/deps.py) and by product domains. Sessions are established,
# consumed and ended only on the application host, app.wolvstreet.com (D-40);
# every state-changing request here has already passed the Origin and Fetch
# Metadata guard (app/core/request_security.py, D-44). Every response under
# /auth is Cache-Control: no-store.

_INCORRECT_CREDENTIALS = "Incorrect email or password"
_AUTHENTICATION_REQUIRED = "Authentication required."  # the answer of current_session (app/core/deps.py)
_LOGIN_RESPONSES = {
    401: {"model": MessageError, "description": "Unknown identity, wrong password, suspended or deactivated (one answer)"},
    403: {"model": CodedError, "description": "`email_verification_required` (correct password, unverified identity), "
                                              "or `request_origin_rejected`"},
    429: {"model": CodedError, "description": "`login_throttled`; see `Retry-After`"},
}
_PASSWORD_CHANGE_RESPONSES = {
    401: {"model": MessageError, "description": "No valid session, or the session ended or the identity changed "
                                                "during the change (nothing changed)"},
    403: {"model": CodedError, "description": "`current_password_incorrect`, or `request_origin_rejected`"},
    422: {"description": "Request shape, or the new password does not meet the password policy"},
    429: {"model": CodedError, "description": "`password_change_throttled`; see `Retry-After`"},
}


def _require_application_host(request: Request) -> None:
    if not is_application_host(request, settings.app_host):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=REQUEST_ORIGIN_REJECTED)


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


@router.post("/login", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, responses=_LOGIN_RESPONSES)
def login(payload: LoginRequest, request: Request, session: Session = Depends(get_session)) -> Response:
    """Sign in with email and password; on success the session cookie is set
    (``__Host-wolvstreet_session``) and the body is empty.

    1. The attempt is counted and committed in its own transaction, before
       the password is verified (D-41); over the limit is 429.
    2. Argon2id verification runs with no transaction open.
    3. One short transaction on the identity row creates the session (D-39).
    4. Only after that commit is the cookie set.
    """
    _require_application_host(request)
    identifier = normalise_email(payload.email)
    decision = record_login_attempt(session, client_ip=client_ip(request, settings.trusted_proxy_networks),
                                    identifier=identifier)
    session.commit()  # independent of everything that follows: a failure below cannot roll it back
    if not decision.allowed:
        logger.warning("Login throttled")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "login_throttled", "message": "Too many sign-in attempts. Try again later."},
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    try:
        verified = verify_login(session, identifier, payload.password)
    except EmailVerificationRequired:
        logger.warning("Login refused: email verification required")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "email_verification_required",
                    "message": "Verify your email address before signing in."},
        )
    except LoginRefused:
        logger.warning("Login rejected")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INCORRECT_CREDENTIALS)
    try:
        issued = establish_session(session, verified)
        session.commit()
    except SessionNotCreated:  # the identity or its credential changed since verification
        session.rollback()
        logger.warning("Login rejected: identity changed during sign-in")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_INCORRECT_CREDENTIALS)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    set_session_cookie(response, issued.token, absolute_expires_at=issued.absolute_expires_at)
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response,
             responses={403: {"model": CodedError, "description": "`request_origin_rejected`"}})
def logout(request: Request, token: Optional[str] = Depends(session_cookie),
           session: Session = Depends(get_session)) -> Response:
    """Sign out: revoke the presented session, whatever its state, and clear
    the cookie. Idempotent: 204 even without a cookie, or with an unknown,
    expired or already revoked one."""
    _require_application_host(request)
    if token is not None and revoke_session_by_token(session, token, SessionRevocationReason.LOGOUT):
        session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookie(response)
    return response


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT, response_class=Response,
             responses=_PASSWORD_CHANGE_RESPONSES)
def change_password(payload: PasswordChangeRequest, resolved: ResolvedSession = Depends(current_session),
                    session: Session = Depends(get_session)) -> Response:
    """Change the signed-in identity's password. On success every session of
    the identity is revoked, this browser receives a new session cookie and
    the body is empty; other browsers must sign in again (D-29).

    1. The current-password check is counted and committed in its own
       transaction, before any verification (D-41 pattern); over the limit
       is 429.
    2. The current password is verified, and the new one screened and hashed,
       with no transaction open.
    3. One short transaction on the identity row stores the credential,
       revokes every session and creates one new session (D-36).
    4. Only after that commit is the cookie set.
    """
    user_id, session_id = resolved.user.id, resolved.auth_session.id
    decision = record_password_change_attempt(session, user_id=user_id)
    session.commit()  # independent of everything that follows: a failure below cannot roll it back
    if not decision.allowed:
        logger.warning("Password change throttled")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "password_change_throttled",
                    "message": "Too many password change attempts. Try again later."},
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    try:
        prepared = prepare_password_change(session, user_id, payload.current_password, payload.new_password)
    except CurrentPasswordIncorrect:
        logger.warning("Password change rejected: current password incorrect")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "current_password_incorrect", "message": "The current password is incorrect."},
        )
    except PasswordRejected as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))
    except PasswordChangeRefused:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_AUTHENTICATION_REQUIRED)
    try:
        issued = apply_password_change(session, prepared, current_session_id=session_id)
        session.commit()
    except PasswordChangeRefused:  # the session ended or the identity changed since verification
        session.rollback()
        logger.warning("Password change refused: identity or session changed during the change")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_AUTHENTICATION_REQUIRED)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    set_session_cookie(response, issued.token, absolute_expires_at=issued.absolute_expires_at)
    return response


@router.get("/me", response_model=CurrentUserResponse,
            responses={401: {"model": MessageError, "description": "No valid session"}})
def read_current_user(resolved: ResolvedSession = Depends(current_session)) -> CurrentUserResponse:
    user = resolved.user
    return CurrentUserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        status=user.status,
        roles=sorted(resolved.roles, key=lambda role: role.value),
    )
