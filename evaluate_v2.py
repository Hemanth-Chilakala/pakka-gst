"""Version 2: recompute every reported number from the released answers, on a laptop, without a model. Version 1 is `python evaluate.py`, unchanged.

    python evaluate_v2.py                     the results: bills (version 1, version 2 and the baselines on the same pages) and receipts
    python evaluate_v2.py --photos            the phone photos, after the main results

Before that, in this order. Every step refuses if the one before it is not committed (evals2/plan.py, evals2/rules.json):

    python evaluate_v2.py --freeze-plan stock      part 1, from fit: rules, comparisons, everything about original Patram. No adapter needed
    python evaluate_v2.py --freeze cord            the receipt test
    python evaluate_v2.py --adapter FOLDER         write down name and hash of the adapter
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


def adapter(folder: Path) -> str:
    sha = hashlib.sha256((folder / "adapter_model.safetensors").read_bytes()).hexdigest()
    body = {"name": folder.name, "sha256": sha, "config_sha256": hashlib.sha256((folder / "adapter_config.json").read_bytes()).hexdigest(),
            "revision": f"{world.MODEL_REVISION}+{folder.name}-{sha[:12]}", "engine": f"transformers-cuda+{folder.name}/fp16"}
    if world.plan_path("adapted").exists():
        raise truth.IntegrityError("part 2 of the plan is frozen; the adapter can no longer change")
    world.ADAPTER.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f"{config.show(world.ADAPTER)}: {body['revision']}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--photos", action="store_true")
    ap.add_argument("--freeze-plan", choices=["stock", "adapted"])
    ap.add_argument("--freeze", choices=["cord", "gst"])
    ap.add_argument("--adapter", type=Path, metavar="FOLDER")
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
        elif a.no_adapter:
            print(plan.no_adapter(a.no_adapter))
        else:
            a.out.mkdir(parents=True, exist_ok=True)
            print((score.photo_run if a.photos else score.main_run)(a.out, a.samples, a.workers))
    except truth.IntegrityError as e:
        print(f"\nEVALUATION STOPPED\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
