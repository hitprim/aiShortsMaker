from pathlib import Path

from app.domain.background import BackgroundClip, BackgroundProviderKind
from app.media.ffmpeg import VERTICAL_VF, encode_args, run_ffmpeg
from app.providers.background.base import BackgroundError, BackgroundProvider


class FileBackgroundProvider(BackgroundProvider):
    """Фон из конкретного файла - вручную сделанный AI-клип (§4, human-in-the-loop).

    В отличие от LoopLibrary/Gameplay ничего не выбирает: источник задан явно
    (обычно assets/manual_inbox/<run_id>.mp4). Приводит клип к вертикали 1080x1920
    и зацикливает/режет ровно под длину озвучки - как и остальные провайдеры,
    чтобы дальше по конвейеру фон был неотличим по формату.
    """

    kind = BackgroundProviderKind.MANUAL

    def __init__(self, source_path: str) -> None:
        self._source = Path(source_path)

    async def provide(
        self, *, duration_sec: float, mood_tags: list[str], out_path: str
    ) -> BackgroundClip:
        if not self._source.exists():
            raise BackgroundError(f"ручной фон не найден: {self._source}")

        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        await run_ffmpeg(
            [
                "-y",
                "-stream_loop",
                "-1",
                "-i",
                str(self._source),
                "-t",
                str(duration_sec),
                "-vf",
                VERTICAL_VF,
                *encode_args(out_path),
            ]
        )
        return BackgroundClip(
            path=out_path,
            provider=self.kind,
            mood_tags=mood_tags,
            duration_sec=duration_sec,
        )
