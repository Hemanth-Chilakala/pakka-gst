"""The phone photos: declared in the plan, frozen once after it, scored in a run of their own.

    python -m bench.photo.ingest --declare               before the plan: bench/photo/declared.json, which pages and how many photos. The plan holds its hash
    python -m bench.photo.ingest PHOTOS                  manifest.jsonl, and missing.csv for photos that are not there
    python -m bench.photo.ingest --to-label              after the plan: which values a person has to look at, for labels.csv
    python evaluate.py --freeze photo                    after the plan, once, before Patram reads a photo: evals/frozen_photo.json. Commit it
    python -m evals.collect --only photo --roles test    refused until then
    python evaluate.py --photos                          after the main results. It writes results/photos/ and nothing else

Photos taken after the plan leak nothing into it. What must not happen is a choice among photos by somebody who knows a result, so the set is described
before the plan is made, and frozen before the model has answered anything about it. Nothing is added, replaced or removed after that.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from . import config, protocol, truth
from .truth import IntegrityError

SLOTS = {"A": "ordinary photo", "B": "difficult photo"}
SAME = ("present", "printed", "norm", "also", "printed_valid")


def _file(name: str) -> Path:
    return config.PHOTO / name


def declared() -> dict:
    if not _file("declared.json").exists():
        raise IntegrityError(f"{config.show(_file('declared.json'))} is missing: the photo set has to be declared before the plan is frozen (python -m bench.photo.ingest --declare)")
    return json.loads(_file("declared.json").read_text(encoding="utf-8"))


def wanted(d: dict) -> dict[str, dict]:
    """Every declared photo by its name, for example P05A."""
    return {p["code"] + s: p for p in d["pages"] for s in d["photos"]}


def missing() -> dict[str, str]:
    path = _file("missing.csv")
    return {r["photo"]: r["reason"].strip() for r in csv.DictReader(path.read_text(encoding="utf-8").splitlines())} if path.exists() else {}


def labels() -> dict[tuple[str, str], bool]:
    """What a person said about values that may be unreadable on the photo."""
    path, said = _file("labels.csv"), {}
    for r in csv.DictReader(path.read_text(encoding="utf-8").splitlines()) if path.exists() else ():
        if (legible := {"y": True, "n": False}.get(r["legible"].strip().lower())) is not None:
            said[r["id"], r["field"]] = legible
    return said


def _check_content(rows: list[dict]) -> None:
    """Only declared photos, each with the truth of its printed bill; every other one is listed with a reason; every open value is answered."""
    want, gone = wanted(declared()), missing()
    names = [r["id"].removeprefix("photo-") for r in rows]
    if odd := sorted({n for n in [*names, *gone] if n not in want}):
        raise IntegrityError(f"photo: {', '.join(odd)}: not among the declared photos")
    if twice := sorted({n for n in names if names.count(n) > 1} | set(names) & set(gone)):
        raise IntegrityError(f"photo: {', '.join(twice)}: listed twice")
    if silent := [n for n in want if n not in names and not gone.get(n)]:
        raise IntegrityError(f"photo: {len(silent)} declared photos are not there and {config.show(_file('missing.csv'))} gives no reason: {' '.join(silent)}")
    if len({r["sha256"] for r in rows}) != len(rows) or len({r["pixels"] for r in rows}) != len(rows):
        raise IntegrityError("photo: the same picture stands for two photos")
    printed = {r["id"]: r for r in truth._rows(truth.gst_manifest("gst", "test"))} if rows else {}
    for n, r in zip(names, rows):
        bill = printed.get(want[n]["id"])
        if bill is None or bill["sha256"] != want[n]["sha256"] or r["base_id"] != bill["base_id"] or r["split"] != "photo" or r["condition"] != SLOTS[n[-1]] \
                or {k: [f[x] for x in SAME] for k, f in r["fields"].items()} != {k: [f[x] for x in SAME] for k, f in bill["fields"].items()}:
            raise IntegrityError(f"photo: {n} does not carry the truth of the bill that was declared for it")
    said, open_ = labels(), {(r["id"], n) for r in rows for n, f in r["fields"].items() if f["present"] and f["legible"] is None}
    if left := open_ - set(said):
        raise IntegrityError(f"photo: {len(left)} of {len(open_)} values still need a person to say whether they can be read on the photo ({config.show(_file('labels.csv'))}). "
                             "Make the list with: python -m bench.photo.ingest --to-label")
    if extra := set(said) - open_:
        raise IntegrityError(f"photo: {config.show(_file('labels.csv'))} answers {len(extra)} values that were not open")


def _hashes() -> dict[str, str | None]:
    return {n: truth._file_hash(_file(n)) if _file(n).exists() else None for n in ("declared.json", "manifest.jsonl", "missing.csv", "labels.csv")}


def freeze() -> str:
    path = config.PHOTO_FROZEN
    if path.exists():
        raise IntegrityError(f"photo: {config.show(path)} exists: the photo set is frozen once, and nothing is added, replaced or removed after that")
    plan = protocol.read(config.PLAN)
    protocol.require(plan["tier"], ("test",))
    if plan["splits"].get("photo/declared") != truth._file_hash(_file("declared.json")):
        raise IntegrityError("photo: the plan holds another declaration of this set, or none")
    rows = truth._rows(truth.gst_manifest("photo", "test"))
    _check_content(rows)
    if (config.EVIDENCE / "photo.jsonl.gz").exists():
        raise IntegrityError("photo: signals of photos are already stored, so it is too late to say which photos count")
    from pakka.reader.cache import Cache

    pixels, cache = {r["pixels"] for r in rows}, Cache(config.CACHE) if config.CACHE.exists() else None
    if cache and any(pixels & set(json.loads(line)["im"]) for line in cache.lines.values()):
        raise IntegrityError("photo: Patram has already answered questions about these photos, so it is too late to say which photos count")
    body = {"what": "The photo set as it was scored. Frozen once, after the plan and before Patram read a photo. See evals/photos.py.", "plan": plan["sha256"],
            "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "photos": len(rows), "missing": missing(), "files": _hashes()}
    path.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return f"{len(rows)} photos, {len(body['missing'])} missing. Commit {config.show(path)} and {config.show(config.PHOTO)}/ before Patram reads a photo."


def check() -> dict:
    """The set is frozen, committed, unchanged, and belongs to this plan. Before any photo is opened, queued or scored."""
    path = config.PHOTO_FROZEN
    if not path.exists():
        raise IntegrityError("photo: the photo set is not frozen yet. After the plan is committed: python evaluate.py --freeze photo")
    record = json.loads(path.read_text(encoding="utf-8"))
    if changed := [k for k, v in _hashes().items() if record["files"].get(k) != v]:
        raise IntegrityError(f"photo: changed since the set was frozen: {', '.join(changed)}")
    if record["plan"] != protocol.read(config.PLAN)["sha256"]:
        raise IntegrityError("photo: the set was frozen for another plan")
    for p in (path, *(_file(n) for n, h in record["files"].items() if h)):
        protocol.committed(p, "Commit it before Patram reads a photo.")
    return record


def describe(record: dict) -> str:
    d = declared()
    total, gone = len(wanted(d)), record["missing"]
    return (f"**Secondary and descriptive.** This set was declared before the plan was frozen: {len(d['pages'])} printed bills, {len(d['photos'])} photos of each, the policy frozen on the "
            f"GST set. The photos themselves were frozen on {record['frozen_at']}, after the plan and before Patram read one of them. They come from a run of their own, "
            f"after the main results, and change nothing there. {record['photos']} of {total} declared photos are here"
            + (". Missing: " + "; ".join(f"{k} ({v})" for k, v in gone.items()) if gone else "") + ". Far too few for a certificate.")
