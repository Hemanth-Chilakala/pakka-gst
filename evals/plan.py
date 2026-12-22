"""What each tier costs and how wide its intervals will be. Uses sizes only, never a model answer.

    python -m evals.plan

Widths come from simulated documents with a stated reading accuracy and dependence inside a document, not from results.
"""
from __future__ import annotations

import sys

import numpy as np

from . import config, metrics as M, truth
from .report import table

# Assumptions, printed with the result.
COVERAGE, UNSAFE, SPREAD = 0.60, 0.02, 0.10          # SPREAD: correlation of two fields in one document
OUT = {"gst": (330, 700, 330), "challenge": (330, 700, 330), "cord": (130, 350, 130), "dude": (15, 25, 15)}   # A, B, native
PROMPT = {"gst": 260, "challenge": 260, "cord": 180, "dude": 60}
DOUBT = 0.25                                         # share of fields read again from a crop
CROP_IN, CROP_OUT = 700, 20
GST_PAGE = (1654, 2339)


def visual_tokens(width: int, height: int, max_crops: int = 24) -> int:
    """Image tokens of Patram 1.5 for one page, following its own image processor."""
    margin, window = 14 * 8, 14 * 19
    tilings = sorted(((r, c) for r in range(1, max_crops + 1) for c in range(1, max_crops + 1) if r * c <= max_crops),
                     key=lambda t: (t[0] * t[1], t[0]))
    scale = [min(r * window / (height - margin), c * window / (width - margin)) for r, c in tilings]
    best = max(range(len(tilings)), key=lambda i: scale[i]) if max(scale) < 1 else \
        min((i for i in range(len(tilings)) if scale[i] >= 1), key=lambda i: scale[i])
    r, c = tilings[best]
    rows, cols = -(-(19 * r + 8) // 2), -(-(19 * c + 8) // 2)
    return rows * (cols + 1) + 14 * 14 + 3 + 2        # one column token per row, the global view, and its markers


def cost(dataset: str, tier: str, sizes: dict[str, tuple[int, int]] | None = None) -> dict:
    per_doc = config.k_of(dataset, tier)
    if dataset in ("cord", "dude"):
        from bench.public.subsets import MANIFESTS
        import json

        docs = json.loads((MANIFESTS / f"{dataset}.json").read_text(encoding="utf-8"))["docs"]
        pages = [(d["role"], visual_tokens(*d["pages"][0]["size"]), min(per_doc, len(d.get("questions", [1] * per_doc))))
                 for d in docs if d["rank"] < config.TIERS[dataset][tier][d["role"]]]
    else:
        n = {r: min(k, 252) if dataset == "challenge" else k for r, k in config.TIERS[dataset][tier].items()}
        pages = [(r, visual_tokens(*GST_PAGE), per_doc) for r, k in n.items() for _ in range(k)]
    out = {"pages": len(pages), "calls": 0, "in": 0, "out": 0, "fresh_in": 0}
    for role, image, items in pages:
        asks = items if dataset == "dude" else 1       # one call per question, or one per page
        reads = 2 + (role == "test")                   # Read A, Read B; the native prompt only on test
        crops = DOUBT * items
        out["calls"] += asks * reads + crops
        out["in"] += asks * reads * (image + PROMPT[dataset]) + crops * CROP_IN
        out["fresh_in"] += image + asks * reads * PROMPT[dataset] + crops * CROP_IN    # page prefix reused between prompts
        out["out"] += asks * sum(OUT[dataset][:reads]) + crops * CROP_OUT
    return out


def widths(docs: int, k: int, versions: int = 1, runs: int = 400, seed: int = 0) -> tuple[float, float, float]:
    """Half-widths of the 95% interval for coverage and for the unsafe rate, and the upper bound if no error is seen."""
    rng = np.random.default_rng(seed)
    groups = max(docs // versions, 2)

    def draw(p, shape):
        a = p * (1 / SPREAD - 1)
        return rng.beta(a, (1 - p) * (1 / SPREAD - 1), shape)

    n = k * versions
    acc = rng.binomial(n, draw(COVERAGE, (runs, groups)))
    bad = rng.binomial(acc, draw(UNSAFE, (runs, groups)))
    cov, risk = acc.sum(1) / (n * groups), bad.sum(1) / acc.sum(1)
    half = lambda x: float(np.subtract(*np.quantile(x, [.975, .025])) / 2)
    return half(cov), half(risk), M.upper_bound(np.full(groups, k * COVERAGE), np.zeros(groups), k)


def rows(tiers=("S", "M", "L")) -> list[list[str]]:
    out = []
    for t in tiers:
        for d in ("gst", "dude", "cord"):
            z, c = config.TIERS[d][t], cost(d, t)
            w = widths(z["test"], config.k_of(d, t), 3 if d == "gst" else 1)
            items = "" if d != "dude" else f" x {z['per_doc']} questions"
            out.append([t, d, f"{z['fit']} / {z['calibrate']} / {z['test']}{items}", f"{c['calls']:,.0f}", f"{c['in'] / 1e6:.1f}M",
                        f"{c['fresh_in'] / 1e6:.1f}M", f"{c['out'] / 1e3:,.0f}k", f"±{100 * w[0]:.1f}", f"±{100 * w[1]:.1f}", f"{100 * w[2]:.1f}%"])
    return out


HEAD = ["Tier", "Set", "Pages fit / calibrate / test", "Calls", "Input tokens", "... with page reuse", "Output tokens",
        "Coverage, points", "Unsafe rate, points", "Upper bound if 0 unsafe"]

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(table(HEAD, rows()))
    print(f"\nAssumed: {COVERAGE:.0%} coverage, {UNSAFE:.0%} unsafe among accepted, correlation {SPREAD} inside a document, "
          f"{DOUBT:.0%} of fields read again. GST test pages come as 3 versions of one bill.")
    for w, h in ((1131, 1600), (905, 1280), (724, 1024), (864, 1296)):
        print(f"{w}x{h}: {visual_tokens(w, h)} image tokens")
