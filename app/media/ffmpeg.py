import asyncio

# Целевой холст Shorts (§9)
WIDTH = 1080
HEIGHT = 1920
FPS = 30

# Вписать с заполнением и обрезать по центру до вертикали + зафиксировать fps
VERTICAL_VF = (
    f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
    f"crop={WIDTH}:{HEIGHT},fps={FPS}"
)


class FFmpegError(Exception):
    """Ненулевой код ffmpeg/ffprobe или нечитаемый вывод."""


async def run_ffmpeg(args: list[str]) -> None:
    """Запустить ffmpeg. При ненулевом коде - FFmpegError с хвостом stderr."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        tail = stderr.decode("utf-8", errors="ignore")[-500:]
        raise FFmpegError(f"ffmpeg вернул {proc.returncode}: {tail}")


async def probe_duration(path: str) -> float:
    """Длительность видео/аудио в секундах через ffprobe."""
    proc = await asyncio.create_subprocess_exec(
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        path,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise FFmpegError(f"ffprobe вернул {proc.returncode}: {stderr.decode(errors='ignore')}")
    try:
        return float(stdout.decode().strip())
    except ValueError as exc:
        raise FFmpegError(f"ffprobe: не удалось прочитать длительность {path}") from exc


def encode_args(out_path: str) -> list[str]:
    """Общий хвост видеокодирования: H.264, yuv420p, без звука (звук добавит /assemble)."""
    return [
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "veryfast",
        out_path,
    ]


def escape_filter_path(path: str) -> str:
    """Экранировать путь для фильтра ffmpeg (subtitles=...).

    На Windows главные боли - обратные слеши и двоеточие диска. Внутри
    filtergraph значение оборачивается в одинарные кавычки вызывающим кодом.
    """
    return path.replace("\\", "/").replace(":", "\\:")
