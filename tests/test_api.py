from app.api.deps import get_generate_service
from app.domain.hook import HookFormula
from app.domain.script import BodySegment, ScriptDraft
from app.main import app


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_performance_create_and_update(client):
    r = client.post(
        "/performance",
        json={
            "video_id": "api_a",
            "formula": "open_loop",
            "hook_text": "хук",
            "platform": "youtube",
        },
    )
    assert r.status_code == 201
    assert r.json()["retention_3s"] is None

    r = client.post("/performance/api_a/metrics", json={"retention_3s": 0.6, "views": 999})
    assert r.status_code == 200
    assert r.json()["retention_3s"] == 0.6
    assert r.json()["captured_at"] is not None


def test_performance_update_missing_404(client):
    r = client.post("/performance/nope/metrics", json={"retention_3s": 0.5})
    assert r.status_code == 404


def test_performance_validation_422(client):
    r = client.post("/performance/api_a/metrics", json={"retention_3s": 1.5})
    assert r.status_code == 422


class _StubGen:
    async def generate(self, *, topic, formula, target_duration_sec):
        return ScriptDraft(
            hook_text="сген",
            formula=HookFormula.OPEN_LOOP,
            body_segments=[BodySegment(text="t", visual_cue=None, order=0)],
            cta="c",
            est_duration_sec=30,
        )


def test_generate_endpoint_with_override(client):
    app.dependency_overrides[get_generate_service] = lambda: _StubGen()
    try:
        r = client.post("/generate", json={"topic": "тема видео"})
        assert r.status_code == 200
        assert r.json()["hook_text"] == "сген"
    finally:
        app.dependency_overrides.pop(get_generate_service, None)
