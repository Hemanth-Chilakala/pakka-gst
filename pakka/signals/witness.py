"""The witness: a small independent OCR engine (Tesseract). It says where text is. It never supplies a value."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Protocol

from PIL import Image

from ..reader.keys import image_sha
from .layout import Word

CONFIG = "v2-eng+hin-psm3-2200"       # part of the cache name: change it when the settings below change
LONG_SIDE = 2200
LOOK = "v1-eng-psm6-1800"             # the same for `look`


class Witness(Protocol):
    def words(self, image: Image.Image) -> list[Word] | None: ...


class TesseractWitness:
    """Word boxes in page pixels, kept in `cache_dir` so that results can be recomputed without Tesseract.

    Returns None when the page is not cached and Tesseract is not installed; the signal is then missing,
    which can only lower trust (see pakka/trust)."""

    def __init__(self, cache_dir: str | os.PathLike | None = None, live: bool = True):
        self.dir, self.live = Path(cache_dir) if cache_dir else None, live

    def words(self, image: Image.Image) -> list[Word] | None:
        """All words of a page."""
        return self._cached(image, CONFIG, LONG_SIDE, "eng+hin", 3)

    def look(self, image: Image.Image) -> list[Word] | None:
        """The words of an enlarged part of a page, read as one block. Codes and dates that fail on the whole page often work here."""
        return self._cached(image, LOOK, 1800, "eng", 6)

    def _cached(self, image: Image.Image, config: str, *how) -> list[Word] | None:
        path = self.dir / f"{image_sha(image)}.{config}.json" if self.dir else None
        if path and path.exists():
            return [Word(t, (a, b, c, d), conf, line) for t, a, b, c, d, conf, line in json.loads(path.read_text(encoding="utf-8"))]
        words = _tesseract(image, *how) if self.live else None
        if path and words is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps([[w.text, *w.box, w.conf, w.line] for w in words], ensure_ascii=False, separators=(",", ":")),
                           encoding="utf-8")
            tmp.replace(path)
        return words


def _tesseract(image: Image.Image, long_side: int, lang: str, psm: int) -> list[Word] | None:
    try:
        import pytesseract
    except ImportError:
        return None
    os.environ.setdefault("OMP_THREAD_LIMIT", "1")      # many pages at once beat many threads per page
    gray = image.convert("L")
    scale = max(1.0, long_side / max(gray.size))
    if scale > 1:
        gray = gray.resize((round(gray.width * scale), round(gray.height * scale)), Image.Resampling.BICUBIC)
    try:
        d = pytesseract.image_to_data(gray, lang=lang, config=f"--psm {psm}", output_type=pytesseract.Output.DICT)
    except (pytesseract.TesseractNotFoundError, pytesseract.TesseractError):
        return None
    out, lines = [], {}
    for i, text in enumerate(d["text"]):
        if not text.strip() or float(d["conf"][i]) < 0:
            continue
        line = lines.setdefault((d["block_num"][i], d["par_num"][i], d["line_num"][i]), len(lines))
        x, y, w, h = (d[k][i] / scale for k in ("left", "top", "width", "height"))
        out.append(Word(text.strip(), (int(x), int(y), int(x + w + 1), int(y + h + 1)), round(float(d["conf"][i]), 1), line))
    return out


def _fill(args: tuple[str, str]) -> bool:
    path, cache = args
    with Image.open(path) as im:
        return TesseractWitness(cache).words(im.convert("RGB")) is not None


def main(argv: list[str] | None = None) -> int:
    """python -m pakka.signals.witness IMAGES_FOLDER --cache cache/witness --procs 3      (safe to stop and restart)"""
    import argparse
    from multiprocessing import Pool

    ap = argparse.ArgumentParser(description=main.__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--cache", default="cache/witness")
    ap.add_argument("--procs", type=int, default=3)
    a = ap.parse_args(argv)
    files = sorted(str(p) for p in a.folder.rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
    with Pool(a.procs) as pool:
        done = list(pool.imap_unordered(_fill, [(f, a.cache) for f in files]))
    print(f"{sum(done)} of {len(files)} pages read")
    return 0 if all(done) else 1


if __name__ == "__main__":
    raise SystemExit(main())
