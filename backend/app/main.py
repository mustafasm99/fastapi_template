import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from app.core.errors import install_error_handlers
from app.core.security import require_trusted_origin
from app.core.settings import settings
from app.db.engin import database
from app.db.migrate import upgrade_to_head
from app.endpoints.main import router as api_router
from app.logger.logger import logger


def custom_generate_unique_id(route: APIRoute) -> str:
    return f"{route.tags[0]}-{route.name}" if route.tags else route.name


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.AUTO_MIGRATE:
        # Alembic runs its own event loop, so it gets a worker thread.
        await asyncio.to_thread(upgrade_to_head, database.url)
    yield
    await database.engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.APP_VERSION,
    openapi_url="/openapi.json" if settings.API_DOCS_ENABLED else None,
    generate_unique_id_function=custom_generate_unique_id,
    lifespan=lifespan,
)

# Added before CORS so it runs inside it: rejected requests still carry CORS headers.
app.middleware("http")(require_trusted_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,  # the session cookie
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Accept", "Content-Type", "Authorization"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    # Method, path, status and timing. Never bodies, cookies or query strings.
    started = time.perf_counter()
    response = await call_next(request)
    logger.info("%s %s -> %s (%.0f ms)", request.method, request.url.path, response.status_code, (time.perf_counter() - started) * 1000)
    return response


install_error_handlers(app)
app.include_router(api_router)
