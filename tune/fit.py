"""Read A and the closer looks on the 150 FIT pages of version 1: the adapted model against the stored answers of the original one.

    python -m tune.fit queue --revision REV --root ~/data/gst --jobs JOBS [--crops fit_aims.jsonl]     puts the requests in a queue
    python -m tune.fit table --revision REV --base fit_pages.jsonl --new ANSWERS --shas fit_shas.json  the table and the go / no-go rule

Judged by evals/judge.py through evals/truth.py. Development data: no number here is a result.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from evals import truth
from pakka.pipeline import clean_reply, without_time
from pakka.prompts import CROP_TOKENS, READ_A, READ_A_TOKENS, crop_question
from pakka.reader.cache import Cache
from pakka.reader.keys import MODEL_REVISION, cache_key
from pakka.signals.beliefs import field_matches, is_abstention, json_values
from pakka.types import GST_FIELDS

GAIN, CLEAN = 4.0, 1.0              # points, docs/notes/v2_plan.md


def values(text: str) -> dict[str, str | None]:
    """As pakka/pipeline.py takes them from Read A."""
    found, _ = json_values(text)
    out = {n: next((v.value if not is_abstention(v.value) else None for v in field_matches(found, n)), None) for n in GST_FIELDS}
    if out["invoice_date"]:
        out["invoice_date"] = without_time(out["invoice_date"])
    return out


def cells(pages, answer) -> dict[tuple[str, str], str]:
    """(page, field) -> right, wrong, none, invented, absent"""
    out = {}
    for p in pages:
        got = values(answer(p.doc_id))
        for n, f in p.fields.items():
            v = got[n]
            out[p.doc_id, n] = (("none" if v is None else "right" if truth.right("gst", n, f, v) else "wrong") if f["present"]
                                else "absent" if v is None else "invented")
    return out


def share(a: int, b: int) -> str:
    return f"{100 * a / b:.1f}% ({a}/{b})" if b else "-"


def counts(cell: dict, keys) -> tuple[int, int, int, int]:
    got = [cell[k] for k in keys]
    printed = [g for g in got if g in ("right", "wrong", "none")]
    return printed.count("right"), len(printed), got.count("invented"), len(got) - len(printed)


def table(pages, old: dict, new: dict, by) -> list[str]:
    out = ["| | Original: read right | Adapted: read right | Points | Fixed / broken | Original: invented | Adapted: invented |", "|---|---|---|---|---|---|---|"]
    groups: dict[str, list] = {}
    for p in pages:
        for n in p.fields:
            groups.setdefault(by(p, n), []).append((p.doc_id, n))
    for g, keys in [*sorted(groups.items()), ("all", list(old))]:
        a, b = counts(old, keys), counts(new, keys)
        fixed = sum(new[k] == "right" != old[k] for k in keys)
        broken = sum(old[k] == "right" != new[k] for k in keys)
        out.append(f"| {g} | {share(a[0], a[1])} | {share(b[0], b[1])} | {100 * (b[0] - a[0]) / a[1] if a[1] else 0:+.1f} | {fixed} / {broken} | {share(a[2], a[3])} | {share(b[2], b[3])} |")
    return out


def interval(pages, old, new, draws: int = 5000) -> tuple[float, float]:
    """95% interval of the gain in points, pages drawn again."""
    per = np.array([[sum(c[p.doc_id, n] == "right" for n in p.fields) for c in (old, new)] + [sum(f["present"] for f in p.fields.values())] for p in pages], float)
    pick = np.random.default_rng(0).integers(0, len(per), (draws, len(per)))
    s = per[pick].sum(1)
    return tuple(np.percentile(100 * (s[:, 1] - s[:, 0]) / s[:, 2], [2.5, 97.5]))


def crops(aims: Path, base: Cache, new: Cache, revision: str, pages) -> list[str]:
    """The same crops and questions for both models. `value in the crop`: the true box lies inside."""
    from .data import cover

    known, seen = {p.doc_id: p for p in pages}, {}
    for a in map(json.loads, aims.read_text().splitlines()):
        rec = base.record(a["key"])
        key = cache_key(rec["im"], rec["p"], rec["n"], rec["tk"], revision)
        if key not in new:
            continue
        f, inside = known[a["id"]].fields[a["name"]], a["present"] and max(cover(b, a["aim"]) for b in a["boxes"]) > 0.98
        for i, r in enumerate((rec, new.record(key))):
            v = clean_reply(a["name"], "".join(r["t"]))
            what = ("in the crop: " + ("right" if v is not None and truth.right("gst", a["name"], f, v) else "none given" if v is None else "wrong") if inside
                    else "not in the crop: " + ("none given" if v is None else "right all the same" if a["present"] and truth.right("gst", a["name"], f, v) else "value given"))
            seen.setdefault(what, [0, 0])[i] += 1
    return ["| Closer look, same crops | Original | Adapted |", "|---|---|---|", *(f"| {k} | {v[0]} | {v[1]} |" for k, v in sorted(seen.items()))] if seen else []


def report(a) -> None:
    pages, shas = truth.gst("L", roles=("fit",)), json.loads(a.shas.read_text())
    base, new = Cache(a.base), Cache(a.new)
    if a.base_crops:
        base.lines.update(Cache(a.base_crops).lines)
    text = lambda c, rev: lambda pid: "".join(c.record(cache_key([shas[pid]], READ_A, READ_A_TOKENS, 5, rev))["t"])
    old, now = cells(pages, text(base, MODEL_REVISION)), cells(pages, text(new, a.revision))
    ao, bo = counts(old, old), counts(now, now)
    gain, (lo, hi) = 100 * (bo[0] - ao[0]) / ao[1], interval(pages, old, now)
    clean = [(p.doc_id, n) for p in pages if p.condition == "clean" for n in p.fields]
    ca, cb = counts(old, clean), counts(now, clean)
    drop = 100 * (ca[0] - cb[0]) / ca[1]
    broken = sum(json_values(text(new, a.revision)(p.doc_id))[1] is not None for p in pages)
    print(f"Adapter `{a.revision.split('+')[1]}`, {len(pages)} fit pages. Answers that are no valid JSON: {broken}.\n")
    print(f"- Read right: {share(*ao[:2])} -> {share(*bo[:2])}: {gain:+.1f} points, 95% interval [{lo:+.1f}, {hi:+.1f}]. Needed: +{GAIN}. {'MET' if gain >= GAIN else 'NOT MET'}")
    print(f"- Invented where none is printed: {share(*ao[2:])} -> {share(*bo[2:])}. {'MET' if bo[2] <= ao[2] else 'NOT MET'}")
    print(f"- Clean pages: {share(*ca[:2])} -> {share(*cb[:2])}. At most {CLEAN} point lost. {'MET' if drop <= CLEAN else 'NOT MET'}\n")
    for by in (lambda p, n: n, lambda p, n: p.condition, lambda p, n: p.template):
        print(*table(pages, old, now, by), "", sep="\n")
    if a.aims:
        print(*crops(a.aims, base, new, a.revision, pages), "", sep="\n")
    if a.changes:
        for p in pages:
            x, y = values(text(base, MODEL_REVISION)(p.doc_id)), values(text(new, a.revision)(p.doc_id))
            for n, f in p.fields.items():
                if new_bad(old[p.doc_id, n], now[p.doc_id, n]):
                    print(f"{p.doc_id} {p.condition} {n}: printed {f.get('printed')!r}, original {x[n]!r}, adapted {y[n]!r}")


def new_bad(a: str, b: str) -> bool:
    return b in ("wrong", "none", "invented") and a != b


def queue(a) -> None:
    from PIL import Image

    from pakka.reader.jobs import JobQueue
    from pakka.reader.keys import Request

    jobs = JobQueue(a.jobs)
    for r in truth._rows(truth.gst_manifest("gst", "fit")):
        req = Request.of([Image.open(a.root / r["image"]).convert("RGB")], READ_A, READ_A_TOKENS)
        req.revision = a.revision
        jobs.add(req)
    print(len(jobs.pending()), "requests")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["queue", "table"])
    ap.add_argument("--revision", default=MODEL_REVISION)
    for x in ("root", "jobs", "base", "new", "shas", "aims", "base-crops"):
        ap.add_argument(f"--{x}", type=Path)
    ap.add_argument("--changes", action="store_true")
    a = ap.parse_args()
    (queue if a.what == "queue" else report)(a)


if __name__ == "__main__":
    main()
