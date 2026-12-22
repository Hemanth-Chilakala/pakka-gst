"""The OCR engines behind the evidence, Tesseract first: it decides where crops are cut and whether a page is turned.

    python -m evals.ocr --tier M --cache ~/work/D/release --workers 2                       # page words of every engine for the fit split
    python -m evals.ocr --tier M --cache ~/work/D/release --workers 2 --roles calibrate     # later: refuses until a plan is committed

It fills cache/witness ahead of `evals.collect`, which would otherwise read the pages one by one. Safe to stop and to start again. It prints counts only.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OMP_THREAD_LIMIT", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from pakka.signals import witness as tesseract, witness_rapid as rapid

from . import config, truth


@dataclass(frozen=True)
class Engine:
    title: str
    kind: type
    words: str                      # part of the file names in cache/witness: the settings for a page ...
    look: str                       # ... and for an enlarged part
    install: str


ENGINES = {
    "tesseract": Engine("Tesseract", tesseract.TesseractWitness, tesseract.CONFIG, tesseract.LOOK, "install Tesseract with the eng and hin data"),
    "rapid": Engine("RapidOCR", rapid.RapidWitness, rapid.CONFIG, rapid.LOOK,
                    "install rapidocr and onnxruntime and run python -m pakka.signals.download_rapid_models (docs/notes/witness_rapid.md)"),
}


def engines(dataset: str) -> tuple[Engine, ...]:
    return tuple(ENGINES[n] for n in config.OCR.get(dataset, ("tesseract",)))


def witnesses(dataset: str, folder: Path, live: bool = True) -> list:
    return [e.kind(folder, live=live) for e in engines(dataset)]


def page_files(dataset: str, image: str) -> list[str]:
    """The files of page words that evidence made from this image must name, one per engine."""
    return [f"{image}.{e.words}.json" for e in engines(dataset)]


def settings() -> dict:
    """What the plan records."""
    return {"engines": {n: list(config.OCR[n]) for n in sorted(config.OCR)}, "settings": {n: {"page": e.words, "part": e.look} for n, e in ENGINES.items()}}


def fill(dataset: str, cache: str, page) -> Counter:
    from pakka.reader.keys import image_sha
    from pakka.signals.upright import turn_needed, turned

    from .collect import image_of

    folder, n = Path(cache) / "witness", Counter()
    image = image_of(dataset, page).convert("RGB")
    readers = witnesses(dataset, folder)
    if dataset not in ("cord", "dude"):              # as in the pipeline: only bills are turned
        image = turned(image, turn_needed(image, readers[0]))
    for e, w in zip(engines(dataset), readers):
        there = (folder / f"{image_sha(image)}.{e.words}.json").exists()
        if w.words(image) is None:
            raise truth.IntegrityError(f"{e.title} cannot read pages on this machine: {e.install}")
        n[e.title, "there" if there else "new"] += 1
    return n


def main(argv: list[str] | None = None) -> int:
    from . import protocol
    from .collect import unpack_cord

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", choices=["S", "M", "L"], required=True)
    ap.add_argument("--only", nargs="+", choices=list(truth.LOADERS))
    ap.add_argument("--roles", nargs="+", choices=config.ROLES, default=["fit"])
    ap.add_argument("--cache", type=Path, default=config.CACHE)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    try:
        protocol.require(a.tier, a.roles)            # before a page outside fit is loaded
        with ProcessPoolExecutor(a.workers) as pool:
            for name in a.only or [n for n in truth.LOADERS if truth.available(n)]:
                start, pages = time.time(), truth.load(name, a.tier, a.roles)
                if name == "cord" and pages:
                    unpack_cord({p.doc_id for p in pages})
                n = sum(pool.map(partial(fill, name, str(a.cache.expanduser())), pages, chunksize=2), Counter())
                print(f"{name}: {len(pages)} pages, " + ", ".join(f"{e} {k} {v}" for (e, k), v in sorted(n.items())) + f", {time.time() - start:.0f} s", flush=True)
    except truth.IntegrityError as e:
        print(f"\nSTOPPED\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
