from contextlib import asynccontextmanager
import logging
import traceback

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import academy_admin, academy_participant, academy_public, auth, health, identity_admin
from app.core.api_errors import INTERNAL_ERROR, request_validation_error
from app.core.config import get_settings
from app.core.request_security import RequestOriginGuard

settings = get_settings()
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger("wolvstreet")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("WOLVSTREET API starting environment=%s", settings.ENVIRONMENT)
    yield
    logger.info("WOLVSTREET API stopped")


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)
app.add_exception_handler(RequestValidationError, request_validation_error)


@app.middleware("http")
async def safe_server_errors(request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        # Do not log exception messages/SQL parameters, request bodies or auth headers.
        frames = [(frame.filename, frame.lineno, frame.name) for frame in traceback.extract_tb(exc.__traceback__)]
        logger.error("Unhandled request failure type=%s frames=%s", type(exc).__name__, frames)
        return JSONResponse({"detail": INTERNAL_ERROR}, status_code=500)

# The browser API is same-origin /api/v1 on each host (D-14, D-40): no CORS.
# The Origin / Fetch Metadata guard runs before routing (D-44); the host check,
# when configured, runs before it.
app.add_middleware(RequestOriginGuard, app_origin=settings.APP_ORIGIN, api_prefix=settings.API_V1_PREFIX)
if settings.trusted_hosts_list:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts_list)

app.include_router(health.router, prefix=settings.API_V1_PREFIX)
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(academy_public.router, prefix=settings.API_V1_PREFIX)
app.include_router(academy_participant.router, prefix=settings.API_V1_PREFIX)
app.include_router(academy_admin.router, prefix=settings.API_V1_PREFIX)
app.include_router(identity_admin.router, prefix=settings.API_V1_PREFIX)


@app.get("/")
def root() -> dict:
    return {"name": settings.APP_NAME, "status": "running"}
