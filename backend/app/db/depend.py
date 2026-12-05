from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.engin import database


async def db_connection() -> AsyncGenerator[AsyncSession, None]:
    """One session per request; inject it with `session: DBSession`."""
    async with database.sessionmaker() as session:
        yield session


DBSession = Annotated[AsyncSession, Depends(db_connection)]
