from app.domain.background import BackgroundClip, BackgroundProviderKind
from app.domain.hook import HookFormula
from app.domain.script import BodySegment, ScriptDraft
from app.domain.subtitle import SubtitleTrack
from app.domain.timing import WordTiming
from app.domain.video import Platform, VideoArtifact
from app.domain.voice import VoiceTrack
from app.services.pipeline import (
    PipelineService,
    collect_moods,
    script_to_narration,
)


def _draft() -> ScriptDraft:
    return ScriptDraft(
        hook_text="ХУК",
        formula=HookFormula.OPEN_LOOP,
        body_segments=[
            BodySegment(text="второй", visual_cue="Огонь", order=1),
            BodySegment(text="первый", visual_cue="туман", order=0),
            BodySegment(text="третий", visual_cue="туман", order=2),
        ],
        cta="ЦТА",
        est_duration_sec=30,
    )


def test_narration_order_hook_segments_cta():
    text = script_to_narration(_draft())
    assert text == "ХУК\nпервый\nвторой\nтретий\nЦТА"


def test_collect_moods_unique_ordered_lowercase():
    # сегменты сортируются по order: туман(0), огонь(1), туман(2) -> [туман, огонь]
    assert collect_moods(_draft()) == ["туман", "огонь"]


class _Gen:
    def __init__(self):
        self.calls = 0

    async def generate(self, *, topic, formula, target_duration_sec):
        self.calls += 1
        return _draft()


class _Syn:
    async def synthesize(self, text, *, basename):
        return VoiceTrack(
            audio_path=f"/tmp/{basename}.mp3",
            word_timings=[WordTiming(word="а", start=0.0, end=0.5)],
        )


class _Bg:
    def __init__(self):
        self.duration = None
        self.from_file_source = None

    async def provide(self, *, duration_sec, mood_tags, basename):
        self.duration = duration_sec
        return BackgroundClip(
            path=f"/tmp/{basename}_bg.mp4",
            provider=BackgroundProviderKind.LOOP_LIBRARY,
            mood_tags=mood_tags,
            duration_sec=duration_sec,
        )

    async def provide_from_file(self, source_path, *, duration_sec, mood_tags, basename):
        self.from_file_source = source_path
        self.duration = duration_sec
        return BackgroundClip(
            path=f"/tmp/{basename}_bg.mp4",
            provider=BackgroundProviderKind.MANUAL,
            mood_tags=mood_tags,
            duration_sec=duration_sec,
        )


class _Sub:
    async def create(self, *, audio_path, text, basename):
        return SubtitleTrack(ass_path=f"/tmp/{basename}.ass", word_timings=[])


class _Asm:
    async def assemble(self, *, background_path, audio_path, ass_path, script_ref, basename):
        return VideoArtifact(
            path=f"/tmp/{basename}.mp4",
            script_ref=script_ref,
            background_ref=background_path,
            platform_targets=[],
        )


def _service(bg, gen=None):
    return PipelineService(
        generate=gen or _Gen(),
        synthesize=_Syn(),
        background=bg,
        subtitle=_Sub(),
        assemble=_Asm(),
    )


async def test_pipeline_dry_run_keeps_targets_empty(monkeypatch):
    import app.services.pipeline as pl

    async def _fake(_):
        return 7.5

    monkeypatch.setattr(pl, "probe_duration", _fake)
    bg = _Bg()
    res = await _service(bg).run(
        topic="страшная история", platform_targets=[Platform.YOUTUBE], dry_run=True
    )
    assert res.video.platform_targets == []
    assert res.dry_run is True
    assert bg.duration == 7.5  # фон заказан ровно под длину озвучки


async def test_pipeline_real_run_sets_targets(monkeypatch):
    import app.services.pipeline as pl

    async def _fake(_):
        return 7.5

    monkeypatch.setattr(pl, "probe_duration", _fake)
    res = await _service(_Bg()).run(
        topic="страшная история", platform_targets=[Platform.YOUTUBE], dry_run=False
    )
    assert res.video.platform_targets == [Platform.YOUTUBE]


async def test_pipeline_background_path_uses_manual_provider(monkeypatch):
    # human-in-the-loop §4: задан background_path -> берём ручной AI-клип в обход селектора
    import app.services.pipeline as pl

    async def _fake(_):
        return 7.5

    monkeypatch.setattr(pl, "probe_duration", _fake)
    bg = _Bg()
    res = await _service(bg).run(
        topic="страшная история", background_path="assets/manual_inbox/run123.mp4"
    )
    assert bg.from_file_source == "assets/manual_inbox/run123.mp4"
    assert res.background.provider == BackgroundProviderKind.MANUAL
    assert bg.duration == 7.5  # ручной фон тоже режется ровно под озвучку


async def test_pipeline_no_background_path_uses_auto_provider(monkeypatch):
    import app.services.pipeline as pl

    async def _fake(_):
        return 7.5

    monkeypatch.setattr(pl, "probe_duration", _fake)
    bg = _Bg()
    res = await _service(bg).run(topic="страшная история")
    assert bg.from_file_source is None  # provide_from_file не вызывался
    assert res.background.provider == BackgroundProviderKind.LOOP_LIBRARY


async def test_pipeline_ready_script_skips_generate(monkeypatch):
    # 2-я фаза human-in-the-loop §4: дан готовый сценарий -> /generate не зовётся,
    # итоговое видео строится ровно по нему (иначе клип не совпал бы с текстом).
    import app.services.pipeline as pl

    async def _fake(_):
        return 7.5

    monkeypatch.setattr(pl, "probe_duration", _fake)
    gen = _Gen()
    ready = _draft()
    res = await _service(_Bg(), gen).run(script=ready, background_path="manual/run.mp4")
    assert gen.calls == 0  # генерация пропущена
    assert res.script is ready


async def test_pipeline_requires_topic_or_script():
    import pytest

    with pytest.raises(ValueError):
        await _service(_Bg()).run()
