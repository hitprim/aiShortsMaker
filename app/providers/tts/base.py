from abc import ABC, abstractmethod

from app.domain.voice import VoiceTrack


class TTSError(Exception):
    """Сбой синтеза речи (сеть, пустой текст, нет границ слов)."""


class TTSProvider(ABC):
    """Интерфейс озвучки (§8: провайдер за интерфейсом, меняется без правок выше).

    Пишет аудио в out_path и возвращает VoiceTrack с word-level таймингами.
    """

    name: str

    @abstractmethod
    async def synthesize(self, text: str, *, out_path: str) -> VoiceTrack: ...
