import logging
from abc import ABC, abstractmethod

from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.data.repositories import PerformanceRepository
from app.domain.hook import HookFormula
from app.domain.performance import PerformanceRecord
from app.domain.video import Platform

logger = logging.getLogger(__name__)


class FewShotExample(BaseModel):
    """Пример хука для few-shot в /generate (§5).

    retention_3s заполняется для примеров из БД (топ-перформеры). У seed-примеров
    его нет - это просто стартовая затравка на холодную БД.
    """

    formula: HookFormula
    hook_text: str
    retention_3s: float | None = None


# Затравка на холодный старт (пустая БД). Сильные RU-хуки по формулам (§9).
SEED_EXAMPLES: list[FewShotExample] = [
    FewShotExample(formula=HookFormula.OPEN_LOOP, hook_text="НЕ СТОИЛО ЕЙ ЭТО ГОВОРИТЬ"),
    FewShotExample(
        formula=HookFormula.OPEN_LOOP, hook_text="Он открыл дверь и сразу пожалел об этом"
    ),
    FewShotExample(
        formula=HookFormula.FORBIDDEN_KNOWLEDGE,
        hook_text="Этого тебе не расскажут в школе",
    ),
    FewShotExample(
        formula=HookFormula.FORBIDDEN_KNOWLEDGE,
        hook_text="Банки молчат об этом не просто так",
    ),
    FewShotExample(
        formula=HookFormula.CONFLICT, hook_text="Все думали, что он проиграл. Все ошибались"
    ),
    FewShotExample(
        formula=HookFormula.NUMBER_LIST, hook_text="3 фразы, после которых тебя зауважают"
    ),
    FewShotExample(formula=HookFormula.CONFESSION, hook_text="Я молчал об этом пять лет"),
]


def seed_fewshot(formula: HookFormula | None = None, limit: int = 5) -> list[FewShotExample]:
    """Затравка на холодный старт: только статичные seed-примеры (§5).

    Используется как фолбэк, когда в БД ещё нет перформеров или она недоступна.
    """
    pool = SEED_EXAMPLES
    if formula is not None:
        filtered = [e for e in pool if e.formula == formula]
        # если под формулу нет seed-примеров - не оставляем промпт без затравки
        pool = filtered or SEED_EXAMPLES
    return pool[:limit]


def _from_record(rec: PerformanceRecord) -> FewShotExample:
    """Маппинг метрики из БД в few-shot пример (берём формулу, текст, retention)."""
    return FewShotExample(
        formula=rec.formula, hook_text=rec.hook_text, retention_3s=rec.retention_3s
    )


def _merge_with_seed(
    learned: list[FewShotExample], formula: HookFormula | None, limit: int
) -> list[FewShotExample]:
    """Дополнить выученные примеры seed'ом до limit (без дублей по тексту хука)."""
    out = list(learned)
    seen = {e.hook_text for e in out}
    for example in seed_fewshot(formula=formula, limit=limit):
        if len(out) >= limit:
            break
        if example.hook_text not in seen:
            out.append(example)
            seen.add(example.hook_text)
    return out[:limit]


class FewShotSource(ABC):
    """Источник few-shot примeров для /generate. За интерфейсом (§8):
    seed-only для тестов, БД-петля в проде - меняется без правок GenerateService."""

    @abstractmethod
    async def build(
        self, formula: HookFormula | None = None, limit: int = 5
    ) -> list[FewShotExample]: ...


class SeedFewShot(FewShotSource):
    """Только seed-примеры (холодный старт, тесты, прогон без БД)."""

    async def build(
        self, formula: HookFormula | None = None, limit: int = 5
    ) -> list[FewShotExample]:
        return seed_fewshot(formula=formula, limit=limit)


class LearnedFewShot(FewShotSource):
    """Петля обучения (§5): топ-перформеры из БД + добивка seed'ом.

    Запрос идёт в своей короткой сессии (read-only), независимо от транзакции
    запроса. Если БД недоступна или пуста - тихий откат на seed, генерация не падает.
    """

    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        *,
        platform: Platform | None = None,
    ) -> None:
        self._sessionmaker = sessionmaker
        self._platform = platform

    async def build(
        self, formula: HookFormula | None = None, limit: int = 5
    ) -> list[FewShotExample]:
        try:
            async with self._sessionmaker() as session:
                repo = PerformanceRepository(session)
                top = await repo.top_by_retention(
                    formula=formula, platform=self._platform, limit=limit
                )
        except (SQLAlchemyError, OSError) as exc:
            # OSError - сырой отказ соединения (asyncpg бросает его до того, как
            # SQLAlchemy успеет завернуть в свой тип). Это тоже "БД недоступна".
            logger.warning("few-shot из БД недоступен (%s); откат на seed", exc)
            return seed_fewshot(formula=formula, limit=limit)
        if not top:
            return seed_fewshot(formula=formula, limit=limit)
        return _merge_with_seed([_from_record(r) for r in top], formula, limit)
