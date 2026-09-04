from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlmodel import Session, text
from app.core.deps import get_session

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    """Simple liveness check used by uptime monitors and local dev sanity checks."""
    return {"status": "ok"}


@router.get("/ready")
def readiness(session: Session = Depends(get_session)):
    """Database connectivity, not migration or external-gateway verification."""
    try:
        session.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ready"}
