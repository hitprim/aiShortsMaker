from pathlib import Path
from uuid import uuid4

from app.domain.subtitle import SubtitleTrack
from app.providers.align.base import Aligner
from app.services.ass import SubtitleStyle, render_karaoke_ass


class SubtitleService:
    """Субтитры (выход /subtitle). Выравнивание за Aligner, рендер в ASS (§6)."""

    def __init__(
        self,
        aligner: Aligner,
        output_dir: str,
        style: SubtitleStyle | None = None,
    ) -> None:
        self._aligner = aligner
        self._output_dir = output_dir
        self._style = style

    async def create(
        self, *, audio_path: str, text: str, basename: str | None = None
    ) -> SubtitleTrack:
        timings = await self._aligner.align(audio_path, text)
        ass = render_karaoke_ass(timings, self._style)

        name = basename or uuid4().hex
        out_path = Path(self._output_dir) / f"{name}.ass"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(ass, encoding="utf-8")

        return SubtitleTrack(ass_path=str(out_path), word_timings=timings)
