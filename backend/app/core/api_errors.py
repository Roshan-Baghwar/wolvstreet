"""The browser-facing error contract (Issue #94).

Every deliberate error answer is ``{"detail": {"code": ..., "message": ...}}``:
the browser branches on the HTTP status and the stable lower_snake_case
``code``, never on ``message``, which is display text and may change. A code
never says whether an account exists or what state it is in: an answer that
must be indistinguishable across causes (failed sign-in, failed verification)
has one code and one body for all of them.

Two answers keep another shape: request-schema validation (FastAPI's list,
sanitized below) and ``TrustedHostMiddleware``'s plain-text 400.

A route may claim one specific schema error as part of a coded answer
(``coded_validation_error``): when that error is the request's only one, the
route's coded answer is returned instead of the list. Password-reset
completion uses this so that a token over its schema bound fails exactly like
any other malformed token (Issue #136).
"""
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse


def coded(code: str, message: str) -> dict:
    """The ``detail`` of a coded error."""
    return {"code": code, "message": message}


AUTHENTICATION_REQUIRED = coded("authentication_required", "Authentication required.")
FORBIDDEN = coded("forbidden", "You do not have access to this resource.")
INTERNAL_ERROR = coded("internal_error", "An unexpected server error occurred. Please try again.")

# (path, loc, error type) → (status, coded detail); see coded_validation_error.
_CODED_VALIDATION_ERRORS: dict[tuple[str, tuple, str], tuple[int, dict]] = {}


def coded_validation_error(path: str, loc: tuple, error_type: str, status_code: int, detail: dict) -> None:
    """Answer ``status_code`` with ``detail`` instead of the 422 list when a
    request to ``path`` fails validation with exactly one error, of
    ``error_type`` at ``loc``. Any other error, or more than one, keeps the
    422 list."""
    _CODED_VALIDATION_ERRORS[(path, tuple(loc), error_type)] = (status_code, detail)


# Kept from each request-validation error. ``input`` (the submitted value --
# a password, for one) and ``ctx`` are never returned.
_VALIDATION_ERROR_FIELDS = ("type", "loc", "msg")


async def request_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's 422 list, without echoing what was submitted, or a route's
    coded answer for the one error it claimed."""
    if len(exc.errors()) == 1:
        [error] = exc.errors()
        coded_answer = _CODED_VALIDATION_ERRORS.get((request.url.path, tuple(error["loc"]), error["type"]))
        if coded_answer is not None:
            status_code, detail = coded_answer
            return JSONResponse({"detail": detail}, status_code=status_code)
    errors = [{key: error[key] for key in _VALIDATION_ERROR_FIELDS if key in error} for error in exc.errors()]
    return JSONResponse({"detail": jsonable_encoder(errors)}, status_code=422)
