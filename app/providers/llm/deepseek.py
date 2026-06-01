from app.providers.llm.openai_compat import OpenAICompatProvider


class DeepSeekProvider(OpenAICompatProvider):
    """Основной LLM (§2). OpenAI-совместимый, поддерживает json_object."""

    name = "deepseek"
    base_url = "https://api.deepseek.com"
    default_model = "deepseek-chat"
