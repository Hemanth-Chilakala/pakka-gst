"""Which way up is the page? A scan can lie on its side or upside down, and then nobody reads it: not Patram, not the OCR engine.

The OCR engine gives the evidence. Two signs, and only clear ones count, because turning a page that was right loses everything:

    on its side     the engine still reads words, but nearly all their boxes are taller than wide
    upside down     it reads next to nothing

and in both cases many times as many words once the page is turned the right way as in any other way.
A page with few words either way stays as it is."""
from __future__ import annotations

import re
from typing import Sequence

from PIL import Image

from .layout import Box, Word

SURE = 70.0
ENOUGH = 25                 # clear words that a page must show before its direction is judged
TIMES = 3                   # as many clear words after the turn as before


def _clear(words: Sequence[Word] | None) -> tuple[int, int]:
    """(clear words, those with a box wider than tall). Short pieces say nothing: "1" is tall on any page."""
    good = [w.box for w in words or () if w.conf >= SURE and len(re.sub(r"\W", "", w.text)) >= 3]
    return len(good), sum(b[2] - b[0] > b[3] - b[1] for b in good)


def turn_needed(page: Image.Image, witness) -> int:
    """Degrees to turn the page counter-clockwise so that it stands upright: 0, 90, 180 or 270. An unclear page gets 0."""
    clear, wide = _clear(witness.words(page))
    if wide >= 2 * ENOUGH or clear >= ENOUGH and clear // 10 < wide < clear - ENOUGH:      # enough of it can be read as it lies
        return 0
    side = clear >= ENOUGH and wide <= clear // 10
    seen = {d: _clear(witness.words(turned(page, d)))[1] for d in ((90, 270) if side else (90, 180, 270))}
    best = max(seen, key=seen.get)
    others = max(wide, *(n for d, n in seen.items() if d != best))
    return best if seen[best] >= max(ENOUGH, TIMES * others) else 0


_WAYS = {90: Image.Transpose.ROTATE_90, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_270}


def turned(page: Image.Image, degrees: int) -> Image.Image:
    """Turned without any loss: every pixel only moves."""
    return page.transpose(_WAYS[degrees]) if degrees else page


def turn_back(box: Box, degrees: int, size: tuple[int, int]) -> tuple[int, int, int, int]:
    """A box on the turned page, in the pixels of the page as it came in (`size`)."""
    w, h = size
    def back(x, y): return {0: (x, y), 90: (w - y, x), 180: (w - x, h - y), 270: (y, h - x)}[degrees]
    (a, b), (c, d) = back(box[0], box[1]), back(box[2], box[3])
    return int(min(a, c)), int(min(b, d)), int(max(a, c)), int(max(b, d))
