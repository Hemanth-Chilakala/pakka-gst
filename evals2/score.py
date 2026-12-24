"""The one scored run of version 2: bills and receipts together, then the phone photos in a run of their own.

Every world is loaded, checked, certified and applied by version 1's functions. New here is only the table that puts systems of both worlds side by side on
the same bills. All its differences are paired: both models read the same pages, and every system is resampled over the same draws of bills.
"""
from __future__ import annotations

import json
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import evaluate
from evals import analysis, config, protocol, report, run
from evals.frame import Frame, Output
from evals.report import ERR, errors, pct, pts, table
from evals.summary import Scorer, difference
from evals.systems import OTHER, OURS, PRIMARY_BASELINE, accept_everything, apply, strict_verdict
from evals.truth import IntegrityError, load
from pakka.trust import Policy

from . import plan as P, world

NAMES = {"stock_accept_all": "Patram, accept everything", "stock_token_rules": "Patram, token probability + rules (primary baseline)", "v1": "Pakka version 1, as published",
         "stock_ours": "Pakka version 1, threshold tested again on the new pages", "adapted_accept_all": "Patram + adapter, accept everything",
         "adapted_token_rules": "Patram + adapter, token probability + rules", "adapted_ours": "**Pakka version 2**", "adapted_other": "Pakka version 2, the other gate"}
Side = dict[str, tuple[Frame, Output]]


def one_world(which: str, names: list[str], photos: bool, pool, folder: Path, samples: int) -> tuple[Side, str, dict]:
    """(systems of this world on the test bills or photos, what was checked, hashes of the answers). Writes the full report of each set, in version 1's form."""
    frozen = protocol.read(config.PLAN)
    display, cache = protocol.check(frozen, world.TIER), world.cache()
    loaded = {n: run.load(n, world.TIER, cache, ("fit", "calibrate") if photos else config.ROLES) for n in names}
    tests = {n: run.load("photo", world.TIER, cache)["test"] if photos else f["test"] for n, f in loaded.items()}
    costs = {n: f["fit"].cost for n, f in loaded.items()} | ({"photo": tests["gst"].cost} if photos else {})
    protocol.check_engine(frozen, costs)
    ready = {n: protocol.check_fit(frozen, n, f["fit"]) for n, f in loaded.items()}
    scored, hashes = protocol.released({"photo": costs["photo"]} if photos else costs)
    jobs = {n: run.submit(pool, f, [tests[n]], ready[n]) for n, f in loaded.items()}
    outs = {n: {s: o[0] for s, j in js.items() if (o := j.result())} for n, js in jobs.items()}
    if photos:
        same_policies(outs["gst"], folder / which / "policies")
    else:
        record = {k: frozen[k] for k in ("sha256", "commit", "frozen_at", "tier", "engine", "model_revision")}
        for j in [pool.submit(evaluate.finish, run.as_chosen(tests[n], ready[n]["version"]), outs[n], evaluate.sizes(f), folder / which, world.TIER, samples, record, ready[n]["version"])
                  for n, f in loaded.items()]:
            j.result()
    f, got = run.as_chosen(tests["gst"], ready["gst"]["version"]), outs["gst"]
    side = {f"{which}_accept_all": accept_everything(f), f"{which}_token_rules": got[PRIMARY_BASELINE], f"{which}_ours": got[OURS]}
    if which == "adapted":
        side["adapted_other"] = next(got[k] for k in OTHER.values() if k in got)
    out = {k: (f, o) for k, o in side.items()}
    if which == "stock":                                 # with the rows it was made for: the crop rule of its own plan
        g = run.as_chosen(tests["gst"], {"config": frozen["version2"]["version1"]["config"]})
        out["v1"] = (g, apply(Policy.load(P.V1_POLICY, "gst"), g))
    return out, protocol.describe(frozen, config.PLAN, display) + "\n\n" + scored, hashes


def same_policies(outs: dict[str, Output], folder: Path) -> None:
    """The photos are judged by the very policies of the main run."""
    with tempfile.TemporaryDirectory() as tmp:
        for s, o in outs.items():
            if o.policy:
                o.policy.save(Path(tmp) / "now.json")
                kept, now = (json.loads(p.read_text(encoding="utf-8")) for p in (folder / f"gst_{s}.json", Path(tmp) / "now.json"))
                if protocol.differs(kept, now):
                    raise IntegrityError(f"{s}: this is not the policy of the main run")


def said(d: dict) -> str:
    """The words for a comparison, by the rule in rules.json ("wording"). `d`: the differences in coverage and in wrong accepts."""
    cover, wrong = d["coverage"], d["wrong_rate"]
    if cover.lo is None or cover.lo <= 0 <= cover.hi:
        return "not clearly different"
    if cover.hi < 0:
        return "accepts less"
    if wrong.lo is None:
        return "accepts more; wrong accepts cannot be compared"
    return "accepts more, and lets more wrong values through" if wrong.lo > 0 else "better"


def target(s) -> str:
    """Is the target met on the test pages? `s`: the share of wrong among accepted."""
    if not s.den:
        return "nothing was accepted"
    return f"{'met' if s.value <= config.TARGET else 'NOT met'}, {pct(s, counts=True)} wrong"


def headline(a: str, b: str, x: dict, y: dict, d: dict) -> str:
    """The one sentence of a primary comparison."""
    words = said(d)
    first = f"{a} and {b}: {words}" if words == "not clearly different" else f"{a} is better than {b}" if words == "better" else f"{a}, against {b}: {words}"
    return (f"**{first}.** Coverage {pct(x['coverage'])} against {pct(y['coverage'])}, difference {pts(d['coverage'])}; wrong among accepted {pts(d['wrong_rate'])}. "
            f"The {config.TARGET:.0%} target on these pages: {a} {target(x['wrong_rate'])}; {b} {target(y['wrong_rate'])}.")


def side_by_side(both: Side, samples: int, title: str, primary: bool = True) -> tuple[str, dict]:
    rules, frames = P.rules()["bills"], [f for f, _ in both.values()]
    asked = [[(p.doc_id, p.group) for p in f.pages] for f in frames]
    if any(a != asked[0] or f.names != frames[0].names or (f.present != frames[0].present).any() for a, f in zip(asked, frames)):
        raise IntegrityError("the systems were not asked for the same values of the same pages")
    scorers = {id(f): Scorer(f, samples) for f in frames}         # one seed and one list of bills: the same draws for all
    full = {k: scorers[id(f)].score(o) for k, (f, o) in both.items()}
    order = [k for k in NAMES if k in full]
    plain = lambda k: NAMES[k].strip("*")
    rows = [[NAMES[k], pct(full[k][0]["coverage"]), pct(full[k][0]["review_share"]), *errors(full[k][0]), "certified on the pages of version 1" if k == "v1" and both[k][1].certified else report.status(both[k][1]), strict_verdict(both[k][1])]
            for k in order]
    pairs = [(tuple(rules["primary"]), "**primary**" if primary else "descriptive"), *((tuple(x), "descriptive") for x in rules["secondary"])]
    diffs = {f"{a} - {b}": {m: difference(full[a], full[b], m) for m in ("coverage", "wrong_rate", "strict_rate", "review_share")} for (a, b), _ in pairs if a in full and b in full}
    lines = [[f"{plain(a)} minus {plain(b)}", kind, pts(d["coverage"]), said(d), pts(d["wrong_rate"]), pts(d["strict_rate"])]
             for (a, b), kind in pairs if (d := diffs.get(f"{a} - {b}"))]
    f = frames[0]
    reads = []
    for k, who in (("stock_accept_all", "Patram"), ("adapted_accept_all", "Patram + adapter")):
        if k in both:
            g, s = both[k][0], scorers[id(both[k][0])]
            for how, label in (("before", "first read"), ("after", "after the closer look")):
                reads.append([f"{who}, {label}", pct(s.ratio(g.right[how], g.present)[0], counts=True), pct(s.ratio(g.has[how] & ~g.present, ~g.present)[0], counts=True)])
    shown = [k for k in ("stock_token_rules", "v1", "adapted_token_rules", "adapted_ours") if k in both]
    parts = {k: analysis.breakdown(g, o, g.condition, scorers[id(g)]) for k, (g, o) in both.items() if k in shown}
    conditions = [[c, plain(k), pct(parts[k][c]["read_right"]), pct(parts[k][c]["coverage"]), *errors(parts[k][c])] for c in sorted(set(f.condition.tolist())) for k in shown]
    n = len({p.group for p in f.pages})
    (a, b), say = rules["primary"], ""
    if a in full and b in full:
        say = ("Primary comparison. " if primary else "Descriptive, not the primary comparison. ") + headline(plain(a), plain(b), full[a][0], full[b][0], diffs[f"{a} - {b}"])
    text = "\n".join([
        f"## {title}", "", *([say, ""] if say else []), f"{len(f.pages)} pages of {n} bills, {len(f)} requested values. Every system read the same pages. Intervals: 95%, {samples} bootstrap samples over bills.", "",
        table(["System", "Accepted automatically", "Sent to a person", *ERR, "Threshold", "Strict test"], rows), "",
        "### Comparisons, fixed in part 1 of the plan", "",
        table(["Comparison", "Kind", "Coverage", "The first one, in words", "Wrong among accepted", "Strict count"], lines), "",
        "### Reading alone", "", table(["Reader", "Printed values read right", "Values given for fields that are not there"], reads), "",
        "### By condition", "", table(["Condition", "System", "Read right", "Accepted", *ERR], conditions), ""])
    return text, {"systems": {k: full[k][0] for k in order}, "differences": diffs, "conditions": parts}


def main_run(folder: Path, samples: int, workers: int) -> str:
    worlds, both, notes, hashes = P.decided(), {}, [], {}
    changed = P.repaired()
    for which in worlds:
        world.enter(which)
        with ProcessPoolExecutor(workers) as pool:           # made after the switch, so that its processes are in this world too
            side, note, hashes[which] = one_world(which, P.SETS[which], False, pool, folder, samples)
        both |= side
        notes.append(f"**{which}.** {note}")
    text, data = side_by_side(both, samples, "Bills with eight layouts that nothing was built on")
    receipts = json.loads((folder / "stock" / "cord.json").read_text(encoding="utf-8"))
    stat = lambda x: report.Stat(**x)
    d = {k: stat(v) for k, v in receipts["primary"].items()}
    r = P.rules()["receipts"]
    s = {k: {m: stat(v) for m, v in receipts["stats"][k].items()} for k in (OURS, PRIMARY_BASELINE)}
    cord = "\n".join([f"## Receipts: {receipts['sizes']['test_pages']} pages of CORD that no version had read", "", r["caveat"], "",
                      table(["System", "Accepted automatically", "Sent to a person", *ERR, "Threshold"],
                            [[report.LABELS[k], pct(s[k]["coverage"]), pct(s[k]["review_share"]), *errors(s[k]), receipts["policies"][k]["note"]] for k in s]), "",
                      "Primary comparison. " + headline("Pakka", "Token probability + rules", s[OURS], s[PRIMARY_BASELINE], d) + f" Strict count {pts(d['strict_rate'])}. Both read the "
                      "answers of original Patram. The full report is in `stock/cord.md`.", ""])
    head = ["# Version 2: results", "", "The results of version 1 are in `results/` and are not changed by this run. Rules and comparisons: `evals2/rules.json`, fixed before the adapter existed.", ""]
    if "adapted" not in worlds:
        head += ["**Version 2 did not get an adapter.** " + json.loads(world.NO_ADAPTER.read_text(encoding="utf-8"))["why"], ""]
    if changed:
        head += [f"Scoring code repaired between the two parts of the plan, before anything was scored: {', '.join(changed)}.", ""]
    text = "\n".join([*head, text, cord, "## What was checked", "", "\n\n".join(notes), ""])
    save(folder / "comparison.json", data)
    (folder / "results.md").write_text(text, encoding="utf-8", newline="\n")
    save(folder / "main_run.json", {"plan": last_plan(worlds)["sha256"], "contents": hashes, "files": evaluate.main_files(folder)})
    return text


def last_plan(worlds: list[str]) -> dict:
    return protocol.read(world.plan_path(worlds[-1]))


def save(path: Path, data) -> None:
    path.write_text(json.dumps(run._json(data), indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def photo_run(folder: Path, samples: int, workers: int) -> str:
    """The frozen policies on the 32 phone photos. Totals only: no value, no picture, no list of errors."""
    worlds, both, notes, hashes = P.decided(), {}, [], {}
    before = evaluate.after_main(folder, last_plan(worlds))
    for which in worlds:
        world.enter(which)
        with ProcessPoolExecutor(workers) as pool:
            side, note, hashes[which] = one_world(which, ["gst"], True, pool, folder, samples)
        both |= side
        notes.append(f"**{which}.** {note}")
    text, data = side_by_side(both, samples, "Phone photos of 16 printed bills", primary=False)
    text = "# Version 2: phone photos\n\nSecondary and descriptive. Declared before the plan of version 1, frozen before Patram read one, and far too few for a certificate.\n\n" + text \
        + "\n## What was checked\n\n" + "\n\n".join(notes) + "\n"
    (folder / "photos").mkdir(exist_ok=True)
    save(folder / "photos" / "comparison.json", data | {"contents": hashes})
    (folder / "photos" / "results.md").write_text(text, encoding="utf-8", newline="\n")
    if evaluate.main_files(folder) != before:
        raise IntegrityError("the photo run changed a file of the main results")
    return text
