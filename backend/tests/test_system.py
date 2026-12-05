from sqlalchemy import create_engine, inspect

from app.db.migrate import downgrade_to_base, head_revision, upgrade_to_head


async def test_health_and_readiness(anon):
    assert (await anon.get("/health")).json()["status"] == "ok"
    assert (await anon.get("/health/ready")).json() == {"ready": True, "database": "ok", "migrations": head_revision()}


def test_migrations_upgrade_and_downgrade(tmp_path):
    path = tmp_path / "m.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    upgrade_to_head(url)
    assert {"users", "user_sessions", "items"} <= set(inspect(create_engine(f"sqlite:///{path.as_posix()}")).get_table_names())
    downgrade_to_base(url)
    assert set(inspect(create_engine(f"sqlite:///{path.as_posix()}")).get_table_names()) <= {"alembic_version"}
