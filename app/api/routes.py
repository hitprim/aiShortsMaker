from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import (
    get_assemble_service,
    get_background_service,
    get_generate_service,
    get_performance_repository,
    get_pipeline_service,
    get_subtitle_service,
    get_synthesize_service,
    get_topic_service,
)
from app.api.schemas import (
    AssembleRequest,
    BackgroundClipOut,
    BackgroundRequest,
    GenerateRequest,
    PerformanceCreateRequest,
    PerformanceMetricsRequest,
    PerformanceOut,
    PipelineRequest,
    PipelineResponse,
    ScriptDraftOut,
    SubtitleRequest,
    SubtitleTrackOut,
    SynthesizeRequest,
    TopicRequest,
    TopicResponse,
    VideoArtifactOut,
    VoiceTrackOut,
)
from app.data.repositories import PerformanceRepository
from app.domain.performance import PerformanceRecord
from app.media.ffmpeg import FFmpegError
from app.providers.align.base import AlignError
from app.providers.background.base import BackgroundError
from app.providers.llm.base import LLMError
from app.providers.tts.base import TTSError
from app.services.assemble import AssembleService
from app.services.background import BackgroundService
from app.services.generate import GenerateError, GenerateService
from app.services.pipeline import PipelineService
from app.services.subtitle import SubtitleService
from app.services.synthesize import SynthesizeService
from app.services.topic import TopicError, TopicService

router = APIRouter()


@router.post("/topic", response_model=TopicResponse)
async def topic(
    req: TopicRequest,
    service: TopicService = Depends(get_topic_service),
) -> TopicResponse:
    """LLM придумывает свежую тему для авто-воркфлоу (§11).

    Разнообразие домена и формата - на стороне сервиса (см. TopicService),
    чтобы темы не сводились к одному типу. Отдаёт topic + formula для /pipeline.
    """
    try:
        idea = await service.brainstorm(avoid=req.avoid)
    except TopicError as exc:
        raise HTTPException(status_code=502, detail=f"тема не сгенерирована: {exc}") from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=f"LLM недоступен: {exc}") from exc
    return TopicResponse(topic=idea.topic, formula=idea.formula)


@router.post("/generate", response_model=ScriptDraftOut)
async def generate(
    req: GenerateRequest,
    service: GenerateService = Depends(get_generate_service),
) -> ScriptDraftOut:
    try:
        draft = await service.generate(
            topic=req.topic,
            formula=req.formula,
            target_duration_sec=req.target_duration_sec,
        )
    except GenerateError as exc:
        # LLM вернул мусор - это 502, не вина клиента
        raise HTTPException(status_code=502, detail=f"генерация не удалась: {exc}") from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=f"LLM недоступен: {exc}") from exc
    return ScriptDraftOut.from_domain(draft)


@router.post("/synthesize", response_model=VoiceTrackOut)
async def synthesize(
    req: SynthesizeRequest,
    service: SynthesizeService = Depends(get_synthesize_service),
) -> VoiceTrackOut:
    try:
        track = await service.synthesize(req.text, basename=req.basename)
    except TTSError as exc:
        raise HTTPException(status_code=502, detail=f"озвучка не удалась: {exc}") from exc
    return VoiceTrackOut.from_domain(track)


@router.post("/background", response_model=BackgroundClipOut)
async def background(
    req: BackgroundRequest,
    service: BackgroundService = Depends(get_background_service),
) -> BackgroundClipOut:
    try:
        clip = await service.provide(
            duration_sec=req.duration_sec,
            mood_tags=req.mood_tags,
            basename=req.basename,
        )
    except (BackgroundError, FFmpegError) as exc:
        raise HTTPException(status_code=502, detail=f"фон не готов: {exc}") from exc
    return BackgroundClipOut.from_domain(clip)


@router.post("/subtitle", response_model=SubtitleTrackOut)
async def subtitle(
    req: SubtitleRequest,
    service: SubtitleService = Depends(get_subtitle_service),
) -> SubtitleTrackOut:
    try:
        track = await service.create(
            audio_path=req.audio_path, text=req.text, basename=req.basename
        )
    except AlignError as exc:
        raise HTTPException(status_code=502, detail=f"субтитры не готовы: {exc}") from exc
    return SubtitleTrackOut.from_domain(track)


@router.post("/assemble", response_model=VideoArtifactOut)
async def assemble(
    req: AssembleRequest,
    service: AssembleService = Depends(get_assemble_service),
) -> VideoArtifactOut:
    try:
        art = await service.assemble(
            background_path=req.background_path,
            audio_path=req.audio_path,
            ass_path=req.ass_path,
            script_ref=req.script_ref,
            basename=req.basename,
        )
    except FFmpegError as exc:
        raise HTTPException(status_code=502, detail=f"сборка не удалась: {exc}") from exc
    return VideoArtifactOut.from_domain(art)


@router.post("/pipeline", response_model=PipelineResponse)
async def pipeline(
    req: PipelineRequest,
    service: PipelineService = Depends(get_pipeline_service),
) -> PipelineResponse:
    try:
        result = await service.run(
            topic=req.topic,
            script=req.script.to_domain() if req.script else None,
            formula=req.formula,
            target_duration_sec=req.target_duration_sec,
            mood_tags=req.mood_tags,
            background_path=req.background_path,
            platform_targets=req.platform_targets,
            dry_run=req.dry_run,
        )
    except (GenerateError, LLMError, TTSError, BackgroundError, AlignError, FFmpegError) as exc:
        # любой шаг 3-7 упал - конвейер не довёл видео, это 502
        raise HTTPException(status_code=502, detail=f"конвейер упал: {exc}") from exc
    return PipelineResponse(
        run_id=result.run_id,
        dry_run=result.dry_run,
        script=ScriptDraftOut.from_domain(result.script),
        voice=VoiceTrackOut.from_domain(result.voice),
        background=BackgroundClipOut.from_domain(result.background),
        subtitle=SubtitleTrackOut.from_domain(result.subtitle),
        video=VideoArtifactOut.from_domain(result.video),
    )


@router.post("/performance", response_model=PerformanceOut, status_code=201)
async def create_performance(
    req: PerformanceCreateRequest,
    repo: PerformanceRepository = Depends(get_performance_repository),
) -> PerformanceOut:
    """n8n вызывает после публикации: фиксируем формулу+хук видео (§5).

    Метрики пустые - их дозаполнит /metrics, когда n8n соберёт аналитику.
    """
    record = PerformanceRecord(
        video_id=req.video_id,
        formula=req.formula,
        hook_text=req.hook_text,
        platform=req.platform,
    )
    await repo.add(record)
    return PerformanceOut.from_domain(record)


@router.post("/performance/{video_id}/metrics", response_model=PerformanceOut)
async def update_performance_metrics(
    video_id: str,
    req: PerformanceMetricsRequest,
    repo: PerformanceRepository = Depends(get_performance_repository),
) -> PerformanceOut:
    """n8n по расписанию шлёт сюда retention/views/ctr из YouTube Analytics (§5)."""
    updated = await repo.update_metrics(
        video_id,
        retention_3s=req.retention_3s,
        retention_full=req.retention_full,
        ctr=req.ctr,
        views=req.views,
        captured_at=req.captured_at,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail=f"видео {video_id} не найдено")
    return PerformanceOut.from_domain(updated)
