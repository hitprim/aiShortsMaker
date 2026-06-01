from enum import Enum

from pydantic import BaseModel, Field


class BackgroundProviderKind(str, Enum):
    """Какой провайдер отдал фон (§4). Пишется в клип для аналитики/воспроизводимости."""

    GAMEPLAY = "gameplay"
    STOCK = "stock"
    LOOP_LIBRARY = "loop_library"
    PROCEDURAL = "procedural"
    MANUAL = "manual"  # вручную сделанный AI-клип из manual_inbox (human-in-the-loop)


class BackgroundClip(BaseModel):
    """Выбранный фон под одно видео (выход BackgroundProvider).

    mood_tags связывают фон с настроением сценария (visual_cue сегментов).
    """

    path: str
    provider: BackgroundProviderKind
    mood_tags: list[str] = Field(default_factory=list)
    duration_sec: float = Field(gt=0)
