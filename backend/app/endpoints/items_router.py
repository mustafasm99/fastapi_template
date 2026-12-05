"""Example resource. Every route needs a signed-in user and only sees that user's items."""

from typing import Annotated

from fastapi import Depends, Query, Response, status

from app.controller.item_controller import ItemController
from app.core.security import CurrentUser
from app.db.depend import DBSession
from app.endpoints.base.base_router import BaseRouter
from app.endpoints.base.pagination import PaginationResponse
from app.models.item_model import Item
from app.schemas.item import ItemCreate, ItemOut, ItemPatch


async def get_items(user: CurrentUser, session: DBSession) -> ItemController:
    return ItemController(session, user)


Items = Annotated[ItemController, Depends(get_items)]


class ItemsRouter(BaseRouter):
    def __init__(self):
        super().__init__(prefix="/api/v1/items", tags=["items"])

    def _register_routes(self) -> None:
        self.add_route("GET", "", self.list_items, response_model=PaginationResponse[ItemOut], summary="My items, newest first")
        self.add_route("POST", "", self.create, response_model=ItemOut, status_code=status.HTTP_201_CREATED, summary="Add an item")
        self.add_route("GET", "/{item_id}", self.get, response_model=ItemOut, summary="An item")
        self.add_route("PATCH", "/{item_id}", self.patch, response_model=ItemOut, summary="Edit an item")
        self.add_route("DELETE", "/{item_id}", self.delete, status_code=status.HTTP_204_NO_CONTENT, summary="Delete an item")

    @staticmethod
    async def list_items(controller: Items, page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100), done: bool | None = None):
        conditions = [] if done is None else [Item.done == done]
        return await controller.read(page, per_page, *conditions)

    @staticmethod
    async def create(data: ItemCreate, controller: Items):
        return await controller.create(Item(**data.model_dump(), owner_id=controller.user.id))

    @staticmethod
    async def get(item_id: int, controller: Items):
        return await controller.require(item_id)

    @staticmethod
    async def patch(item_id: int, data: ItemPatch, controller: Items):
        return await controller.update(await controller.require(item_id), data.model_dump(exclude_unset=True))

    @staticmethod
    async def delete(item_id: int, controller: Items) -> Response:
        await controller.delete(await controller.require(item_id))
        return Response(status_code=status.HTTP_204_NO_CONTENT)


items_router = ItemsRouter()
