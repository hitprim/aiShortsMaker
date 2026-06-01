from abc import ABC, abstractmethod

from app.domain.background import BackgroundClip


class BackgroundError(Exception):
    """Сбой выбора/рендера фона (нет ассетов, упал ffmpeg, нет ключа)."""


class BackgroundProvider(ABC):
    """Sealed-интерфейс выбора фона (§4).

    provide() обязан вернуть готовый вертикальный клип 1080x1920 ровно на
    duration_sec в out_path. Как именно (нарезка/петля/ken burns) - дело провайдера.
    """

    @abstractmethod
    async def provide(
        self, *, duration_sec: float, mood_tags: list[str], out_path: str
    ) -> BackgroundClip: ...
