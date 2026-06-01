from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.orm import PerformanceRow
from app.domain.hook import HookFormula
from app.domain.performance import PerformanceRecord
from app.domain.video import Platform


class PerformanceRepository:
    """Доступ к метрикам видео - топливо петли обучения (§5).

    Принимает и возвращает domain-типы; ORM-строки наружу не текут (§3).
    Аналогия с Go: интерфейс репозитория, абстрагирующий хранилище от сервиса.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, record: PerformanceRecord) -> None:
        """Записать метрику (обычно при публикации, метрики ещё пустые)."""
        self._session.add(PerformanceRow.from_domain(record))
        await self._session.flush()

    async def update_metrics(
        self,
        video_id: str,
        *,
        retention_3s: float | None = None,
        retention_full: float | None = None,
        ctr: float | None = None,
        views: int | None = None,
        captured_at: datetime | None = None,
    ) -> PerformanceRecord | None:
        """Дозаполнить метрики по video_id (n8n тянет из YouTube Analytics, §5).

        Обновляем только переданные поля (None - не трогаем). Нет записи - None.
        """
        row = await self._session.scalar(
            select(PerformanceRow).where(PerformanceRow.video_id == video_id)
        )
        if row is None:
            return None
        if retention_3s is not None:
            row.retention_3s = retention_3s
        if retention_full is not None:
            row.retention_full = retention_full
        if ctr is not None:
            row.ctr = ctr
        if views is not None:
            row.views = views
        row.captured_at = captured_at or datetime.utcnow()
        await self._session.flush()
        return row.to_domain()

    async def top_by_retention(
        self,
        *,
        formula: HookFormula | None = None,
        platform: Platform | None = None,
        limit: int = 5,
    ) -> list[PerformanceRecord]:
        """Топ-N хуков по retention_3s (с опц. фильтром) - вход для few-shot (§5).

        Записи без retention_3s игнорируем: метрика ещё не собрана n8n.
        """
        stmt = (
            select(PerformanceRow)
            .where(PerformanceRow.retention_3s.is_not(None))
            .order_by(PerformanceRow.retention_3s.desc())
            .limit(limit)
        )
        if formula is not None:
            stmt = stmt.where(PerformanceRow.formula == formula.value)
        if platform is not None:
            stmt = stmt.where(PerformanceRow.platform == platform.value)
        rows = (await self._session.scalars(stmt)).all()
        return [row.to_domain() for row in rows]
