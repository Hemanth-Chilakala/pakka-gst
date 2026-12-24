"""Take over what version 1 already read of the same fit pages (and, later, of the photos), so that nothing is read twice.

    python -m evals2.seed --cache cache                      answers and OCR words of the fit bills and fit receipts
    python -m evals2.seed --cache cache --photos             those of the phone photos. Refused before the decision about the adapter and the main results

Only the answers and OCR files that version 1's evidence names for these pages are copied. The evidence itself is made again by version 2's own collection.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import evaluate
from evals import evidence
from pakka.reader.cache import Cache, dumps, read_lines, write_shard

from . import world

SHARD = "transformers-cuda-fp16.jsonl.gz"


def pages(photos: bool) -> dict[str, set[str]]:
    if photos:
        return {"photo": {json.loads(x)["id"] for x in (world.config.PHOTO / "manifest.jsonl").read_text(encoding="utf-8").splitlines()}}
    with world.version1():
        bills = {r["id"] for r in world.truth._rows(world._was["gst_folder"]() / "fit.jsonl")}
    return {"gst": bills, "cord": {json.loads(x)["doc_id"] for x in (world._was["manifests"] / "cord_fit.jsonl").read_text(encoding="utf-8").splitlines()}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, required=True, help="version 1's cache")
    ap.add_argument("--photos", action="store_true")
    a = ap.parse_args()
    if a.photos:                                             # the answers to the photos stay where they are until the main results cannot change any more
        from . import plan, score

        evaluate.after_main(world.RESULTS2, score.last_plan(plan.decided()))
        world.enter("stock")
    old, new = Cache(a.cache), world.cache_folder("stock")
    keep, words, n = {}, set(), {}
    for name, ids in pages(a.photos).items():
        docs = {i: d for i, d in evidence.read(a.cache / "evidence" / f"{name}.jsonl.gz").items() if i in ids}
        n[name] = len(docs)
        for d in docs.values():
            keep |= {c["key"]: dumps(old.record(c["key"])) for c in d["calls"] if c["stage"] not in ("native", "open")}
            words |= {w["file"] for w in d["witness"]}
    if (new / SHARD).exists():
        keep = {**keep, **dict(read_lines(new / SHARD))}
    write_shard(new / SHARD, (keep[k] for k in sorted(keep)))
    (new / "witness").mkdir(parents=True, exist_ok=True)
    for w in sorted(words):
        shutil.copyfile(a.cache / "witness" / w, new / "witness" / w)
    print(f"pages {n}; {len(keep)} answers in the shard, {len(words)} files of OCR words copied")


if __name__ == "__main__":
    main()
