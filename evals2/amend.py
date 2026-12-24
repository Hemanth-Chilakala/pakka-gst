"""A change to something that part 1 of the plan holds, between part 1 and part 2. Never after the last decision, never once something is scored.

    python -m evals2.amend REASONS.json --workers 6        needs the page images, and the evidence that was there before the change

REASONS.json: {"why": "one sentence for the report", "reasons": {"evals2/world.py": "...", "version2 rules": "...", ...}}, one reason for every item
that differs, and no other. The command finds the differences itself and stops if a reason is missing. As in version 1 (evals/amend.py, which does this part),
every page of evidence is made again with the new code and must come out the same, and the plan recomputed from fit must be the frozen one. So an amendment
can change what is compared, checked or written, and cannot change a signal, a weight or a threshold. Splits and sizes are closed: the 8 receipts left out on
24 December are the only change there (world.RECEIPTS_AMENDED). After part 2 nothing is amended, because part 2 holds the hash of this record.

It writes evals2/amendments_stock.json: when, why, and the old and the new value of each item. Commit it together with the change.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import amend as version1, config, protocol
from evals.truth import IntegrityError

from . import plan as P, world



def differences(plan: dict) -> tuple[list[str], dict]:
    """(deciding files that changed, everything else as {part: {item: [frozen or last amended, now]}})"""
    now, was, then = protocol.code(), protocol.amended(plan["code"], plan["sha256"]), world.amended(plan)
    files = sorted(k for k in {*now, *was} - protocol.DISPLAY if now.get(k) != was.get(k))
    fixed = P.fixed("stock")
    pairs = {"splits": (then["splits"], protocol.splits(sorted({k.split("/")[0] for k in plan["splits"]}))), "settings": (then["settings"], protocol.settings(world.TIER)),
             "scoring": (then["version2"]["scoring"], fixed["scoring"]), "version2": ({k: v for k, v in then["version2"].items() if k != "scoring"}, {k: v for k, v in fixed.items() if k != "scoring"})}
    return files, {part: d for part, (a, b) in pairs.items() if (d := {k: [a.get(k), b.get(k)] for k in sorted({*a, *b}) if a.get(k) != b.get(k)})}


def refuse_late(results: Path) -> None:
    if world.plan_path("adapted").exists() or world.NO_ADAPTER.exists():
        raise IntegrityError("the last decision is made: part 1 is no longer amended")
    if (results / "main_run.json").exists():
        raise IntegrityError("the main results exist. After them nothing is amended")


def amend(why: str, reasons: dict[str, str], workers: int = 3) -> str:
    world.enter("stock")
    refuse_late(world.RESULTS2)
    plan = protocol.read(config.PLAN)
    files, also = differences(plan)
    items = {*files, *(k if part == "scoring" else f"{part} {k}" for part, d in also.items() for k in d)}
    if set(files) - {"evals2/world.py"} or set(also) - {"scoring", "version2"} or set(also.get("version2", {})) - {"rules"}:
        raise IntegrityError(f"a split, a size, a setting, version 1 or code of the pipeline differs ({', '.join(sorted(items))}). That is another experiment, not an amendment")
    if not items:
        raise IntegrityError("nothing differs from the plan")
    if items != set(reasons) or not why.strip() or not all(x.strip() for x in reasons.values()):
        raise IntegrityError(f"a reason is needed for exactly these: {', '.join(sorted(items))}\nGiven: {', '.join(sorted(reasons))}")
    read, as_amended = protocol.read, world.amended(plan) | {"code": plan["code"]}
    protocol.read = lambda path: as_amended                  # version 1's command knows changes to code only; the rest is accounted for here
    try:
        version1.amend(files, why, workers)
    finally:
        protocol.read = read
    known = json.loads(config.AMENDED.read_text(encoding="utf-8"))
    known[-1] |= {"also": also, "reasons": dict(sorted(reasons.items()))}
    config.AMENDED.write_text(json.dumps(known, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return f"{known[-1]['pages']} pages came out the same, and so did the plan from fit. Commit {config.show(config.AMENDED)} with the change."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reasons", type=Path)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    body = json.loads(a.reasons.read_text(encoding="utf-8"))
    try:
        print(amend(body["why"], body["reasons"], a.workers))
    except IntegrityError as e:
        print(f"\nNOT RECORDED\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
