from pydantic import BaseModel, Field, field_validator

from app.domain.hook import HookFormula


class BodySegment(BaseModel):
    """Кусок сценария между хуком и CTA, привязанный к раскадровке.

    visual_cue - подсказка, какой визуал/настроение идёт под этот сегмент
    (используется при выборе фона и mood_tags). order - порядок в сценарии.
    """

    text: str
    visual_cue: str | None = None
    order: int = Field(ge=0)


class ScriptDraft(BaseModel):
    """Сгенерированный сценарий одного видео (выход /generate).

    Жёсткая структура из §3, §7: хук 0-2с -> нагнетание (body_segments) ->
    развязка -> обрезанный финал в cta для досмотра.
    """

    hook_text: str
    formula: HookFormula
    body_segments: list[BodySegment]
    cta: str
    est_duration_sec: float = Field(gt=0)
    # Метаданные для публикации (§11): цепляющий заголовок и хештеги под платформу.
    # Опциональны - старые сценарии без них валидны; заполняет их /generate.
    title: str = ""
    hashtags: list[str] = Field(default_factory=list)
    # Готовый промпт для text-to-video генератора (Seedance/Kling и т.п.).
    # Описывает ТОЛЬКО визуал под тему - чтобы вручную сделанный AI-клип совпадал
    # со сценарием (human-in-the-loop, ручной фон). Опционален.
    video_prompt: str = ""

    @field_validator("hashtags", mode="before")
    @classmethod
    def _clean_hashtags(cls, v: object) -> object:
        """Нормализуем теги: убираем '#', пробелы и пустые. Храним без решётки -
        её добавит слой публикации. Так теги одинаковы для YouTube/VK/TikTok."""
        if not isinstance(v, list):
            return v
        out: list[str] = []
        seen: set[str] = set()
        for item in v:
            tag = str(item).lstrip("#").strip().replace(" ", "")
            key = tag.lower()
            if tag and key not in seen:
                seen.add(key)
                out.append(tag)
        return out
