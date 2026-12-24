"""Version 1's evaluation code on version 2's pages. Nothing in `evals` is edited: this module changes its settings while the process runs.

Two worlds, each with a cache, evidence and a frozen plan of its own, made and checked by the same code (evals/protocol.py):

    stock      every answer from original Patram. Bills and receipts                       cache2/stock     evals2/frozen_plan_stock.json     (part 1)
    adapted    Read A and the closer looks from Patram with our adapter, everything        cache2/adapted   evals2/frozen_plan_adapted.json   (part 2)
               else (Read B) from original Patram, read from the stock cache. Bills only

Which model a stored answer comes from is part of its key. In the adapted world an answer of the wrong model stops the evaluation.
The world is taken from $PAKKA_V2 (default stock), so worker processes get it too; `enter` changes it.
"""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from bench.public import subsets
from evals import asked, collect, config, evidence, ocr, photos, protocol, truth
from evals.truth import IntegrityError
from pakka.prompts import FIELD_WORDS, READ_A, crop_question
from pakka.reader import MissingGeneration, ReplayReader
from pakka.reader.cache import Cache, source
from pakka.reader.keys import MODEL_REVISION, Request, cache_key

HERE, PUBLIC2 = config.ROOT / "evals2", config.ROOT / "bench" / "public2"
BILLS = PUBLIC2 / "gst"                              # fit.jsonl, calibrate.jsonl, test.jsonl: byte for byte the manifests of their authors
SEALED = PUBLIC2 / "gst" / "sealed.json"             # the hashes of these files, test included before anybody opens it
CACHE2 = Path(os.environ.get("PAKKA_CACHE2", config.ROOT / "cache2"))
RESULTS2 = config.ROOT / "results_v2"
ADAPTER, NO_ADAPTER = HERE / "adapter.json", HERE / "no_adapter.json"
RULES = HERE / "rules.json"
TIER = "V2"
SIZES = {"gst": {"fit": 150, "calibrate": 400, "test": 252}, "cord": json.loads((PUBLIC2 / "cord.json").read_text(encoding="utf-8"))["sizes"]}
FOLDERS = {"fit": "gst", "calibrate": "gst2", "test": "gst2_test"}         # under $PAKKA_DATA2 (~/data): where the images of each split are
SPLITS = {"calibrate2": "calibrate", "test2": "test"}                      # what their author calls them
ENGINE = "transformers-cuda/fp16"
ADAPTED = frozenset({READ_A, *(crop_question(f) for f in FIELD_WORDS)})     # the same set as tune.engine.ADAPTED, which needs torch to import
SAME_ON_BOTH = ("cord",)                             # sets without an adapted version

WORLD = "stock"
_was = {"plan": config.PLAN, "cache": config.CACHE, "evidence": config.EVIDENCE, "frozen": config.FROZEN, "results": config.RESULTS, "amended": config.AMENDED,
        "manifests": subsets.MANIFESTS, "gst_folder": truth.gst_folder, "gst_root": truth.gst_root, "rows": truth._rows, "check_final": truth.check_final,
        "code": protocol.code, "splits": protocol.splits, "one_engine": protocol.one_engine, "photos": photos.check, "one": collect.one, "witnesses": ocr.witnesses,
        "whole": asked.whole, "verify": evidence.verify}


# ------------------------------------------------------------------------------------------------ files of each world
def plan_path(world: str) -> Path:
    return HERE / f"frozen_plan_{world}.json"


def cache_folder(world: str) -> Path:
    return CACHE2 / world


def adapter() -> dict:
    """{"name", "sha256", "revision", "engine"}, written by `evaluate_v2.py --adapter FOLDER`."""
    if not ADAPTER.exists():
        raise IntegrityError(f"{config.show(ADAPTER)} is missing: there is no adapter yet (python evaluate_v2.py --adapter FOLDER)")
    a = json.loads(ADAPTER.read_text(encoding="utf-8"))
    if a["revision"] != f"{MODEL_REVISION}+{a['name']}-{a['sha256'][:12]}":
        raise IntegrityError(f"{config.show(ADAPTER)}: the revision does not follow from the name and the hash of the adapter")
    return a


def revision(prompt: str) -> str:
    """Which model answers this question in the present world."""
    return adapter()["revision"] if WORLD == "adapted" and prompt in ADAPTED else MODEL_REVISION


# ------------------------------------------------------------------------------------------------ answers
class Joint(Cache):
    """The adapted answers together with the stock ones. OCR words are those of the stock cache."""

    def __init__(self, _=None):
        super().__init__(cache_folder("stock"))
        self.lines = {**self.lines, **Cache(cache_folder("adapted")).lines} if cache_folder("adapted").exists() else self.lines


def cache() -> Cache:
    return Joint() if WORLD == "adapted" else Cache(cache_folder("stock"))


class Reader(ReplayReader):
    """Answers from the cache, each question from the model it belongs to. What is missing is queued under that model's name."""

    def __init__(self, _=None, jobs=None):
        super().__init__(cache(), jobs)

    def generate(self, images, prompt: str, *, max_new_tokens: int = 512, topk: int = 5):
        req = Request.of(images, prompt, max_new_tokens, topk)
        req.revision = revision(prompt)
        if (hit := self.cache.get(req.key)) is not None:
            return hit
        self._miss(req)
        raise MissingGeneration(f"{req.key[:12]} not cached: {prompt[:80]!r}")


def _verify(dataset: str, pages, docs: dict, stored: Cache) -> dict:
    """And every answer comes from the model that the question belongs to."""
    cost, mine = _was["verify"](dataset, pages, docs, stored), adapter() if WORLD == "adapted" else None
    for p in pages:
        for c in docs[p.doc_id]["calls"]:
            rec = stored.record(c["key"])
            want = (revision(rec["p"]), mine["engine"] if mine and rec["p"] in ADAPTED else ENGINE)
            if (rec["rev"], source(rec)) != want:
                raise IntegrityError(f"{dataset}/{p.doc_id}: call {c['key'][:12]} ({c['stage']}) was answered by {source(rec)}, revision {rec['rev'][:60]}; expected {want[1]}")
    return cost


def _one_engine(costs: dict) -> tuple[str, str]:
    """Stock: one engine, as in version 1. Adapted: exactly the two engines this world is made of; which question went to which is checked in `_verify`."""
    if WORLD != "adapted":
        return _was["one_engine"](costs)
    a = adapter()
    engines, revisions = {e for c in costs.values() for e in c["_engines"]}, {r for c in costs.values() for r in c["_revisions"]}
    if engines != {ENGINE, a["engine"]} or revisions != {MODEL_REVISION, a["revision"]}:
        raise IntegrityError(f"the answers come from {sorted(engines)}, revisions {sorted(revisions)}; expected original Patram and {a['revision']}")
    return f"{ENGINE} and {a['engine']}", a["revision"]


def _one(dataset: str, page, truth_page, reader, witness) -> dict:
    """Without the two extra runs of version 1's test: Patram's own abstention, and the injection defence switched off (declared in rules.json)."""
    return _was["one"](dataset, page, replace(truth_page, role="calibrate"), reader, witness)


def _whole(dataset: str, page, image: str) -> dict[str, str]:
    return _was["whole"](dataset, replace(page, role="calibrate"), image)


# ------------------------------------------------------------------------------------------------ pages
def sealed() -> dict:
    return json.loads(SEALED.read_text(encoding="utf-8")) if SEALED.exists() else {}


def _rows(path: Path) -> list[dict]:
    rows = _was["rows"](path)
    if Path(path).parent != BILLS:
        return rows
    role = Path(path).stem
    return [{**r, "split": SPLITS.get(r["split"], r["split"]), "image": f"{FOLDERS[role]}/{r['image']}"} for r in rows]


def _gst_root(dataset: str) -> Path:
    return Path(os.environ.get("PAKKA_DATA2", "~/data")).expanduser() if dataset == "gst" else _was["gst_root"](dataset)


def _check_final(dataset: str, role: str) -> None:
    """The file is the one its author finished: its hash was written down in sealed.json before the plan."""
    if dataset != "gst":
        return _was["check_final"](dataset, role)
    path, known = BILLS / f"{role}.jsonl", sealed().get(role, {})
    if not path.exists() or truth._file_hash(path) != known.get("sha256"):
        raise IntegrityError(f"gst/{role}: {config.show(path)} is not the file whose hash is in {config.show(SEALED)}")


def _splits(names) -> dict[str, str]:
    """As in version 1. For the test bills the hash that was sealed before the plan; the file itself comes after it and must have this hash."""
    out = _was["splits"]([n for n in names if n != "gst"])
    if "gst" in names:
        for role in config.ROLES:
            path, known = BILLS / f"{role}.jsonl", sealed().get(role, {}).get("sha256")
            if not known or path.exists() and truth._file_hash(path) != known or not path.exists() and role != "test":
                raise IntegrityError(f"gst/{role}: {config.show(path)} and its hash in {config.show(SEALED)} do not agree, or one is missing")
            out[f"gst/{role}"] = known
    return out


def _code() -> dict[str, str]:
    """Version 1's code and what this version adds to the decision. Scoring and wording are in score.py; part 2 records them (plan.py)."""
    mine = [config.ROOT / "evals2" / "world.py", *([config.ROOT / "tune" / "engine.py"] if WORLD == "adapted" else [])]
    return _was["code"]() | {f.relative_to(config.ROOT).as_posix(): protocol._sha(f.read_bytes()) for f in mine}


@contextmanager
def version1():
    """The settings of version 1, for the photos: they were frozen under its plan and carry the truth of its test bills."""
    now = config.PLAN, truth.gst_folder, truth._rows
    config.PLAN, truth.gst_folder, truth._rows = _was["plan"], _was["gst_folder"], _was["rows"]
    try:
        yield
    finally:
        config.PLAN, truth.gst_folder, truth._rows = now


def _photos() -> dict:
    with version1():
        return _was["photos"]()


# ------------------------------------------------------------------------------------------------ the switch
def enter(world: str) -> None:
    global WORLD
    if world not in ("stock", "adapted"):
        raise ValueError(world)
    WORLD = os.environ["PAKKA_V2"] = world
    config.PLAN, config.CACHE, config.EVIDENCE = plan_path(world), cache_folder(world), cache_folder(world) / "evidence"
    config.FROZEN, config.AMENDED, config.RESULTS = HERE / "frozen.json", HERE / "amendments.json", RESULTS2 / world
    for name, tiers in config.TIERS.items():
        tiers[TIER] = SIZES.get(name) or tiers["M"]
    subsets.MANIFESTS = PUBLIC2
    truth.gst_folder, truth.gst_root, truth._rows, truth.check_final = lambda: BILLS, _gst_root, _rows, _check_final
    protocol.code, protocol.splits, protocol.one_engine, photos.check = _code, _splits, _one_engine, _photos
    collect.ReplayReader, collect.one, collect.CODE, collect._READER = Reader, _one, protocol.made()["code"], None
    collect._FILES.clear()
    ocr.witnesses = lambda dataset, folder, live=True: _was["witnesses"](dataset, cache_folder("stock") / "witness", live)
    asked.whole, asked.cache_key = _whole, lambda images, prompt, n, topk: cache_key(images, prompt, n, topk, revision(prompt))
    evidence.verify = _verify


enter(os.environ.get("PAKKA_V2", "stock"))
