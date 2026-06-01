from pydantic import BaseModel, Field


class WordTiming(BaseModel):
    """Тайминг одного слова. Общий тип для озвучки и субтитров.

    start/end - секунды от начала аудиодорожки. Источник - TTS-границы слов
    или WhisperX word-level alignment.
    """

    word: str
    start: float = Field(ge=0)
    end: float = Field(ge=0)
