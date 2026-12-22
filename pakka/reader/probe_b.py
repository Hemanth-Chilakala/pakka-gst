"""Read B wordings on fit pages: do they still loop, and do they show as many printed values?

    python -m pakka.reader.probe_b queue JOBS --cache RELEASE            26 looping pages and 24 others, each wording
    python -m pakka.reader.probe_b report CACHE --cache RELEASE          compared with the released answers (current wording)

Reads the fit split only. A value counts if its printed text is in a finished answer.
"""
from __future__ import annotations

import argparse
import random
from collections import defaultdict
from pathlib import Path

from .cache import Cache
from .jobs import JobQueue
from .keys import Request
from .probe import norm

CURRENT = ("Extract all text from this page in reading order. Write tables as HTML. Copy every character exactly as it is "
           "printed. Write [unclear] for text that cannot be read.")
WORDINGS = {
    "skip": "Extract all text from this page in reading order. Write tables as HTML. Copy every character exactly as it is "
            "printed. If a part cannot be read, skip it.",
    "skip, no empty rows": "Extract all text from this page in reading order. Write tables as HTML and leave out empty rows. Copy every "
                           "character exactly as it is printed. If a part cannot be read, skip it.",
    "plain": "give me ocr for this page",
}
LIMITS = {"gst": 3072, "cord": 1536}
CONTROLS = {"gst": 14, "cord": 10}


def fit_pages() -> dict[str, tuple[str, str, object, list[str]]]:
    """page id -> (set, condition, image, printed values)"""
    from evals import collect, truth
    out = {}
    for name, pages in (("gst", truth.gst("M", roles=("fit",))), ("cord", [p for p in truth.cord("M") if p.role == "fit"])):
        for p in pages:
            values = [f["printed"] if name == "gst" else f["gold"] for f in p.fields.values() if f["present"] and f["legible"]]
            values = [v if isinstance(v, str) else v[0] for v in values]
            out[p.doc_id] = (name, p.condition, collect.image_of(name, p).convert("RGB"), values)
    return out


def chosen(pages: dict, release: Cache) -> dict[str, tuple[str, dict]]:
    """page id -> ("loop" or "control", request per wording)"""
    asked = {i: {w: Request.of([im], prompt, LIMITS[s]) for w, prompt in {"current": CURRENT, **WORDINGS}.items()}
             for i, (s, _, im, _) in pages.items()}
    loops = {i for i, r in asked.items() if release.get(r["current"].key).truncated}
    out = {i: ("loop", asked[i]) for i in sorted(loops)}
    for s, n in CONTROLS.items():
        rest = sorted(i for i in pages if pages[i][0] == s and i not in loops)
        out |= {i: ("control", asked[i]) for i in sorted(random.Random(1).sample(rest, n))}
    return out


def report(new: Cache, release: Cache) -> str:
    pages, rows, lines = fit_pages(), defaultdict(lambda: [0, 0, 0, 0, 0]), []
    for i, (kind, asked) in chosen(pages, release).items():
        name, condition, _, values = pages[i]
        cells = []
        for w, req in asked.items():
            g = (release if w == "current" else new).get(req.key)
            if g is None:
                cells.append("not answered")
                continue
            hits = 0 if g.truncated else sum(norm(v) in norm(g.text) for v in values)
            r = rows[name, kind, w]
            for at, x in enumerate((1, g.truncated, hits, len(values), len(g.tokens))):
                r[at] += x
            cells.append(f"{'cut off' if g.truncated else f'{hits}/{len(values)}'}, {len(g.tokens)}")
        lines.append(f"| {i} | {name} {condition} | {kind} | " + " | ".join(cells) + " |")
    head = ["current", *WORDINGS]
    out = ["| Pages | Wording | Pages | Cut off | Printed values found | Tokens per page |", "|---|---|---|---|---|---|"]
    out += [f"| {n} {k} | {w} | {r[0]} | {r[1]} | {r[2]}/{r[3]} | {r[4] / r[0]:.0f} |" for (n, k, w), r in sorted(rows.items(), key=lambda x: (x[0][:2], head.index(x[0][2])))]
    return "\n".join([*out, "", "| Page | Kind | Group | " + " | ".join(f"{w} (found, tokens)" for w in head) + " |", "|" + "---|" * (3 + len(head)), *lines])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["queue", "report"])
    ap.add_argument("path", type=Path)
    ap.add_argument("--cache", type=Path, required=True)
    a = ap.parse_args()
    release = Cache(a.cache)
    if a.what == "report":
        print(report(Cache(a.path), release))
        return
    jobs = JobQueue(a.path)
    for _, asked in chosen(fit_pages(), release).values():
        for w in WORDINGS:
            jobs.add(asked[w])
    print(len(jobs.pending()), "requests queued")


if __name__ == "__main__":
    main()
