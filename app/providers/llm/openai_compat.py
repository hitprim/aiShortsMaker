import httpx

from app.providers.llm.base import ChatMessage, LLMError, LLMProvider


class OpenAICompatProvider(LLMProvider):
    """Базис для OpenAI-совместимых чат-API (DeepSeek, Groq и т.п.).

    Вся работа с httpx и разбор ответа здесь; подклассы лишь подставляют
    base_url и модель по умолчанию. Так смена провайдера не трогает код выше.
    """

    name = "openai_compat"
    base_url = ""
    default_model = ""

    def __init__(
        self,
        api_key: str,
        *,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        if not api_key:
            raise LLMError(f"{self.name}: пустой api_key")
        self._api_key = api_key
        self._model = model or self.default_model
        self._base_url = (base_url or self.base_url).rstrip("/")
        self._timeout = timeout

    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.8,
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> str:
        payload: dict = {
            "model": self._model,
            "messages": [m.model_dump() for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            raise LLMError(
                f"{self.name}: {exc.response.status_code} {exc.response.text[:200]}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"{self.name}: сетевой сбой - {exc}") from exc

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"{self.name}: неожиданная форма ответа - {data}") from exc

        if not content:
            raise LLMError(f"{self.name}: пустой content в ответе")
        return content
