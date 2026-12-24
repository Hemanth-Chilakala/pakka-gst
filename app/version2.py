"""Version 2: Read A and the closer looks come from Patram with our adapter, Read B from original Patram. One base model in memory.

Which model a question belongs to is decided as in tune/engine.py and evals2/world.py, so the app asks what the evaluation asked. A policy file does not
know who read the page; the frozen plan does. So answers, adapter and policy are all checked against evals2/frozen_plan_adapted.json, and what does not fit is refused.

`evals2` itself is not imported here: importing it changes the settings of version 1's evaluation in the same process.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from PIL.Image import Image

from pakka.prompts import FIELD_WORDS, READ_A, crop_question
from pakka.reader.cache import Appender, Cache, decode, dumps, source
from pakka.reader.jobs import JobQueue
from pakka.reader.keys import MODEL_REVISION, Request
from pakka.types import Generation, MissingGeneration

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "evals2" / "frozen_plan_adapted.json"
RESULTS = ROOT / "results_v2"
POLICY = RESULTS / "adapted" / "policies" / "gst_ours.json"
CACHE = ROOT / "cache2"
DEMO = Path(__file__).resolve().parent / "demo_v2"
ADAPTED = frozenset({READ_A, *(crop_question(f) for f in FIELD_WORDS)})      # the same set as tune.engine.ADAPTED, which needs torch to import
FILES = ("adapter_model.safetensors", "adapter_config.json")
_REVISION = re.compile(r'"rev":"([^"]+)"')


def file_hash(path: Path) -> str:
    """Of the contents as they are in git: a checkout may have changed the line ends."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


@dataclass(frozen=True)
class Readers:
    """Who read the pages that the plan of version 2 was made from."""
    name: str                   # of the adapter
    revision: str               # base model and adapter, as it is in every cache key
    engine: str                 # of Read A and the closer looks
    files: tuple[str, str]      # sha256 of FILES
    base_engine: str            # of Read B

    @classmethod
    def of(cls, plan_path: Path = PLAN) -> "Readers":
        try:
            a = json.loads(plan_path.read_text(encoding="utf-8"))["version2"]["adapter"]
            stock = json.loads(plan_path.with_name("frozen_plan_stock.json").read_text(encoding="utf-8"))
            out = cls(a["name"], a["revision"], a["engine"], (a["sha256"], a["config_sha256"]), stock["engine"])
            base = stock["model_revision"]
        except OSError as exc:
            raise FileNotFoundError(f"The plan of version 2 is not complete here: {exc.filename} is missing.") from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"This is not the plan of version 2: {plan_path}") from exc
        if base != MODEL_REVISION or out.revision != f"{MODEL_REVISION}+{out.name}-{out.files[0][:12]}":
            raise ValueError(f"The plan of version 2 was made with another Patram than this copy uses ({base[:10]}, here {MODEL_REVISION[:10]}).")
        return out


def check_adapter(folder: str | Path | None, readers: Readers) -> Path:
    """The folder holds the very adapter of the plan, weights and configuration."""
    if folder is None:
        raise ValueError(f"Version 2 needs the adapter {readers.name}. Name its folder with --adapter.")
    folder = Path(folder)
    if lost := [f for f in FILES if not (folder / f).is_file()]:
        raise FileNotFoundError(f"Adapter not found: {folder} has no {' and no '.join(lost)}. Version 2 needs the folder {readers.name}.")
    if folder.resolve().name != readers.name:
        raise ValueError(f"The adapter's folder must be called {readers.name}, because its name is part of every stored answer. This one is {folder.resolve().name}.")
    if tuple(hashlib.sha256((folder / f).read_bytes()).hexdigest() for f in FILES) != readers.files:
        raise ValueError(f"The adapter in {folder} is not the one that version 2's policy belongs to: its files have other hashes.")
    return folder


def check_answers(answers: Cache, readers: Readers | None, need: bool = False, own: bool = False) -> None:
    """No answers of another model than the version at hand uses. `readers=None`: version 1, original Patram only. `own`: a folder for new answers of version 2."""
    others, wrong, mine = set(), 0, 0
    for line in answers.lines.values():
        revision = m[1] if (m := _REVISION.search(line)) else ""
        if revision == MODEL_REVISION:
            if own and json.loads(line)["p"] in ADAPTED:
                raise ValueError(f"{answers.root} holds answers of version 1. Version 2 needs a folder of its own; leave --cache out or name another one.")
            continue
        if readers is None or revision != readers.revision:
            others.add(revision.removeprefix(MODEL_REVISION + "+") or "an unnamed model")
            continue
        rec = json.loads(line)
        mine += 1
        wrong += tuple(rec.get("ad") or ()) != readers.files
    where = answers.root
    if others and readers is None:
        raise ValueError(f"{where} holds answers of Patram with an adapter ({', '.join(sorted(others))}). They belong to version 2 and are not used for version 1.")
    if others:
        raise ValueError(f"{where} holds answers of another model ({', '.join(sorted(others))}) than version 2's policy belongs to ({readers.name}). Name another folder with --cache.")
    if wrong:
        raise ValueError(f"{where}: {wrong} answers do not say that they were made with both files of the adapter {readers.name}, so version 2's policy does not hold for them.")
    if need and not mine:
        raise ValueError(f"{where} holds no answers of Patram with the adapter {readers.name}. Version 2 cannot be shown from version 1's answers.")


def scored(policy: Path, plan: Path) -> bool:
    """Is this file the one that the scored run in results_v2/ wrote, under this plan?"""
    try:
        name = policy.resolve().relative_to(RESULTS.resolve()).as_posix()
        run = json.loads((RESULTS / "main_run.json").read_text(encoding="utf-8"))
        return run["files"][name] == file_hash(policy) and run["inputs"]["plans"]["adapted"] == file_hash(plan)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def results(policy: Path, plan: Path) -> dict[str, Any] | None:
    """The report of the scored run, only for its own policy file and only if the report is as that run left it."""
    report = RESULTS / "adapted" / "gst.json"
    return json.loads(report.read_text(encoding="utf-8")) if scored(policy, plan) and scored(report, plan) else None


class TwoReaders:
    """The `Reader` contract for version 2. Each question goes to the model it belongs to: first to the stored answers, then to `engine`
    (tune.engine.AdapterEngine), if there is one; otherwise it is queued in `jobs`. New answers go to `out`."""

    def __init__(self, caches: Sequence[Cache], readers: Readers, engine: Any = None, out: Path | None = None, jobs: Path | None = None):
        self.caches, self.readers, self.engine = list(caches), readers, engine
        self.out, self.jobs = Appender(out) if out else None, JobQueue(jobs) if jobs else None
        self.as_measured = True                     # every answer so far came from the engines of the plan

    def generate(self, images: Sequence[Image], prompt: str, *, max_new_tokens: int = 512, topk: int = 5) -> Generation:
        req = Request.of(images, prompt, max_new_tokens, topk)
        first = prompt in ADAPTED
        if first:
            req.revision = self.readers.revision
        rec = next((r for c in self.caches if (r := c.record(req.key)) is not None), None)
        if rec is None and self.engine is not None:
            rec = next(iter(self.engine.run([req])))
            if rec["rev"] != req.revision:
                raise RuntimeError("the answer came from another model than the one that was asked")
            if first:
                rec = rec | {"ad": list(self.readers.files)}
            self.out.add(rec)
            self.caches[0].lines[req.key] = dumps(rec)
        if rec is None:
            if self.jobs:
                self.jobs.add(req)
            raise MissingGeneration(f"{req.key[:12]} not cached: {prompt[:80]!r}")
        self.as_measured &= source(rec) == (self.readers.engine if first else self.readers.base_engine)
        return decode(rec)


def live_engine(model: Path, adapter: Path, device: str, dtype: str) -> Any:
    """One base model with the adapter beside it; it is switched on for Read A and the closer looks only."""
    from tune.engine import AdapterEngine

    return AdapterEngine(model, [adapter], device=device, dtype=dtype, batch=1)
