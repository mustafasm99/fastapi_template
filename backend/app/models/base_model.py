from datetime import datetime, timezone

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DbBaseModel(SQLModel):
    id: int | None = Field(default=None, primary_key=True)
    create_time: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), nullable=False)
    update_time: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), nullable=False)


class OwnedModel(DbBaseModel):
    """A row that belongs to one user. OwnedController filters every query on owner_id, so a user
    only ever reads or changes their own rows. Deleting the user deletes them."""

    owner_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
