import random

from app.domain.background import BackgroundClip
from app.providers.background.base import BackgroundError, BackgroundProvider


class BackgroundSelector:
    """Выбирает провайдера на каждое видео (§4: рандомно, с весами).

    Веса позволяют отдать приоритет LoopLibrary (главная фишка). Микс провайдеров
    важен сам по себе - не один тип фона на канал (§9).
    """

    def __init__(
        self,
        providers: list[BackgroundProvider],
        weights: list[float] | None = None,
        rng: random.Random | None = None,
    ) -> None:
        if not providers:
            raise BackgroundError("BackgroundSelector: нет ни одного провайдера")
        if weights is not None and len(weights) != len(providers):
            raise BackgroundError("BackgroundSelector: длины providers и weights не совпадают")
        self._providers = providers
        self._weights = weights
        self._rng = rng or random.Random()

    def pick(self) -> BackgroundProvider:
        if self._weights:
            return self._rng.choices(self._providers, weights=self._weights)[0]
        return self._rng.choice(self._providers)

    async def select(
        self, *, duration_sec: float, mood_tags: list[str], out_path: str
    ) -> BackgroundClip:
        provider = self.pick()
        return await provider.provide(
            duration_sec=duration_sec, mood_tags=mood_tags, out_path=out_path
        )
