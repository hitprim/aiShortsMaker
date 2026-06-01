import asyncio

from app.domain.timing import WordTiming
from app.providers.align.base import Aligner, AlignError


class WhisperXAligner(Aligner):
    """Word-level тайминги через WhisperX (§6).

    Транскрибируем чистую TTS-озвучку и выравниваем до уровня слов. whisperx
    импортируется лениво - он тащит torch, и без него остальной пайплайн жив.
    """

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        language: str = "ru",
    ) -> None:
        self._model_size = model_size
        self._device = device
        self._compute_type = compute_type
        self._language = language

    async def align(self, audio_path: str, text: str) -> list[WordTiming]:
        # whisperx синхронный и тяжёлый - уводим в поток, чтобы не блокировать loop
        return await asyncio.to_thread(self._align_sync, audio_path)

    def _align_sync(self, audio_path: str) -> list[WordTiming]:
        try:
            import whisperx  # ленивый импорт: torch грузится только здесь
        except ImportError as exc:
            raise AlignError(
                "whisperx не установлен. Поставь extra: pip install '.[whisperx]'"
            ) from exc

        try:
            audio = whisperx.load_audio(audio_path)
            model = whisperx.load_model(
                self._model_size,
                self._device,
                compute_type=self._compute_type,
                language=self._language,
            )
            result = model.transcribe(audio, batch_size=16)

            align_model, metadata = whisperx.load_align_model(
                language_code=self._language, device=self._device
            )
            aligned = whisperx.align(
                result["segments"],
                align_model,
                metadata,
                audio,
                self._device,
                return_char_alignments=False,
            )
        except Exception as exc:  # любая ошибка модели/аудио
            raise AlignError(f"whisperx сбой: {exc}") from exc

        timings = _extract_word_timings(aligned["segments"])
        if not timings:
            raise AlignError("whisperx не вернул слов с таймингами")
        return timings


def _extract_word_timings(segments: list[dict]) -> list[WordTiming]:
    """Развернуть сегменты whisperx в плоский список WordTiming.

    Пропускаем слова без start/end (whisperx иногда не выравнивает пунктуацию/числа).
    """
    timings: list[WordTiming] = []
    for seg in segments:
        for w in seg.get("words", []):
            if w.get("start") is None or w.get("end") is None:
                continue
            word = str(w.get("word", "")).strip()
            if word:
                timings.append(WordTiming(word=word, start=w["start"], end=w["end"]))
    return timings
