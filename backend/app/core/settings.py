from enum import Enum
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from app.logger.logger import setup_logging

BASE_DIR = Path(__file__).resolve().parents[2]  # the backend folder

MIN_SECRET_KEY_LENGTH = 32
DEV_SECRET_KEY = "dev-only-secret-key-change-me-0123456789abcdef"


class ProjectSettings(str, Enum):
    production = "production"
    development = "development"
    testing = "testing"


class DatabaseTypes(str, Enum):
    sqlite = "sqlite"
    postgres = "postgres"


class Settings(BaseSettings):
    PROJECT_NAME: str = "FastAPI Template"
    APP_VERSION: str = "0.1.0"
    PROJECT_STATUS: ProjectSettings = ProjectSettings.development
    DEBUG: bool = False
    API_DOCS_ENABLED: bool = True

    # Required (32+ random chars) in production. Keep it for your own signing/encryption needs.
    SECRET_KEY: SecretStr = SecretStr(DEV_SECRET_KEY)

    # Either set DATABASE_URL directly, or let it be built from DATABASE_TYPE / DATABASE_* fields.
    DATABASE_URL: str | None = None
    DATABASE_TYPE: DatabaseTypes = DatabaseTypes.sqlite
    DATABASE_USERNAME: str | None = None
    DATABASE_PASSWORD: SecretStr | None = None
    DATABASE_HOST: str | None = None
    DATABASE_PORT: int | None = None
    DATABASE_NAME: str = "data/app.db"
    SQLITE_BUSY_TIMEOUT_MS: int = 5000
    AUTO_MIGRATE: bool = True

    PROJECT_LOGGER_PATH: str = "logs"
    LOG_LEVEL: str = "INFO"

    # Exact origins only: the browser sends the session cookie.
    CORS_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    SESSION_COOKIE_NAME: str = "session"
    SESSION_TTL_HOURS: int = 24 * 14
    SESSION_COOKIE_SECURE: bool = False  # must be true behind HTTPS (enforced in production)
    SESSION_COOKIE_SAMESITE: str = "lax"

    # Accounts with these emails become administrators when they sign in.
    ADMIN_EMAILS: Annotated[list[str], NoDecode] = []

    LOGIN_ATTEMPTS_PER_WINDOW: int = 10
    LOGIN_WINDOW_SECONDS: int = 300

    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_ignore_empty=True, extra="ignore", case_sensitive=True)

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, value):
        return [v.strip() for v in value.split(",") if v.strip()] if isinstance(value, str) else value

    @field_validator("ADMIN_EMAILS", mode="before")
    @classmethod
    def _split_admins(cls, value):
        if isinstance(value, str):
            value = value.split(",")
        return [str(v).strip().lower() for v in value or [] if str(v).strip()]

    @field_validator("SESSION_COOKIE_SAMESITE")
    @classmethod
    def _samesite(cls, value: str) -> str:
        if value.lower() not in ("lax", "strict", "none"):
            raise ValueError("SESSION_COOKIE_SAMESITE must be lax, strict or none")
        return value.lower()

    @model_validator(mode="after")
    def _production_requirements(self):
        if self.PROJECT_STATUS == ProjectSettings.production:
            secret = self.SECRET_KEY.get_secret_value()
            if secret == DEV_SECRET_KEY or len(secret) < MIN_SECRET_KEY_LENGTH:
                raise ValueError(f"SECRET_KEY must be a random value of at least {MIN_SECRET_KEY_LENGTH} characters in production")
            if not self.SESSION_COOKIE_SECURE:
                raise ValueError("SESSION_COOKIE_SECURE must be true in production (HTTPS)")
            if "*" in self.CORS_ORIGINS:
                raise ValueError("CORS_ORIGINS must list exact origins")
        if self.SESSION_COOKIE_SAMESITE == "none" and not self.SESSION_COOKIE_SECURE:
            raise ValueError("SESSION_COOKIE_SAMESITE=none requires SESSION_COOKIE_SECURE=true")
        return self

    @property
    def database_url(self) -> str:
        """Async SQLAlchemy URL. Plain sqlite:/// and postgresql:// URLs get async drivers."""
        if self.DATABASE_URL:
            url = self.DATABASE_URL
            if url.startswith("sqlite:///"):
                url = "sqlite+aiosqlite:///" + url.removeprefix("sqlite:///")
            elif url.startswith(("postgresql://", "postgres://")):
                url = "postgresql+asyncpg://" + url.split("://", 1)[1]
            return _absolute_sqlite(url)
        if self.DATABASE_TYPE == DatabaseTypes.sqlite:
            return _absolute_sqlite("sqlite+aiosqlite:///" + self.DATABASE_NAME)
        password = self.DATABASE_PASSWORD.get_secret_value() if self.DATABASE_PASSWORD else None
        if not all([self.DATABASE_USERNAME, password, self.DATABASE_HOST, self.DATABASE_PORT]):
            raise ValueError("PostgreSQL requires DATABASE_USERNAME, DATABASE_PASSWORD, DATABASE_HOST and DATABASE_PORT")
        return (
            f"postgresql+asyncpg://{quote(self.DATABASE_USERNAME, safe='')}:{quote(password, safe='')}"
            f"@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{quote(self.DATABASE_NAME, safe='')}"
        )


def _absolute_sqlite(url: str) -> str:
    # Relative SQLite paths are relative to the backend folder, not the working directory.
    prefix = "sqlite+aiosqlite:///"
    raw = url.removeprefix(prefix)
    if not url.startswith(prefix) or raw in ("", ":memory:") or Path(raw).is_absolute():
        return url
    return prefix + (BASE_DIR / raw).as_posix()


settings = Settings()

logger = setup_logging(log_path=settings.PROJECT_LOGGER_PATH, level="DEBUG" if settings.DEBUG else settings.LOG_LEVEL)
# Never log secrets or the database URL (it contains the password).
logger.info("Settings loaded: project=%s, environment=%s, version=%s", settings.PROJECT_NAME, settings.PROJECT_STATUS.value, settings.APP_VERSION)
