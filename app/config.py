from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Конфиг из env (§8: секреты только через окружение, не хардкодим).

    Ключи опциональны на этапе каркаса - провайдеры появятся на следующих шагах
    и сами проверят наличие нужных ключей.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM (§2): DeepSeek основной, Groq фолбэк
    deepseek_api_key: str | None = None
    groq_api_key: str | None = None
    # Необязательные override для DeepSeek-провайдера: позволяют пустить тот же
    # OpenAI-совместимый код через другой шлюз (напр. OpenRouter) без правок кода.
    deepseek_base_url: str | None = None
    deepseek_model: str | None = None

    # Фон
    pexels_api_key: str | None = None

    # TTS (§2): RU-голос edge-tts
    tts_voice: str = "ru-RU-SvetlanaNeural"

    # Субтитры (§6): word-level alignment.
    # aligner: "whisperx" (точно, нужен torch) или "edge"
    # (тайминги из edge-tts, без тяжёлых зависимостей).
    aligner: str = "whisperx"
    content_language: str = "ru"
    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    # Хранилище
    database_url: str = "postgresql+asyncpg://shorts:shorts@localhost:5432/shorts"

    # Пути к ассетам и артефактам рендера
    assets_dir: str = "assets"
    output_dir: str = "assets/output"
    loops_dir: str = "assets/backgrounds/loops"
    gameplay_dir: str = "assets/backgrounds/gameplay"


@lru_cache
def get_settings() -> Settings:
    return Settings()
