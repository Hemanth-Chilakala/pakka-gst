"""The two parts of the plan, and the go or no-go rule. The protections are those of version 1 (evals/protocol.py): each part is made from fit only, once,
from committed files, and holds hashes of the code, prompts, settings, splits, fit data and answers. Everything stops when one of them changes.

Part 1 also fixes what no adapter can change: the rules (rules.json), the policy of version 1, and the hash of the test bills. Part 2 names part 1, the adapter,
and which of the two training runs it comes from. What changed in between is in amendments_stock.json with its reason (amend.py), and nothing else may differ.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from evals import config, evidence, protocol, run, truth
from evals.frame import build
from evals.systems import OTHER, OURS, PRIMARY_BASELINE, TRUST, propose, wanted
from evals.truth import IntegrityError
from pakka.prompts import READ_A, READ_A_TOKENS
from pakka.pipeline import TOPK
from pakka.reader.cache import Cache, decode, record_key, source
from pakka.reader.keys import MODEL_REVISION, cache_key
from pakka.signals.beliefs import json_values

from . import world

V1_POLICY = config.ROOT / "results" / "policies" / "gst_ours.json"
SCORING = ("evals2/plan.py", "evals2/score.py", "evals2/amend.py", "evaluate_v2.py", "tune/fit.py")      # may change until part 2, with an amendment
RUN_ORDER = ("pakka-v2a-s615", "pakka-v2b-s802")    # the first and the second training run; world.RUNS holds their hashes
CHOICE = "choice.json"                               # in world.HERE: which training run, by the rule in rules.json ("second_run")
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
    return base if which == "stock" else base | {"part1": truth._file_hash(world.plan_path("stock")), "adapter": world.adapter(), "amendments": world.ledger()}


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


# ------------------------------------------------------------------------------------------------ which training run
def first_reads(revision: str, engine: str, home: Path, files: list[str] | None = None) -> dict:
    """The same three numbers from the stored Read A alone, so that a run can be counted before it has made any closer look. An answer that was cut off or is no
    whole JSON object counts as no answer, as in the evidence. Every answer must come from this model. `files`: the hashes it has to carry."""
    from tune.fit import cells, counts

    world.enter("stock")
    pages, answers = truth.load("gst", world.TIER, ("fit",)), Cache(home)
    docs = evidence.read(config.EVIDENCE / "gst.jsonl.gz")
    seen = {p.doc_id: docs[p.doc_id]["turned"]["image"] if "turned" in docs[p.doc_id] else docs[p.doc_id]["images"][0] for p in pages}
    keys = {i: cache_key([sha], READ_A, READ_A_TOKENS, TOPK, revision) for i, sha in seen.items()}
    if missing := sum(k not in answers for k in keys.values()):
        raise IntegrityError(f"{revision.split('+')[-1]}: {missing} of {len(keys)} fit pages have no answer yet")
    texts = {}
    for i, k in keys.items():
        rec = answers.record(k)
        if (record_key(rec), rec["rev"], source(rec), rec.get("ad")) != (k, revision, engine, files):
            raise IntegrityError(f"{revision.split('+')[-1]}, fit page {i}: the answer {k[:12]} is from another model or engine, or does not carry the hashes of both files")
        g = decode(rec)
        texts[i] = "" if g.truncated or json_values(g.text)[1] else g.text
    got = cells(pages, texts.get)
    everything, clean_ = counts(got, got), counts(got, [(p.doc_id, n) for p in pages if p.condition == "clean" for n in p.fields])
    return {"right": list(everything[:2]), "invented": list(everything[2:]), "clean_right": list(clean_[:2])}


def better_run(first: dict, second: dict) -> dict:
    """The rule for the second run, on the same fit pages: may it replace the first?"""
    r, pct = rules()["second_run"], lambda x: 100 * x[0] / x[1]
    if any(first[k][1] != second[k][1] for k in first):
        raise IntegrityError("the two runs were not asked about the same values")
    gain, loss = pct(second["right"]) - pct(first["right"]), pct(first["clean_right"]) - pct(second["clean_right"])
    tests = {"gain": gain >= r["gain_points"] - 1e-9, "invented": second["invented"][0] <= r["invented_max"], "clean": loss <= r["clean_loss_points"] + 1e-9}
    return {"gain_points": round(gain, 2), "clean_loss_points": round(loss, 2), "met": tests, "second_replaces_first": all(tests.values())}


def counted(run: dict) -> dict:
    """A run with its counts, from its own answers. `run`: as in `world.candidates`."""
    path = world.cache_folder("adapted") / f"{run['name']}-fp16.jsonl.gz"
    if not path.exists():
        raise IntegrityError(f"{config.show(path)} is missing: fold the fit answers of {run['name']} first")
    return {**run, "fit": first_reads(run["revision"], run["engine"], path, world.files_of(run))}


def choose(why_one: str = "") -> dict:
    """The runs of runs.json in its order, never in an order given by hand. The first one alone only if the second has not ended, and with a reason.
    Computed again when part 2 is made."""
    runs = world.candidates()
    order = [r["name"] for r in json.loads(world.RUNS.read_text(encoding="utf-8"))["runs"]]
    if order != list(RUN_ORDER) or [r["name"] for r in runs] not in (order, order[:1]):
        raise IntegrityError(f"{config.show(world.RUNS)} must hold {' and then '.join(RUN_ORDER)}, the first one with its hashes. The second alone is never used")
    if (len(runs) == 1) != bool(why_one.strip()):
        raise IntegrityError("both runs are registered, so both are compared" if len(runs) == 2 else f"{order[1]} is not registered. If it did not end in time: --choose --only-run \"WHY\"")
    found = [counted(x) for x in runs]
    verdict = better_run(found[0]["fit"], found[1]["fit"]) if len(found) == 2 else {"only_run": why_one.strip(), "second_replaces_first": False}
    return {"runs": found, **verdict, "chosen": found[verdict["second_replaces_first"]]["name"]}


def chosen(stock: dict, adapted: dict) -> dict:
    """The committed choice, still true, and the adapter of this plan is the one it names."""
    path = world.HERE / CHOICE
    if not path.exists():
        raise IntegrityError(f"{config.show(path)} is missing: python evaluate_v2.py --choose")
    was = json.loads(path.read_text(encoding="utf-8"))
    now = choose(was.get("only_run", ""))
    mine = world.adapter()
    if was != now or was["chosen"] != mine["name"] or not any(all(x[k] == mine[k] for k in mine) for x in was["runs"]):
        raise IntegrityError(f"{config.show(path)} is not what the stored answers of the runs give now, or names another adapter than {config.show(world.ADAPTER)}")
    alone = first_reads(MODEL_REVISION, world.ENGINE, world.cache_folder("stock")), next(x["fit"] for x in was["runs"] if x["name"] == mine["name"])
    if alone != (stock, adapted):
        raise IntegrityError("the counts from Read A alone are not those of the evidence")
    return was


# ------------------------------------------------------------------------------------------------ writing and checking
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


def second_systems(pick: dict) -> list:
    """The systems of the second target (rules.json, "second_target"), with the version that was chosen for the first."""
    return [s for s in wanted(TRUST, False, run.gate_of(pick), run.other_gate(pick)) if s.name in (PRIMARY_BASELINE, OURS, *OTHER.values())]


def second_target(f, pick: dict) -> dict[str, dict]:
    """Weights and ordered thresholds for it, from fit."""
    return {s.name: propose(s, run.as_chosen(f, pick), target=rules()["bills"]["second_target"]["target"]) for s in second_systems(pick)}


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
        before = stock_fit(part1)
        counts = reading(before), reading(fit_frame("adapted"))
        extra["choice"] = chosen(*counts)
        world.enter(which)
        verdict = go(*counts)
        if not verdict["go"]:
            raise IntegrityError(f"NO-GO, by the rule fixed in part 1: {json.dumps(verdict)}\nWrite it down with: python evaluate_v2.py --no-adapter \"WHY\"")
        extra["go"] = verdict
    fits = {n: fit_frame(which, n) for n in SETS[which]}
    tmp = path.with_suffix(".tmp")
    if path.exists():
        raise IntegrityError(f"{config.show(path)} exists: a plan is frozen once")
    try:
        plan = protocol.write(tmp, world.TIER, made_from, fits, run.plan(pool, fits))
        if which == "adapted":
            extra["second_target"] = {"stock": second_target(before, part1["sets"]["gst"]["version"]), "adapted": second_target(fits["gst"], plan["sets"]["gst"]["version"])}
        plan |= {"version2": extra}
    finally:
        tmp.unlink(missing_ok=True)
    path.write_text(json.dumps(plan, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    return (f"{config.show(path)}: commit {made_from[:10]}, " + ", ".join(f"{n} from {x['fit_pages']} fit pages, version {x['version']['chosen']}" for n, x in plan["sets"].items())
            + ("" if which == "stock" else f"; {json.dumps(extra['go'])}") + "\nCommit this file before anything else is read.")


def check(path: Path, which: str) -> dict:
    """The part is there, committed and still true, code and rules included. What was amended after part 1 counts as amended, with its reason."""
    world.enter(which)
    plan = protocol.read(path)
    protocol.committed(path, "Commit the plan first.")
    protocol.check(plan, world.TIER)
    now, was = fixed(which), world.amended(plan)["version2"]
    if bad := [k for k in now if now[k] != was.get(k)]:
        raise IntegrityError(f"this is not what was frozen in {config.show(path)}. Different now: {', '.join(bad)}")
    return plan


def no_adapter(why: str) -> str:
    """The other end of the plan: version 2 goes on without the adapter, and says why."""
    if world.plan_path("adapted").exists() or world.NO_ADAPTER.exists():
        raise IntegrityError("it is already decided: part 2 or no_adapter.json exists")
    check(world.plan_path("stock"), "stock")
    body = {"why": why, "decided_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "part1": truth._file_hash(world.plan_path("stock")), "scoring": scoring(), "amendments": world.ledger()}
    world.NO_ADAPTER.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return f"{config.show(world.NO_ADAPTER)} written. Commit it."


def decided() -> list[str]:
    """Which worlds are scored. Stops as long as neither part 2 nor the decision against the adapter is committed, if both are there, and if an amendment came or
    changed after the decision."""
    part1 = check(world.plan_path("stock"), "stock")
    if world.NO_ADAPTER.exists():
        if world.plan_path("adapted").exists():
            raise IntegrityError(f"{config.show(world.plan_path('adapted'))} and {config.show(world.NO_ADAPTER)} are both there. Only one decision can hold")
        protocol.committed(world.NO_ADAPTER, "Commit the decision.")
        body = json.loads(world.NO_ADAPTER.read_text(encoding="utf-8"))
        if body["part1"] != part1["sha256"] or body["scoring"] != scoring() or body["amendments"] != world.ledger():
            raise IntegrityError("no_adapter.json belongs to another plan, or the scoring code or the amendments changed since then")
        return ["stock"]
    check(world.plan_path("adapted"), "adapted")
    return ["stock", "adapted"]


def amendments() -> list[dict]:
    """What changed between part 1 and the last decision. Allowed, because nothing was scored in between, and always reported."""
    world.enter("stock")
    return protocol.amendments(protocol.read(world.plan_path("stock"))["sha256"])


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
