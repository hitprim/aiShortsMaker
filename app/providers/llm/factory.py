from app.config import Settings, get_settings
from app.providers.llm.base import LLMError, LLMProvider
from app.providers.llm.deepseek import DeepSeekProvider
from app.providers.llm.fallback import FallbackLLM
from app.providers.llm.groq import GroqProvider


def build_llm(settings: Settings | None = None) -> LLMProvider:
    """Собрать LLM из настроек: DeepSeek primary + Groq fallback (§2).

    - оба ключа есть -> FallbackLLM(deepseek, groq)
    - только один -> этот провайдер без фолбэка
    - ни одного -> LLMError (конфиг неполный)
    """
    settings = settings or get_settings()

    deepseek = (
        DeepSeekProvider(
            settings.deepseek_api_key,
            model=settings.deepseek_model,
            base_url=settings.deepseek_base_url,
        )
        if settings.deepseek_api_key
        else None
    )
    groq = GroqProvider(settings.groq_api_key) if settings.groq_api_key else None

    if deepseek and groq:
        return FallbackLLM(deepseek, groq)
    if deepseek:
        return deepseek
    if groq:
        return groq
    raise LLMError("не задан ни DEEPSEEK_API_KEY, ни GROQ_API_KEY")
