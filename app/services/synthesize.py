from pathlib import Path
from uuid import uuid4

from app.domain.voice import VoiceTrack
from app.providers.tts.base import TTSProvider


class SynthesizeService:
    """Озвучка сценария (выход /synthesize). За интерфейсом TTSProvider (§8).

    Решает, куда писать аудио (output_dir + имя); сам синтез делает провайдер.
    """

    def __init__(self, tts: TTSProvider, output_dir: str) -> None:
        self._tts = tts
        self._output_dir = output_dir

    async def synthesize(self, text: str, *, basename: str | None = None) -> VoiceTrack:
        name = basename or uuid4().hex
        out_path = Path(self._output_dir) / f"{name}.mp3"
        return await self._tts.synthesize(text, out_path=str(out_path))
