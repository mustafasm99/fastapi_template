from pathlib import Path

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.settings import settings

SQLITE_PREFIX = "sqlite+aiosqlite:///"


def ensure_sqlite_directory(url: str) -> None:
    raw = url.removeprefix(SQLITE_PREFIX)
    if url.startswith(SQLITE_PREFIX) and raw and raw != ":memory:":
        Path(raw).parent.mkdir(parents=True, exist_ok=True)


def _configure_sqlite(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")  # SQLite ignores foreign keys unless asked, per connection
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute(f"PRAGMA busy_timeout={int(settings.SQLITE_BUSY_TIMEOUT_MS)}")
    cursor.close()


def build_engine(url: str) -> AsyncEngine:
    ensure_sqlite_directory(url)
    if url.startswith("sqlite"):
        engine = create_async_engine(url, echo=settings.DEBUG, connect_args={"timeout": settings.SQLITE_BUSY_TIMEOUT_MS / 1000})
        event.listen(engine.sync_engine, "connect", _configure_sqlite)
        return engine
    return create_async_engine(url, echo=settings.DEBUG, pool_pre_ping=True)


class Database:
    """Holds the engine and session factory. Tests rebind it to a temporary database."""

    def __init__(self, url: str):
        self.url = url
        self.engine = build_engine(url)
        self.sessionmaker = async_sessionmaker(bind=self.engine, class_=AsyncSession, expire_on_commit=False)

    async def rebind(self, url: str) -> None:
        await self.engine.dispose()
        self.__init__(url)


database = Database(settings.database_url)
