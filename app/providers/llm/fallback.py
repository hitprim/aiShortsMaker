import logging

from app.providers.llm.base import ChatMessage, LLMError, LLMProvider

logger = logging.getLogger(__name__)


class FallbackLLM(LLMProvider):
    """Пробует primary, при LLMError переключается на fallback (§2).

    Сам реализует тот же интерфейс, поэтому код выше по стеку не знает,
    что под капотом два провайдера.
    """

    name = "fallback"

    def __init__(self, primary: LLMProvider, fallback: LLMProvider) -> None:
        self._primary = primary
        self._fallback = fallback

    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.8,
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> str:
        try:
            return await self._primary.complete(
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=json_mode,
            )
        except LLMError as exc:
            logger.warning(
                "LLM primary '%s' упал (%s), переключаюсь на '%s'",
                self._primary.name,
                exc,
                self._fallback.name,
            )
            return await self._fallback.complete(
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=json_mode,
            )
