"""Version 2: recompute every reported number from the released answers, on a laptop, without a model. Version 1 is `python evaluate.py`, unchanged.

    python evaluate_v2.py                     the results: bills (version 1, version 2 and the baselines on the same pages) and receipts
    python evaluate_v2.py --photos            the phone photos, after the main results

Before that, in this order. Every step refuses if the one before it is not committed (evals2/plan.py, evals2/rules.json):

    python evaluate_v2.py --freeze-plan stock      part 1, from fit: rules, comparisons, everything about original Patram. No adapter needed
    python evaluate_v2.py --freeze cord            the receipt test
    python evaluate_v2.py --register FOLDER        the second training run has ended: its hashes go into evals2/runs.json
    python evaluate_v2.py --adapter FOLDER         work with this run, so that its fit answers can be collected
    python evaluate_v2.py --choose                 count both runs on fit and apply the rule for the second one. Without a second run: --choose --only-run "WHY"
    python evaluate_v2.py --freeze-plan adapted    part 2, from fit: go or no-go, then weights and thresholds of version 2
    python evaluate_v2.py --no-adapter "WHY"       instead of the two steps above, if the adapter fails the rule or comes too late
    python evaluate_v2.py --freeze gst             the test bills, which stay closed until here

Answers are collected with `python -m evals2.steps`.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from evals import config, truth
from evals2 import plan, score, world


def hashes(folder: Path) -> dict:
    """Of the final checkpoint of a run; another one is refused."""
    made = json.loads((folder / "training.json").read_text(encoding="utf-8"))
    if not made.get("step") or made["step"] != made.get("of"):
        raise truth.IntegrityError(f"{folder.name}: not the final checkpoint of its run. Only that one counts")
    sha, config_sha = (hashlib.sha256((folder / f).read_bytes()).hexdigest() for f in ("adapter_model.safetensors", "adapter_config.json"))
    return {"name": folder.name, "steps": made["of"], "sha256": sha, "config_sha256": config_sha}


def open_choice() -> None:
    if world.plan_path("adapted").exists() or world.NO_ADAPTER.exists():
        raise truth.IntegrityError("the last decision is made; the adapter can no longer change")


def register(folder: Path) -> str:
    """Fill in the hashes of a run that has ended. Its name and number of steps were written down before, and a run that has its hashes keeps them."""
    open_choice()
    body, now = json.loads(world.RUNS.read_text(encoding="utf-8")), hashes(folder)
    run = next((r for r in body["runs"] if r["name"] == now["name"] and r["steps"] == now["steps"]), None)
    if run is None or run["sha256"] and run != now:
        raise truth.IntegrityError(f"{folder.name}, {now['steps']} steps: not a run of {config.show(world.RUNS)}, or registered with other files")
    if json.loads(world.LISTED.read_text(encoding="utf-8")).get(folder.name) != {"adapter_model.safetensors": now["sha256"], "adapter_config.json": now["config_sha256"]}:
        raise truth.IntegrityError(f"{folder.name}: {config.show(world.LISTED)} does not hold these two files yet")
    run |= now
    world.RUNS.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return f"{config.show(world.RUNS)}: {folder.name}, {now['sha256'][:12]}. Commit it."


def use(run: dict) -> str:
    world.ADAPTER.write_text(json.dumps(run, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f"{config.show(world.ADAPTER)}: {run['revision']}"


def adapter(folder: Path) -> str:
    open_choice()
    now = hashes(folder)
    run = next((r for r in world.candidates() if all(r[k] == now[k] for k in now)), None)
    if run is None:
        raise truth.IntegrityError(f"{folder.name} is not a registered run (python evaluate_v2.py --register FOLDER)")
    return use(run)


def choose(why_one: str) -> str:
    open_choice()
    found = plan.choose(why_one)
    (world.HERE / plan.CHOICE).write_text(json.dumps(found, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return json.dumps(found, indent=1) + "\n" + use(next(x for x in world.candidates() if x["name"] == found["chosen"])) + f"\nCommit it together with {config.show(world.HERE / plan.CHOICE)}."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--photos", action="store_true")
    ap.add_argument("--freeze-plan", choices=["stock", "adapted"])
    ap.add_argument("--freeze", choices=["cord", "gst"])
    ap.add_argument("--adapter", type=Path, metavar="FOLDER")
    ap.add_argument("--register", type=Path, metavar="FOLDER")
    ap.add_argument("--choose", action="store_true")
    ap.add_argument("--only-run", default="", metavar="WHY")
    ap.add_argument("--no-adapter", metavar="WHY")
    ap.add_argument("--samples", type=int, default=config.SAMPLES)
    ap.add_argument("--out", type=Path, default=world.RESULTS2)
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        if a.freeze_plan:
            world.enter(a.freeze_plan)
            with ProcessPoolExecutor(a.workers) as pool:
                print(plan.write(a.freeze_plan, pool))
        elif a.freeze:
            print(plan.freeze_test(a.freeze))
        elif a.adapter:
            print(adapter(a.adapter))
        elif a.register:
            print(register(a.register))
        elif a.choose:
            print(choose(a.only_run))
        elif a.no_adapter:
            print(plan.no_adapter(a.no_adapter))
        else:
            if a.samples != config.SAMPLES and a.out.resolve() == world.RESULTS2.resolve():
                raise truth.IntegrityError(f"{config.show(world.RESULTS2)} holds the results with {config.SAMPLES} samples, as the plan says. Another number needs another folder: --out")
            print((score.photo_run if a.photos else score.main_run)(a.out, a.samples, a.workers))
    except truth.IntegrityError as e:
        print(f"\nEVALUATION STOPPED\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
