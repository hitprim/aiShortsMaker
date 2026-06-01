from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.data.db import get_session, get_sessionmaker
from app.data.repositories import PerformanceRepository
from app.learning.feedback import LearnedFewShot
from app.providers.align.base import Aligner
from app.providers.align.edge_aligner import EdgeAligner
from app.providers.align.whisperx_aligner import WhisperXAligner
from app.providers.background.factory import build_background_selector
from app.providers.llm.base import LLMProvider
from app.providers.llm.factory import build_llm
from app.providers.tts.edge_tts import EdgeTTSProvider
from app.services.assemble import AssembleService
from app.services.background import BackgroundService
from app.services.generate import GenerateService
from app.services.pipeline import PipelineService
from app.services.subtitle import SubtitleService
from app.services.synthesize import SynthesizeService
from app.services.topic import TopicService


def get_topic_service() -> TopicService:
    """DI для /topic. Тот же LLM, что и /generate; few-shot тут не нужен."""
    return TopicService(build_llm())


def get_generate_service() -> GenerateService:
    """DI для /generate. build_llm читает ключи из env (§8).

    Few-shot - из петли обучения: топ-перформеры из БД + seed-добивка (§5).
    При недоступной/пустой БД LearnedFewShot сам откатывается на seed.
    """
    llm: LLMProvider = build_llm()
    fewshot = LearnedFewShot(get_sessionmaker())
    return GenerateService(llm, fewshot=fewshot)


def get_synthesize_service() -> SynthesizeService:
    """DI для /synthesize. Голос и output_dir из настроек."""
    settings = get_settings()
    tts = EdgeTTSProvider(voice=settings.tts_voice)
    return SynthesizeService(tts, output_dir=settings.output_dir)


def get_background_service() -> BackgroundService:
    """DI для /background. Селектор собирается из доступных провайдеров."""
    settings = get_settings()
    selector = build_background_selector(settings)
    return BackgroundService(selector, output_dir=settings.output_dir)


def get_subtitle_service() -> SubtitleService:
    """DI для /subtitle. Выравниватель по настройке aligner (§6, §8).

    "edge" - тайминги из edge-tts (без torch, для лёгкого прогона);
    иначе WhisperX с параметрами из настроек (точнее, но тяжёлый).
    """
    settings = get_settings()
    aligner: Aligner
    if settings.aligner == "edge":
        aligner = EdgeAligner(voice=settings.tts_voice)
    else:
        aligner = WhisperXAligner(
            model_size=settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
            language=settings.content_language,
        )
    return SubtitleService(aligner, output_dir=settings.output_dir)


def get_assemble_service() -> AssembleService:
    """DI для /assemble. Только output_dir - вся работа во ffmpeg."""
    settings = get_settings()
    return AssembleService(output_dir=settings.output_dir)


def get_performance_repository(
    session: AsyncSession = Depends(get_session),
) -> PerformanceRepository:
    """DI для эндпоинтов метрик. Сессия на запрос, commit/rollback в get_session."""
    return PerformanceRepository(session)


def get_pipeline_service() -> PipelineService:
    """DI для /pipeline. Композиция всех сервисов шагов 3-7."""
    return PipelineService(
        generate=get_generate_service(),
        synthesize=get_synthesize_service(),
        background=get_background_service(),
        subtitle=get_subtitle_service(),
        assemble=get_assemble_service(),
    )
