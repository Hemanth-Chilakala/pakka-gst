"""A change to something that part 1 of the plan holds, between part 1 and part 2. Never after the last decision, never once something is scored.

    python -m evals2.amend REASONS.json --workers 6        needs the page images, and the evidence that was there before the change

REASONS.json: {"why": "one sentence for the report", "reasons": {"evals2/world.py": "...", "splits cord/calibrate": "...", ...}}, one reason for every item
that differs, and no other. The command finds the differences itself and stops if a reason is missing. As in version 1 (evals/amend.py, which does this part),
every page of evidence is made again with the new code and must come out the same, and the plan recomputed from fit must be the frozen one. So an amendment
can change what is compared, checked or written, or leave pages out, and cannot change a signal, a weight or a threshold.

It writes evals2/amendments_stock.json: when, why, and the old and the new value of each item. Commit it together with the change.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import amend as version1, config, evidence, protocol, truth
from evals.truth import IntegrityError

from . import plan as P, world

FIXED = ("version1", "sealed", "part1", "adapter")          # the policy of version 1, the hashes of the bills: no reason is good enough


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


def leave_out(sets: set[str]) -> int:
    """Take pages that are in no split any more out of the evidence. Their stored answers stay where they are and are used by nothing."""
    gone = 0
    for name in sets:
        path = config.EVIDENCE / f"{name}.jsonl.gz"
        if path.exists():
            docs, ids = evidence.read(path), {p.doc_id for p in truth.load(name, world.TIER, tuple(evidence.note(config.EVIDENCE).get(name, {})))}
            gone += len(set(docs) - ids)
            evidence.write(path, [d for i, d in docs.items() if i in ids])
    return gone


def amend(why: str, reasons: dict[str, str], workers: int = 3) -> str:
    world.enter("stock")
    refuse_late(world.RESULTS2)
    plan = protocol.read(config.PLAN)
    files, also = differences(plan)
    items = {*files, *(k if part == "scoring" else f"{part} {k}" for part, d in also.items() for k in d)}
    if set(FIXED) & set(also.get("version2", {})) or set(also.get("settings", {})) - {"sizes"} or any(k.startswith("gst") or k.endswith("/test") for k in also.get("splits", {})):
        raise IntegrityError("a test split, a split of the bills, a setting of the pipeline or the policy of version 1 differs. That is another experiment, not an amendment")
    if not items:
        raise IntegrityError("nothing differs from the plan")
    if items != set(reasons) or not why.strip() or not all(x.strip() for x in reasons.values()):
        raise IntegrityError(f"a reason is needed for exactly these: {', '.join(sorted(items))}\nGiven: {', '.join(sorted(reasons))}")
    gone, read = leave_out({k.split("/")[0] for k in also.get("splits", {})}), protocol.read
    as_amended = world.amended(plan)
    for part, d in also.items():
        where = as_amended["version2"]["scoring"] if part == "scoring" else as_amended["version2"] if part == "version2" else as_amended[part]
        where |= {k: new for k, (_, new) in d.items()}
    protocol.read = lambda path: as_amended                  # version 1's command knows changes to code only; the rest is accounted for here
    try:
        version1.amend(files, why, workers)
    finally:
        protocol.read = read
    known = json.loads(config.AMENDED.read_text(encoding="utf-8"))
    known[-1] |= {"also": also, "reasons": dict(sorted(reasons.items())), "pages_left_out": gone}
    config.AMENDED.write_text(json.dumps(known, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return f"{known[-1]['pages']} pages came out the same, {gone} are left out, and the plan from fit is the frozen one. Commit {config.show(config.AMENDED)} with the change."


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
