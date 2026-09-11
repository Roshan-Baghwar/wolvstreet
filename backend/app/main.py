from contextlib import asynccontextmanager
import logging
import os
import traceback

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    admin, auth, cohorts, consents, enrollments, finance, gateway, health, payments, products, students,
    subscriptions, waitlist, webhooks, evaluations, rewards, leads, academy_operations,
    operations, evaluation_workspace, admission_appointments, lab_memberships, legacy_archive, academy_lifecycle,
    academy_billing,
)
from app.core.config import get_settings

settings = get_settings()
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger("academy")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.ENVIRONMENT in {"staging", "production"}:
        root = settings.consent_storage_path
        if not root.is_dir() or not os.access(root, os.R_OK | os.W_OK | os.X_OK):
            raise RuntimeError("Consent storage must be provisioned as a readable/writable persistent directory before startup.")
    logger.info("Academy API starting environment=%s", settings.ENVIRONMENT)
    yield
    logger.info("Academy API stopped")


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)


@app.middleware("http")
async def safe_server_errors(request, call_next):
    try:
        response = await call_next(request)
        if request.url.path.endswith("/webhooks/razorpay") and response.status_code >= 400:
            logger.warning("Webhook rejected status=%s", response.status_code)
        return response
    except Exception as exc:
        # Do not log exception messages/SQL parameters, request bodies or auth headers.
        frames = [(frame.filename, frame.lineno, frame.name) for frame in traceback.extract_tb(exc.__traceback__)]
        logger.error("Unhandled request failure type=%s frames=%s", type(exc).__name__, frames)
        return JSONResponse({"detail": "An unexpected server error occurred. Please try again."}, status_code=500)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
if settings.trusted_hosts_list:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts_list)

app.include_router(health.router, prefix=settings.API_V1_PREFIX)
app.include_router(waitlist.router, prefix=settings.API_V1_PREFIX)
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(students.router, prefix=settings.API_V1_PREFIX)
app.include_router(cohorts.router, prefix=settings.API_V1_PREFIX)
app.include_router(enrollments.router, prefix=settings.API_V1_PREFIX)
app.include_router(consents.router, prefix=settings.API_V1_PREFIX)
app.include_router(consents.document_router, prefix=settings.API_V1_PREFIX)
app.include_router(consents.template_router, prefix=settings.API_V1_PREFIX)
app.include_router(payments.router, prefix=settings.API_V1_PREFIX)
app.include_router(gateway.router, prefix=settings.API_V1_PREFIX)
app.include_router(webhooks.router, prefix=settings.API_V1_PREFIX)
app.include_router(products.router, prefix=settings.API_V1_PREFIX)
app.include_router(subscriptions.router, prefix=settings.API_V1_PREFIX)
app.include_router(evaluations.router, prefix=settings.API_V1_PREFIX)
app.include_router(rewards.router, prefix=settings.API_V1_PREFIX)
app.include_router(leads.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)
app.include_router(finance.router, prefix=settings.API_V1_PREFIX)
app.include_router(academy_operations.router, prefix=settings.API_V1_PREFIX)
app.include_router(operations.router, prefix=settings.API_V1_PREFIX)
app.include_router(evaluation_workspace.router, prefix=settings.API_V1_PREFIX)
app.include_router(legacy_archive.router, prefix=settings.API_V1_PREFIX)
app.include_router(academy_lifecycle.router, prefix=settings.API_V1_PREFIX)
app.include_router(admission_appointments.router, prefix=settings.API_V1_PREFIX)
app.include_router(lab_memberships.router, prefix=settings.API_V1_PREFIX)
app.include_router(academy_billing.router, prefix=settings.API_V1_PREFIX)


@app.get("/")
def root() -> dict:
    return {"name": settings.APP_NAME, "status": "running"}
