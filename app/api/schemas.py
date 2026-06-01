from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.domain.background import BackgroundClip, BackgroundProviderKind
from app.domain.hook import HookFormula
from app.domain.performance import PerformanceRecord
from app.domain.script import BodySegment, ScriptDraft
from app.domain.subtitle import SubtitleTrack
from app.domain.video import Platform, VideoArtifact
from app.domain.voice import VoiceTrack


class GenerateRequest(BaseModel):
    """Вход /generate (HTTP DTO, отдельно от domain - §3)."""

    topic: str = Field(min_length=3, description="Тема/идея видео")
    formula: HookFormula | None = Field(
        default=None, description="Зафиксировать формулу хука; None - выберет модель"
    )
    target_duration_sec: float = Field(default=35.0, gt=0, le=90)


class TopicRequest(BaseModel):
    """Вход /topic (HTTP DTO). Брейнсторм темы для авто-воркфлоу (§11)."""

    avoid: list[str] = Field(
        default_factory=list, description="Недавние темы, которых избегать (опц.)"
    )


class TopicResponse(BaseModel):
    """Выход /topic (HTTP DTO): свежая тема + формула хука под неё."""

    topic: str
    formula: HookFormula


class BodySegmentOut(BaseModel):
    text: str
    visual_cue: str | None
    order: int


class ScriptDraftOut(BaseModel):
    """Выход /generate (HTTP DTO). Ручной маппинг из domain ScriptDraft."""

    hook_text: str
    formula: HookFormula
    body_segments: list[BodySegmentOut]
    cta: str
    est_duration_sec: float
    title: str
    hashtags: list[str]
    video_prompt: str

    @classmethod
    def from_domain(cls, draft: ScriptDraft) -> "ScriptDraftOut":
        return cls(
            hook_text=draft.hook_text,
            formula=draft.formula,
            body_segments=[
                BodySegmentOut(text=s.text, visual_cue=s.visual_cue, order=s.order)
                for s in draft.body_segments
            ],
            cta=draft.cta,
            est_duration_sec=draft.est_duration_sec,
            title=draft.title,
            hashtags=draft.hashtags,
            video_prompt=draft.video_prompt,
        )


class SynthesizeRequest(BaseModel):
    """Вход /synthesize (HTTP DTO)."""

    text: str = Field(min_length=1, description="Текст на озвучку")
    basename: str | None = Field(
        default=None, description="Имя файла без расширения; None - сгенерируется"
    )


class WordTimingOut(BaseModel):
    word: str
    start: float
    end: float


class VoiceTrackOut(BaseModel):
    """Выход /synthesize (HTTP DTO). Ручной маппинг из domain VoiceTrack."""

    audio_path: str
    word_timings: list[WordTimingOut]

    @classmethod
    def from_domain(cls, track: VoiceTrack) -> "VoiceTrackOut":
        return cls(
            audio_path=track.audio_path,
            word_timings=[
                WordTimingOut(word=t.word, start=t.start, end=t.end) for t in track.word_timings
            ],
        )


class SubtitleRequest(BaseModel):
    """Вход /subtitle (HTTP DTO)."""

    audio_path: str = Field(min_length=1, description="Путь к озвучке от /synthesize")
    text: str = Field(min_length=1, description="Текст сценария для выравнивания")
    basename: str | None = None


class SubtitleTrackOut(BaseModel):
    """Выход /subtitle (HTTP DTO). Ручной маппинг из domain SubtitleTrack."""

    ass_path: str
    word_timings: list[WordTimingOut]

    @classmethod
    def from_domain(cls, track: SubtitleTrack) -> "SubtitleTrackOut":
        return cls(
            ass_path=track.ass_path,
            word_timings=[
                WordTimingOut(word=t.word, start=t.start, end=t.end) for t in track.word_timings
            ],
        )


class BackgroundRequest(BaseModel):
    """Вход /background (HTTP DTO)."""

    duration_sec: float = Field(gt=0, le=90)
    mood_tags: list[str] = Field(default_factory=list)
    basename: str | None = None


class BackgroundClipOut(BaseModel):
    """Выход /background (HTTP DTO). Ручной маппинг из domain BackgroundClip."""

    path: str
    provider: BackgroundProviderKind
    mood_tags: list[str]
    duration_sec: float

    @classmethod
    def from_domain(cls, clip: BackgroundClip) -> "BackgroundClipOut":
        return cls(
            path=clip.path,
            provider=clip.provider,
            mood_tags=clip.mood_tags,
            duration_sec=clip.duration_sec,
        )


class AssembleRequest(BaseModel):
    """Вход /assemble (HTTP DTO)."""

    background_path: str = Field(min_length=1)
    audio_path: str = Field(min_length=1)
    ass_path: str = Field(min_length=1)
    script_ref: str = ""
    basename: str | None = None


class VideoArtifactOut(BaseModel):
    """Выход /assemble (HTTP DTO). Ручной маппинг из domain VideoArtifact."""

    path: str
    script_ref: str
    background_ref: str
    platform_targets: list[Platform]

    @classmethod
    def from_domain(cls, art: VideoArtifact) -> "VideoArtifactOut":
        return cls(
            path=art.path,
            script_ref=art.script_ref,
            background_ref=art.background_ref,
            platform_targets=art.platform_targets,
        )


class BodySegmentIn(BaseModel):
    """Сегмент сценария на вход (для повторного прогона готового сценария)."""

    text: str = Field(min_length=1)
    visual_cue: str | None = None
    order: int = Field(ge=0)


class ScriptDraftIn(BaseModel):
    """Готовый сценарий на вход /pipeline (HTTP DTO). Ручной маппинг в domain.

    Нужен для второй фазы human-in-the-loop (§4): WF1 сгенерировал сценарий и
    показал video_prompt, человек сделал AI-клип под него; WF2 присылает тот же
    сценарий обратно, чтобы итоговое видео совпадало с клипом, а не перегенерилось.
    """

    hook_text: str = Field(min_length=1)
    formula: HookFormula
    body_segments: list[BodySegmentIn] = Field(min_length=1)
    cta: str
    est_duration_sec: float = Field(gt=0)
    title: str = ""
    hashtags: list[str] = Field(default_factory=list)
    video_prompt: str = ""

    def to_domain(self) -> ScriptDraft:
        return ScriptDraft(
            hook_text=self.hook_text,
            formula=self.formula,
            body_segments=[
                BodySegment(text=s.text, visual_cue=s.visual_cue, order=s.order)
                for s in self.body_segments
            ],
            cta=self.cta,
            est_duration_sec=self.est_duration_sec,
            title=self.title,
            hashtags=self.hashtags,
            video_prompt=self.video_prompt,
        )


class PipelineRequest(BaseModel):
    """Вход /pipeline (HTTP DTO). Ручной прогон одного видео.

    Два режима: либо topic (сценарий сгенерируется), либо готовый script
    (вторая фаза human-in-the-loop - сценарий уже есть, перегенерация не нужна).
    """

    topic: str | None = Field(default=None, min_length=3, description="Тема/идея видео")
    script: ScriptDraftIn | None = Field(
        default=None,
        description="Готовый сценарий (2-я фаза §4); если задан - /generate пропускается",
    )
    formula: HookFormula | None = None
    target_duration_sec: float = Field(default=35.0, gt=0, le=90)
    mood_tags: list[str] | None = Field(
        default=None, description="Переопределить теги фона; None - возьмём из сценария"
    )
    background_path: str | None = Field(
        default=None,
        description="Путь к ручному AI-фону (human-in-the-loop §4); None - авто-выбор провайдера",
    )
    platform_targets: list[Platform] = Field(default_factory=list)
    dry_run: bool = Field(
        default=True, description="True - не помечать артефакт к публикации (безопасно)"
    )

    @model_validator(mode="after")
    def _topic_or_script(self) -> "PipelineRequest":
        if self.topic is None and self.script is None:
            raise ValueError("нужен либо topic, либо готовый script")
        return self


class PipelineResponse(BaseModel):
    """Выход /pipeline (HTTP DTO): все артефакты одного прогона."""

    run_id: str
    dry_run: bool
    script: ScriptDraftOut
    voice: VoiceTrackOut
    background: BackgroundClipOut
    subtitle: SubtitleTrackOut
    video: VideoArtifactOut


class PerformanceCreateRequest(BaseModel):
    """Вход POST /performance. n8n зовёт после публикации - метрики ещё пустые (§5)."""

    video_id: str = Field(min_length=1, description="ID видео на платформе")
    formula: HookFormula
    hook_text: str = Field(min_length=1)
    platform: Platform


class PerformanceMetricsRequest(BaseModel):
    """Вход POST /performance/{video_id}/metrics. n8n дозаполняет из аналитики (§5).

    Любое поле опционально - обновляем только присланное.
    """

    retention_3s: float | None = Field(default=None, ge=0, le=1)
    retention_full: float | None = Field(default=None, ge=0, le=1)
    ctr: float | None = Field(default=None, ge=0, le=1)
    views: int | None = Field(default=None, ge=0)
    captured_at: datetime | None = None


class PerformanceOut(BaseModel):
    """Выход эндпоинтов метрик (HTTP DTO). Ручной маппинг из domain."""

    video_id: str
    formula: HookFormula
    hook_text: str
    platform: Platform
    retention_3s: float | None
    retention_full: float | None
    ctr: float | None
    views: int | None
    captured_at: datetime | None

    @classmethod
    def from_domain(cls, rec: PerformanceRecord) -> "PerformanceOut":
        return cls(
            video_id=rec.video_id,
            formula=rec.formula,
            hook_text=rec.hook_text,
            platform=rec.platform,
            retention_3s=rec.retention_3s,
            retention_full=rec.retention_full,
            ctr=rec.ctr,
            views=rec.views,
            captured_at=rec.captured_at,
        )
