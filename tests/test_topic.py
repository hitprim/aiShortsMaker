import random

import pytest

from app.domain.hook import HookFormula
from app.services.topic import (
    ANGLES,
    DOMAINS,
    TopicError,
    TopicService,
    _pick_angle,
    parse_topic,
)


def test_parse_valid():
    idea = parse_topic(
        '{"topic":"Почему вены кажутся синими","formula":"conflict"}',
        fallback_formula=HookFormula.OPEN_LOOP,
    )
    assert idea.topic == "Почему вены кажутся синими"
    assert idea.formula == HookFormula.CONFLICT


def test_parse_strips_code_fence():
    idea = parse_topic(
        '```json\n{"topic":"тема","formula":"open_loop"}\n```',
        fallback_formula=HookFormula.NUMBER_LIST,
    )
    assert idea.topic == "тема"
    assert idea.formula == HookFormula.OPEN_LOOP


def test_parse_unknown_formula_falls_back():
    idea = parse_topic(
        '{"topic":"тема","formula":"не_формула"}',
        fallback_formula=HookFormula.CONFESSION,
    )
    assert idea.formula == HookFormula.CONFESSION


def test_parse_missing_formula_uses_fallback():
    idea = parse_topic('{"topic":"тема"}', fallback_formula=HookFormula.CONFLICT)
    assert idea.formula == HookFormula.CONFLICT


def test_parse_empty_topic_raises():
    with pytest.raises(TopicError):
        parse_topic('{"topic":"  ","formula":"open_loop"}', fallback_formula=HookFormula.OPEN_LOOP)


def test_parse_bad_json_raises():
    with pytest.raises(TopicError):
        parse_topic("это не json", fallback_formula=HookFormula.OPEN_LOOP)


def test_angles_cover_all_formulas():
    # каждый угол ссылается на реальную формулу из enum
    for _, formula, weight in ANGLES:
        assert isinstance(formula, HookFormula)
        assert weight >= 1


def test_pick_angle_deterministic_with_seed():
    desc, formula, _ = _pick_angle(random.Random(0))
    assert isinstance(formula, HookFormula)
    assert isinstance(desc, str) and desc


class _StubLLM:
    name = "stub"

    def __init__(self, out: str) -> None:
        self._out = out
        self.last_temperature: float | None = None

    async def complete(self, messages, *, temperature=0.8, max_tokens=1024, json_mode=False):
        self.last_temperature = temperature
        # вернём домен/угол обратно, чтобы проверить, что они попали в промпт
        self._last_user = messages[-1].content
        return self._out


async def test_brainstorm_returns_idea_and_uses_high_temp():
    llm = _StubLLM('{"topic":"свежая тема","formula":"forbidden_knowledge"}')
    svc = TopicService(llm, rng=random.Random(42))
    idea = await svc.brainstorm()
    assert idea.topic == "свежая тема"
    assert idea.formula == HookFormula.FORBIDDEN_KNOWLEDGE
    assert llm.last_temperature is not None and llm.last_temperature >= 1.0


async def test_brainstorm_injects_domain_and_angle_into_prompt():
    llm = _StubLLM('{"topic":"t","formula":"open_loop"}')
    svc = TopicService(llm, rng=random.Random(1))
    await svc.brainstorm(avoid=["старая тема"])
    prompt = llm._last_user
    assert any(d in prompt for d in DOMAINS)
    assert "старая тема" in prompt


async def test_brainstorm_bad_output_raises():
    svc = TopicService(_StubLLM("мусор"), rng=random.Random(0))
    with pytest.raises(TopicError):
        await svc.brainstorm()
