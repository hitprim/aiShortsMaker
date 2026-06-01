import json

from pydantic import ValidationError

from app.domain.hook import HookFormula
from app.domain.script import ScriptDraft
from app.learning.feedback import FewShotExample, FewShotSource, SeedFewShot
from app.providers.llm.base import ChatMessage, LLMProvider


class GenerateError(Exception):
    """LLM вернул не то: невалидный JSON или не проходит схему ScriptDraft."""


_FORMULAS = ", ".join(f.value for f in HookFormula)

SYSTEM_PROMPT = f"""Ты сценарист коротких вертикальных видео (Shorts / VK Клипы) на русском языке.
Твоя задача - написать сценарий на 30-45 секунд (примерно 80-110 слов озвучки).

Жёсткая структура (соблюдай строго):
1. hook_text - крючок на первые 0-2 секунды. Коротко, бьёт сразу, держит палец на экране.
2. body_segments - нагнетание и развязка по нарастающей. Каждый сегмент - короткая мысль
   с привязкой к визуалу (visual_cue: настроение/что показать под этот кусок).
3. cta - обрезанный финал, который заставляет досмотреть и пересмотреть (недосказанность,
   вопрос, обрыв на самом интересном). НЕ призыв "подпишись".
4. title - вирусный, завлекающий заголовок ролика (до ~70 символов). Любопытство, интрига,
   эмоция. Можно КАПС для одного-двух ключевых слов. БЕЗ кликбейта-обмана: заголовок должен
   честно отражать видео. НЕ "подпишись", НЕ ставь хештеги в title.
5. hashtags - 5-8 релевантных хештегов под Shorts/Клипы. Смесь: 1-2 широких (shorts, вирусное)
   и остальные по теме. Каждый тег одним словом, БЕЗ пробелов внутри. Решётку "#" не ставь -
   её добавит слой публикации.
6. video_prompt - готовый промпт для text-to-video генератора (Seedance/Kling/Veo). Пиши его
   ПО-АНГЛИЙСКИ. Это сюрреалистичный, чуть безумный визуал по теме - добавь РОВНО один
   неожиданный твист, делающий сцену странной и запоминающейся: антропоморфизм (животное ходит
   на двух лапах, наливает кофе, читает газету), невозможная физика, неуместный масштаб, логика
   сна. Абсурд должен быть СВЯЗАН с темой, а не случайный. Сюрреализм, но красиво и киношно:
   опиши сцену, главный странный объект и его абсурдное действие, движение камеры, свет, стиль.
   Вертикальный кадр 9:16. БЕЗ текста и надписей в кадре (сверху лягут субтитры), оставь воздух
   снизу под субтитры. 1-3 предложения.

Формула хука (formula) - одна из: {_FORMULAS}.
Если формула задана пользователем - следуй ей. Если нет - выбери самую подходящую под тему.

Правила оформления:
- Только русский язык (хештеги могут быть латиницей).
- Дефис "-", НИКОГДА длинное тире.
- Живой разговорный тон, без канцелярита и без маркетинга.

Верни СТРОГО JSON-объект ровно такой формы, без markdown и пояснений:
{{
  "hook_text": "строка",
  "formula": "одна из формул выше",
  "body_segments": [
    {{"text": "строка", "visual_cue": "строка или null", "order": 0}}
  ],
  "cta": "строка",
  "est_duration_sec": число (оценка длительности озвучки в секундах),
  "title": "вирусный заголовок ролика",
  "hashtags": ["тег1", "тег2", "тег3"],
  "video_prompt": "english surreal text-to-video prompt with one absurd twist tied to the topic"
}}"""


def _render_examples(examples: list[FewShotExample]) -> str:
    lines = [f"- [{e.formula.value}] {e.hook_text}" for e in examples]
    return "Примеры сильных хуков (ориентир по стилю, не копируй дословно):\n" + "\n".join(lines)


def _build_user_prompt(topic: str, formula: HookFormula | None, target_duration_sec: float) -> str:
    parts = [f"Тема видео: {topic}"]
    if formula is not None:
        parts.append(f"Обязательная формула хука: {formula.value}")
    parts.append(f"Целевая длительность: ~{int(target_duration_sec)} секунд.")
    return "\n".join(parts)


def _strip_code_fence(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1] if "\n" in text else text
        if text.endswith("```"):
            text = text[:-3]
        # убрать возможный язык в первой строке (json)
        text = text.strip()
        if text.startswith("json"):
            text = text[4:].strip()
    return text


def parse_script(raw: str) -> ScriptDraft:
    """Распарсить ответ LLM в ScriptDraft. Маппинг сырого текста в домен (§3)."""
    cleaned = _strip_code_fence(raw)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise GenerateError(f"невалидный JSON от LLM: {exc}") from exc
    try:
        return ScriptDraft.model_validate(data)
    except ValidationError as exc:
        raise GenerateError(f"JSON не проходит схему ScriptDraft: {exc}") from exc


class GenerateService:
    """Генерация сценария (выход /generate). За интерфейсом LLMProvider (§8)."""

    def __init__(self, llm: LLMProvider, fewshot: FewShotSource | None = None) -> None:
        self._llm = llm
        # без источника - seed-only (тесты, прогон без БД); петля подключается через DI
        self._fewshot = fewshot or SeedFewShot()

    async def generate(
        self,
        *,
        topic: str,
        formula: HookFormula | None = None,
        target_duration_sec: float = 35.0,
    ) -> ScriptDraft:
        examples = await self._fewshot.build(formula=formula, limit=5)
        messages = [
            ChatMessage(role="system", content=SYSTEM_PROMPT),
            ChatMessage(role="system", content=_render_examples(examples)),
            ChatMessage(
                role="user",
                content=_build_user_prompt(topic, formula, target_duration_sec),
            ),
        ]
        raw = await self._llm.complete(messages, temperature=0.9, max_tokens=1200, json_mode=True)
        return parse_script(raw)
