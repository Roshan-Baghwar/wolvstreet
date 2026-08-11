from fastapi import APIRouter, HTTPException, status

from app.schemas.waitlist import WaitlistSignupRequest, WaitlistSignupResponse

router = APIRouter(prefix="/waitlist", tags=["waitlist"])

# NOTE: in-memory placeholder only — swap for a real table (e.g. via SQLModel/SQLAlchemy)
# before this goes anywhere near production. Restarting the server wipes this list.
_signups: set[str] = set()


@router.post("", response_model=WaitlistSignupResponse, status_code=status.HTTP_201_CREATED)
def join_waitlist(payload: WaitlistSignupRequest) -> WaitlistSignupResponse:
    if payload.email in _signups:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already on the waitlist.")
    _signups.add(payload.email)
    return WaitlistSignupResponse(email=payload.email)


@router.get("/count")
def waitlist_count() -> dict:
    return {"count": len(_signups)}
