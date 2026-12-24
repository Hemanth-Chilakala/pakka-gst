"""The two parts of the plan, and the go or no-go rule. The protections are those of version 1 (evals/protocol.py): each part is made from fit only, once,
from committed files, and holds hashes of the code, prompts, settings, splits, fit data and answers. Everything stops when one of them changes.

Part 1 also fixes what no adapter can change: the rules (rules.json), the policy of version 1, and the hash of the test bills. Part 2 names part 1 and the adapter.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from evals import config, evidence, protocol, run, truth
from evals.frame import build
from evals.truth import IntegrityError

from . import world

V1_POLICY = config.ROOT / "results" / "policies" / "gst_ours.json"
SCORING = ("evals2/plan.py", "evals2/score.py", "evaluate_v2.py")      # part 1 records them too. A repair is possible until the last decision (part 2), and is reported
SETS = {"stock": ["gst", "cord"], "adapted": ["gst"]}


def rules() -> dict:
    return json.loads(world.RULES.read_text(encoding="utf-8"))


def scoring() -> dict[str, str]:
    return {n: truth._file_hash(config.ROOT / n) for n in SCORING}


def fixed(which: str) -> dict:
    """What this part holds beside the plan of version 1's kind."""
    v1 = json.loads(world._was["plan"].read_text(encoding="utf-8"))
    base = {"rules": truth._file_hash(world.RULES), "scoring": scoring(), "version1": {"plan": truth._file_hash(world._was["plan"]), "policy": truth._file_hash(V1_POLICY), "config": v1["sets"]["gst"]["version"]["config"]},
            "sealed": world.sealed()}
    return base if which == "stock" else base | {"part1": truth._file_hash(world.plan_path("stock")), "adapter": world.adapter()}


def clean(which: str) -> None:
    if dirty := protocol._git("status", "--porcelain", "--", "evals2", "evaluate_v2.py", "tune/engine.py", "results", "bench/public2"):
        raise IntegrityError(f"commit these files before freezing part {1 if which == 'stock' else 2} of the plan:\n{dirty}")


def reading(f) -> dict:
    """The three numbers of the go or no-go rule, from the first read of the fit bills."""
    clean_ = f.condition == "clean"
    share = lambda a, b: [int((a & b).sum()), int(b.sum())]
    return {"right": share(f.right["before"], f.present), "invented": share(f.has["before"], ~f.present), "clean_right": share(f.right["before"], f.present & clean_)}


def go(stock: dict, adapted: dict) -> dict:
    r, pct = rules()["go"], lambda x: 100 * x[0] / x[1]
    if any(stock[k][1] != adapted[k][1] for k in stock):
        raise IntegrityError("the two models were not asked about the same values")
    gain, loss = pct(adapted["right"]) - pct(stock["right"]), pct(stock["clean_right"]) - pct(adapted["clean_right"])
    tests = {"gain": gain >= r["gain_points"] - 1e-9, "invented": adapted["invented"][0] <= stock["invented"][0], "clean": loss <= r["clean_loss_points"] + 1e-9}
    return {"stock": stock, "adapted": adapted, "gain_points": round(gain, 2), "clean_loss_points": round(loss, 2), "met": tests, "go": all(tests.values())}


def fit_frame(which: str, name: str = "gst"):
    """The fit pages of this world, while its evidence holds nothing else."""
    world.enter(which)
    return run.load_fit(name, world.TIER, world.cache(), replayed=True)


def stock_fit(part1: dict):
    """The fit bills as part 1 froze them. By part 2 the same file also holds calibrate pages: those are left out unread."""
    world.enter("stock")
    pages = truth.load("gst", world.TIER, ("fit",))
    ids, docs = {p.doc_id for p in pages}, evidence.read(config.EVIDENCE / "gst.jsonl.gz")
    docs = {i: d for i, d in docs.items() if i in ids}
    f = build("gst", config.k_of("gst", world.TIER), pages, docs, evidence.verify("gst", pages, docs, world.cache()))
    protocol.check_fit(part1, "gst", f)
    return f


def write(which: str, pool) -> str:
    world.enter(which)
    path = config.PLAN
    clean(which)
    if world.NO_ADAPTER.exists():
        raise IntegrityError(f"{config.show(world.NO_ADAPTER)} says that version 2 does without the adapter")
    if which == "adapted":
        part1 = check(world.plan_path("stock"), "stock")
        world.enter(which)
    made_from, extra = protocol.commit(), fixed(which)
    if which == "adapted":
        verdict = go(reading(stock_fit(part1)), reading(fit_frame("adapted")))
        if not verdict["go"]:
            raise IntegrityError(f"NO-GO, by the rule fixed in part 1: {json.dumps(verdict)}\nWrite it down with: python evaluate_v2.py --no-adapter \"WHY\"")
        extra["go"] = verdict
    fits = {n: fit_frame(which, n) for n in SETS[which]}
    tmp = path.with_suffix(".tmp")
    if path.exists():
        raise IntegrityError(f"{config.show(path)} exists: a plan is frozen once")
    try:
        plan = protocol.write(tmp, world.TIER, made_from, fits, run.plan(pool, fits)) | {"version2": extra}
    finally:
        tmp.unlink(missing_ok=True)
    path.write_text(json.dumps(plan, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    return (f"{config.show(path)}: commit {made_from[:10]}, " + ", ".join(f"{n} from {x['fit_pages']} fit pages, version {x['version']['chosen']}" for n, x in plan["sets"].items())
            + ("" if which == "stock" else f"; {json.dumps(extra['go'])}") + "\nCommit this file before anything else is read.")


def check(path: Path, which: str) -> dict:
    """The part is there, committed and still true, code and rules included."""
    world.enter(which)
    plan = protocol.read(path)
    protocol.committed(path, "Commit the plan first.")
    protocol.check(plan, world.TIER)
    now, was = fixed(which), plan["version2"]
    late = ("scoring",) if which == "stock" else ()       # the last decision holds the code that counts, see `decided`
    if bad := [k for k in now if now[k] != was.get(k) and k not in late]:
        raise IntegrityError(f"this is not what was frozen in {config.show(path)}. Different now: {', '.join(bad)}")
    return plan


def no_adapter(why: str) -> str:
    """The other end of the plan: version 2 goes on without the adapter, and says why."""
    if world.plan_path("adapted").exists() or world.NO_ADAPTER.exists():
        raise IntegrityError("it is already decided: part 2 or no_adapter.json exists")
    check(world.plan_path("stock"), "stock")
    body = {"why": why, "decided_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "part1": truth._file_hash(world.plan_path("stock")), "scoring": scoring()}
    world.NO_ADAPTER.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return f"{config.show(world.NO_ADAPTER)} written. Commit it."


def decided() -> list[str]:
    """Which worlds are scored. Stops as long as neither part 2 nor the decision against the adapter is committed."""
    part1 = check(world.plan_path("stock"), "stock")
    if world.NO_ADAPTER.exists():
        protocol.committed(world.NO_ADAPTER, "Commit the decision.")
        body = json.loads(world.NO_ADAPTER.read_text(encoding="utf-8"))
        if body["part1"] != part1["sha256"] or body["scoring"] != scoring():
            raise IntegrityError("no_adapter.json belongs to another plan, or the scoring code changed since then")
        return ["stock"]
    check(world.plan_path("adapted"), "adapted")
    return ["stock", "adapted"]


def repaired() -> list[str]:
    """Scoring files that changed between part 1 and the last decision. Allowed, because nothing was scored in between, and always reported."""
    was = protocol.read(world.plan_path("stock"))["version2"]["scoring"]
    return [n for n, h in scoring().items() if was.get(n) != h]


def freeze_test(name: str) -> str:
    """Receipts: with part 1. Bills: only after the plan is complete, because until then nobody opens them."""
    if name == "gst":
        decided()
    world.enter("stock")
    protocol.require(world.TIER, ("test",))
    pages = truth.load(name, world.TIER)                 # all three splits: nothing may be shared between them
    n = {r: sum(p.role == r for p in pages) for r in config.ROLES}
    if n != world.SIZES[name]:
        raise IntegrityError(f"{name}: {n} pages, and the plan says {world.SIZES[name]}")
    return f"{name} {truth.freeze(name)}, {n}. Commit {config.show(config.FROZEN)}."
