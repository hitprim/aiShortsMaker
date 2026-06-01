import pytest

from app.config import Settings
from app.providers.llm.base import LLMError
from app.providers.llm.deepseek import DeepSeekProvider
from app.providers.llm.factory import build_llm
from app.providers.llm.fallback import FallbackLLM
from app.providers.llm.groq import GroqProvider


class _OK:
    name = "ok"

    async def complete(self, messages, **kwargs):
        return "ok"


class _Boom:
    name = "boom"

    async def complete(self, messages, **kwargs):
        raise LLMError("упал")


async def test_fallback_primary_ok():
    assert await FallbackLLM(_OK(), _Boom()).complete([]) == "ok"


async def test_fallback_switches_on_error():
    assert await FallbackLLM(_Boom(), _OK()).complete([]) == "ok"


async def test_fallback_both_fail():
    with pytest.raises(LLMError):
        await FallbackLLM(_Boom(), _Boom()).complete([])


def _settings(**kw) -> Settings:
    base = {"deepseek_api_key": "", "groq_api_key": ""}
    base.update(kw)
    return Settings(**base)


def test_build_both_keys_gives_fallback():
    llm = build_llm(_settings(deepseek_api_key="a", groq_api_key="b"))
    assert isinstance(llm, FallbackLLM)


def test_build_only_deepseek():
    assert isinstance(build_llm(_settings(deepseek_api_key="a")), DeepSeekProvider)


def test_build_only_groq():
    assert isinstance(build_llm(_settings(groq_api_key="b")), GroqProvider)


def test_build_no_keys_raises():
    with pytest.raises(LLMError):
        build_llm(_settings())
