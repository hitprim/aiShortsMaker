from abc import ABC, abstractmethod

from pydantic import BaseModel


class ChatMessage(BaseModel):
    """Сообщение чата. role: system | user | assistant."""

    role: str
    content: str


class LLMError(Exception):
    """Любой сбой обращения к LLM (сеть, не-200, кривой ответ).

    Один тип ошибки на весь слой, чтобы фолбэк ловил его независимо от провайдера.
    """


class LLMProvider(ABC):
    """Интерфейс генерации текста (§2: голый вызов, без LangChain).

    Возвращаем сырую строку - парсинг JSON-сценария делает сервис /generate,
    а не провайдер (вход != выход, §3).
    """

    name: str

    @abstractmethod
    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.8,
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> str:
        """Вернуть текст ответа. json_mode -> просим строгий JSON-объект."""
        ...
