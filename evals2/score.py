"""The one scored run of version 2: bills and receipts together, then the phone photos in a run of their own.

Every world is loaded, checked, certified and applied by version 1's functions. New here is only the table that puts systems of both worlds side by side on
the same bills. All its differences are paired: both models read the same pages, and every system is resampled over the same draws of bills.

A run writes into a folder of its own and moves the files over when all of them are there. Stored results are replaced only by a run with the same inputs.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import evaluate
from evals import analysis, config, protocol, report, run, truth
from evals.frame import Frame, Output
from evals.report import ERR, errors, pct, pts, table
from evals.summary import Scorer, difference
from evals.systems import OTHER, OURS, PRIMARY_BASELINE, accept_everything, apply, learn, propose, strict_test, strict_verdict
from evals.truth import IntegrityError, load
from pakka.trust import Policy

from . import plan as P, world

NAMES = {"stock_accept_all": "Patram, accept everything", "stock_token_rules": "Patram, token probability + rules (primary baseline)", "v1": "Pakka version 1, as published",
         "stock_ours": "Pakka version 1, threshold tested again on the new pages", "adapted_accept_all": "Patram + adapter, accept everything",
         "adapted_token_rules": "Patram + adapter, token probability + rules", "adapted_ours": "**Pakka version 2**", "adapted_other": "Pakka version 2, the other gate"}
Side = dict[str, tuple[Frame, Output]]


def one_world(which: str, names: list[str], photos: bool, pool, folder: Path, samples: int, second: Side | None = None) -> tuple[Side, str, dict]:
    """`second`: gets the systems at the second target. (systems of this world on the test bills or photos, what was checked, hashes of the answers). Writes the full report of each set, in version 1's form."""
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
        for n in names:
            path = folder / which / f"{n}.md"
            path.write_text(relabelled(which, n, path.read_text(encoding="utf-8"), run.as_chosen(tests[n], ready[n]["version"])), encoding="utf-8", newline="\n")
    if second is not None:
        second |= second_side(which, loaded["gst"], ready["gst"]["version"], pool)
    f, got = run.as_chosen(tests["gst"], ready["gst"]["version"]), outs["gst"]
    side = {f"{which}_accept_all": accept_everything(f), f"{which}_token_rules": got[PRIMARY_BASELINE], f"{which}_ours": got[OURS]}
    if which == "adapted":
        side["adapted_other"] = next(got[k] for k in OTHER.values() if k in got)
    out = {k: (f, o) for k, o in side.items()}
    if which == "stock":                                 # with the rows it was made for: the crop rule of its own plan
        g = run.as_chosen(tests["gst"], {"config": frozen["version2"]["version1"]["config"]})
        out["v1"] = (g, apply(Policy.load(P.V1_POLICY, "gst"), g))
    return out, protocol.describe(frozen, config.PLAN, display) + "\n\n" + scored, hashes


def at_second_target(system, f_fit: Frame, f_cal: Frame, f_test: Frame, frozen: dict) -> Output:
    """The recipe of `run_one`, with the thresholds that part 2 fixed for the second target."""
    protocol.compare(f"{system.name} at the second target", frozen, propose(system, f_fit, target=frozen["target"]))
    return apply(learn(system, frozen, f_fit, f_cal), f_test, strict_test(system, frozen, f_fit, f_cal))


def second_side(which: str, loaded: dict[str, Frame], pick: dict, pool) -> Side:
    frozen = protocol.read(world.plan_path("adapted"))["version2"]["second_target"][which]
    fit, cal, test = (run.as_chosen(loaded[r], pick) for r in config.ROLES)
    jobs = {s.name: pool.submit(at_second_target, s, fit, cal, test, frozen[s.name]) for s in P.second_systems(pick)}
    key = lambda name: f"{which}_{name}" if name in (OURS, PRIMARY_BASELINE) else f"{which}_other"
    keep = P.rules()["bills"]["second_target"]["systems"]
    return {key(n): (test, j.result()) for n, j in jobs.items() if key(n) in keep}


def second_table(both: Side, samples: int) -> tuple[list[str], dict]:
    """Descriptive: the same systems when at most 1% of the accepted values may be wrong."""
    r = P.rules()["bills"]["second_target"]
    full = {k: Scorer(f, samples).score(o) for k, (f, o) in both.items()}
    plain = lambda k: NAMES[k].strip("*").replace(", threshold tested again on the new pages", ", original Patram").replace(" (primary baseline)", "")
    rows = [[plain(k), pct(s["coverage"]), pct(s["review_share"]), *errors(s), report.status(both[k][1]), strict_verdict(both[k][1])] for k in r["systems"] for s in [full[k][0]]]
    diffs = {f"{a} - {b}": {m: difference(full[a], full[b], m) for m in ("coverage", "wrong_rate", "strict_rate", "review_share")} for a, b in r["pairs"]}
    said_ = [f"{plain(a)} against {plain(b)}: {said(diffs[f'{a} - {b}'])}." for a, b in r["pairs"]]
    return ([f"### When only {r['target']:.0%} may be wrong (descriptive)", "", r["added"], "", r["how"], "",
             table(["System", "Accepted automatically", "Sent to a person", *ERR, "Threshold", "Strict test"], rows), "", *(x for s in said_ for x in (s, ""))],
            {"target": r["target"], "systems": {k: full[k][0] for k in r["systems"]}, "differences": diffs})


def same_policies(outs: dict[str, Output], folder: Path) -> None:
    """The photos are judged by the very policies of the main run."""
    with tempfile.TemporaryDirectory() as tmp:
        for s, o in outs.items():
            if o.policy:
                o.policy.save(Path(tmp) / "now.json")
                kept, now = (json.loads(p.read_text(encoding="utf-8")) for p in (folder / f"gst_{s}.json", Path(tmp) / "now.json"))
                if protocol.differs(kept, now):
                    raise IntegrityError(f"{s}: this is not the policy of the main run")


def reader_names(which: str) -> tuple[str, str]:
    """Who gives the first read and the closer looks, and who the second read."""
    stock = f"original Patram 1.5 ({world.MODEL_REVISION[:10]})"
    if which == "stock":
        return stock, stock
    a = world.adapter()
    return f"Patram 1.5 with our adapter {a['name']} (weights {a['sha256'][:12]}, configuration {a['config_sha256'][:12]})", stock


STAGES = {"page": "first read", "second": "second read (Read B)", "crop": "closer looks"}


def calls(f: Frame, stages=tuple(STAGES)) -> dict[str, float]:
    """Model calls per page by kind, of those that a decision uses."""
    return {s: sum(f.cost[p.doc_id].get(s, {}).get("calls", 0) for p in f.pages) / len(f.pages) if s in stages else 0.0 for s in STAGES}


def relabelled(which: str, name: str, text: str, f: Frame) -> str:
    """The report of one model, in version 1's words. The declared comparison of the bills is the one in results.md; here it is descriptive."""
    first, second = reader_names(which)
    n = calls(f)
    say = {"Headline, fixed in advance: coverage": "Descriptive, within one model: coverage", "**frozen before the test: the declared comparison**": "frozen before the test: descriptive here",
           "the comparison that was fixed in advance is coverage at the frozen threshold": "the comparisons fixed in advance are in `results.md`"}
    if name == "cord":
        say = {"The headline comparison on this benchmark": "The primary comparison of the receipts (`evals2/rules.json`)"}
    say |= {"| Patram, first read ": "| Patram + adapter, first read ", "| Patram, after crop re-read ": "| Patram + adapter, after crop re-read "} if which == "adapted" else {}
    for a, b in say.items():
        if a not in text:
            raise IntegrityError(f"{which}/{name}.md: the words {a!r} are not in the report, so its captions cannot be corrected")
        text = text.replace(a, b)
    if "headline" in text.lower():
        raise IntegrityError(f"{which}/{name}.md still calls something a headline")
    head, rest = text.split("\n", 1)
    role = "The declared comparison of version 2 is in `results.md`; this report is descriptive." if name == "gst" else "The declared comparison is repeated in `results.md`."
    return (f"{head}\n\n**Which model.** First read and closer looks: {first}. Second read (Read B): {second}. {role} Model calls per page of Pakka: "
            f"{n['page'] + n['second'] + n['crop']:.2f}, of these {n['page']:.2f} first read, {n['second']:.2f} Read B and {n['crop']:.2f} closer looks.\n{rest}")


def fact(d: Stat, what: str) -> str:
    """One difference in the words fixed in rules.json ("wording")."""
    if d.value is None or d.lo is None:
        return f"{what} cannot be compared"
    return f"{what} is {'clearly higher' if d.lo > 0 else 'clearly lower' if d.hi < 0 else 'not clearly different'}, {pts(d)}"


def said(d: dict) -> str:
    """Both facts, never one verdict. `d`: the differences in coverage and in wrong accepts."""
    return f"{fact(d['coverage'], 'coverage')}; {fact(d['wrong_rate'], 'the share of wrong values among the accepted')}"


def target(s) -> str:
    """Is the target met on the test pages? `s`: the share of wrong among accepted."""
    if not s.den:
        return "nothing was accepted"
    return f"{'met' if s.value <= config.TARGET else 'NOT met'}, {pct(s, counts=True)} wrong"


def headline(a: str, b: str, x: dict, y: dict, d: dict) -> str:
    """The one sentence of a primary comparison."""
    return (f"**{a} against {b}: {said(d)}.** Coverage {pct(x['coverage'])} against {pct(y['coverage'])}. "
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
    short = lambda d: fact(d, "").split(",")[0].strip().removeprefix("is ")
    lines = [[f"{plain(a)} minus {plain(b)}", kind, pts(d["coverage"]), short(d["coverage"]), pts(d["wrong_rate"]), short(d["wrong_rate"]), pts(d["strict_rate"])]
             for (a, b), kind in pairs if (d := diffs.get(f"{a} - {b}"))]
    f = frames[0]
    reads = []
    for k, who in (("stock_accept_all", "Patram"), ("adapted_accept_all", "Patram + adapter")):
        if k in both:
            g, s = both[k][0], scorers[id(both[k][0])]
            for how, label in (("before", "first read"), ("after", "after the closer look")):
                reads.append([f"{who}, {label}", pct(s.ratio(g.right[how], g.present)[0], counts=True), pct(s.ratio(g.has[how] & ~g.present, ~g.present)[0], counts=True)])
    asked_ = [[plain(k), *(f"{n[s]:.2f}" for s in STAGES), f"{sum(n.values()):.2f}"] for k in order for n in [calls(both[k][0], both[k][1].stages)]]
    shown = [k for k in ("stock_token_rules", "v1", "adapted_token_rules", "adapted_ours") if k in both]
    parts = {k: analysis.breakdown(g, o, g.condition, scorers[id(g)]) for k, (g, o) in both.items() if k in shown}
    conditions = [[c, plain(k), pct(parts[k][c]["read_right"]), pct(parts[k][c]["coverage"]), *errors(parts[k][c])] for c in sorted(set(f.condition.tolist())) for k in shown]
    n = len({p.group for p in f.pages})
    (a, b), say = rules["primary"], ""
    if a in full and b in full:
        say = ("Primary comparison. " if primary else "Descriptive, not the primary comparison. ") + headline(plain(a), plain(b), full[a][0], full[b][0], diffs[f"{a} - {b}"])
    (a, b), beside = rules["secondary"][0], ""                    # as large as the primary one, and directly below it
    if primary and a in full and b in full:
        beside = "Descriptive, on the same answers of the adapted model. " + headline(plain(a), plain(b), full[a][0], full[b][0], diffs[f"{a} - {b}"])
    text = "\n".join([
        f"## {title}", "", *(x for s in (say, beside) if s for x in (s, "")), f"{len(f.pages)} pages of {n} bills, {len(f)} requested values. Every system read the same pages. Intervals: 95%, {samples} bootstrap samples over bills.", "",
        table(["System", "Accepted automatically", "Sent to a person", *ERR, "Threshold", "Strict test"], rows), "",
        "### Comparisons, fixed in part 1 of the plan", "",
        table(["Comparison", "Kind", "Coverage", "In words", "Wrong among accepted", "In words", "Strict count"], lines), "",
        "### Reading alone", "", table(["Reader", "Printed values read right", "Values given for fields that are not there"], reads), "",
        "### Model calls per page", "", table(["System", *(x[0].upper() + x[1:] for x in STAGES.values()), "Together"], asked_), "",
        "Read B always comes from original Patram. Both versions of Pakka and both baselines with rules use the same stored answers; they are counted for each, because each needs them.", "",
        "### By condition", "", table(["Condition", "System", "Read right", "Accepted", *ERR], conditions), ""])
    return text, {"systems": {k: full[k][0] for k in order}, "differences": diffs, "conditions": parts}


def inputs(worlds: list[str], hashes: dict, samples: int) -> dict:
    """Everything a result depends on. Two runs with the same inputs are the same run."""
    amended = world.amendments_path("stock")
    return {"plans": {w: protocol.read(world.plan_path(w))["sha256"] for w in worlds}, "decision": None if "adapted" in worlds else truth._file_hash(world.NO_ADAPTER),
            "amendments": truth._file_hash(amended) if amended.exists() else None, "scoring": P.scoring(), "samples": samples, "contents": json.loads(json.dumps(hashes)),
            "display": {n: truth._file_hash(config.ROOT / n) for n in sorted(protocol.DISPLAY)}}


def fresh(folder: Path) -> Path:
    """Where an unfinished run writes. What an interrupted one left there is thrown away."""
    tmp = folder.with_name(folder.name + ".unfinished")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    return tmp


def publish(tmp: Path, folder: Path, record: str, now: dict) -> str:
    """Move a complete run to its place, the record last. Over stored results only if they come from the same inputs."""
    here = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and not (record == "main_run.json" and p.relative_to(folder).parts[0] == "photos")} if folder.exists() else set()
    note = "stored for the first time"
    if here:
        if record not in here:
            raise IntegrityError(f"{config.show(folder)} holds files but no {record}, so they are not from a finished run. Look at them first; nothing was changed")
        was = json.loads((folder / record).read_text(encoding="utf-8"))["inputs"]
        if other := sorted(k for k in {*was, *now} if was.get(k) != now.get(k)):
            raise IntegrityError(f"{config.show(folder)} holds results from other inputs ({', '.join(other)}). They are not replaced. For a look at the new ones use another --out")
        differ = sorted(p.relative_to(tmp).as_posix() for p in tmp.rglob("*") if p.is_file() and (not (q := folder / p.relative_to(tmp)).exists() or q.read_bytes() != p.read_bytes()))
        note = f"the same inputs as the stored results, and {'every file came out the same' if not differ else 'these files differ in their bytes: ' + ', '.join(differ)}"
    for p in sorted((p for p in tmp.rglob("*") if p.is_file()), key=lambda p: p.name == record):
        (folder / p.relative_to(tmp)).parent.mkdir(parents=True, exist_ok=True)
        os.replace(p, folder / p.relative_to(tmp))
    return note


def changes() -> list[str]:
    """What was amended after part 1, with the reasons, for the report."""
    out = []
    for a in P.amendments():
        out += [f"**Changed after part 1 and before the last decision, {a['at']}, with nothing scored in between.** {a['why']}", "", *(f"- `{k}`: {v}" for k, v in a.get("reasons", {}).items()), ""]
    return ["## Changes to the plan", "", *out] if out else []


def main_run(folder: Path, samples: int, workers: int) -> str:
    tmp = fresh(folder)
    try:
        text, now = everything(tmp, samples, workers)
        return text + "\n" + publish(tmp, folder, "main_run.json", now)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def everything(folder: Path, samples: int, workers: int) -> tuple[str, dict]:
    """All reports of the main run, in an empty folder."""
    worlds, both, notes, hashes = P.decided(), {}, [], {}
    second = {} if "adapted" in worlds else None
    for which in worlds:
        world.enter(which)
        with ProcessPoolExecutor(workers) as pool:           # made after the switch, so that its processes are in this world too
            side, note, hashes[which] = one_world(which, P.SETS[which], False, pool, folder, samples, second)
        both |= side
        notes.append(f"**{which}.** {note}")
    text, data = side_by_side(both, samples, "Bills with eight layouts that nothing was built on")
    if second:
        lines, data["second_target"] = second_table(second, samples)
        text += "\n" + "\n".join(lines)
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
    head = ["# Version 2: results", "", "The results of version 1 are in `results/` and are not changed by this run. Rules and comparisons: `evals2/rules.json`, fixed in part 1 of the plan, before the adapter existed"
            + ("; what was changed after that, and why, stands under \"Changes to the plan\"." if P.amendments() else "."), ""]
    if "adapted" not in worlds:
        head += ["**Version 2 did not get an adapter.** " + json.loads(world.NO_ADAPTER.read_text(encoding="utf-8"))["why"], ""]
    else:
        head += [run_choice(), ""]
    text = "\n".join([*head, text, cord, *changes(), "## What was checked", "", "\n\n".join(notes), ""])
    save(folder / "comparison.json", data)
    (folder / "results.md").write_text(text, encoding="utf-8", newline="\n")
    now = inputs(worlds, hashes, samples)
    save(folder / "main_run.json", {"plan": last_plan(worlds)["sha256"], "inputs": now, "files": evaluate.main_files(folder)})
    return text, now


def run_choice() -> str:
    """Which training run the adapter comes from, as part 2 fixed it."""
    c = protocol.read(world.plan_path("adapted"))["version2"]["choice"]
    one = lambda x: f"{x['name']} ({x['fit']['right'][0]} of {x['fit']['right'][1]} printed values read right on the fit pages, {x['fit']['invented'][0]} of {x['fit']['invented'][1]} invented)"
    return (f"Adapter: {c['chosen']}, chosen on the fit pages by the rule for the second training run. Runs: {'; '.join(map(one, c['runs']))}."
            + (f" There was one run: {c['only_run']}" if c.get("only_run") else ""))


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
    now, home = inputs(worlds, hashes, samples), folder / "photos"
    text = "# Version 2: phone photos\n\nSecondary and descriptive. Declared before the plan of version 1, frozen before Patram read one, and far too few for a certificate.\n\n" + text \
        + "\n## What was checked\n\n" + "\n\n".join(notes) + "\n"
    tmp = fresh(folder.with_name(folder.name + ".photos"))
    try:
        save(tmp / "comparison.json", data)
        (tmp / "results.md").write_text(text, encoding="utf-8", newline="\n")
        save(tmp / "photos_run.json", {"plan": last_plan(worlds)["sha256"], "inputs": now})
        note = publish(tmp, home, "photos_run.json", now)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if evaluate.main_files(folder) != before:
        raise IntegrityError("the photo run changed a file of the main results")
    return text + "\n" + note
