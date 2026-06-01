from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings
from app.data.orm import Base


@lru_cache
def get_engine() -> AsyncEngine:
    """Один async-движок на процесс (пул соединений живёт внутри)."""
    settings = get_settings()
    return create_async_engine(settings.database_url, future=True)


@lru_cache
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    # expire_on_commit=False: domain-объекты уже отмаплены, перечитывать из БД не нужно
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def create_all() -> None:
    """Создать таблицы по metadata. Для dev/тестов; в проде - миграции (Alembic, позже)."""
    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI-зависимость: одна сессия на запрос, коммит при успехе, откат при ошибке."""
    async with get_sessionmaker()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
