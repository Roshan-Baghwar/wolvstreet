import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core.api_errors import AUTHENTICATION_REQUIRED, coded, coded_validation_error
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
    PasswordChangeRequest,
    PasswordResetCompletion,
    PasswordResetRequest,
    PasswordResetRequestAcceptedResponse,
    RegistrationAcceptedResponse,
    RegistrationRequest,
    RegistrationTermsResponse,
    VerificationResendAcceptedResponse,
    VerificationResendRequest,
)
from app.services.auth_sessions import ResolvedSession, SessionNotCreated, revoke_session_by_token
from app.services.credentials import PasswordRejected
from app.services.identity import (
    CurrentPasswordIncorrect,
    EmailVerificationFailed,
    EmailVerificationRequired,
    LoginRefused,
    PasswordChangeRefused,
    PasswordResetFailed,
    RegistrationError,
    apply_email_verification,
    apply_password_change,
    apply_password_reset,
    apply_password_reset_request,
    apply_registration,
    apply_verification_resend,
    establish_session,
    normalise_email,
    prepare_email_verification,
    prepare_password_change,
    prepare_password_reset,
    prepare_registration,
    verify_login,
)
from app.services.login_throttle import (
    record_email_verification_attempt,
    record_login_attempt,
    record_password_change_attempt,
    record_password_reset_attempt,
    record_password_reset_request_attempt,
    record_registration_attempt,
    record_verification_resend_attempt,
)

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()
logger = logging.getLogger("wolvstreet.auth")

# Public registration creates or restarts a PENDING_VERIFICATION identity only
# (D-17, D-53); it grants no role and no Academy/Lab/Floor/Mind participation,
# and verification activates an identity without signing it in (D-18).
# Administrators are still provisioned by app/scripts/create_admin.py, never
# through the API.
#
# Login is identity-only: any active, email-verified account may obtain a
# session. What that session may do is decided by role checks
# (app/core/deps.py) and by product domains. Sessions are established,
# consumed and ended only on the application host, app.wolvstreet.com (D-40);
# every state-changing request here has already passed the Origin and Fetch
# Metadata guard (app/core/request_security.py, D-44). Every response under
# /auth is Cache-Control: no-store.

# One code and one body for every cause of each of these answers, so neither
# reveals whether an account exists or what state it is in (Issue #94).
_INCORRECT_CREDENTIALS = coded("invalid_credentials", "Incorrect email or password.")
_VERIFICATION_FAILED = coded("verification_failed", "Invalid or expired verification link, or incorrect password.")
_LOGIN_RESPONSES = {
    401: {"model": CodedError, "description": "`invalid_credentials`: unknown identity, wrong password, suspended "
                                              "or deactivated (one answer)"},
    403: {"model": CodedError, "description": "`email_verification_required` (correct password, unverified identity), "
                                              "or `request_origin_rejected`"},
    429: {"model": CodedError, "description": "`login_throttled`; see `Retry-After`"},
}
_VERIFICATION_RESPONSES = {
    400: {"model": CodedError, "description": "`verification_failed`: unusable token, wrong or superseded password, "
                                              "or an identity that is not pending verification (one answer; nothing "
                                              "changed)"},
    429: {"model": CodedError, "description": "`email_verification_throttled`; see `Retry-After`"},
}
_PASSWORD_CHANGE_RESPONSES = {
    401: {"model": CodedError, "description": "`authentication_required`: no valid session, or the session ended or "
                                              "the identity changed during the change (nothing changed)"},
    403: {"model": CodedError, "description": "`current_password_incorrect`, or `request_origin_rejected`"},
    422: {"description": "Request shape (validation list), or `password_rejected`: the new password does not meet "
                          "the password policy"},
    429: {"model": CodedError, "description": "`password_change_throttled`; see `Retry-After`"},
}


def _require_application_host(request: Request) -> None:
    if not is_application_host(request, settings.app_host):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=REQUEST_ORIGIN_REJECTED)


_REGISTRATION_RESPONSES = {
    422: {"description": "Request shape (validation list), or `invalid_email`, `invalid_full_name`, "
                         "`consent_version_mismatch` (not the currently published versions, or none is published) or "
                         "`password_rejected`"},
    429: {"model": CodedError, "description": "`registration_throttled` (per client, never per address); "
                                              "see `Retry-After`"},
}


@router.get("/registration-terms", response_model=RegistrationTermsResponse,
            responses={503: {"model": CodedError, "description": "`registration_unavailable`: no Terms of Service or "
                                                                 "Privacy Policy version is published"}})
def read_registration_terms() -> RegistrationTermsResponse:
    """The currently published Terms of Service and Privacy Policy versions
    (D-20), which a registration must accept by sending them back exactly.
    Public and identity-free: version identifiers only, nothing else of the
    configuration. Fails closed while either is unpublished (C-21), so a
    registration form never looks usable when no registration can succeed."""
    if not (settings.TERMS_OF_SERVICE_VERSION and settings.PRIVACY_POLICY_VERSION):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=coded("registration_unavailable", "Registration is not available yet."),
        )
    return RegistrationTermsResponse(terms_of_service_version=settings.TERMS_OF_SERVICE_VERSION,
                                     privacy_policy_version=settings.PRIVACY_POLICY_VERSION)


@router.post("/register", response_model=RegistrationAcceptedResponse, status_code=status.HTTP_202_ACCEPTED,
             responses=_REGISTRATION_RESPONSES)
def register(payload: RegistrationRequest, request: Request,
             session: Session = Depends(get_session)) -> RegistrationAcceptedResponse:
    """Register, or restart a pending registration (D-17, D-53).

    The response is the same whether the address is new, belongs to a
    pending identity (whose candidate credential is then replaced, unless the
    verification-email abuse control refuses the restart) or to any other
    identity (left unchanged), so it cannot be used to discover accounts.

    1. The request is counted per client IP and committed in its own
       transaction before anything else (D-50 request-level limit); over the
       limit is 429, and no password is screened or hashed.
    2. The candidate password is screened and hashed with no transaction open.
    3. One short transaction on the identity row commits the identity change,
       the consent records and the verification-email intent together.

    No token is generated and no email is sent here (D-51, D-52.1).
    """
    decision = record_registration_attempt(session, client_ip=client_ip(request, settings.trusted_proxy_networks))
    session.commit()  # independent of everything that follows: a failure below cannot roll it back
    if not decision.allowed:
        logger.warning("Registration throttled")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "registration_throttled", "message": "Too many registration attempts. Try again later."},
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    try:
        prepared = prepare_registration(
            email=payload.email, password=payload.password, full_name=payload.full_name,
            accepted_terms_of_service_version=payload.accepted_terms_of_service_version,
            accepted_privacy_policy_version=payload.accepted_privacy_policy_version,
        )
    except RegistrationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=coded(exc.code, str(exc)))
    for attempt in (1, 2):
        try:
            apply_registration(session, prepared)
            session.commit()
            break
        except IntegrityError:
            # A concurrent registration claimed the address first: applying
            # again finds that identity and treats this request accordingly.
            # Failing again is not that race; nothing was changed.
            session.rollback()
            if attempt == 2:
                raise
    return RegistrationAcceptedResponse()


_RESEND_RESPONSES = {
    429: {"model": CodedError, "description": "`resend_verification_throttled` (per client, never per address); "
                                              "see `Retry-After`"},
}


@router.post("/resend-verification", response_model=VerificationResendAcceptedResponse,
             status_code=status.HTTP_202_ACCEPTED, responses=_RESEND_RESPONSES)
def resend_verification(payload: VerificationResendRequest, request: Request,
                        session: Session = Depends(get_session)) -> VerificationResendAcceptedResponse:
    """Ask for another verification email for a pending registration (D-48
    to D-50, D-52, D-53). Unauthenticated; creates no session and never
    changes the identity, its candidate credential or its pending deadline.

    The response is the same whether the address is unknown, belongs to an
    identity in any state, or the request merged into an unsent email,
    queued a new one or was refused by the per-identity cooldown or budget,
    so it cannot be used to discover accounts.

    1. The request is counted per client IP and committed in its own
       transaction before anything else (D-50 request-level limit); over the
       limit is 429.
    2. One short transaction on the identity row decides and commits any new
       verification-email intent.

    No token is generated and no email is sent here (D-51, D-52.1).
    """
    decision = record_verification_resend_attempt(session,
                                                  client_ip=client_ip(request, settings.trusted_proxy_networks))
    session.commit()  # independent of everything that follows: a failure below cannot roll it back
    if not decision.allowed:
        logger.warning("Verification resend throttled")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "resend_verification_throttled",
                    "message": "Too many requests. Try again later."},
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    apply_verification_resend(session, payload.email)
    session.commit()
    return VerificationResendAcceptedResponse()


@router.post("/verify-email", response_model=EmailVerificationResponse, responses=_VERIFICATION_RESPONSES)
def confirm_email(payload: EmailVerificationRequest, request: Request,
                  session: Session = Depends(get_session)) -> EmailVerificationResponse:
    """Activate a pending identity with both proofs (D-53): the verification
    token and the identity's current candidate password. Creates no session:
    the user then signs in (D-18).

    1. The attempt is counted and committed in its own transaction, before
       any verification (D-41 pattern); over the limit is 429.
    2. The token is read and the password verified with no transaction open.
    3. One short transaction on the identity row re-checks both, consumes the
       token and activates the identity.
    """
    decision = record_email_verification_attempt(session, client_ip=client_ip(request, settings.trusted_proxy_networks))
    session.commit()  # independent of everything that follows: a failure below cannot roll it back
    if not decision.allowed:
        logger.warning("Email verification throttled")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "email_verification_throttled",
                    "message": "Too many verification attempts. Try again later."},
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    try:
        prepared = prepare_email_verification(session, payload.token, payload.password)
        apply_email_verification(session, prepared)
        session.commit()
    except EmailVerificationFailed:
        session.rollback()
        logger.warning("Email verification rejected")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=_VERIFICATION_FAILED)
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
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail=coded("password_rejected", str(exc)))
    except PasswordChangeRefused:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=AUTHENTICATION_REQUIRED)
    try:
        issued = apply_password_change(session, prepared, current_session_id=session_id)
        session.commit()
    except PasswordChangeRefused:  # the session ended or the identity changed since verification
        session.rollback()
        logger.warning("Password change refused: identity or session changed during the change")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=AUTHENTICATION_REQUIRED)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    set_session_cookie(response, issued.token, absolute_expires_at=issued.absolute_expires_at)
    return response


_PASSWORD_RESET_FAILED = coded("password_reset_failed", "Invalid or expired password reset link.")
_PASSWORD_RESET_REQUEST_RESPONSES = {
    403: {"model": CodedError, "description": "`request_origin_rejected`"},
    429: {"model": CodedError, "description": "`password_reset_request_throttled` (per client, never per address); "
                                              "see `Retry-After`"},
}
_PASSWORD_RESET_RESPONSES = {
    400: {"model": CodedError, "description": "`password_reset_failed`: malformed, unknown, expired, consumed or "
                                              "superseded token, or an identity that is no longer active (one "
                                              "answer; nothing changed)"},
    403: {"model": CodedError, "description": "`request_origin_rejected`"},
    422: {"description": "Request shape (validation list), or `password_rejected`: the token is usable but the new "
                         "password does not meet the password policy (the token is not consumed)"},
    429: {"model": CodedError, "description": "`password_reset_throttled`; see `Retry-After`"},
}


@router.post("/password-reset/request", response_model=PasswordResetRequestAcceptedResponse,
             status_code=status.HTTP_202_ACCEPTED, responses=_PASSWORD_RESET_REQUEST_RESPONSES)
def request_password_reset(payload: PasswordResetRequest, request: Request,
                           session: Session = Depends(get_session)) -> PasswordResetRequestAcceptedResponse:
    """Ask for a password-reset email (D-10). Unauthenticated; creates no
    session and changes no identity.

    The response is the same whether the address is unknown, belongs to an
    identity in any state, or the request merged into an unsent email,
    queued a new one or was refused by the per-identity cooldown or budget,
    so it cannot be used to discover accounts. Only an ACTIVE, verified
    identity is ever emailed.

    1. The request is counted per client IP and committed in its own
       transaction before anything else (D-41 pattern); over the limit is 429.
    2. One short transaction on the identity row decides and commits any new
       password-reset intent.

    No token is generated and no email is sent here (D-52.1).
    """
    _require_application_host(request)
    decision = record_password_reset_request_attempt(session,
                                                     client_ip=client_ip(request, settings.trusted_proxy_networks))
    session.commit()  # independent of everything that follows: a failure below cannot roll it back
    if not decision.allowed:
        logger.warning("Password reset request throttled")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "password_reset_request_throttled", "message": "Too many requests. Try again later."},
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    apply_password_reset_request(session, payload.email)
    session.commit()
    return PasswordResetRequestAcceptedResponse()


# A token over the schema bound is a malformed token: the same 400 as any
# other, not the validation list (Issue #136). Only when it is the request's
# sole error; a missing or non-string token, or any other error, stays 422.
coded_validation_error(f"{settings.API_V1_PREFIX}{router.prefix}/password-reset/complete", ("body", "token"),
                       "string_too_long", status.HTTP_400_BAD_REQUEST, _PASSWORD_RESET_FAILED)


@router.post("/password-reset/complete", status_code=status.HTTP_204_NO_CONTENT, response_class=Response,
             responses=_PASSWORD_RESET_RESPONSES)
def complete_password_reset(payload: PasswordResetCompletion, request: Request,
                            session: Session = Depends(get_session)) -> Response:
    """Set a new password with a reset token (D-10). On success every session
    of the identity is revoked, this browser's session cookie is cleared, no
    session is created and the body is empty: the person signs in with the
    new password.

    1. The attempt is counted per client IP and committed in its own
       transaction, before the token is read (D-41 pattern); over the limit
       is 429.
    2. The token is checked, then the new password screened and hashed with
       no transaction open.
    3. One short transaction on the identity row re-checks both, consumes the
       token, stores the credential and revokes every session.
    """
    _require_application_host(request)
    decision = record_password_reset_attempt(session, client_ip=client_ip(request, settings.trusted_proxy_networks))
    session.commit()  # independent of everything that follows: a failure below cannot roll it back
    if not decision.allowed:
        logger.warning("Password reset throttled")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "password_reset_throttled", "message": "Too many attempts. Try again later."},
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    try:
        prepared = prepare_password_reset(session, payload.token, payload.new_password)
        apply_password_reset(session, prepared)
        session.commit()
    except PasswordResetFailed:
        session.rollback()
        logger.warning("Password reset rejected")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=_PASSWORD_RESET_FAILED)
    except PasswordRejected as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail=coded("password_rejected", str(exc)))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookie(response)
    return response


@router.get("/me", response_model=CurrentUserResponse,
            responses={401: {"model": CodedError, "description": "`authentication_required`: no valid session"}})
def read_current_user(resolved: ResolvedSession = Depends(current_session)) -> CurrentUserResponse:
    user = resolved.user
    return CurrentUserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        status=user.status,
        roles=sorted(resolved.roles, key=lambda role: role.value),
    )
