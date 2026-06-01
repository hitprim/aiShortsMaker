from app.domain.voice import VoiceTrack
from app.providers.tts.base import TTSProvider


class ElevenLabsProvider(TTSProvider):
    """Заглушка (§2, §6). ElevenLabs - опциональный платный провайдер позже.

    Точка расширения: интерфейс тот же, поэтому подключится без правок выше по стеку.
    """

    name = "elevenlabs"

    async def synthesize(self, text: str, *, out_path: str) -> VoiceTrack:
        raise NotImplementedError("ElevenLabs провайдер будет добавлен позже (§2)")
