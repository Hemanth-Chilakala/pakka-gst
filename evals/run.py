"""Score one benchmark: frames in, every table out."""
from __future__ import annotations

import json
from concurrent.futures import Executor
from dataclasses import asdict
from pathlib import Path

import numpy as np

from . import analysis, config, evidence, figures, judge, metrics as M, protocol, report, truth
from .frame import Frame, Output, build, split
from .summary import Scorer, difference, plain
from .systems import (END_TO_END, LABELS, OTHER, OURS, PRIMARY_BASELINE, SHOWN, TRUST, accept_everything, as_chosen, choose_version, propose, run_one, setup, strict_verdict, wanted)


def load(dataset: str, tier: str, cache, roles=config.ROLES) -> dict[str, Frame]:
    """Truth plus verified evidence, by role. Stops on anything missing, changed or shared between splits."""
    truth.check_frozen(dataset)
    pages = truth.load(dataset, tier, roles)
    docs = evidence.read(config.EVIDENCE / f"{dataset}.jsonl.gz")
    cost = evidence.verify(dataset, pages, docs, cache)
    evidence.check_replayed(dataset, pages, docs, config.EVIDENCE)
    f = build(dataset, config.k_of(dataset, tier), pages, docs, cost)
    return {r: split(f, r) for r in config.ROLES if any(p.role == r for p in pages)}


def load_fit(dataset: str, tier: str, cache, replayed: bool = False) -> Frame:
    """Step 1 of the protocol sees this and nothing else. `replayed`: also ask for the note that the rows were made again and came out the same."""
    pages = truth.load(dataset, tier, ("fit",))
    docs = evidence.read(config.EVIDENCE / f"{dataset}.jsonl.gz")
    protocol.only_fit(dataset, docs, pages)
    cost = evidence.verify(dataset, pages, docs, cache)
    if replayed:
        evidence.check_replayed(dataset, pages, docs, config.EVIDENCE)
    return build(dataset, config.k_of(dataset, tier), pages, docs, cost)


def plan(pool: Executor, fits: dict[str, Frame], ablations: bool = True) -> dict[str, dict]:
    """Everything the fit split decides, per set: first the version (docs/DATA.md), then weights and thresholds under it."""
    for f in fits.values():
        protocol.gate_active(f)
    picks = {n: j.result() for n, j in {n: pool.submit(choose_version, f) for n, f in fits.items()}.items()}
    jobs = {n: {s.name: pool.submit(propose, s, as_chosen(f, picks[n])) for s in wanted(TRUST, ablations, gate_of(picks[n]), other_gate(picks[n]))} for n, f in fits.items()}
    return {n: {"version": picks[n], "systems": {k: j.result() for k, j in js.items()}} for n, js in jobs.items()}


def gate_of(pick: dict | None) -> str:
    return pick["gate"] if pick else "proof"


def other_gate(pick: dict | None) -> str | None:
    return pick.get("other") if pick else None


def submit(pool: Executor, frames: dict[str, Frame], tests: list[Frame], frozen: dict, ablations: bool = True) -> dict:
    """`frozen`: this set's part of the plan. The choice of the version is recomputed too, and must be the same."""
    for f in (frames["fit"], frames["calibrate"], *tests):
        protocol.gate_active(f)
    pick = frozen["version"]
    protocol.compare(f"{frames['fit'].dataset}, the version", pick, choose_version(frames["fit"]))
    f_fit, f_cal, *tests = (as_chosen(f, pick) for f in (frames["fit"], frames["calibrate"], *tests))
    return {s.name: pool.submit(run_one, s, f_fit, f_cal, tests, frozen["systems"], setup(f_fit.dataset, pick)) for s in wanted(TRUST, ablations, gate_of(pick), other_gate(pick))}


def reading_quality(f: Frame, scorer: Scorer) -> dict:
    out = {"Patram, first read": ("before", None), "Patram, after crop re-read": ("after", None)}
    other = config.EVIDENCE / f"{f.dataset}_tesseract.json"
    if other.exists():
        out[LABELS["tesseract"]] = (None, json.loads(other.read_text(encoding="utf-8")))
    res = {}
    for label, (key, answers) in out.items():
        if key:
            right, has = f.right[key], f.has[key]
        else:
            got = [answers.get(f.pages[i].doc_id, {}).get(n) for i, n in zip(f.page_of, f.names)]
            right = np.array([truth.right(f.dataset, n, f.pages[i].fields[n], v) for i, n, v in zip(f.page_of, f.names, got)], bool)
            has = np.array([v is not None for v in got], bool)
        res[label] = {"right": scorer.ratio(right, f.present)[0], "invented": scorer.ratio(has & ~f.present, ~f.present)[0]}
    return res


def dude_official(f: Frame, outs: dict[str, Output]) -> dict:
    out = {}
    for name in ("accept_all", "token", OURS):
        if o := outs.get(name):
            vals = [(r.after if "crop" in o.stages else r.before).value for r in f.rows]
            s = np.array([judge.anls(f.pages[i].fields[n]["gold"], v) for i, n, v in zip(f.page_of, f.names, vals)])
            has = np.isfinite(o.p)
            out[name] = {"anls": float(s.mean()), "ece": M.ece_dude(o.p[has], s[has] >= .5) if has.sum() > 1 else float("nan")}
    return out


def score(f: Frame, outs: dict[str, Output], sizes: dict, samples: int = config.SAMPLES, version: dict | None = None) -> dict:
    """Everything reported about one test set."""
    protocol.gate_active(f)
    outs = {"accept_all": accept_everything(f)} | outs
    if f.native_ran:
        outs["native"] = accept_everything(f, "native", "native")
    scorer = Scorer(f, samples)
    full = {k: scorer.score(o) for k, o in outs.items()}
    stats = {k: v[0] for k, v in full.items()}
    minus = lambda a, b: {m: difference(full[a], full[b], m) for m in ("coverage", "wrong_rate", "strict_rate", "review_share", "aurc")}
    main = [n for n in SHOWN if n in outs]
    pages = np.array([p.condition for p in f.pages])[f.page_of]
    ours, base = outs[OURS], outs.get(PRIMARY_BASELINE)
    names = np.array(f.names)
    kinds = np.array([f.pages[i].fields[n].get("type", n) for i, n in zip(f.page_of, f.names)])
    return {
        "dataset": f.dataset, "engine": ", ".join(f.cost.get("_engines", {})), "version": version, "outputs": outs, "stats": stats, "trust": main,
        "end_to_end": [n for n in END_TO_END if n in outs],
        "sizes": sizes | {"test_pages": len(f.pages), "test_groups": scorer.n, "test_fields": len(f), "exportable": int(f.exportable.sum())},
        "primary": minus(OURS, PRIMARY_BASELINE) if base else None,
        "at_shares": {t: difference(full[OURS], full[PRIMARY_BASELINE], f"oracle_coverage_at_{100 * t:g}%") for t in config.SHARES} if base else None,
        "primary_other": {k: minus(k, PRIMARY_BASELINE) for k in OTHER.values() if base and k in outs},
        "same_answers": minus("ours_no_crop", PRIMARY_BASELINE) if base and "ours_no_crop" in outs else None,
        "ablations": {k: minus(k, OURS) for k in outs if k.startswith("ours_without_")},
        "crop": analysis.crop_changes(f, ours), "injection": analysis.injection(f, outs, scorer),
        "conditions": analysis.breakdown(f, ours, pages, scorer),
        "conditions_baseline": analysis.breakdown(f, base, pages, scorer) if base else None,
        "fields": analysis.breakdown(f, ours, kinds if f.dataset == "dude" else names, scorer),
        "reading": reading_quality(f, scorer), "official": dude_official(f, outs) if f.dataset == "dude" else None,
        "failures": analysis.failures(f, ours), "vetoes": analysis.vetoes(f, ours, kinds if f.dataset == "dude" else names)}


def _json(x):
    from .summary import Stat

    if isinstance(x, Stat):
        return {k: v for k, v in vars(x).items() if v is not None or k == "value"}
    if isinstance(x, dict):
        return {str(k): _json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_json(v) for v in x]
    return x.item() if isinstance(x, np.generic) else x


def certificate(cert) -> dict:
    d = asdict(cert)
    for t in d["trials"]:
        if not np.isfinite(t["log_evidence"]):       # not valid JSON; null means that one document ruled it out for good
            t["log_evidence"] = None
    return d


def save(r: dict, f: Frame, folder: Path, tier: str, plan: dict | None = None) -> str:
    """Writes the JSON, the Markdown and the figures. Returns the Markdown."""
    name = f.dataset
    folder.mkdir(parents=True, exist_ok=True)
    body = {k: v for k, v in r.items() if k != "outputs"} | {"tier": tier, "plan": plan, "errors": config.ERRORS, "policies": {
        k: {"threshold": o.threshold, "certified": o.certified, "note": o.note,
            **({"strict": {"verdict": strict_verdict(o), "certificate": certificate(o.strict_certificate)}} if o.strict_certificate else {})} for k, o in r["outputs"].items()}}
    (folder / f"{name}.json").write_text(json.dumps(_json(body), indent=1, ensure_ascii=False, allow_nan=False, default=str) + "\n",
                                         encoding="utf-8", newline="\n")
    if name not in config.BORROWED:                          # its policies are the ones of the GST set
        for k, o in r["outputs"].items():
            if o.policy:
                (folder / "policies").mkdir(exist_ok=True)
                o.policy.save(folder / "policies" / f"{name}_{k}.json")
    text = report.dataset_report(config.TITLES[name], r)
    (folder / f"{name}.md").write_text(text + "\n", encoding="utf-8", newline="\n")
    figures.risk_coverage(f, r["outputs"], r["trust"], folder / f"{name}_risk_coverage.png")
    figures.reliability(f, r["outputs"][OURS], folder / f"{name}_reliability.png")
    if len(r["conditions"]) > 1:
        figures.conditions(f, r["conditions"], r["conditions_baseline"], folder / f"{name}_conditions.png")
    return text
