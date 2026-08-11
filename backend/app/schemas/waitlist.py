from pydantic import BaseModel, EmailStr


class WaitlistSignupRequest(BaseModel):
    email: EmailStr


class WaitlistSignupResponse(BaseModel):
    email: EmailStr
    message: str = "You're on the list."
