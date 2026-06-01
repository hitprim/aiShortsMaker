from app.providers.llm.openai_compat import OpenAICompatProvider


class GroqProvider(OpenAICompatProvider):
    """Фолбэк-LLM (§2). OpenAI-совместимый эндпоинт Groq."""

    name = "groq"
    base_url = "https://api.groq.com/openai/v1"
    default_model = "llama-3.3-70b-versatile"
