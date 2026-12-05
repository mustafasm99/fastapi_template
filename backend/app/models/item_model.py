"""Example resource: copy this file (with its schema, controller, router, migration and test)
to add your own."""

from sqlmodel import Field

from app.models.base_model import OwnedModel


class Item(OwnedModel, table=True):
    __tablename__ = "items"

    title: str = Field(max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    done: bool = Field(default=False)
