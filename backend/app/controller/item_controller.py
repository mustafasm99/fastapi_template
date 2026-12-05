from sqlalchemy.ext.asyncio import AsyncSession

from app.controller.base_controller import OwnedController
from app.models.auth.user_model import User
from app.models.item_model import Item


class ItemController(OwnedController[Item]):
    entity = "item"

    def __init__(self, session: AsyncSession, user: User):
        super().__init__(Item, session, user)
