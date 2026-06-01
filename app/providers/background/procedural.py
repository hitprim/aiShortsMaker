from app.domain.background import BackgroundClip, BackgroundProviderKind
from app.providers.background.base import BackgroundProvider


class ProceduralProvider(BackgroundProvider):
    """ЗАГЛУШКА (§4). Реализация в Phase 1.5.

    План: оффлайн-рендер GLSL через moderngl (headless OpenGL), кадры -> FFmpeg.
    Надёжнее Three.js/Puppeteer для батча и переиспользует Shadertoy-опыт автора.
    Точка расширения: интерфейс уже совпадает, подключится без правок выше.
    """

    kind = BackgroundProviderKind.PROCEDURAL

    async def provide(
        self, *, duration_sec: float, mood_tags: list[str], out_path: str
    ) -> BackgroundClip:
        # TODO(Phase 1.5): рендер шейдера через moderngl -> кадры -> ffmpeg
        raise NotImplementedError("ProceduralProvider будет реализован в Phase 1.5 (§4)")
