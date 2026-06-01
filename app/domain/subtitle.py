from pydantic import BaseModel

from app.domain.timing import WordTiming


class SubtitleTrack(BaseModel):
    """Субтитры в формате ASS (выход /subtitle).

    ass_path - готовый ASS-файл (караоке-стиль, крупный шрифт). word_timings
    сохраняем рядом, чтобы не перечитывать ASS при пересборке.
    """

    ass_path: str
    word_timings: list[WordTiming]
