"""Version 1's evaluation code on version 2's pages. Nothing in `evals` is edited: this module changes its settings while the process runs.

Two worlds, each with a cache, evidence and a frozen plan of its own, made and checked by the same code (evals/protocol.py):

    stock      every answer from original Patram. Bills and receipts                       cache2/stock     evals2/frozen_plan_stock.json     (part 1)
    adapted    Read A and the closer looks from Patram with our adapter, everything        cache2/adapted   evals2/frozen_plan_adapted.json   (part 2)
               else (Read B) from original Patram, read from the stock cache. Bills only

Which model a stored answer comes from is part of its key. In the adapted world an answer of the wrong model stops the evaluation. The key names the weights
of the adapter only, so every adapted answer also carries the hashes of both its files ("ad": weights, configuration), as the session that made it computed them.
The world is taken from $PAKKA_V2 (default stock), so worker processes get it too; `enter` changes it.
"""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from bench.public import subsets
from evals import asked, collect, config, evidence, ocr, photos, protocol, run, truth
from evals.frame import build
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
RUNS = HERE / "runs.json"                            # the training runs that count, in the order of the rule
LISTED = config.ROOT / "tune" / "adapters.json"      # both hashes of every adapter that counts
TIER = "V2"
SIZES = {"gst": {"fit": 150, "calibrate": 400, "test": 252}, "cord": json.loads((PUBLIC2 / "cord.json").read_text(encoding="utf-8"))["sizes"]}
FOLDERS = {"fit": "gst", "calibrate": "gst2", "test": "gst2_test"}         # under $PAKKA_DATA2 (~/data): where the images of each split are
SPLITS = {"calibrate2": "calibrate", "test2": "test"}                      # what their author calls them
RECEIPTS_AMENDED = "b6114c15fc9c079f59ee0d0bb2d027b75c4f2d25845037f7a27ed57deb195e4e"     # the one amendment that changed a split: 212 calibrate receipts. No other may
ENGINE = "transformers-cuda/fp16"
ADAPTED = frozenset({READ_A, *(crop_question(f) for f in FIELD_WORDS)})     # the same set as tune.engine.ADAPTED, which needs torch to import
SAME_ON_BOTH = ("cord",)                             # sets without an adapted version

WORLD = "stock"
_was = {"plan": config.PLAN, "cache": config.CACHE, "evidence": config.EVIDENCE, "frozen": config.FROZEN, "results": config.RESULTS, "amended": config.AMENDED,
        "manifests": subsets.MANIFESTS, "gst_folder": truth.gst_folder, "gst_root": truth.gst_root, "rows": truth._rows, "check_final": truth.check_final,
        "code": protocol.code, "splits": protocol.splits, "one_engine": protocol.one_engine, "photos": photos.check, "one": collect.one, "witnesses": ocr.witnesses,
        "whole": asked.whole, "verify": evidence.verify, "check": protocol.check, "check_frozen": truth.check_frozen, "load": run.load}


# ------------------------------------------------------------------------------------------------ files of each world
def plan_path(world: str) -> Path:
    return HERE / f"frozen_plan_{world}.json"


def cache_folder(world: str) -> Path:
    return CACHE2 / world


def amendments_path(world: str) -> Path:
    return HERE / f"amendments_{world}.json"


def candidates() -> list[dict]:
    """The training runs of runs.json, in its order, as far as they have ended: name, hashes of both files and what follows from them."""
    out = []
    for r in json.loads(RUNS.read_text(encoding="utf-8"))["runs"]:
        if r["sha256"] and r["config_sha256"]:
            out.append({"name": r["name"], "sha256": r["sha256"], "config_sha256": r["config_sha256"], "revision": f"{MODEL_REVISION}+{r['name']}-{r['sha256'][:12]}",
                        "engine": f"transformers-cuda+{r['name']}/fp16", "steps": r["steps"]})
    listed = json.loads(LISTED.read_text(encoding="utf-8"))
    if bad := [a["name"] for a in out if listed.get(a["name"]) != {"adapter_model.safetensors": a["sha256"], "adapter_config.json": a["config_sha256"]}]:
        raise IntegrityError(f"{', '.join(bad)}: weights and configuration are not those written down in {config.show(LISTED)}")
    return out


def adapter() -> dict:
    """One of the runs of runs.json, as `evaluate_v2.py --adapter` or `--choose` wrote it down."""
    if not ADAPTER.exists():
        raise IntegrityError(f"{config.show(ADAPTER)} is missing: there is no adapter yet (python evaluate_v2.py --adapter FOLDER)")
    a = json.loads(ADAPTER.read_text(encoding="utf-8"))
    if a not in candidates():
        raise IntegrityError(f"{config.show(ADAPTER)} is not one of the runs in {config.show(RUNS)}, both files and the number of steps included")
    return a


def files_of(a: dict) -> list[str]:
    """What every answer of this adapter carries: the hashes of its weights and of its configuration."""
    return [a["sha256"], a["config_sha256"]]


def revision(prompt: str) -> str:
    """Which model answers this question in the present world."""
    return adapter()["revision"] if WORLD == "adapted" and prompt in ADAPTED else MODEL_REVISION


# ------------------------------------------------------------------------------------------------ answers
class Joint(Cache):
    """The adapted answers together with the stock ones. OCR words are those of the stock cache. An answer of original Patram has one home, the stock cache:
    another one under the same key would let the two worlds score different answers of the same model."""

    def __init__(self, _=None):
        super().__init__(cache_folder("stock"))
        mine = Cache(cache_folder("adapted")).lines if cache_folder("adapted").exists() else {}
        if other := [k for k, x in mine.items() if json.loads(x)["rev"] == MODEL_REVISION and (k not in self.lines or json.loads(self.lines[k]) != json.loads(x))]:
            raise IntegrityError(f"{len(other)} answers of original Patram in {config.show(cache_folder('adapted'))} are not those of the stock cache, e.g. {other[0][:12]}")
        self.lines = {**mine, **self.lines}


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
            if mine and rec["p"] in ADAPTED and rec.get("ad") != files_of(mine):
                raise IntegrityError(f"{dataset}/{p.doc_id}: call {c['key'][:12]} ({c['stage']}) does not say that it was made with both files of {mine['name']}")
    return cost


def _check_frozen(dataset: str) -> str:
    """And the freeze is committed, before every use of test pages. For the photos version 1's own check says so already."""
    now = _was["check_frozen"](dataset)
    if dataset != "photo":
        protocol.committed(config.FROZEN, "Commit the frozen hash of the test set before its pages are read.")
    return now


def _load(dataset: str, tier: str, cache_, roles=config.ROLES) -> dict:
    """As in version 1, but every split is built alone. Built together, a crop that replaces a value on a calibrate page would add a second set of rows to the
    fit pages as well, and the hash of the fit data would no longer be the one that part 1 or part 2 froze."""
    if "test" in roles:
        truth.check_frozen(dataset)
    pages = truth.load(dataset, tier, roles)
    docs = evidence.read(config.EVIDENCE / f"{dataset}.jsonl.gz")
    cost = evidence.verify(dataset, pages, docs, cache_)
    evidence.check_replayed(dataset, pages, docs, config.EVIDENCE)
    return {r: build(dataset, config.k_of(dataset, tier), mine, docs, cost) for r in config.ROLES if (mine := [p for p in pages if p.role == r])}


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


def entry_hash(a: dict) -> str:
    return protocol._sha(protocol._canonical(a))


def ledger() -> str | None:
    """Hash of the amendments to part 1. The last decision holds it; after that they are closed. The adapted plan has none: it is the last decision itself."""
    if amendments_path("adapted").exists():
        raise IntegrityError(f"{config.show(amendments_path('adapted'))} may not exist: part 2 is never amended")
    path = amendments_path("stock")
    return truth._file_hash(path) if path.exists() else None


def amended(plan: dict) -> dict:
    """The plan with the changes that evals2/amend.py recorded. Each entry is checked again when it is read: it may change the code in evals2/world.py, the rules and
    the scoring code, it must start from the value that held before it, and only the one known entry changed a split."""
    plan = deepcopy(plan)
    for a in protocol.amendments(plan["sha256"]):
        also = a.get("also", {})
        allowed = {"scoring", "version2"} | ({"splits", "settings"} if entry_hash(a) == RECEIPTS_AMENDED else set())
        if set(a["files"]) - {"evals2/world.py"} or set(also) - allowed or set(also.get("version2", {})) - {"rules"}:
            raise IntegrityError(f"{config.show(config.AMENDED)}: the entry of {a['at']} changes something that is not amended")
        for part, changes in (("code", a["files"]), *also.items()):
            where = plan["version2"] if part == "version2" else plan["version2"]["scoring"] if part == "scoring" else plan[part]
            for k, (old, new) in changes.items():
                if where.get(k) != old:
                    raise IntegrityError(f"{config.show(config.AMENDED)}: the entry of {a['at']} does not start from the {k} that held before it")
                where[k] = new
    return plan


def _check(plan: dict, tier: str) -> list[str]:
    if "version2" not in plan:
        return _was["check"](plan, tier)
    now = amended(plan)                                      # its code is version 1's business (`protocol.amended`), which reads the same entries
    return _was["check"](now | {"code": plan["code"]}, tier)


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
    config.FROZEN, config.AMENDED, config.RESULTS = HERE / "frozen.json", amendments_path(world), RESULTS2 / world
    for name, tiers in config.TIERS.items():
        tiers[TIER] = SIZES.get(name) or tiers["M"]
    subsets.MANIFESTS = PUBLIC2
    truth.gst_folder, truth.gst_root, truth._rows, truth.check_final = lambda: BILLS, _gst_root, _rows, _check_final
    protocol.code, protocol.splits, protocol.one_engine, photos.check = _code, _splits, _one_engine, _photos
    collect.ReplayReader, collect.one, collect.CODE, collect._READER = Reader, _one, protocol.made()["code"], None
    collect._FILES.clear()
    ocr.witnesses = lambda dataset, folder, live=True: _was["witnesses"](dataset, cache_folder("stock") / "witness", live)
    asked.whole, asked.cache_key = _whole, lambda images, prompt, n, topk: cache_key(images, prompt, n, topk, revision(prompt))
    evidence.verify, protocol.check, run.load = _verify, _check, _load
    truth.check_frozen = _check_frozen


enter(os.environ.get("PAKKA_V2", "stock"))
