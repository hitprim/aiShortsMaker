from datetime import datetime

from app.api.schemas import (
    PerformanceOut,
    ScriptDraftOut,
    VoiceTrackOut,
)
from app.domain.hook import HookFormula
from app.domain.performance import PerformanceRecord
from app.domain.script import BodySegment, ScriptDraft
from app.domain.timing import WordTiming
from app.domain.video import Platform
from app.domain.voice import VoiceTrack


def test_script_draft_out_mapping():
    draft = ScriptDraft(
        hook_text="х",
        formula=HookFormula.CONFESSION,
        body_segments=[BodySegment(text="t", visual_cue="v", order=0)],
        cta="c",
        est_duration_sec=20,
    )
    dto = ScriptDraftOut.from_domain(draft)
    assert dto.formula == HookFormula.CONFESSION
    assert dto.body_segments[0].visual_cue == "v"


def test_voice_track_out_mapping():
    track = VoiceTrack(
        audio_path="/a.mp3",
        word_timings=[WordTiming(word="w", start=0.0, end=0.2)],
    )
    dto = VoiceTrackOut.from_domain(track)
    assert dto.audio_path == "/a.mp3"
    assert dto.word_timings[0].word == "w"


def test_performance_out_mapping():
    rec = PerformanceRecord(
        video_id="v",
        formula=HookFormula.NUMBER_LIST,
        hook_text="h",
        platform=Platform.YOUTUBE,
        retention_3s=0.4,
        captured_at=datetime(2026, 5, 1),
    )
    dto = PerformanceOut.from_domain(rec)
    assert dto.video_id == "v"
    assert dto.retention_3s == 0.4
    assert dto.ctr is None
