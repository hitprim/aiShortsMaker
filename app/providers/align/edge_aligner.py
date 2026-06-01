import tempfile
from pathlib import Path

from app.domain.timing import WordTiming
from app.providers.align.base import Aligner, AlignError
from app.providers.tts.base import TTSError
from app.providers.tts.edge_tts import EdgeTTSProvider


class EdgeAligner(Aligner):
    """Лёгкий выравниватель без torch: берёт word-тайминги из edge-tts (§6, §8).

    Точка расширения, заявленная в Aligner ("позже - тайминги TTS напрямую").
    Повторно озвучивает тот же текст тем же голосом и собирает события
    WordBoundary - это и есть word-level тайминги. Никаких тяжёлых моделей,
    в отличие от WhisperX. Аудио-файл от первой озвучки не нужен - выравнивание
    идёт по тексту, поэтому audio_path игнорируется.
    """

    def __init__(self, voice: str = "ru-RU-SvetlanaNeural", rate: str = "+0%") -> None:
        self._tts = EdgeTTSProvider(voice=voice, rate=rate)

    async def align(self, audio_path: str, text: str) -> list[WordTiming]:
        if not text.strip():
            raise AlignError("пустой текст для выравнивания")
        tmp = Path(tempfile.gettempdir()) / f"edge_align_{abs(hash(text))}.mp3"
        try:
            track = await self._tts.synthesize(text, out_path=str(tmp))
        except TTSError as exc:
            raise AlignError(f"edge-tts выравнивание не удалось: {exc}") from exc
        finally:
            tmp.unlink(missing_ok=True)
        if not track.word_timings:
            raise AlignError("edge-tts не вернул границы слов")
        return track.word_timings
