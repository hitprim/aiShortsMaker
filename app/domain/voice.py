from pydantic import BaseModel

from app.domain.timing import WordTiming


class VoiceTrack(BaseModel):
    """Озвучка сценария (выход /synthesize).

    word_timings нужны субтитрам (караоке-подсветка) и для оценки реальной
    длительности видео.
    """

    audio_path: str
    word_timings: list[WordTiming]
