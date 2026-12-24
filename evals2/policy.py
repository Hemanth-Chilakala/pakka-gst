"""A policy of version 2 for use outside the evaluation, for example in the app. It says "certified" only for the two readers it was certified with.

    from evals2.policy import load, readers
    policy = load("adapted", readers(ADAPTER_FOLDER, "transformers-cuda/fp16"))      # Read A and closer looks: Patram with this adapter; Read B: original Patram
    policy.certified, policy.note                                                    # False and the reason if anything differs

A policy file does not know who read the page. The plan does: name, weights and configuration of the adapter, the revision of original Patram and the engine.
Whatever differs takes the claim away and leaves the decisions as they are. Another configuration of the pipeline is checked by `Policy.under`, as in version 1.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evals import protocol
from pakka.reader.keys import MODEL_REVISION
from pakka.trust import Policy

from . import world


def readers(adapter: str | Path | None, engine: str) -> dict[str, dict]:
    """Who reads in this program. `adapter`: its folder, both files are hashed. `engine`: "<backend>/<number type>" of the runner, without the adapter's name."""
    plain = {"revision": MODEL_REVISION, "engine": engine}
    if adapter is None:
        return {"first": plain, "second": plain}
    folder = Path(adapter)
    sha, config_sha = (hashlib.sha256((folder / f).read_bytes()).hexdigest() for f in ("adapter_model.safetensors", "adapter_config.json"))
    backend, number = engine.split("/")
    return {"first": {"revision": f"{MODEL_REVISION}+{folder.name}-{sha[:12]}", "engine": f"{backend}+{folder.name}/{number}", "sha256": sha, "config_sha256": config_sha}, "second": plain}


def measured_with(which: str) -> dict[str, dict]:
    """The readers behind a frozen plan."""
    plan = protocol.read(world.plan_path(which))
    stock = plan if which == "stock" else protocol.read(world.plan_path("stock"))      # part 2 names part 1, where the second reader comes from
    plain = {"revision": stock["model_revision"], "engine": stock["engine"]}
    if which == "stock":
        return {"first": plain, "second": plain}
    return {"first": {k: plan["version2"]["adapter"][k] for k in ("revision", "engine", "sha256", "config_sha256")}, "second": plain}


def load(which: str, now: dict[str, dict], system: str = "ours", results: Path | None = None) -> Policy:
    """The policy for bills of this world from the scored run, with its certificate only if it is the file of that run and both readers are the ones of the plan."""
    folder = results or world.RESULTS2
    name = f"{which}/policies/gst_{system}.json"
    policy, record = Policy.load(folder / name, "gst"), folder / "main_run.json"
    wrong = []
    scored = json.loads(record.read_text(encoding="utf-8")) if record.exists() else {}
    if scored.get("files", {}).get(name) != hashlib.sha256((folder / name).read_bytes()).hexdigest() or \
            scored.get("inputs", {}).get("plans", {}).get(which) != protocol.read(world.plan_path(which))["sha256"]:
        wrong.append("this file is not the one of the scored run")
    want = measured_with(which)
    for who, title in (("first", "first read and closer looks"), ("second", "second read")):
        if other := sorted(k for k in {*want[who], *now.get(who, {})} if want[who].get(k) != now.get(who, {}).get(k)):
            wrong.append(f"{title}: another reader than the measured one ({', '.join(other)})")
    return policy.uncertified("; ".join(wrong)) if wrong else policy
