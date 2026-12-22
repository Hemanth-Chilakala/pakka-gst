"""Read B was cut off: does one more call on the lower part of the page finish, and does it show the totals?

    python -m pakka.reader.probe_lower queue JOBS --cache RELEASE --second WORDING_ANSWERS
    python -m pakka.reader.probe_lower report CACHE --cache RELEASE --second WORDING_ANSWERS

Pages: the GST fit pages where Read B still does not finish, and as many that do. A value counts for a cut if its printed box lies below
the cut. It is found if a finished answer has it, with no further digit on either side.
"""
from __future__ import annotations

import argparse
import random
import re
from pathlib import Path

from .cache import Cache
from .jobs import JobQueue
from .keys import Request
from .probe import norm
from .probe_b import WORDINGS, chosen, fit_pages
from .views import lower_cut, lower_part

PROMPT, LIMIT = WORDINGS["skip, no empty rows"], 1536
SHARES = (0.35, 0.50)
FIELDS = ("taxable_value", "cgst", "sgst", "igst", "total", "amount_in_words")


def shown(value: str, text: str) -> bool:
    return re.search(r"(?<!\d)(?<!\d[.,])" + re.escape(norm(value)) + r"(?![.,]?\d)", norm(text)) is not None


def pages(release: Cache, second: Cache) -> list[tuple]:
    """(page id, "loop" or "control", condition, image, printed fields, whole-page answer)"""
    from evals import truth
    fields, all_pages = {p.doc_id: p.fields for p in truth.gst("M", roles=("fit",))}, fit_pages()
    rows = {"loop": [], "control": []}
    for i, (_, asked) in chosen(all_pages, release).items():
        name, condition, image, _ = all_pages[i]
        if name == "gst":
            whole = second.get(asked["skip, no empty rows"].key)
            rows["loop" if whole.truncated else "control"].append((i, condition, image, fields[i], whole))
    rows["control"] = sorted(random.Random(1).sample(sorted(rows["control"], key=lambda r: r[0]), len(rows["loop"])), key=lambda r: r[0])
    return [(r[0], kind, *r[1:]) for kind, rs in rows.items() for r in rs]


def request(image, share: float) -> Request:
    return Request.of([lower_part(image, share)], PROMPT, LIMIT)


def report(new: Cache, chosen_pages: list[tuple]) -> str:
    out, sums = [], {}
    for i, kind, condition, image, fields, whole in chosen_pages:
        cells = []
        for share in SHARES:
            g, top = new.get(request(image, share).key), lower_cut(image, share)
            here = {n: fields[n] for n in FIELDS if fields[n]["present"] and fields[n]["legible"]}
            below = {n: f for n, f in here.items() if f["box"][1] >= top}
            crossed = sum(f["box"][1] < top < f["box"][3] for f in here.values())
            hits = {n for n, f in below.items() if g and not g.truncated and shown(f["printed"], g.text)}
            before = {n for n, f in below.items() if not whole.truncated and shown(f["printed"], whole.text)}
            s = sums.setdefault((kind, share), [0] * 8)
            for at, x in enumerate((1, bool(g and not g.truncated), len(hits), len(below), len(before), len(here), crossed, len(g.tokens) if g else 0)):
                s[at] += x
            cells.append(f"{'not answered' if g is None else 'cut off' if g.truncated else 'finished'}, {len(hits)}/{len(below)}, "
                         f"{len(g.tokens) if g else 0}" + (f", missed {' '.join(sorted(below.keys() - hits))}" if hits and below.keys() - hits else ""))
        out.append(f"| {i} | {condition} | {kind} | " + " | ".join(cells) + " |")
    head = ["| Pages | Lower part | Finished | Values below the cut found | Same values in the whole-page answer | All six fields on the page | Lines cut through | Tokens |",
            "|" + "---|" * 8]
    head += [f"| {k} | {sh:.0%} | {s[1]}/{s[0]} | {s[2]}/{s[3]} | {s[4]}/{s[3]} | {s[5]} | {s[6]} | {s[7] / s[0]:.0f} |" for (k, sh), s in sums.items()]
    return "\n".join([*head, "", "| Page | Condition | Group | " + " | ".join(f"lower {s:.0%}" for s in SHARES) + " |", "|---|---|---|---|---|", *out])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["queue", "report"])
    ap.add_argument("path", type=Path)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--second", type=Path, required=True)
    a = ap.parse_args()
    todo = pages(Cache(a.cache), Cache(a.second))
    if a.what == "report":
        print(report(Cache(a.path), todo))
        return
    jobs = JobQueue(a.path)
    for row in todo:
        for share in SHARES:
            jobs.add(request(row[3], share))
    print(len(jobs.pending()), "requests queued")


if __name__ == "__main__":
    main()
