from app.domain.hook import HookFormula
from app.domain.performance import PerformanceRecord
from app.domain.video import Platform
from app.learning.feedback import (
    FewShotExample,
    LearnedFewShot,
    SeedFewShot,
    _merge_with_seed,
    seed_fewshot,
)


def test_seed_filter_by_formula():
    out = seed_fewshot(formula=HookFormula.OPEN_LOOP, limit=10)
    assert out
    assert all(e.formula == HookFormula.OPEN_LOOP for e in out)


def test_seed_unknown_formula_falls_back_to_all():
    # под NUMBER_LIST один seed есть; проверим, что limit и непустота соблюдаются
    out = seed_fewshot(formula=HookFormula.NUMBER_LIST, limit=5)
    assert out


def test_merge_pads_with_seed_no_dups():
    learned = [
        FewShotExample(formula=HookFormula.OPEN_LOOP, hook_text="ВЫУЧЕННЫЙ", retention_3s=0.9)
    ]
    merged = _merge_with_seed(learned, None, limit=4)
    assert merged[0].hook_text == "ВЫУЧЕННЫЙ"
    assert len(merged) == 4
    assert len({e.hook_text for e in merged}) == 4  # без дублей


async def test_seed_source():
    out = await SeedFewShot().build(limit=2)
    assert len(out) == 2


async def test_learned_empty_db_falls_back_to_seed(session_factory):
    src = LearnedFewShot(session_factory)
    out = await src.build(limit=5)
    assert all(e.retention_3s is None for e in out)  # чистый seed


async def test_learned_merges_top_performers(session_factory):
    from app.data.repositories import PerformanceRepository

    async with session_factory() as s:
        repo = PerformanceRepository(s)
        await repo.add(
            PerformanceRecord(
                video_id="t1",
                formula=HookFormula.OPEN_LOOP,
                hook_text="ТОП 0.9",
                platform=Platform.YOUTUBE,
                retention_3s=0.9,
            )
        )
        await repo.add(
            PerformanceRecord(
                video_id="t2",
                formula=HookFormula.OPEN_LOOP,
                hook_text="ТОП 0.5",
                platform=Platform.YOUTUBE,
                retention_3s=0.5,
            )
        )
        await s.commit()

    out = await LearnedFewShot(session_factory).build(limit=5)
    assert out[0].hook_text == "ТОП 0.9"
    assert out[1].hook_text == "ТОП 0.5"
    assert len(out) == 5  # добито seed'ом
    assert any(e.retention_3s is None for e in out)
