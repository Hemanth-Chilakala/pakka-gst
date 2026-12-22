"""What the pipeline saw for every field, stored without a decision, and its link back to the cached model calls.

One line per page in cache/evidence/<benchmark>.jsonl.gz:

    doc_id     page
    images     pixel hash of the page image given to the model
    turned     {"degrees", "image"}: only if the page came in on its side or upside down. Hash of the upright page, which all whole-page calls saw
    calls      [{"key": cache key, "stage": "page" (first read) | "second" | "crop" | "native" | "open"}]
    witness    [{"file", "sha256"}]: every file of OCR words in cache/witness that was used, of the page and of enlarged parts, of every engine
    flags      page flags, for example instruction-like text
    rows       one FieldRow per requested field: readings, signals and vetoes before and after the crop re-read
    open_rows  the same with the injection defence switched off; only on flagged GST test pages, elsewhere nothing changes
    kept_rows  GST: the same when a crop re-read may not replace a value; only on pages where one did. open_kept_rows: both switched off
    native     name -> value from the native-abstention prompt (null = it declined); missing if not run
    native_failed  names for which that answer was cut off, malformed or missing: they go to a person
"""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

from pakka.reader.cache import Cache, record_key, source

from . import config, ocr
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


def _texts(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, (dict, list)):
        for y in x.values() if isinstance(x, dict) else x:
            yield from _texts(y)


def _check_words(dataset: str, doc_id: str, image: str, words: list[dict] | None, cache: Path, engines: int | None = None) -> None:
    """The OCR words decide where a crop is cut and what counts as proof, so all of them are part of the release, those of enlarged
    parts too. Where the licence forbids that, only their hashes are. Every engine of the set must have read the page; `engines` limits that to
    the first ones, for a page that was turned after the first engine had seen it."""
    files, need = {w["file"] for w in words or ()}, ocr.page_files(dataset, image)[:engines]
    if lost := [e.title for e, f in zip(ocr.engines(dataset), need) if f not in files]:
        raise IntegrityError(f"{dataset}/{doc_id}: the evidence does not say which OCR words of the page it used ({', '.join(lost)}). "
                             "Collect it again with the current engines and settings.")
    for w in words:
        path = cache / "witness" / w["file"]
        if not path.exists():
            if dataset in config.WITHHELD:
                continue
            raise IntegrityError(f"{dataset}/{doc_id}: the OCR words {w['file'][:12]}... are missing in cache/witness/")
        if hashlib.sha256(path.read_bytes()).hexdigest() != w["sha256"]:
            raise IntegrityError(f"{dataset}/{doc_id}: the OCR words in cache/witness/ are not the ones the evidence was made from")


def verify(dataset: str, pages: list[Page], docs: dict[str, dict], cache: Cache) -> dict[str, dict]:
    """Every page has evidence, every model call behind it is in the cache with a valid key and the right image.

    Returns tokens and seconds per page and stage, read from the cache rather than trusted from the evidence."""
    missing = [p.doc_id for p in pages if p.doc_id not in docs]
    if missing:
        raise IntegrityError(f"{dataset}: no evidence for {len(missing)} of {len(pages)} pages, e.g. {missing[0]}")
    cost, engines, revisions = {}, {}, set()
    for p in pages:
        d = docs[p.doc_id]
        if p.image_sha and d["images"] != [p.image_sha]:
            raise IntegrityError(f"{dataset}/{p.doc_id}: evidence was made from another image than the manifest records")
        if not d["calls"]:
            raise IntegrityError(f"{dataset}/{p.doc_id}: evidence without any model call")
        seen, flags = d["images"], [x for x in d.get("flags", ()) if x.startswith("page_turned_")]
        if flags != ([f"page_turned_{d['turned']['degrees']}"] if "turned" in d else []):
            raise IntegrityError(f"{dataset}/{p.doc_id}: the evidence does not agree with itself on whether the page was turned")
        _check_words(dataset, p.doc_id, d["images"][0], d.get("witness"), cache.root, 1 if "turned" in d else None)
        if "turned" in d:
            seen = [d["turned"]["image"]]
            _check_words(dataset, p.doc_id, seen[0], d.get("witness"), cache.root)
        if dataset in config.WITHHELD and any(len(t) > config.LONGEST for t in _texts(d)):
            raise IntegrityError(f"{dataset}/{p.doc_id}: the evidence holds a long text, and page text of this set may not be released")
        per = {}
        for c in d["calls"]:
            rec = cache.record(c["key"])
            if rec is None:
                raise IntegrityError(f"{dataset}/{p.doc_id}: model call {c['key'][:12]} ({c['stage']}) is not in the cache")
            if record_key(rec) != c["key"]:
                raise IntegrityError(f"{dataset}/{p.doc_id}: cached call {c['key'][:12]} does not match its own key")
            if c["stage"] in ("page", "second", "native") and rec["im"] != seen:
                raise IntegrityError(f"{dataset}/{p.doc_id}: call {c['key'][:12]} was made on another image")
            s = per.setdefault(c["stage"], {"calls": 0, "tokens_in": 0, "tokens_out": 0, "seconds": 0.0})
            s["calls"] += 1
            s["tokens_in"] += rec["pt"]
            s["tokens_out"] += len(rec["t"])
            s["seconds"] += rec["s"]
            by_role = engines.setdefault(source(rec), {})
            by_role[p.role] = by_role.get(p.role, 0) + 1
            revisions.add(rec["rev"])
        cost[p.doc_id] = per
    cost["_engines"], cost["_revisions"] = dict(sorted(engines.items())), sorted(revisions)       # engine -> split -> answers used
    return cost
