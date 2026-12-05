import os
import tempfile
from pathlib import Path

# Configure before the app (and its settings singleton) is imported; overrides backend/.env.
_TMP = Path(tempfile.mkdtemp(prefix="api-tests-"))
os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{(_TMP / 'bootstrap.db').as_posix()}",
        "PROJECT_LOGGER_PATH": str(_TMP / "logs"),
        "PROJECT_STATUS": "testing",
        "AUTO_MIGRATE": "false",
        "CORS_ORIGINS": "http://localhost:5173",
        "ADMIN_EMAILS": "admin@example.com",
    }
)

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.core.security import login_limiter  # noqa: E402
from app.db.engin import database  # noqa: E402
from app.db.migrate import upgrade_to_head  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "correct horse battery"


@pytest.fixture
def db_url(tmp_path) -> str:
    # Sync fixture: Alembic runs its own event loop.
    url = f"sqlite+aiosqlite:///{(tmp_path / 'test.db').as_posix()}"
    upgrade_to_head(url)
    return url


@pytest.fixture
async def db(db_url):
    await database.rebind(db_url)
    login_limiter.reset()
    yield database
    await database.engine.dispose()


def new_browser() -> httpx.AsyncClient:
    # Each client keeps its own cookie jar: one browser.
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver")


async def sign_up(c: httpx.AsyncClient, email: str, name: str = "Test") -> dict:
    response = await c.post("/api/v1/auth/sign-up", json={"email": email, "password": PASSWORD, "display_name": name})
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
async def anon(db):
    async with new_browser() as c:
        yield c


@pytest.fixture
async def client(db):
    """Signed in as Alice."""
    async with new_browser() as c:
        await sign_up(c, "alice@example.com", "Alice")
        yield c


@pytest.fixture
async def other(db):
    """Signed in as Bob, in another browser."""
    async with new_browser() as c:
        await sign_up(c, "bob@example.com", "Bob")
        yield c
