from pathlib import Path
from uuid import uuid4

from app.domain.background import BackgroundClip
from app.providers.background.file_source import FileBackgroundProvider
from app.providers.background.selector import BackgroundSelector


class BackgroundService:
    """Выбор и подготовка фона (выход /background). За BackgroundSelector (§4)."""

    def __init__(self, selector: BackgroundSelector, output_dir: str) -> None:
        self._selector = selector
        self._output_dir = output_dir

    def _out_path(self, basename: str | None) -> str:
        name = basename or uuid4().hex
        return str(Path(self._output_dir) / f"{name}_bg.mp4")

    async def provide(
        self,
        *,
        duration_sec: float,
        mood_tags: list[str] | None = None,
        basename: str | None = None,
    ) -> BackgroundClip:
        return await self._selector.select(
            duration_sec=duration_sec,
            mood_tags=mood_tags or [],
            out_path=self._out_path(basename),
        )

    async def provide_from_file(
        self,
        source_path: str,
        *,
        duration_sec: float,
        mood_tags: list[str] | None = None,
        basename: str | None = None,
    ) -> BackgroundClip:
        """Фон из заданного файла (ручной AI-клип) в обход селектора (§4)."""
        provider = FileBackgroundProvider(source_path)
        return await provider.provide(
            duration_sec=duration_sec,
            mood_tags=mood_tags or [],
            out_path=self._out_path(basename),
        )
