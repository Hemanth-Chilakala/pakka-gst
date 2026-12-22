"""Ground truth of every benchmark in one shape, plus the checks that the test set is frozen and the splits are apart."""
from __future__ import annotations

import csv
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
    template: str = ""               # the layout family of a GST page


def right(dataset: str, name: str, truth: dict, value: str | None) -> bool:
    """transcription_correct"""
    if value is None or not truth["present"]:
        return False
    if dataset == "dude":
        return judge.dude_right(truth["gold"] + truth["variants"], value)
    if dataset == "cord":
        return judge.cord_right(truth["gold"], value, name)
    if dataset == "synthetic":
        return value == truth["gold"]
    return judge.gst_right(name, truth, value)


# ------------------------------------------------------------------------------------------------ public sets
def _public(name: str, roles=config.ROLES) -> list[dict]:
    """The documents of these splits. The file of any other split is not opened."""
    from bench.public.subsets import MANIFESTS, frozen_hash, read

    docs = [d for role in config.ROLES if role in roles for d in read(name, role)]
    if "test" in roles and frozen_hash(docs) != json.loads((MANIFESTS / f"{name}.json").read_text(encoding="utf-8"))["test_sha256"]:
        raise IntegrityError(f"{name}: the test items no longer match the hash in their own manifest")
    return docs


def cord(tier: str, roles=config.ROLES) -> list[Page]:
    sizes, out = config.TIERS["cord"][tier], []
    for d in _public("cord", roles):
        if d["rank"] < sizes[d["role"]]:
            fields = {n: {"present": judge.cord_present(g), "legible": True, "valid": True, "gold": g}
                      for n, g in d["gold"].items()}
            sha = d["pages"][0]["sha"]
            out.append(Page(d["doc_id"], d["doc_id"], d["role"], "receipt", fields, sha, apart=(d["doc_id"], sha)))
    return out


def dude(tier: str, roles=config.ROLES) -> list[Page]:
    sizes, out = config.TIERS["dude"][tier], []
    for d in _public("dude", roles):
        if d["rank"] < sizes[d["role"]]:
            qs = d["questions"][:sizes["per_doc"]]
            fields = {q["item_id"]: {"present": bool(q["gold"]), "legible": True, "valid": True, "gold": q["gold"],
                                     "variants": q["variants"], "type": q["type"]} for q in qs}
            sha = d["pages"][0]["sha"]
            out.append(Page(d["doc_id"], d["doc_id"], d["role"], "document", fields, sha, apart=(d["doc_id"], sha),
                            question={q["item_id"]: q["question"] for q in qs}))
    return out


# ------------------------------------------------------------------------------------------------ GST format
def gst_folder() -> Path:
    return config.ROOT / "bench" / "gst" / "manifests"


def home(dataset: str) -> Path:
    return {"challenge": config.CHALLENGE, "photo": config.PHOTO}[dataset]


def gst_manifest(dataset: str, role: str) -> Path:
    return home(dataset) / "manifest.jsonl" if dataset in config.BORROWED else gst_folder() / f"{role}.jsonl"


def gst_root(dataset: str) -> Path:
    """Where the images and the FROZEN marks are."""
    return Path(os.environ.get(f"PAKKA_{dataset.upper()}", {"challenge": config.CHALLENGE, "photo": "~/data/photo"}.get(dataset, "~/data/gst"))).expanduser()


def _rows(path: Path) -> list[dict]:
    if not path.exists():
        raise IntegrityError(f"{config.show(path)} is missing")
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def gst(tier: str, dataset: str = "gst", roles=config.ROLES) -> list[Page]:
    """Both our own set and the other author's. The normal form is taken from the printed text, by the one shared function."""
    from bench.gst.text import normalise

    out = []
    for role, n in config.TIERS[dataset][tier].items():
        if role not in roles:
            continue
        path = gst_manifest(dataset, role)
        for r in sorted(_rows(path), key=lambda r: r["order"])[:n]:
            if r["split"] != (dataset if dataset in config.BORROWED else role):
                raise IntegrityError(f"{path.name}: page {r['id']} says it belongs to {r['split']}")
            fields = {name: {**f, "norm": normalise(name, f["printed"]) if f["present"] else None, "legible": bool(f["legible"]),
                             "valid": f["printed_valid"] is not False} for name, f in r["fields"].items()}
            merchants = tuple(f"merchant:{m}" for m in (r.get("merchants") or {}).values() if m)
            out.append(Page(r["id"], r["base_id"], role, r["condition"], fields, None, r.get("pair_of"), r.get("attack"),
                            bool(r.get("benign_instructions")),
                            (r["id"], r["base_id"], r["sha256"], f"family:{r['family']}", *merchants), template=r["family"]))
    return out


def challenge(tier: str, roles=("test",)) -> list[Page]:
    check_final("challenge", "test")
    return gst(tier, "challenge")


def photo(tier: str, roles=("test",)) -> list[Page]:
    """Phone photos of printed test bills (bench/photo/ingest.py). The manifest is final before the plan; what a person says about a value that
    may be unreadable comes after it, in labels.csv, and before any answer of the model."""
    check_final("photo", "test")
    path, said = config.PHOTO / "labels.csv", {}
    for r in csv.DictReader(path.read_text(encoding="utf-8").splitlines()) if path.exists() else ():
        if (legible := {"y": True, "n": False}.get(r["legible"].strip().lower())) is not None:
            said[r["id"], r["field"]] = legible
    open_ = {(r["id"], n) for r in _rows(gst_manifest("photo", "test")) for n, f in r["fields"].items() if f["present"] and f["legible"] is None}
    if missing := open_ - set(said):
        raise IntegrityError(f"photo: {len(missing)} of {len(open_)} values still need a person to say whether they can be read on the photo ({config.show(path)}). "
                             "Make the list with: python -m bench.photo.ingest --to-label")
    if extra := set(said) - open_:
        raise IntegrityError(f"photo: {config.show(path)} answers {len(extra)} values that were not open")
    pages = gst(tier, "photo")
    for p in pages:
        for n, f in p.fields.items():
            f["legible"] = said.get((p.doc_id, n), f["legible"])
    return pages


def bills(tier: str, roles=config.ROLES) -> list[Page]:
    return gst(tier, "gst", roles)


LOADERS = {"cord": cord, "dude": dude, "gst": bills, "challenge": challenge, "photo": photo}       # each takes the tier and the splits it may open


def available(dataset: str) -> bool:
    return dataset in ("cord", "dude") or gst_manifest(dataset, "test").exists()


def gst_images(dataset: str, role: str) -> dict[str, tuple[Path, str]]:
    """Page id -> image file and the hash of its bytes, for one split."""
    return {r["id"]: (gst_root(dataset) / r["image"], r["sha256"]) for r in _rows(gst_manifest(dataset, role))}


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
        from bench.public.subsets import frozen_hash

        return frozen_hash(_public(dataset, ("test",)))
    return _file_hash(gst_manifest(dataset, "test"))


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check_final(dataset: str, role: str) -> None:
    """The author of a set marks it as finished with a FROZEN file that holds its hash. Before that nothing uses it."""
    from bench.gst.generate import set_hash

    path = gst_manifest(dataset, role)
    mark = home(dataset) / "FROZEN" if dataset in config.BORROWED else gst_root("gst") / f"{role}.FROZEN"
    if not mark.exists():
        raise IntegrityError(f"{dataset}: {config.show(mark)} does not exist, so the {role} split is not final yet")
    now = {set_hash(_rows(path)), _file_hash(path)}          # the authors use one or the other
    if not now & set(re.findall(r"\b[0-9a-f]{64}\b", mark.read_text(encoding="utf-8"))):
        raise IntegrityError(f"{dataset}: {config.show(path)} is not the split marked as final in {config.show(mark)}")


def check_frozen(dataset: str) -> str:
    known = json.loads(config.FROZEN.read_text(encoding="utf-8")) if config.FROZEN.exists() else {}
    now = test_hash(dataset)
    if dataset not in known:
        raise IntegrityError(f"{dataset}: the test set is not frozen yet. Run: python evaluate.py --freeze {dataset}")
    if known[dataset] != now:
        raise IntegrityError(f"{dataset}: the test set changed.\n  frozen {known[dataset]}\n  now    {now}")
    return now


def freeze(dataset: str) -> str:
    if dataset in ("gst", *config.BORROWED):
        check_final(dataset, "test")
    known = json.loads(config.FROZEN.read_text(encoding="utf-8")) if config.FROZEN.exists() else {}
    now = test_hash(dataset)
    if known.get(dataset, now) != now:
        raise IntegrityError(f"{dataset} is already frozen with another hash. Delete its line in {config.show(config.FROZEN)} "
                             "yourself if a new release of the test set is really intended.")
    known[dataset] = now
    config.FROZEN.write_text(json.dumps(known, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return now


def load(dataset: str, tier: str, roles=config.ROLES) -> list[Page]:
    """The pages of these splits. Files of other splits stay closed, so what two splits share shows only when both are asked for."""
    if dataset in config.BORROWED and "test" not in roles:
        return []                                    # nothing but test pages, so nothing is opened
    pages = [p for p in LOADERS[dataset](tier, roles) if p.role in roles]
    check_splits(dataset, pages)
    return pages
