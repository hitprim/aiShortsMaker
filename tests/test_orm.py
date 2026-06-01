from datetime import datetime

from app.data.orm import PerformanceRow
from app.domain.hook import HookFormula
from app.domain.performance import PerformanceRecord
from app.domain.video import Platform


def test_round_trip_domain_orm_domain():
    rec = PerformanceRecord(
        video_id="v",
        formula=HookFormula.CONFLICT,
        hook_text="хук",
        platform=Platform.VK,
        retention_3s=0.5,
        views=10,
        captured_at=datetime(2026, 1, 1, 12, 0, 0),
    )
    row = PerformanceRow.from_domain(rec)
    assert row.formula == "conflict"  # enum -> строка в БД
    assert row.platform == "vk"
    assert row.to_domain() == rec  # обратный маппинг без потерь
