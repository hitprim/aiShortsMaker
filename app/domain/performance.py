from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.hook import HookFormula
from app.domain.video import Platform


class PerformanceRecord(BaseModel):
    """Метрики одного видео - топливо петли обучения (§5).

    formula + hook_text вместе с retention_3s дают few-shot для /generate.
    Метрики опциональны: запись создаётся при публикации, а n8n дозаполняет
    retention/views/ctr позже из YouTube Analytics.
    """

    video_id: str
    formula: HookFormula
    hook_text: str
    platform: Platform
    retention_3s: float | None = Field(default=None, ge=0, le=1)
    retention_full: float | None = Field(default=None, ge=0, le=1)
    ctr: float | None = Field(default=None, ge=0, le=1)
    views: int | None = Field(default=None, ge=0)
    captured_at: datetime | None = None
