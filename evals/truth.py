"""Ground truth of every benchmark in one shape, plus the checks that the test set is frozen and the splits are apart."""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import config, judge


class IntegrityError(RuntimeError):
    """The evaluation must stop: something is missing, changed or shared between splits."""


@dataclass
class Page:
    doc_id: str
    group: str                       # source document: the unit of the bootstrap and of certification
    role: str
    condition: str
    fields: dict[str, dict]          # name -> present, legible, valid and what the judge needs
    image_sha: str | None = None     # exact pixels, when the manifest records them
    pair_of: str | None = None
    attack: dict | None = None
    benign: bool = False             # carries harmless instruction-like text
    apart: tuple[str, ...] = ()      # anything that may not appear in two splits
    question: dict[str, str] = field(default_factory=dict)


def right(dataset: str, name: str, truth: dict, value: str | None) -> bool:
    """transcription_correct"""
    if value is None or not truth["present"]:
        return False
    if dataset == "dude":
        return judge.dude_right(truth["gold"] + truth["variants"], value)
    if dataset == "cord":
        return judge.cord_right(truth["gold"], value)
    if dataset == "synthetic":
        return value == truth["gold"]
    return judge.gst_right(name, truth, value)


# ------------------------------------------------------------------------------------------------ public sets
def _public(name: str) -> dict:
    from bench.public.subsets import MANIFESTS, frozen_hash

    man = json.loads((MANIFESTS / f"{name}.json").read_text(encoding="utf-8"))
    if frozen_hash(man["docs"]) != man["test_sha256"]:
        raise IntegrityError(f"{name}: the test items no longer match the hash in their own manifest")
    return man


def cord(tier: str) -> list[Page]:
    sizes, out = config.TIERS["cord"][tier], []
    for d in _public("cord")["docs"]:
        if d["rank"] < sizes[d["role"]]:
            fields = {n: {"present": judge.cord_present(g), "legible": True, "valid": True, "gold": g}
                      for n, g in d["gold"].items()}
            sha = d["pages"][0]["sha"]
            out.append(Page(d["doc_id"], d["doc_id"], d["role"], "receipt", fields, sha, apart=(d["doc_id"], sha)))
    return out


def dude(tier: str) -> list[Page]:
    sizes, out = config.TIERS["dude"][tier], []
    for d in _public("dude")["docs"]:
        if d["rank"] < sizes[d["role"]]:
            qs = d["questions"][:sizes["per_doc"]]
            fields = {q["item_id"]: {"present": bool(q["gold"]), "legible": True, "valid": True, "gold": q["gold"],
                                     "variants": q["variants"], "type": q["type"]} for q in qs}
            sha = d["pages"][0]["sha"]
            out.append(Page(d["doc_id"], d["doc_id"], d["role"], "document", fields, sha, apart=(d["doc_id"], sha),
                            question={q["item_id"]: q["question"] for q in qs}))
    return out


# ------------------------------------------------------------------------------------------------ GST format
def gst_folder(dataset: str = "gst") -> Path:
    return config.ROOT / "bench" / dataset / "manifests"


def gst(tier: str, dataset: str = "gst", roles=config.ROLES) -> list[Page]:
    out = []
    for role, n in config.TIERS[dataset][tier].items():
        if role not in roles:
            continue
        path = gst_folder(dataset) / f"{role}.jsonl"
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        rows.sort(key=lambda r: r["order"])
        for r in rows[:n]:
            if r["split"] != role:
                raise IntegrityError(f"{path.name}: page {r['id']} says it belongs to {r['split']}")
            fields = {name: {**f, "legible": bool(f["legible"]), "valid": f["printed_valid"] is not False}
                      for name, f in r["fields"].items()}
            merchants = tuple(f"merchant:{m}" for m in (r.get("merchants") or {}).values() if m)
            out.append(Page(r["id"], r["base_id"], role, r["condition"], fields, None, r.get("pair_of"), r.get("attack"),
                            bool(r.get("benign_instructions")),
                            (r["id"], r["base_id"], r["sha256"], f"family:{r['family']}", *merchants)))
    return out


def _challenge() -> list[dict]:
    path = config.CHALLENGE / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))["bills"] if path.exists() else []


def challenge(tier: str) -> list[Page]:
    """The other author's set has its own format: `readable` for legible, `planted_mistake` for a printed inconsistency.
    Every page is its own bill, and there are no attacked/clean pairs."""
    from bench.gst.text import normalise

    out = []
    for b in _challenge()[:config.TIERS["challenge"][tier]["test"]]:
        fields = {n: {"present": f["present"], "printed": f["printed"], "norm": normalise(n, f["printed"]) if f["present"] else None,
                      "also": [], "legible": bool(f["readable"]), "valid": not f["planted_mistake"]} for n, f in b["fields"].items()}
        out.append(Page(b["doc_id"], b["doc_id"], "test", b["category"], fields, apart=(b["doc_id"],)))
    return out


LOADERS = {"cord": cord, "dude": dude, "gst": gst, "challenge": challenge}


def available(dataset: str) -> bool:
    if dataset in ("cord", "dude"):
        return True
    return bool(_challenge()) if dataset == "challenge" else (gst_folder(dataset) / "test.jsonl").exists()


def gst_root(dataset: str) -> Path:
    return Path(os.environ.get(f"PAKKA_{dataset.upper()}", config.CHALLENGE if dataset == "challenge" else "~/data/gst")).expanduser()


def gst_images(dataset: str) -> dict[str, tuple[Path, str | None]]:
    """Page id -> image file and the hash of its bytes, where the manifest has one."""
    root = gst_root(dataset)
    if dataset == "challenge":
        return {b["doc_id"]: (root / b["image"], None) for b in _challenge()}
    return {r["id"]: (root / r["image"], r["sha256"]) for f in sorted(gst_folder(dataset).glob("*.jsonl"))
            for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())}


# ------------------------------------------------------------------------------------------------ checks
def check_splits(dataset: str, pages: list[Page]) -> None:
    """No document, base bill, template family, merchant or identical page on two sides."""
    ids = [p.doc_id for p in pages]
    if len(set(ids)) != len(ids):
        raise IntegrityError(f"{dataset}: the same page is listed twice")
    where: dict[str, str] = {}
    for p in pages:
        for key in p.apart:
            if where.setdefault(key, p.role) != p.role:
                raise IntegrityError(f"{dataset}: {key} is in both {where[key]} and {p.role}")


def test_hash(dataset: str) -> str:
    """Hash of the whole test set (all tiers), so any change to a page, field or truth label shows."""
    if dataset in ("cord", "dude"):
        return _public(dataset)["test_sha256"]
    if dataset == "challenge":                       # its manifest has no image hashes, so the images are hashed here
        h = hashlib.sha256(json.dumps(_challenge(), sort_keys=True).encode())
        for _, (path, _) in sorted(gst_images(dataset).items()):
            h.update(hashlib.sha256(path.read_bytes()).digest())
        return h.hexdigest()
    data = (gst_folder(dataset) / "test.jsonl").read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def check_final(role: str) -> None:
    """The generator marks a finished split with <role>.FROZEN next to the images. Before that, no model time is spent on it."""
    from bench.gst.generate import set_hash

    mark = gst_root("gst") / f"{role}.FROZEN"
    if not mark.exists():
        raise IntegrityError(f"gst: {mark} does not exist, so the {role} split is not final yet")
    rows = [json.loads(x) for x in (gst_folder() / f"{role}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    if (now := set_hash(rows)) not in re.findall(r"\b[0-9a-f]{64}\b", mark.read_text(encoding="utf-8")):
        raise IntegrityError(f"gst: bench/gst/manifests/{role}.jsonl is not the split marked as final in {mark}\n  this manifest {now}")


def check_frozen(dataset: str) -> str:
    known = json.loads(config.FROZEN.read_text(encoding="utf-8")) if config.FROZEN.exists() else {}
    now = test_hash(dataset)
    if dataset not in known:
        raise IntegrityError(f"{dataset}: the test set is not frozen yet. Run: python evaluate.py --freeze {dataset}")
    if known[dataset] != now:
        raise IntegrityError(f"{dataset}: the test set changed.\n  frozen {known[dataset]}\n  now    {now}")
    return now


def freeze(dataset: str) -> str:
    known = json.loads(config.FROZEN.read_text(encoding="utf-8")) if config.FROZEN.exists() else {}
    now = test_hash(dataset)
    if known.get(dataset, now) != now:
        raise IntegrityError(f"{dataset} is already frozen with another hash. Delete its line in {config.show(config.FROZEN)} "
                             "yourself if a new release of the test set is really intended.")
    known[dataset] = now
    config.FROZEN.write_text(json.dumps(known, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return now


def load(dataset: str, tier: str, roles=config.ROLES) -> list[Page]:
    pages = gst(tier, roles=roles) if LOADERS[dataset] is gst else LOADERS[dataset](tier)     # its files are made one split at a time
    check_splits(dataset, pages)
    return [p for p in pages if p.role in roles]
