import random
from pathlib import Path

from pydantic import BaseModel

from app.domain.background import BackgroundClip, BackgroundProviderKind
from app.media.ffmpeg import VERTICAL_VF, encode_args, run_ffmpeg
from app.providers.background.base import BackgroundError, BackgroundProvider


class LoopEntry(BaseModel):
    """Запись в manifest.json: имя файла петли + теги настроения."""

    file: str
    mood_tags: list[str] = []


class LoopManifest(BaseModel):
    loops: list[LoopEntry] = []


def load_manifest(manifest_path: str) -> LoopManifest:
    path = Path(manifest_path)
    if not path.exists():
        raise BackgroundError(f"манифест петель не найден: {manifest_path}")
    return LoopManifest.model_validate_json(path.read_text(encoding="utf-8"))


def select_loop(loops: list[LoopEntry], mood_tags: list[str], rng: random.Random) -> LoopEntry:
    """Выбрать петлю: максимум пересечения по mood_tags, среди равных - случайно.

    Пустые mood_tags -> случайная петля. Чистая функция, тестируется без ffmpeg.
    """
    if not loops:
        raise BackgroundError("в манифесте нет петель")
    if not mood_tags:
        return rng.choice(loops)

    wanted = set(mood_tags)
    best = max(len(wanted & set(e.mood_tags)) for e in loops)
    candidates = [e for e in loops if len(wanted & set(e.mood_tags)) == best]
    return rng.choice(candidates)


class LoopLibraryProvider(BackgroundProvider):
    """Главное преимущество (§4): выбор готовой бесшовной петли - нулевая стоимость рендера.

    Рендер сводится к зацикливанию выбранной петли до нужной длительности и
    приведению к вертикали 1080x1920.
    """

    kind = BackgroundProviderKind.LOOP_LIBRARY

    def __init__(self, loops_dir: str, rng: random.Random | None = None) -> None:
        self._loops_dir = Path(loops_dir)
        self._rng = rng or random.Random()

    async def provide(
        self, *, duration_sec: float, mood_tags: list[str], out_path: str
    ) -> BackgroundClip:
        manifest = load_manifest(str(self._loops_dir / "manifest.json"))
        entry = select_loop(manifest.loops, mood_tags, self._rng)

        src = self._loops_dir / entry.file
        if not src.exists():
            raise BackgroundError(f"файл петли не найден: {src}")

        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        await run_ffmpeg(
            [
                "-y",
                "-stream_loop",
                "-1",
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
            mood_tags=entry.mood_tags,
            duration_sec=duration_sec,
        )
