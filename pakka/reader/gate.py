"""May this engine produce released answers? Compares it with the CPU bf16 answers to the same calls.

    python -m pakka.reader.gate REFERENCE OTHER

It passes if (a) all prompt lengths match, (b) every first difference is a near-tie for the reference (its two most likely
tokens are less than 0.5 apart in log-probability), and (c) against what is printed on the
bills it is at most 2 points less accurate than the reference on the same calls, with the pipeline's two reads answered
on all 12 smoke bills. The text itself may differ. Decided on 22 December 2026; see docs/notes/disclosures.md.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from functools import lru_cache

from .cache import Cache
from .probe import calls, grade, smoke_calls

MARGIN, POINTS, BILLS = 0.5, 2.0, 12
READS = ("A0 pipeline", "B0 pipeline")
# what counts as accuracy; the other marks are about format
COUNTED = ("present right", "absent left empty", "printed values found in the text", "declines", "absent: declines", "value found")


@lru_cache(None)
def cases() -> list[tuple]:
    """(set, group, prompt name, page, field, what is right, request). Drawn once; it takes some seconds."""
    return [(name, *c) for name, source in (("rendered", calls), ("smoke", smoke_calls)) for c in source()]


def parting(a, b) -> tuple[float, float] | None:
    """Where the answers part: the reference's margin between its two best tokens, and how far below its own choice it
    put the other engine's token (infinite if that was not among its top choices). None: same text."""
    for x, y in zip(a.tokens, b.tokens):
        if x.id != y.id:
            lps = sorted((lp for _, lp in x.topk), reverse=True)
            margin = lps[0] - lps[1] if len(lps) > 1 else float("inf")
            return round(margin, 4), round(x.logprob - dict(x.topk).get(y.text, float("-inf")), 4)
    return None if len(a.tokens) == len(b.tokens) else (float("inf"), float("inf"))


def gate(ref: Cache, other: Cache) -> dict:
    keys = sorted(ref.lines.keys() & other.lines.keys())
    pairs = {k: (ref.get(k), other.get(k)) for k in keys}
    gaps = {k: g for k, (a, b) in pairs.items() if (g := parting(a, b)) is not None}
    lengths = sum(a.prompt_tokens != b.prompt_tokens for a, b in pairs.values())

    score: dict = defaultdict(lambda: [0, 0, 0])  # reference right, other right, cases
    bills: dict = defaultdict(set)
    flips = []
    for name, group, label, page, field, truth, req in cases():
        if req.key not in pairs:
            continue
        a, b = (grade(group, field, truth, g.text) for g in pairs[req.key])
        if name == "smoke":
            bills[label].add(page)
        for mark in COUNTED:
            if mark in a or mark in b:
                (x, n), (y, m) = a.get(mark, (0, 0)), b.get(mark, (0, 0))
                for row in ((name, group), (name, "all"), (name, label) if label in READS else None):
                    if row:
                        score[row][0] += x
                        score[row][1] += y
                        score[row][2] += max(n, m)
                if x != y:
                    flips.append({"set": name, "prompt": label, "page": page, "field": field, "reference": x, "other": y})
    points = lambda s: round(100 * (s[1] - s[0]) / s[2], 2) if s[2] else None
    table = {" / ".join(k): {"reference": s[0], "other": s[1], "cases": s[2], "points": points(s)} for k, s in score.items()}
    covered = {r: len(bills[r]) for r in READS}
    judged = [v["points"] for k, v in table.items() if k in ("smoke / all", *(f"smoke / {r}" for r in READS))]
    a, b = bool(keys) and lengths == 0, all(m < MARGIN for m, _ in gaps.values())
    c = None if any(n < BILLS for n in covered.values()) else all(p >= -POINTS for p in judged)
    return {"calls": len(keys), "a_prompt_lengths": a, "b_near_ties": b, "c_accuracy": c, "pass": a and b and bool(c),
            "texts_that_differ": len(gaps), "largest_margin": max((m for m, _ in gaps.values()), default=0),
            "largest_distance_to_the_other_token": max((d for _, d in gaps.values()), default=0), "bills_covered": covered,
            "accuracy": table, "flips": flips, "reference": ref.sources(), "other": other.sources()}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    result = gate(Cache(sys.argv[1]), Cache(sys.argv[2]))
    print(json.dumps(result, indent=1, ensure_ascii=False))
    sys.exit(0 if result["pass"] else 1)
