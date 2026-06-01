from app.domain.timing import WordTiming
from app.services.ass import (
    _chunk,
    _escape,
    _even_chunks,
    _format_ts,
    _group_lines,
    render_karaoke_ass,
)


def test_format_ts_zero():
    assert _format_ts(0) == "0:00:00.00"


def test_format_ts_minutes():
    assert _format_ts(75.5) == "0:01:15.50"


def test_format_ts_negative_clamped():
    assert _format_ts(-3) == "0:00:00.00"


def test_escape_removes_braces_and_newlines():
    assert _escape("a{b}\nc") == "a(b) c"


def test_chunk_splits_by_size():
    items = [WordTiming(word=str(i), start=i, end=i + 1) for i in range(5)]
    chunks = _chunk(items, 2)
    assert [len(c) for c in chunks] == [2, 2, 1]


def test_even_chunks_balances_no_orphan():
    # 4 слова при максимуме 3 -> 2+2, а не 3+1 (без висящего хвоста)
    items = [WordTiming(word=str(i), start=i, end=i + 1) for i in range(4)]
    sizes = [len(c) for c in _even_chunks(items, 3)]
    assert sizes == [2, 2]


def test_group_lines_breaks_on_pause():
    # большая пауза между "туда" и "Почему" -> разные строки, слово не дробится
    timings = [
        WordTiming(word="Не", start=0.0, end=0.2),
        WordTiming(word="стоит", start=0.2, end=0.5),
        WordTiming(word="туда", start=0.5, end=0.9),
        WordTiming(word="Почему", start=1.6, end=2.0),  # пауза 0.7с до этого слова
        WordTiming(word="тогда", start=2.0, end=2.4),
    ]
    groups = _group_lines(timings, max_words=3, pause_gap=0.32)
    words = [[w.word for w in g] for g in groups]
    assert ["Не", "стоит", "туда"] in words
    assert ["Почему", "тогда"] in words


def test_group_lines_breaks_on_punctuation():
    timings = [
        WordTiming(word="Раз,", start=0.0, end=0.3),  # запятая = граница
        WordTiming(word="два", start=0.3, end=0.6),
        WordTiming(word="три", start=0.6, end=0.9),
    ]
    groups = _group_lines(timings, max_words=3, pause_gap=5.0)  # пауза не сработает
    assert [w.word for w in groups[0]] == ["Раз,"]


def test_render_has_header_and_dialogue():
    timings = [
        WordTiming(word="раз", start=0.0, end=0.4),
        WordTiming(word="два", start=0.4, end=0.8),
        WordTiming(word="три", start=0.8, end=1.2),
        WordTiming(word="четыре", start=1.2, end=1.6),
    ]
    ass = render_karaoke_ass(timings)
    assert "[Script Info]" in ass
    assert "[Events]" in ass
    assert "PlayResX: 1080" in ass
    # 4 слова, по 3 на строку -> 2 диалоговые строки
    assert ass.count("Dialogue:") == 2
    assert "\\kf" in ass  # караоке-теги на месте
