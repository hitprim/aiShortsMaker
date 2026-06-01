import random

import pytest

from app.providers.background.base import BackgroundError
from app.providers.background.loop_library import (
    LoopEntry,
    load_manifest,
    select_loop,
)

LOOPS = [
    LoopEntry(file="a.mp4", mood_tags=["calm", "blue"]),
    LoopEntry(file="b.mp4", mood_tags=["energetic", "red"]),
    LoopEntry(file="c.mp4", mood_tags=["calm"]),
]


def test_select_max_tag_overlap():
    rng = random.Random(0)
    chosen = select_loop(LOOPS, ["calm", "blue"], rng)
    assert chosen.file == "a.mp4"  # 2 совпадения против 1 и 0


def test_select_empty_tags_is_random_but_valid():
    rng = random.Random(0)
    chosen = select_loop(LOOPS, [], rng)
    assert chosen in LOOPS


def test_select_empty_loops_raises():
    with pytest.raises(BackgroundError):
        select_loop([], ["calm"], random.Random(0))


def test_load_manifest_missing_raises():
    with pytest.raises(BackgroundError):
        load_manifest("нет/такого/manifest.json")


def test_load_manifest_reads(tmp_path):
    p = tmp_path / "manifest.json"
    p.write_text('{"loops":[{"file":"x.mp4","mood_tags":["calm"]}]}', encoding="utf-8")
    manifest = load_manifest(str(p))
    assert manifest.loops[0].file == "x.mp4"
