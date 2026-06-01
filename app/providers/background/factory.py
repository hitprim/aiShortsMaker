from pathlib import Path

from app.config import Settings, get_settings
from app.providers.background.base import BackgroundError, BackgroundProvider
from app.providers.background.gameplay import GameplayProvider
from app.providers.background.loop_library import LoopLibraryProvider, load_manifest
from app.providers.background.selector import BackgroundSelector
from app.providers.background.stock import StockProvider

# Микс фонов 50/50 между петлями и геймплеем (§9: не один тип фона на канал).
# Раньше петли доминировали (3.0), но залипательный gameplay-фон хочется так же часто.
_WEIGHTS = {
    "loop_library": 1.0,
    "gameplay": 1.0,
    "stock": 1.0,
}


def build_background_selector(settings: Settings | None = None) -> BackgroundSelector:
    """Собрать селектор из доступных провайдеров (§4).

    Включаем провайдера только если под него есть ресурсы: непустой манифест
    петель, файлы gameplay, ключ Pexels. Procedural - заглушка, не включаем.
    """
    settings = settings or get_settings()
    providers: list[BackgroundProvider] = []
    weights: list[float] = []

    manifest_path = Path(settings.loops_dir) / "manifest.json"
    if manifest_path.exists() and load_manifest(str(manifest_path)).loops:
        providers.append(LoopLibraryProvider(settings.loops_dir))
        weights.append(_WEIGHTS["loop_library"])

    gameplay_dir = Path(settings.gameplay_dir)
    if gameplay_dir.exists() and any(gameplay_dir.glob("*.mp4")):
        providers.append(GameplayProvider(settings.gameplay_dir))
        weights.append(_WEIGHTS["gameplay"])

    if settings.pexels_api_key:
        providers.append(StockProvider(settings.pexels_api_key))
        weights.append(_WEIGHTS["stock"])

    if not providers:
        raise BackgroundError(
            "нет доступных фон-провайдеров: пустой манифест петель, "
            "нет gameplay и нет PEXELS_API_KEY"
        )
    return BackgroundSelector(providers, weights=weights)
