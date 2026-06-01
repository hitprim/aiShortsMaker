import math
from dataclasses import dataclass

from app.domain.timing import WordTiming

# Холст субтитров совпадает с видео (§9)
PLAY_RES_X = 1080
PLAY_RES_Y = 1920

# Знаки конца смысловой единицы: после них рвём строку (если edge-tts оставил их в слове)
_SENTENCE_END = (".", "!", "?", "…", ":", ";", ",")


@dataclass(frozen=True)
class SubtitleStyle:
    """Стиль караоке-субтитров (§6: крупный шрифт - смотрят без звука).

    Цвета в формате ASS &HAABBGGRR. primary - цвет уже произнесённого слова
    (подсветка), secondary - ещё не произнесённого.
    """

    font: str = "Arial"
    font_size: int = 96
    primary: str = "&H0000FFFF"  # жёлтый - подсветка спетого слова
    secondary: str = "&H00FFFFFF"  # белый - базовый
    outline_colour: str = "&H00000000"  # чёрная обводка
    outline: int = 5
    shadow: int = 2
    bold: int = 1
    alignment: int = 2  # снизу по центру
    margin_v: int = 420  # поднять над нижним краём
    words_per_line: int = 3
    # пауза между словами больше этого (сек) считается границей фразы -> новая строка.
    # Между словами одной фразы edge-tts даёт зазор ~0; на концах предложений/запятых - больше.
    pause_gap_sec: float = 0.32


def _format_ts(seconds: float) -> str:
    """Секунды -> ASS-таймкод H:MM:SS.cc."""
    if seconds < 0:
        seconds = 0.0
    cs = int(round(seconds * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def _chunk(timings: list[WordTiming], size: int) -> list[list[WordTiming]]:
    return [timings[i : i + size] for i in range(0, len(timings), size)]


def _even_chunks(seq: list[WordTiming], max_size: int) -> list[list[WordTiming]]:
    """Разбить фразу на сбалансированные строки <= max_size без висящих одиночек.

    Вместо 3+3+1 даём 3+2+2: число строк = ceil(len/max_size), длины почти равны.
    Так в конце фразы не остаётся одинокого слова ("хвоста").
    """
    n = max(1, math.ceil(len(seq) / max_size))
    base, extra = divmod(len(seq), n)
    out: list[list[WordTiming]] = []
    idx = 0
    for k in range(n):
        size = base + (1 if k < extra else 0)
        out.append(seq[idx : idx + size])
        idx += size
    return out


def _group_lines(
    timings: list[WordTiming], max_words: int, pause_gap: float
) -> list[list[WordTiming]]:
    """Сгруппировать слова в строки субтитров по СМЫСЛУ, а не каждые N подряд.

    Сначала режем на сегменты по естественным границам (пауза в речи или знак конца
    фразы), затем длинные сегменты бьём на сбалансированные строки. Это убирает
    "обрыв" фразы посреди строки и одиночные слова-хвосты.
    """
    segments: list[list[WordTiming]] = []
    cur: list[WordTiming] = []
    for i, w in enumerate(timings):
        cur.append(w)
        ends_phrase = w.word.strip().endswith(_SENTENCE_END)
        gap_next = timings[i + 1].start - w.end if i + 1 < len(timings) else 0.0
        if ends_phrase or gap_next >= pause_gap:
            segments.append(cur)
            cur = []
    if cur:
        segments.append(cur)

    lines: list[list[WordTiming]] = []
    for seg in segments:
        lines.extend(_even_chunks(seg, max_words))
    return lines


def _dialogue_line(words: list[WordTiming]) -> str:
    start = _format_ts(words[0].start)
    end = _format_ts(words[-1].end)
    parts = []
    for w in words:
        k_cs = max(1, int(round((w.end - w.start) * 100)))
        parts.append(f"{{\\kf{k_cs}}}{_escape(w.word)} ")
    text = "".join(parts).rstrip()
    return f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}"


def render_karaoke_ass(timings: list[WordTiming], style: SubtitleStyle | None = None) -> str:
    """Собрать ASS-файл с word-level караоке из таймингов (§6).

    Слова бьются на короткие строки; внутри строки \\kf подсвечивает текущее
    слово по мере произнесения. Чистая функция - тестируется без аудио.
    """
    st = style or SubtitleStyle()
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {PLAY_RES_X}
PlayResY: {PLAY_RES_Y}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{st.font},{st.font_size},{st.primary},{st.secondary},{st.outline_colour},&H00000000,{st.bold},0,0,0,100,100,0,0,1,{st.outline},{st.shadow},{st.alignment},60,60,{st.margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""

    groups = _group_lines(timings, st.words_per_line, st.pause_gap_sec)
    lines = [_dialogue_line(g) for g in groups]
    return header + "\n" + "\n".join(lines) + "\n"
