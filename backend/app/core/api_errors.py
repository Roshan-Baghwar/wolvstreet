"""The browser-facing error contract (Issue #94).

Every deliberate error answer is ``{"detail": {"code": ..., "message": ...}}``:
the browser branches on the HTTP status and the stable lower_snake_case
``code``, never on ``message``, which is display text and may change. A code
never says whether an account exists or what state it is in: an answer that
must be indistinguishable across causes (failed sign-in, failed verification)
has one code and one body for all of them.

Two answers keep another shape: request-schema validation (FastAPI's list,
sanitized below) and ``TrustedHostMiddleware``'s plain-text 400.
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

# Kept from each request-validation error. ``input`` (the submitted value --
# a password, for one) and ``ctx`` are never returned.
_VALIDATION_ERROR_FIELDS = ("type", "loc", "msg")


async def request_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's 422 list, without echoing what was submitted."""
    errors = [{key: error[key] for key in _VALIDATION_ERROR_FIELDS if key in error} for error in exc.errors()]
    return JSONResponse({"detail": jsonable_encoder(errors)}, status_code=422)
