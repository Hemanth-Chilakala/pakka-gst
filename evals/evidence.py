"""What the pipeline saw for every field, stored without a decision, and its link back to the cached model calls.

One line per page in cache/evidence/<benchmark>.jsonl.gz:

    doc_id     page
    images     pixel hash of the page image given to the model
    calls      [{"key": cache key, "stage": "page" | "crop" | "native"}]
    flags      page flags, for example instruction-like text
    rows       one FieldRow per requested field: readings, signals and vetoes before and after the crop re-read
    native     name -> value from the native-abstention prompt (null = it declined); missing if not run
    native_error   set when that answer could not be parsed
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from pakka.reader.cache import Cache, record_key

from .truth import IntegrityError, Page


def read(path: Path) -> dict[str, dict]:
    if not path.exists():
        raise IntegrityError(f"{path.name} is missing in {path.parent.name}/. Without it there is nothing to evaluate.")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        docs = [json.loads(line) for line in f if line.strip()]
    out = {d["doc_id"]: d for d in docs}
    if len(out) != len(docs):
        raise IntegrityError(f"{path.name}: a page is listed twice")
    return out


def write(path: Path, docs: list[dict]) -> None:
    """Byte-identical for the same content."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
        for d in sorted(docs, key=lambda d: d["doc_id"]):
            gz.write((json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode())


def verify(dataset: str, pages: list[Page], docs: dict[str, dict], cache: Cache) -> dict[str, dict]:
    """Every page has evidence, every model call behind it is in the cache with a valid key and the right image.

    Returns tokens and seconds per page and stage, read from the cache rather than trusted from the evidence."""
    missing = [p.doc_id for p in pages if p.doc_id not in docs]
    if missing:
        raise IntegrityError(f"{dataset}: no evidence for {len(missing)} of {len(pages)} pages, e.g. {missing[0]}")
    cost, sources = {}, set()
    for p in pages:
        d = docs[p.doc_id]
        if p.image_sha and d["images"] != [p.image_sha]:
            raise IntegrityError(f"{dataset}/{p.doc_id}: evidence was made from another image than the manifest records")
        if not d["calls"]:
            raise IntegrityError(f"{dataset}/{p.doc_id}: evidence without any model call")
        per = {}
        for c in d["calls"]:
            rec = cache.record(c["key"])
            if rec is None:
                raise IntegrityError(f"{dataset}/{p.doc_id}: model call {c['key'][:12]} ({c['stage']}) is not in the cache")
            if record_key(rec) != c["key"]:
                raise IntegrityError(f"{dataset}/{p.doc_id}: cached call {c['key'][:12]} does not match its own key")
            if c["stage"] != "crop" and rec["im"] != d["images"]:
                raise IntegrityError(f"{dataset}/{p.doc_id}: call {c['key'][:12]} was made on another image")
            s = per.setdefault(c["stage"], {"calls": 0, "tokens_in": 0, "tokens_out": 0, "seconds": 0.0})
            s["calls"] += 1
            s["tokens_in"] += rec["pt"]
            s["tokens_out"] += len(rec["t"])
            s["seconds"] += rec["s"]
            sources.add((rec.get("src"), rec.get("dt"), rec["rev"]))
        cost[p.doc_id] = per
    cost["_sources"] = sorted(map(str, sources))
    return cost
