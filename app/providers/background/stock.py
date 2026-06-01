import random
import tempfile
from pathlib import Path

import httpx

from app.domain.background import BackgroundClip, BackgroundProviderKind
from app.media.ffmpeg import FPS, HEIGHT, WIDTH, encode_args, run_ffmpeg
from app.providers.background.base import BackgroundError, BackgroundProvider

_PEXELS_SEARCH = "https://api.pexels.com/v1/search"


def _kenburns_vf(duration_sec: float) -> str:
    """Скейл под вертикаль + медленный zoompan (эффект Кена Бёрнса, §4)."""
    frames = max(1, int(duration_sec * FPS))
    return (
        f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        f"zoompan=z='min(zoom+0.0005,1.5)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    )


class StockProvider(BackgroundProvider):
    """Сток-фото с Pexels + ken burns (§4).

    Ищем фото по mood_tags (portrait), качаем и оживляем zoompan'ом в видео.
    """

    kind = BackgroundProviderKind.STOCK

    def __init__(
        self, api_key: str, rng: random.Random | None = None, timeout: float = 30.0
    ) -> None:
        if not api_key:
            raise BackgroundError("StockProvider: пустой PEXELS_API_KEY")
        self._api_key = api_key
        self._rng = rng or random.Random()
        self._timeout = timeout

    async def _search_photo_url(self, query: str) -> str:
        headers = {"Authorization": self._api_key}
        params = {"query": query, "orientation": "portrait", "per_page": 15}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(_PEXELS_SEARCH, headers=headers, params=params)
                resp.raise_for_status()
                photos = resp.json().get("photos", [])
        except httpx.HTTPError as exc:
            raise BackgroundError(f"Pexels: сбой запроса - {exc}") from exc
        if not photos:
            raise BackgroundError(f"Pexels: ничего не найдено по '{query}'")
        return self._rng.choice(photos)["src"]["large2x"]

    async def _download(self, url: str) -> Path:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                data = resp.content
        except httpx.HTTPError as exc:
            raise BackgroundError(f"Pexels: не скачать фото - {exc}") from exc
        tmp = Path(tempfile.gettempdir()) / f"pexels_{self._rng.randrange(1_000_000)}.jpg"
        tmp.write_bytes(data)
        return tmp

    async def provide(
        self, *, duration_sec: float, mood_tags: list[str], out_path: str
    ) -> BackgroundClip:
        query = " ".join(mood_tags) if mood_tags else "abstract background"
        url = await self._search_photo_url(query)
        photo = await self._download(url)

        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        try:
            await run_ffmpeg(
                [
                    "-y",
                    "-loop",
                    "1",
                    "-i",
                    str(photo),
                    "-t",
                    str(duration_sec),
                    "-vf",
                    _kenburns_vf(duration_sec),
                    *encode_args(out_path),
                ]
            )
        finally:
            photo.unlink(missing_ok=True)

        return BackgroundClip(
            path=out_path,
            provider=self.kind,
            mood_tags=mood_tags,
            duration_sec=duration_sec,
        )
