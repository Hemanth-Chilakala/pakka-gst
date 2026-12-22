"""One page model for two sources: Patram's transcript (Read B) and OCR word boxes (the witness).

Both become `Seg`s: short runs of text with a position. OCR segments carry page pixels. Transcript segments
carry a grid position (line, or table row and column), so "the label to the left" and "the column header"
mean the same thing in both, and the label rules are written once.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Sequence

Box = tuple[float, float, float, float]
_WIDE = 100_000.0        # a transcript line outside tables spans every column


@dataclass
class Word:
    text: str
    box: tuple[int, int, int, int]
    conf: float = 100.0
    line: int = 0


@dataclass
class Seg:
    text: str
    box: Box
    src: list[int]                    # per character: offset in the transcript, or index of the OCR word
    words: Sequence[Word] | None = field(default=None, repr=False)
    table: int | None = None          # which table of the transcript; a column header names only its own table

    def span_box(self, a: int, b: int) -> Box:
        """Position of characters a..b: exact for OCR words, the whole cell for a transcript."""
        if self.words is None:
            return self.box
        boxes = [self.words[i].box for i in sorted({i for i in self.src[a:b] if i >= 0})]
        return union(boxes) if boxes else self.box


class Page(list):
    """The segments of one source that do not change any more. `memo` keeps what was already found in them, because every field asks again."""

    def __init__(self, segs: Sequence[Seg] = ()):
        super().__init__(segs)
        self.memo: dict = {}


def union(boxes: Sequence[Box]) -> Box:
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


# ------------------------------------------------------------------------------------- OCR words
def tilt(words: Sequence[Word]) -> float:
    """How far the lines of a page run down per pixel to the right. 0 when the page is straight, or when too few long lines tell.

    A page turned by one degree puts the figures of one row beside the label of another. Only the boxes are levelled, never the image."""
    lines: dict[int, list[Word]] = {}
    for w in words:
        if w.text.strip():
            lines.setdefault(w.line, []).append(w)
    centre = lambda w: ((w.box[0] + w.box[2]) / 2, (w.box[1] + w.box[3]) / 2)
    width = max((w.box[2] for w in words), default=0) - min((w.box[0] for w in words), default=0)
    slopes = []
    for line in lines.values():
        a, b = min(line, key=lambda w: w.box[0]), max(line, key=lambda w: w.box[2])
        (x0, y0), (x1, y1) = centre(a), centre(b)
        if x1 - x0 >= 0.25 * width > 0:
            slopes.append((y1 - y0) / (x1 - x0))
    slopes.sort()
    middle = slopes[len(slopes) // 2] if len(slopes) >= 3 else 0.0
    return middle if abs(middle) * width >= 0.5 * _height(words) else 0.0      # less than half a line across the page: it does no harm


def _height(words: Sequence[Word]) -> float:
    heights = sorted(w.box[3] - w.box[1] for w in words)
    return heights[len(heights) // 2] if heights else 0.0


def level(words: Sequence[Word], slope: float) -> list[Word]:
    """The same words with their boxes moved up or down, so that the lines run straight."""
    out = []
    for w in words:
        shift = slope * (w.box[0] + w.box[2]) / 2
        out.append(Word(w.text, (w.box[0], round(w.box[1] - shift), w.box[2], round(w.box[3] - shift)), w.conf, w.line))
    return out


def segments_from_words(words: Sequence[Word]) -> list[Seg]:
    """Join the words of an OCR line, cutting where the gap is wide enough to be another column."""
    lines: dict[int, list[int]] = {}
    for i, w in enumerate(words):
        if w.text.strip():
            lines.setdefault(w.line, []).append(i)
    segs = []
    for idx in lines.values():
        idx.sort(key=lambda i: words[i].box[0])
        heights = sorted(words[i].box[3] - words[i].box[1] for i in idx)
        gap = 1.6 * max(1, heights[len(heights) // 2])
        run: list[int] = []
        for i in idx:
            if run and words[i].box[0] - words[run[-1]].box[2] > gap:
                segs.append(_seg(words, run))
                run = []
            run.append(i)
        if run:
            segs.append(_seg(words, run))
    return sorted(segs, key=lambda s: (s.box[1], s.box[0]))


def _seg(words: Sequence[Word], run: list[int]) -> Seg:
    text, src = "", []
    for i in run:
        if text:
            text += " "
            src.append(-1)
        text += words[i].text
        src += [i] * len(words[i].text)
    return Seg(text, union([words[i].box for i in run]), src, words)


# ------------------------------------------------------------------------------------- transcript
_TAG = re.compile(r"<\s*(/?)\s*([a-zA-Z][a-zA-Z0-9]*)([^<>]*)>")
_INLINE = re.compile(r"<\s*/?\s*(b|i|u|s|strong|em|small|big|span|font|mark|sup|sub|del|ins)(\s[^<>]*)?>", re.I)


_HALF = re.compile(r"(\(\s*[-+−–]\s*\)|[-+−–]|₹|rs\.?|inr|\s)+", re.I)


class _Builder:
    def __init__(self, raw: str):
        self.raw, self.segs = raw, []
        self.tables, self.pipes_end = 0, -1.0      # how many tables so far, and where the last Markdown row ended
        self.y = 0.0
        self.table: dict | None = None     # {"col", "busy": {col: rows left}, "bottom"}
        self.cell: dict | None = None

    def emit(self, start: int, end: int) -> None:
        text, src, i = "", [], start
        while i < end:
            ch, step = self.raw[i], 1
            if ch == "&" and (m := re.match(r"&(#\d+|#x[0-9a-fA-F]+|[a-zA-Z]+);", self.raw[i:i + 12])):
                ch, step = html.unescape(m[0]), len(m[0])
            if ch not in "*\0" and not (ch == "#" and not text.strip()):
                text += ch
                src += [i] * len(ch)
            i += step
        lead = len(text) - len(text.lstrip())
        text, src = text.strip(), src[lead:lead + len(text.strip())]
        if not text:
            return
        if self.cell:
            y = self.cell["y"]
            last = self.segs[-1] if y > self.y else None
            if last and _HALF.fullmatch(last.text) and re.match(r"\W*\d", text):       # "(-)" on one line of the cell, its figure on the next
                self.segs[-1] = Seg(f"{last.text} {text}", last.box, [*last.src, -1, *src], table=self.tables)
                return
            self.cell["y"] = y + 1
            self.table["bottom"] = max(self.table["bottom"], y + 1)
            self.segs.append(Seg(text, (self.cell["x0"], y, self.cell["x1"], y + 1), src, table=self.tables))
        else:
            self.segs.append(Seg(text, (0.0, self.y, _WIDE, self.y + 1), src))
            self.y += 1

    def lines(self, start: int, end: int) -> None:
        pos = start
        for part in self.raw[start:end].split("\n"):
            stop = pos + len(part)
            if self.table is None and part.strip().startswith("|") and part.count("|") > 2:
                self.markdown_row(pos, stop)
            else:
                self.emit(pos, stop)
            pos = stop + 1

    def markdown_row(self, start: int, end: int) -> None:
        if re.fullmatch(r"[\s|:\-]+", self.raw[start:end]):
            return
        bars = [i for i in range(start, end) if self.raw[i] == "|"]
        self.tables += self.y != self.pipes_end      # rows without anything between them are one table
        self.table = {"bottom": self.y}
        for col, (a, b) in enumerate(zip(bars, bars[1:] + ([end] if self.raw[bars[-1] + 1:end].strip() else []))):
            self.cell = {"x0": col * 100.0, "x1": col * 100.0 + 99, "y": self.y}
            self.emit(a + 1, b)
        self.y = self.pipes_end = self.table["bottom"]
        self.table = self.cell = None

    def tag(self, closing: bool, name: str, attrs: str) -> None:
        if name == "table":
            if not closing and self.table is None:
                self.table = {"col": 0, "busy": {}, "bottom": self.y}
                self.tables += 1
            elif closing and self.table is not None:
                self.y, self.table, self.cell = self.table["bottom"], None, None
        elif self.table is not None and name == "tr" and not closing:
            t = self.table
            self.y = max(self.y, t["bottom"])
            t["busy"] = {c: n - 1 for c, n in t["busy"].items() if n > 1}
            t["col"], self.cell = 0, None
        elif self.table is not None and name in ("td", "th"):
            if closing:
                self.cell = None
                return
            t = self.table
            span = {k: max(1, int(v)) for k, v in re.findall(r"(colspan|rowspan)\s*=\s*[\"']?(\d{1,2})", attrs)}
            while t["col"] in t["busy"]:
                t["col"] += 1
            c, n = t["col"], span.get("colspan", 1)
            for k in range(c, c + n):
                if span.get("rowspan", 1) > 1:
                    t["busy"][k] = span["rowspan"]
            t["col"] = c + n
            self.cell = {"x0": c * 100.0, "x1": (c + n) * 100.0 - 1, "y": self.y}
            t["bottom"] = max(t["bottom"], self.y + 1)


def segments_from_transcript(raw: str) -> list[Seg]:
    """Lines and table cells of an OCR transcript that may mix plain text, HTML tables and Markdown tables."""
    raw = _INLINE.sub(lambda m: "\0" * len(m[0]), raw)     # "<b>TOTAL</b> 27,300" is one line
    b, pos = _Builder(raw), 0
    for m in _TAG.finditer(raw):
        b.lines(pos, m.start())
        b.tag(bool(m[1]), m[2].lower(), m[3])
        pos = m.end()
    b.lines(pos, len(raw))
    return b.segs


def finished_part(raw: str) -> str:
    """What a transcript that was cut off had written before it began to repeat itself: whole lines and whole table rows only.

    A transcript that ran into the limit without a loop is finished up to its last whole line."""
    start = len(raw)
    for period in range(1, min(1500, len(raw) // 2)):
        if raw[-1] != raw[-1 - period]:
            continue
        same = 1
        while same + period < len(raw) and raw[-1 - same] == raw[-1 - same - period]:
            same += 1
        if same >= max(2 * period, 150):
            start = min(start, len(raw) - same - period)
    if start == 0:
        return ""
    marks = [m.end() for m in re.finditer(r"\n|</tr>|</table>", raw)]
    # The end of the last good row looks like the end of every empty one, so the repetition seems to begin inside that row.
    ends = [e for e in marks if start <= e <= start + 12] or [e for e in reversed(marks) if e <= start]
    return raw[:ends[0]] if ends else ""
