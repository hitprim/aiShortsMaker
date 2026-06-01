import logging
from dataclasses import dataclass
from uuid import uuid4

from app.domain.background import BackgroundClip
from app.domain.hook import HookFormula
from app.domain.script import ScriptDraft
from app.domain.subtitle import SubtitleTrack
from app.domain.video import Platform, VideoArtifact
from app.domain.voice import VoiceTrack
from app.media.ffmpeg import probe_duration
from app.services.assemble import AssembleService
from app.services.background import BackgroundService
from app.services.generate import GenerateService
from app.services.subtitle import SubtitleService
from app.services.synthesize import SynthesizeService

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Всё, что произвёл один прогон конвейера (для ответа /pipeline)."""

    run_id: str
    script: ScriptDraft
    voice: VoiceTrack
    background: BackgroundClip
    subtitle: SubtitleTrack
    video: VideoArtifact
    dry_run: bool


def script_to_narration(draft: ScriptDraft) -> str:
    """Собрать текст озвучки из сценария: хук -> сегменты по порядку -> cta.

    Перевод строки между частями даёт TTS естественные паузы.
    """
    segments = sorted(draft.body_segments, key=lambda s: s.order)
    parts = [draft.hook_text, *[s.text for s in segments], draft.cta]
    return "\n".join(p.strip() for p in parts if p.strip())


# Формула хука -> теги настроения фона (§5, §9). Это связывает ЧТО мы говорим
# (тип хука) с ТЕМ, на что зритель смотрит, пока слушает. open_loop держит
# напряжение - фон должен «вот-вот сорваться»; confession тише и интимнее.
# Словарь общий с тегами петель в manifest.json, иначе выбор не попадает.
FORMULA_MOODS: dict[HookFormula, list[str]] = {
    HookFormula.OPEN_LOOP: ["tension", "buildup", "suspense"],
    HookFormula.CONFLICT: ["tension", "aggressive"],
    HookFormula.FORBIDDEN_KNOWLEDGE: ["mystery", "dark"],
    HookFormula.NUMBER_LIST: ["dynamic", "energetic"],
    HookFormula.CONFESSION: ["calm", "intimate"],
}


def collect_moods(draft: ScriptDraft) -> list[str]:
    """Теги настроения для фона из visual_cue сегментов (без повторов, по порядку)."""
    seen: dict[str, None] = {}
    for seg in sorted(draft.body_segments, key=lambda s: s.order):
        if seg.visual_cue:
            seen.setdefault(seg.visual_cue.strip().lower(), None)
    return list(seen)


def moods_for_draft(draft: ScriptDraft) -> list[str]:
    """Итоговые теги фона: настроение формулы хука + visual_cue сценария.

    Теги формулы идут первыми - они из контролируемого словаря и реально
    совпадают с тегами петель; visual_cue добавляет нюанс под конкретный сюжет.
    """
    seen: dict[str, None] = {}
    for tag in FORMULA_MOODS.get(draft.formula, []):
        seen.setdefault(tag, None)
    for tag in collect_moods(draft):
        seen.setdefault(tag, None)
    return list(seen)


class PipelineService:
    """Оркестрация шагов 3-7 для одного видео (§7 шаг 8).

    Сама не публикует - публикация это n8n (§1). dry_run гейтит намерение
    публикации: при True артефакт выходит без platform_targets.
    """

    def __init__(
        self,
        generate: GenerateService,
        synthesize: SynthesizeService,
        background: BackgroundService,
        subtitle: SubtitleService,
        assemble: AssembleService,
    ) -> None:
        self._generate = generate
        self._synthesize = synthesize
        self._background = background
        self._subtitle = subtitle
        self._assemble = assemble

    async def run(
        self,
        *,
        topic: str | None = None,
        script: ScriptDraft | None = None,
        formula: HookFormula | None = None,
        target_duration_sec: float = 35.0,
        mood_tags: list[str] | None = None,
        background_path: str | None = None,
        platform_targets: list[Platform] | None = None,
        dry_run: bool = True,
    ) -> PipelineResult:
        run_id = uuid4().hex
        logger.info("pipeline %s старт (dry_run=%s) тема=%r", run_id, dry_run, topic)

        # 3. сценарий: либо готовый (2-я фаза human-in-the-loop §4 - клип уже сделан
        # под этот текст, перегенерация всё сломает), либо генерируем из темы.
        if script is not None:
            logger.info("pipeline %s готовый сценарий, /generate пропущен", run_id)
            draft = script
        elif topic is not None:
            draft = await self._generate.generate(
                topic=topic, formula=formula, target_duration_sec=target_duration_sec
            )
        else:
            raise ValueError("нужен либо topic, либо готовый script")

        # 4. озвучка
        narration = script_to_narration(draft)
        voice = await self._synthesize.synthesize(narration, basename=run_id)

        # 5. фон ровно под длину озвучки. Если задан background_path - это ручной
        # AI-клип (human-in-the-loop §4): берём его в обход селектора, иначе
        # обычная авто-ротация провайдеров.
        audio_sec = await probe_duration(voice.audio_path)
        moods = mood_tags if mood_tags is not None else moods_for_draft(draft)
        if background_path:
            logger.info("pipeline %s ручной фон: %s", run_id, background_path)
            background = await self._background.provide_from_file(
                background_path, duration_sec=audio_sec, mood_tags=moods, basename=run_id
            )
        else:
            background = await self._background.provide(
                duration_sec=audio_sec, mood_tags=moods, basename=run_id
            )

        # 6. субтитры
        subtitle = await self._subtitle.create(
            audio_path=voice.audio_path, text=narration, basename=run_id
        )

        # 7. финальная сборка
        video = await self._assemble.assemble(
            background_path=background.path,
            audio_path=voice.audio_path,
            ass_path=subtitle.ass_path,
            script_ref=run_id,
            basename=run_id,
        )

        # публикация - дело n8n; здесь лишь проставляем намерение, если не dry-run
        if not dry_run and platform_targets:
            video = video.model_copy(update={"platform_targets": platform_targets})
        else:
            logger.info("pipeline %s dry-run: публикация не помечена", run_id)

        logger.info("pipeline %s готов: %s", run_id, video.path)
        return PipelineResult(
            run_id=run_id,
            script=draft,
            voice=voice,
            background=background,
            subtitle=subtitle,
            video=video,
            dry_run=dry_run,
        )
