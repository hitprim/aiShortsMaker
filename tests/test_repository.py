from app.data.repositories import PerformanceRepository
from app.domain.hook import HookFormula
from app.domain.performance import PerformanceRecord
from app.domain.video import Platform


def _rec(video_id, formula, ret, platform=Platform.YOUTUBE):
    return PerformanceRecord(
        video_id=video_id,
        formula=formula,
        hook_text=f"хук {video_id}",
        platform=platform,
        retention_3s=ret,
    )


async def test_add_and_top_ordering(session_factory):
    async with session_factory() as s:
        repo = PerformanceRepository(s)
        await repo.add(_rec("a", HookFormula.OPEN_LOOP, 0.4))
        await repo.add(_rec("b", HookFormula.OPEN_LOOP, 0.8))
        await repo.add(_rec("c", HookFormula.CONFLICT, None))  # без метрики - не в топе
        await s.commit()

    async with session_factory() as s:
        repo = PerformanceRepository(s)
        top = await repo.top_by_retention(limit=5)
        assert [r.video_id for r in top] == ["b", "a"]


async def test_top_filter_by_formula(session_factory):
    async with session_factory() as s:
        repo = PerformanceRepository(s)
        await repo.add(_rec("a", HookFormula.OPEN_LOOP, 0.4))
        await repo.add(_rec("b", HookFormula.CONFLICT, 0.9))
        await s.commit()

    async with session_factory() as s:
        repo = PerformanceRepository(s)
        only = await repo.top_by_retention(formula=HookFormula.OPEN_LOOP)
        assert [r.video_id for r in only] == ["a"]


async def test_update_metrics_partial_and_missing(session_factory):
    async with session_factory() as s:
        repo = PerformanceRepository(s)
        await repo.add(_rec("a", HookFormula.OPEN_LOOP, None))
        await s.commit()

    async with session_factory() as s:
        repo = PerformanceRepository(s)
        updated = await repo.update_metrics("a", retention_3s=0.6, views=100)
        await s.commit()
        assert updated is not None
        assert updated.retention_3s == 0.6
        assert updated.views == 100
        assert updated.captured_at is not None

    async with session_factory() as s:
        repo = PerformanceRepository(s)
        # частичный апдейт не затирает уже заполненное
        again = await repo.update_metrics("a", ctr=0.05)
        await s.commit()
        assert again.retention_3s == 0.6
        assert again.ctr == 0.05

        assert await repo.update_metrics("missing", retention_3s=0.5) is None
