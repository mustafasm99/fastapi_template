"""Runs Alembic from code (startup and tests)."""

from alembic.config import Config
from alembic.script import ScriptDirectory

from alembic import command
from app.core.settings import BASE_DIR


def alembic_config(url: str | None = None) -> Config:
    config = Config(str(BASE_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BASE_DIR / "alembic"))
    config.attributes["skip_logging_config"] = True  # keep the app's own logging
    if url:
        config.attributes["database_url"] = url
    return config


def upgrade_to_head(url: str | None = None) -> None:
    command.upgrade(alembic_config(url), "head")


def downgrade_to_base(url: str | None = None) -> None:
    command.downgrade(alembic_config(url), "base")


def head_revision() -> str | None:
    return ScriptDirectory.from_config(alembic_config()).get_current_head()
