from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

PASSWORD_MIN = 10
PASSWORD_MAX = 256


class SignUpRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)
    display_name: str = Field(min_length=1, max_length=200)

    @field_validator("display_name")
    @classmethod
    def _strip(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Name is required")
        return value.strip()


class SignInRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=PASSWORD_MAX)
    new_password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)


class UserOut(BaseModel):
    id: int
    email: str
    display_name: str
    role: str
    create_time: datetime


class TokenOut(BaseModel):
    """For clients that cannot use cookies (mobile, scripts): send as Authorization: Bearer <token>."""

    user: UserOut
    token: str
    token_type: str = "bearer"


class SessionOut(BaseModel):
    id: int
    current: bool
    user_agent: str | None
    create_time: datetime
    last_seen_at: datetime | None
    expires_at: datetime
