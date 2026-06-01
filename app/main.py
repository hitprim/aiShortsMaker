import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.data.db import create_all

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # таблицы по metadata (Phase 1, без миграций). БД недоступна - не валим старт:
    # петля обучения просто уйдёт в seed-режим, остальной пайплайн работает.
    try:
        await create_all()
    except Exception as exc:  # noqa: BLE001
        logger.warning("БД недоступна на старте (%s); петля в seed-режиме", exc)
    yield


app = FastAPI(title="AI Shorts Pipeline", version="0.1.0", lifespan=lifespan)
app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
