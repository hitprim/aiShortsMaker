from pathlib import Path

import edge_tts

from app.domain.timing import WordTiming
from app.domain.voice import VoiceTrack
from app.providers.tts.base import TTSError, TTSProvider

# edge-tts отдаёт offset/duration в 100-наносекундных тиках
_TICKS_PER_SEC = 10_000_000


def _timing_from_boundary(chunk: dict) -> WordTiming:
    start = chunk["offset"] / _TICKS_PER_SEC
    duration = chunk["duration"] / _TICKS_PER_SEC
    return WordTiming(word=chunk["text"], start=start, end=start + duration)


class EdgeTTSProvider(TTSProvider):
    """Озвучка через edge-tts (§2: бесплатно, без ключа, RU-голоса).

    Стримит аудио и события WordBoundary одновременно: пишем mp3 в файл,
    из границ слов собираем тайминги для субтитров.
    """

    name = "edge_tts"

    def __init__(self, voice: str = "ru-RU-SvetlanaNeural", rate: str = "+0%") -> None:
        self._voice = voice
        self._rate = rate

    async def synthesize(self, text: str, *, out_path: str) -> VoiceTrack:
        if not text.strip():
            raise TTSError("пустой текст на озвучку")

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)

        # boundary="WordBoundary" обязателен: в edge-tts 7.x дефолт - SentenceBoundary,
        # а нам нужны word-level тайминги для караоке-субтитров (§6).
        communicate = edge_tts.Communicate(
            text, voice=self._voice, rate=self._rate, boundary="WordBoundary"
        )
        timings: list[WordTiming] = []
        try:
            with open(out, "wb") as f:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        timings.append(_timing_from_boundary(chunk))
        except Exception as exc:  # сетевой/протокольный сбой edge-tts
            raise TTSError(f"edge-tts сбой: {exc}") from exc

        if not timings:
            raise TTSError("edge-tts не вернул границы слов")
        return VoiceTrack(audio_path=str(out), word_timings=timings)
