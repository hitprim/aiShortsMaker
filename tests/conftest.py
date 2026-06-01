import tempfile
from pathlib import Path

import pytest
import pytest_asyncio


@pytest.fixture(scope="session")
def database_url():
    """URL БД для интеграционных тестов.

    §12: Postgres через testcontainers. Если Docker/пакета нет - откат на файловый
    sqlite, чтобы набор гонялся в любой среде (CI без Docker, быстрый локальный прогон).
    """
    try:
        from testcontainers.postgres import PostgresContainer

        with PostgresContainer("postgres:16-alpine", driver="asyncpg") as pg:
            yield pg.get_connection_url()
        return
    except Exception:
        tmp = Path(tempfile.mkdtemp()) / "test.db"
        yield f"sqlite+aiosqlite:///{tmp.as_posix()}"


@pytest.fixture
def db_env(database_url, monkeypatch):
    """Привязать приложение к тестовой БД: env + сброс lru_cache движка/настроек."""
    monkeypatch.setenv("DATABASE_URL", database_url)
    from app.config import get_settings
    from app.data import db

    get_settings.cache_clear()
    db.get_engine.cache_clear()
    db.get_sessionmaker.cache_clear()
    yield database_url
    get_settings.cache_clear()
    db.get_engine.cache_clear()
    db.get_sessionmaker.cache_clear()


@pytest_asyncio.fixture
async def session_factory(db_env):
    """Готовая фабрика сессий: таблицы созданы, performance очищена перед тестом."""
    from sqlalchemy import delete

    from app.data import db
    from app.data.orm import PerformanceRow

    await db.create_all()
    maker = db.get_sessionmaker()
    async with maker() as s:
        await s.execute(delete(PerformanceRow))
        await s.commit()
    yield maker
    await db.get_engine().dispose()


@pytest.fixture
def client(db_env):
    """TestClient с поднятым lifespan (create_all в собственном цикле клиента)."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c
