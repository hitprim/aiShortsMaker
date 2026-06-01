from pathlib import Path
from uuid import uuid4

from app.domain.video import VideoArtifact
from app.media.ffmpeg import escape_filter_path, run_ffmpeg


class AssembleService:
    """Финальная сборка видео (выход /assemble, §7).

    Фон уже вертикальный 1080x1920 без звука; здесь прожигаем ASS-субтитры
    и подмешиваем озвучку. -shortest обрезает по более короткой дорожке.
    """

    def __init__(self, output_dir: str) -> None:
        self._output_dir = output_dir

    async def assemble(
        self,
        *,
        background_path: str,
        audio_path: str,
        ass_path: str,
        script_ref: str = "",
        basename: str | None = None,
    ) -> VideoArtifact:
        name = basename or uuid4().hex
        out_path = Path(self._output_dir) / f"{name}.mp4"
        out_path.parent.mkdir(parents=True, exist_ok=True)

        subs = escape_filter_path(ass_path)
        await run_ffmpeg(
            [
                "-y",
                "-i",
                background_path,
                "-i",
                audio_path,
                "-filter_complex",
                f"[0:v]subtitles='{subs}'[v]",
                "-map",
                "[v]",
                "-map",
                "1:a:0",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "veryfast",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-shortest",
                "-movflags",
                "+faststart",
                str(out_path),
            ]
        )

        return VideoArtifact(
            path=str(out_path),
            script_ref=script_ref or audio_path,
            background_ref=background_path,
            platform_targets=[],
        )
