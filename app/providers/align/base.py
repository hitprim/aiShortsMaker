from abc import ABC, abstractmethod

from app.domain.timing import WordTiming


class AlignError(Exception):
    """Сбой выравнивания (не установлен whisperx, упала модель, нет слов)."""


class Aligner(ABC):
    """Интерфейс word-level выравнивания аудио (§6, §8).

    За интерфейсом, чтобы источник таймингов можно было сменить (WhisperX сейчас,
    позже - тайминги TTS напрямую и т.п.) без правок в /subtitle.
    """

    @abstractmethod
    async def align(self, audio_path: str, text: str) -> list[WordTiming]: ...
