import json
import random
from dataclasses import dataclass

from app.domain.hook import HookFormula
from app.providers.llm.base import ChatMessage, LLMProvider
from app.services.generate import _strip_code_fence


class TopicError(Exception):
    """LLM вернул не то: невалидный JSON или пустая тема."""


# Предметные области - чтобы темы не липли к одному домену (космос-космос-космос).
DOMAINS = [
    "космос и астрономия",
    "история и древние цивилизации",
    "психология и работа мозга",
    "природа и животные",
    "океан и глубоководье",
    "технологии и будущее",
    "деньги, экономика и бизнес",
    "тело человека и медицина",
    "еда и её химия",
    "нераскрытые тайны и загадки",
    "искусство и культура",
    "язык, слова и их происхождение",
    "физика и устройство мира",
    "география и странные места планеты",
    "мифы, которые все считают правдой",
    "обычные вещи и их скрытая история",
    "спорт и пределы человеческого тела",
    "преступления и расследования",
    "великие изобретения и провалы",
    "климат и катастрофы",
]

# Угол подачи -> формула хука + вес. number_list намеренно с низким весом,
# чтобы темы не сводились к вечным "5 фактов" / "топ-N".
ANGLES: list[tuple[str, HookFormula, int]] = [
    ("интрига с недосказанностью, обрыв на самом интересном", HookFormula.OPEN_LOOP, 3),
    ("спор и противоречие, развенчание популярного мнения", HookFormula.CONFLICT, 3),
    ("то, что скрывают или о чём не принято говорить вслух", HookFormula.FORBIDDEN_KNOWLEDGE, 3),
    ("личное признание, история от первого лица", HookFormula.CONFESSION, 2),
    ("список фактов под счёт", HookFormula.NUMBER_LIST, 1),
]


@dataclass(frozen=True)
class TopicIdea:
    """Результат брейнсторма: тема + формула хука, под которую её придумали."""

    topic: str
    formula: HookFormula


SYSTEM_PROMPT = """Ты продюсер коротких вирусных видео (Shorts) на русском языке.
Задача - придумать РОВНО ОДНУ свежую цепляющую тему для одного ролика на 30-45 секунд.

Требования к теме:
- Конкретная и узкая, а не общая ("Почему вены кажутся синими, хотя кровь красная",
  а не "Интересные факты о теле").
- Вызывает любопытство с первой секунды, обещает неожиданную развязку.
- Реальная и правдивая, без выдуманных фактов.
- На русском языке, живой формулировкой, без канцелярита.
- НЕ обязательно формат "N фактов" или "топ-5" - опирайся на заданный угол подачи.
- Дефис "-", не длинное тире.

Верни СТРОГО JSON-объект без markdown и пояснений:
{"topic": "тема одной строкой", "formula": "одна из формул хука"}"""


def _build_user_prompt(
    domain: str, angle_desc: str, formula: HookFormula, avoid: list[str]
) -> str:
    parts = [
        f"Предметная область: {domain}.",
        f"Угол подачи: {angle_desc}.",
        f"Формула хука: {formula.value} - тема должна органично лечь под неё.",
    ]
    if avoid:
        joined = "; ".join(avoid)
        parts.append(f"НЕ повторяй и не пересекайся по смыслу с недавними темами: {joined}.")
    parts.append("Дай тему, непохожую на заезженные шаблоны.")
    return "\n".join(parts)


def _pick_angle(rng: random.Random) -> tuple[str, HookFormula, int]:
    weights = [w for _, _, w in ANGLES]
    return rng.choices(ANGLES, weights=weights, k=1)[0]


def parse_topic(raw: str, *, fallback_formula: HookFormula) -> TopicIdea:
    """Распарсить ответ LLM в TopicIdea. Маппинг сырого текста в результат сервиса."""
    cleaned = _strip_code_fence(raw)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise TopicError(f"невалидный JSON от LLM: {exc}") from exc
    if not isinstance(data, dict):
        raise TopicError("ожидался JSON-объект с полем topic")
    topic = str(data.get("topic") or "").strip()
    if not topic:
        raise TopicError("LLM не вернул topic")
    raw_formula = data.get("formula")
    try:
        formula = HookFormula(raw_formula) if raw_formula else fallback_formula
    except ValueError:
        # модель вернула формулу не из enum - не валимся, берём заданный угол
        formula = fallback_formula
    return TopicIdea(topic=topic, formula=formula)


class TopicService:
    """Брейнсторм темы для авто-воркфлоу (§11). За интерфейсом LLMProvider (§8).

    Разнообразие - не на совести модели: домен и угол подачи выбираем случайно
    сами и кладём в промпт, плюс высокая температура. number_list редкий, чтобы
    не скатываться в вечные "N фактов". rng инжектируется - тесты детерминированы.
    """

    def __init__(self, llm: LLMProvider, rng: random.Random | None = None) -> None:
        self._llm = llm
        self._rng = rng or random.Random()

    async def brainstorm(self, *, avoid: list[str] | None = None) -> TopicIdea:
        domain = self._rng.choice(DOMAINS)
        angle_desc, formula, _ = _pick_angle(self._rng)
        messages = [
            ChatMessage(role="system", content=SYSTEM_PROMPT),
            ChatMessage(
                role="user",
                content=_build_user_prompt(domain, angle_desc, formula, avoid or []),
            ),
        ]
        raw = await self._llm.complete(
            messages, temperature=1.1, max_tokens=300, json_mode=True
        )
        return parse_topic(raw, fallback_formula=formula)
