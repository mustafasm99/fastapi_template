from typing import Literal

from pydantic import BaseModel
from sqlalchemy import text

from app.core.settings import settings
from app.db.depend import DBSession
from app.endpoints.base.base_router import BaseRouter


class HealthOut(BaseModel):
    status: Literal["ok", "down"]
    version: str


class ReadinessOut(BaseModel):
    ready: bool
    database: str
    migrations: str


class HealthRouter(BaseRouter):
    def __init__(self):
        super().__init__(prefix="", tags=["system"])

    def _register_routes(self) -> None:
        self.add_route("GET", "/health", self.health, response_model=HealthOut, summary="Liveness")
        self.add_route("GET", "/health/ready", self.ready, response_model=ReadinessOut, summary="Readiness: database reachable and migrated")

    @staticmethod
    async def health(session: DBSession) -> HealthOut:
        try:
            await session.execute(text("SELECT 1"))
        except Exception:
            return HealthOut(status="down", version=settings.APP_VERSION)
        return HealthOut(status="ok", version=settings.APP_VERSION)

    @staticmethod
    async def ready(session: DBSession) -> ReadinessOut:
        try:
            version = await session.scalar(text("SELECT version_num FROM alembic_version"))
        except Exception:
            return ReadinessOut(ready=False, database="unreachable", migrations="unknown")
        return ReadinessOut(ready=version is not None, database="ok", migrations=version or "not applied")


health_router = HealthRouter()
