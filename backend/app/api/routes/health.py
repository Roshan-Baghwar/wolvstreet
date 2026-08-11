from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    """Simple liveness check used by uptime monitors and local dev sanity checks."""
    return {"status": "ok"}
