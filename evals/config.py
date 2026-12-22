"""Choices fixed before any test result is seen. Tier sizes are settings; everything else is part of the protocol."""
from __future__ import annotations

from pathlib import Path

from bench.public.subsets import TIERS as PUBLIC_TIERS

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache"                 # released model answers
EVIDENCE = CACHE / "evidence"          # released signals per field, one file per benchmark
RESULTS = ROOT / "results"
FROZEN = ROOT / "evals" / "frozen.json"

TARGET = 0.02
DESCRIPTIVE = 0.01
SAMPLES = 2000
ROLES = ("fit", "calibrate", "test")
DEFAULT_TIER = "S"

# Pages per role. GST pages are taken in the order given by the benchmark, so every prefix is balanced.
TIERS = {
    "gst": {"S": {"fit": 60, "calibrate": 150, "test": 84},
            "M": {"fit": 150, "calibrate": 400, "test": 168},
            "L": {"fit": 150, "calibrate": 400, "test": 252}},
    "challenge": {"S": {"test": 40}, "M": {"test": 80}, "L": {"test": 10_000}},   # a policy is never fitted on it
    **PUBLIC_TIERS,
}
TITLES = {"gst": "GST stress set", "challenge": "Challenge set (other author)", "dude": "DUDE, single-page documents",
          "cord": "CORD v2 receipts, monetary fields", "synthetic": "SYNTHETIC smoke test, not a result"}
K = {"gst": 12, "challenge": 12, "cord": 8, "synthetic": 8}      # most fields per document; DUDE: questions per document


def k_of(dataset: str, tier: str) -> int:
    return TIERS["dude"][tier]["per_doc"] if dataset == "dude" else K[dataset]


def show(path: Path) -> str:
    path = Path(path)
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)
