"""Choices fixed before any test result is seen. Tier sizes are settings; everything else is part of the protocol."""
from __future__ import annotations

import os
from pathlib import Path

from bench.public.subsets import TIERS as PUBLIC_TIERS

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("PAKKA_CACHE", ROOT / "cache"))     # released model answers
EVIDENCE = CACHE / "evidence"          # released signals per field, one file per benchmark
LONGEST = 1200                         # characters; a short answer is never near this, a page transcript is over it
WITHHELD = ("dude",)                   # OCR words of these pages may not be released, see docs/DATA.md
RESULTS = ROOT / "results"
CHALLENGE = ROOT / "bench" / "challenge"
PHOTO = ROOT / "bench" / "photo"
BORROWED = ("challenge", "photo")      # test pages only; they are judged by the policy frozen on the GST set
# The OCR engines of each set, see ocr.py. The first one places the crops.
OCR = {"gst": ("tesseract", "rapid"), "challenge": ("tesseract", "rapid"), "photo": ("tesseract", "rapid"), "cord": ("tesseract", "rapid"), "dude": ("tesseract",)}
FROZEN = ROOT / "evals" / "frozen.json"             # hashes of the test sets
PHOTO_FROZEN = ROOT / "evals" / "frozen_photo.json"  # the phone photos, frozen after the plan, see photos.py
AMENDED = ROOT / "evals" / "amendments.json"         # crashes repaired after the plan, see amend.py
PLAN = ROOT / "evals" / "frozen_plan.json"          # what was fixed on the fit split, see protocol.py

TARGET = 0.02
SHARES = (TARGET, 0.01, 0.005)           # coverage is also shown at these shares of wrong values, with the threshold picked afterwards: descriptive only
ERRORS = {"wrong": "accepted and not as printed, or nothing is printed there, or the page contradicts itself at that value",       # the headline: weights, thresholds, first certificate
          "strict": "the same, or the field is labelled not legible, even when the value is right"}                              # tested and shown beside it, every time
SAMPLES = 2000
ROLES = ("fit", "calibrate", "test")
DEFAULT_TIER = "S"

# Pages per role. GST pages are taken in the order given by the benchmark, so every prefix is balanced.
TIERS = {
    "gst": {"S": {"fit": 60, "calibrate": 150, "test": 84},
            "M": {"fit": 150, "calibrate": 400, "test": 252},
            "L": {"fit": 150, "calibrate": 400, "test": 252}},
    "challenge": {t: {"test": 40} for t in "SML"},     # always whole; a policy is never fitted on it
    "photo": {t: {"test": 32} for t in "SML"},         # 16 bills, two photos each
    **PUBLIC_TIERS,
}
TITLES = {"gst": "GST stress set", "challenge": "Challenge set (other author)", "photo": "Phone photos of 16 printed test bills", "dude": "DUDE, single-page documents",
          "cord": "CORD v2 receipts, monetary fields", "synthetic": "SYNTHETIC smoke test, not a result"}
K = {"gst": 12, "challenge": 12, "photo": 12, "cord": 8, "synthetic": 8}      # most fields per document; DUDE: questions per document


# Two versions per set, the strict one first; the choice is made on fit by the rule in docs/DATA.md. On GST: may another reading replace the first one?
VERSIONS = {"gst": ("KEEP", "ADOPT"), "cord": ("STRICT", "LABEL"), "dude": ("STRICT", "AGREE"), "synthetic": ("STRICT", "LOOSE")}
# On GST a second choice comes first, with KEEP: GATE accepts proven values only; SIGNAL lets a missing proof lower the trust instead of deciding alone.
GATES = {"gst": ("GATE", "SIGNAL")}
VERSION_MARGIN = 0.02                  # the looser one must accept this much more on fit


def k_of(dataset: str, tier: str) -> int:
    return TIERS["dude"][tier]["per_doc"] if dataset == "dude" else K[dataset]


def show(path: Path) -> str:
    path = Path(path)
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)
