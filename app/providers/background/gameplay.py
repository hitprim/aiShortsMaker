import random
from pathlib import Path

from app.domain.background import BackgroundClip, BackgroundProviderKind
from app.media.ffmpeg import VERTICAL_VF, encode_args, probe_duration, run_ffmpeg
from app.providers.background.base import BackgroundError, BackgroundProvider

_VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}


class GameplayProvider(BackgroundProvider):
    """Нарезка случайного фрагмента из длинного фонового видео (§4).

    Берём случайный файл из gameplay-папки и вырезаем кусок нужной длины
    со случайной позиции, приводя к вертикали.
    """

    kind = BackgroundProviderKind.GAMEPLAY

    def __init__(self, gameplay_dir: str, rng: random.Random | None = None) -> None:
        self._dir = Path(gameplay_dir)
        self._rng = rng or random.Random()

    def _pick_source(self) -> Path:
        files = [p for p in self._dir.glob("*") if p.suffix.lower() in _VIDEO_EXTS]
        if not files:
            raise BackgroundError(f"нет gameplay-видео в {self._dir}")
        return self._rng.choice(files)

    async def provide(
        self, *, duration_sec: float, mood_tags: list[str], out_path: str
    ) -> BackgroundClip:
        src = self._pick_source()
        total = await probe_duration(str(src))
        start = self._rng.uniform(0, max(0.0, total - duration_sec))

        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        await run_ffmpeg(
            [
                "-y",
                "-ss",
                str(start),
                "-i",
                str(src),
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
