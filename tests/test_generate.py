import pytest

from app.domain.hook import HookFormula
from app.services.generate import (
    GenerateError,
    GenerateService,
    _strip_code_fence,
    parse_script,
)

VALID = (
    '{"hook_text":"крючок","formula":"open_loop",'
    '"body_segments":[{"text":"раз","visual_cue":null,"order":0}],'
    '"cta":"а дальше?","est_duration_sec":30}'
)


def test_strip_plain():
    assert _strip_code_fence('{"a":1}') == '{"a":1}'


def test_strip_fenced_json():
    assert _strip_code_fence('```json\n{"a":1}\n```') == '{"a":1}'


def test_strip_fenced_plain():
    assert _strip_code_fence('```\n{"a":1}\n```') == '{"a":1}'


def test_parse_valid():
    draft = parse_script(VALID)
    assert draft.formula == HookFormula.OPEN_LOOP
    assert draft.body_segments[0].text == "раз"
    assert draft.cta == "а дальше?"
    # title/hashtags/video_prompt опциональны - старый JSON без них валиден
    assert draft.title == ""
    assert draft.hashtags == []
    assert draft.video_prompt == ""


def test_parse_with_title_and_hashtags_normalized():
    raw = (
        '{"hook_text":"к","formula":"open_loop",'
        '"body_segments":[{"text":"раз","visual_cue":null,"order":0}],'
        '"cta":"?","est_duration_sec":30,'
        '"title":"ОН НЕ ОЖИДАЛ такого финала",'
        '"hashtags":["#shorts"," вирусное ","Shorts","#история"],'
        '"video_prompt":"dark rainy city at night, slow cinematic camera, 9:16"}'
    )
    draft = parse_script(raw)
    assert draft.title == "ОН НЕ ОЖИДАЛ такого финала"
    # решётки и пробелы убраны, дубль Shorts/#shorts схлопнут (без учёта регистра)
    assert draft.hashtags == ["shorts", "вирусное", "история"]
    assert draft.video_prompt.startswith("dark rainy city")


def test_parse_bad_json():
    with pytest.raises(GenerateError):
        parse_script("это не json")


def test_parse_schema_fail():
    with pytest.raises(GenerateError):
        parse_script('{"hook_text":"только хук"}')


class _StubLLM:
    name = "stub"

    def __init__(self, out: str) -> None:
        self._out = out

    async def complete(self, messages, *, temperature=0.8, max_tokens=1024, json_mode=False):
        return self._out


async def test_generate_service_uses_seed_and_parses():
    svc = GenerateService(_StubLLM(VALID))
    draft = await svc.generate(topic="тема видео", formula=HookFormula.OPEN_LOOP)
    assert draft.hook_text == "крючок"


async def test_generate_service_bad_output_raises():
    svc = GenerateService(_StubLLM("мусор"))
    with pytest.raises(GenerateError):
        await svc.generate(topic="тема видео")
