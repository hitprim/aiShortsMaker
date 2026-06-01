from enum import Enum

from pydantic import BaseModel, Field


class Platform(str, Enum):
    """Целевая площадка публикации (§2)."""

    YOUTUBE = "youtube"
    VK = "vk"
    TIKTOK = "tiktok"
    REELS = "reels"


class VideoArtifact(BaseModel):
    """Финальное собранное видео (выход /assemble).

    script_ref/background_ref - ссылки (id или путь) на исходники, чтобы
    восстановить, из чего собрано видео, и связать с PerformanceRecord.
    """

    path: str
    script_ref: str
    background_ref: str
    platform_targets: list[Platform] = Field(default_factory=list)
