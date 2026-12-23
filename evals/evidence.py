"""What the pipeline saw for every field, stored without a decision, and its link back to the cached model calls.

One line per page in cache/evidence/<benchmark>.jsonl.gz:

    doc_id     page
    made       what made this record: hash of the deciding code, version of the proof gate, hashes of the prompts and settings (protocol.made)
    images     pixel hash of the page image given to the model
    turned     {"degrees", "image"}: only if the page came in on its side or upside down. Hash of the upright page, which all whole-page calls saw
    calls      [{"key": cache key, "stage": "page" (first read) | "second" | "crop" | "native" | "open", "sha256": hash of the whole stored answer}]
    witness    [{"file", "sha256"}]: every file of OCR words in cache/witness that was used, of the page and of enlarged parts, of every engine
    flags      page flags, for example instruction-like text
    rows       one FieldRow per requested field: readings, signals and vetoes before and after the crop re-read
    open_rows  the same with the injection defence switched off; only on flagged GST test pages, elsewhere nothing changes
    kept_rows  GST: the same when a crop re-read may not replace a value; only on pages where one did. open_kept_rows: both switched off
    native     name -> value from the native-abstention prompt (null = it declined); missing if not run
    native_failed  names for which that answer was cut off, malformed or missing: they go to a person

A record is used only if the current code, gate, prompts and settings made it, only if its calls are the ones that code asks for, and only if every
answer and every file of OCR words in the cache still has the content it was made from. That its rows
follow from these calls is shown by making them again: `python -m evals.collect --check` notes in replay.json what it has made again and found equal.
Nothing is frozen or scored from evidence that is not in that note, so this also holds on a laptop without the page images.
"""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

from pakka.reader.cache import Cache, record_key, source

from . import asked, config, ocr, protocol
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


def digest(docs: dict[str, dict], ids) -> str:
    h = hashlib.sha256()
    for i in sorted(ids):
        h.update((json.dumps(docs[i], ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode())
    return h.hexdigest()


def content(rec: dict) -> str:
    """Hash of everything stored about one answer. Its key covers the question only, so a changed answer keeps its key."""
    return hashlib.sha256(json.dumps(rec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def contents(docs: dict[str, dict], ids) -> dict:
    """The answers and the files of OCR words behind these pages: how many, and one hash over the sorted lines "name hash" of each kind."""
    out = {}
    for kind, name in (("calls", "key"), ("witness", "file")):
        found = sorted({f"{x[name]} {x.get('sha256')}\n" for i in ids for x in docs[i].get(kind) or ()})
        out["answers" if kind == "calls" else "words"] = {"number": len(found), "sha256": hashlib.sha256("".join(found).encode()).hexdigest()}
    return out


def note(folder: Path) -> dict:
    """{set: {split: {"pages", "sha256", "answers", "words"}}}: what was made again from images and stored answers and came out the same."""
    path = folder / "replay.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def noted(dataset: str, role: str, docs: dict[str, dict], ids, folder: Path) -> dict:
    """What the note says of a split if nothing changed since. The table of plain Tesseract readings of the receipts belongs to it."""
    out, beside = {"pages": len(ids), "sha256": digest(docs, ids), **contents(docs, ids)}, folder / "cord_tesseract.json"
    if dataset == "cord" and role == "test" and beside.exists():
        out["tesseract"] = hashlib.sha256(beside.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return out


def check_replayed(dataset: str, pages: list[Page], docs: dict[str, dict], folder: Path) -> None:
    known = note(folder).get(dataset, {})
    for role in sorted({p.role for p in pages}):
        ids = [p.doc_id for p in pages if p.role == role]
        if known.get(role) != noted(dataset, role, docs, ids, folder):
            raise IntegrityError(f"{dataset}/{role}: this evidence was not made again from the stored answers and found equal, so nothing shows that its rows follow from "
                                 f"them. Run, where the page images are: python -m evals.collect --check --only {dataset} --roles {role}")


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
    """Every page has evidence, made by the current code, gate, prompts and settings from exactly the questions that code asks. Every model call
    behind it is in the cache with a valid key, the right image and the very answer the evidence was made from.

    Returns tokens and seconds per page and stage, read from the cache rather than trusted from the evidence."""
    missing = [p.doc_id for p in pages if p.doc_id not in docs]
    if missing:
        raise IntegrityError(f"{dataset}: no evidence for {len(missing)} of {len(pages)} pages, e.g. {missing[0]}")
    cost, engines, revisions, now = {}, {}, set(), protocol.made()
    for p in pages:
        d = docs[p.doc_id]
        if p.image_sha and d["images"] != [p.image_sha]:
            raise IntegrityError(f"{dataset}/{p.doc_id}: evidence was made from another image than the manifest records")
        if not d["calls"]:
            raise IntegrityError(f"{dataset}/{p.doc_id}: evidence without any model call")
        if old := [k for k in now if d.get("made", {}).get(k) != now[k]]:
            raise IntegrityError(f"{dataset}/{p.doc_id}: this evidence is stale: it was made with other {', '.join(old)}. Collect it again.")
        seen, flags = d["images"], [x for x in d.get("flags", ()) if x.startswith("page_turned_")]
        if flags != ([f"page_turned_{d['turned']['degrees']}"] if "turned" in d else []):
            raise IntegrityError(f"{dataset}/{p.doc_id}: the evidence does not agree with itself on whether the page was turned")
        _check_words(dataset, p.doc_id, d["images"][0], d.get("witness"), cache.root, 1 if "turned" in d else None)
        if "turned" in d:
            seen = [d["turned"]["image"]]
            _check_words(dataset, p.doc_id, seen[0], d.get("witness"), cache.root)
        if dataset in config.WITHHELD and any(len(t) > config.LONGEST for t in _texts(d)):
            raise IntegrityError(f"{dataset}/{p.doc_id}: the evidence holds a long text, and page text of this set may not be released")
        per, want, closer = {}, asked.whole(dataset, p, seen[0]), asked.parts(dataset, p)
        have = {c["key"]: c["stage"] for c in d["calls"]}
        if len(have) != len(d["calls"]):
            raise IntegrityError(f"{dataset}/{p.doc_id}: a model call is listed twice")
        if lost := sorted({stage for key, stage in want.items() if have.get(key) != stage}):
            raise IntegrityError(f"{dataset}/{p.doc_id}: the evidence does not hold the answer to the question that is asked now about this image ({', '.join(lost)})")
        for c in d["calls"]:
            rec = cache.record(c["key"])
            if rec is None:
                raise IntegrityError(f"{dataset}/{p.doc_id}: model call {c['key'][:12]} ({c['stage']}) is not in the cache")
            if record_key(rec) != c["key"]:
                raise IntegrityError(f"{dataset}/{p.doc_id}: cached call {c['key'][:12]} does not match its own key")
            if c["key"] not in want and (c["stage"] in asked.WHOLE or (rec["p"], rec["n"]) not in closer or rec["tk"] != asked.TOPK):
                raise IntegrityError(f"{dataset}/{p.doc_id}: call {c['key'][:12]} ({c['stage']}) is not one that the current code makes")
            if content(rec) != c.get("sha256"):
                raise IntegrityError(f"{dataset}/{p.doc_id}: the cached answer {c['key'][:12]} ({c['stage']}) is not the one the evidence was made from")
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
    cost["_contents"] = {r: contents(docs, [p.doc_id for p in pages if p.role == r]) for r in config.ROLES if any(p.role == r for p in pages)}
    return cost
