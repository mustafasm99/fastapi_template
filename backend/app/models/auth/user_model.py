from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field

from app.models.base_model import DbBaseModel


class User(DbBaseModel, table=True):
    __tablename__ = "users"

    email: str = Field(max_length=320, unique=True, index=True)  # stored lower-cased
    display_name: str = Field(max_length=200)
    password_hash: str = Field(max_length=255)  # argon2id
    role: str = Field(default="user", max_length=16)  # "user" | "admin"
    is_active: bool = Field(default=True)
    last_login_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class UserSession(DbBaseModel, table=True):
    """A signed-in device. Only the token's SHA-256 is stored. Revoking = setting revoked_at."""

    __tablename__ = "user_sessions"

    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True)
    token_hash: str = Field(max_length=64, unique=True, index=True)
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))
    revoked_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    last_seen_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    user_agent: str | None = Field(default=None, max_length=300)
