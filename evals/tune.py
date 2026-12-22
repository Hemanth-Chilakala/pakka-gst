"""Everything that may be looked at before the plan is frozen, from the fit split alone.

    python -m evals.tune --tier M --cache ~/work/D/release --jobs ~/work/D/queue_crops
    python -m evals.tune ... --backend cuda --model WEIGHTS         # also answers what is missing here, until nothing is

It collects the signals of the fit pages. Answers that are missing, usually the crop re-reads, are queued: answer them (`python -m
pakka.reader.batch JOBS ...`) with the engine that gave the first reads, because engines are never mixed, and run the same command again. Then it chooses the version of every set by the rule in docs/DATA.md and
prints coverage and wrong accepts, by both definitions, by cross-validation over documents. It reads no other split and writes no plan;
`python evaluate.py --freeze-plan` does that, and repeats the same choice.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from pakka.trust import SYSTEMS, System
from pakka.trust.model import _folds

from . import collect, config, protocol, run, truth
from .frame import Frame
from .report import table
from .systems import LABELS, OURS, PRIMARY_BASELINE, TRUST, as_chosen, choose_version, cross_validated, gated, has_signals, loosest, versions

SETS = ("gst", "cord", "dude")


def held_out(rows: list, score: np.ndarray, free: np.ndarray, wrong: np.ndarray, strict: np.ndarray, target: float) -> tuple[int, int, int]:
    """Accepted, wrong and strictly unsafe when the threshold for each fifth of the documents comes from the other four."""
    fold, on = _folds(rows), np.zeros(len(rows), bool)
    for k in np.unique(fold):
        t = loosest(score[fold != k], free[fold != k], wrong[fold != k], target)
        if t is not None:
            on |= (fold == k) & free & (score >= t)
    return int(on.sum()), int(wrong[on].sum()), int(strict[on].sum())


def look(system: System, f: Frame, target: float = config.TARGET) -> dict | None:
    if not has_signals(system, f):
        return None
    rows, score, free, wrong, strict = cross_validated(system, f)
    t = loosest(score, free, wrong, target)
    on = free & (score >= t) if t is not None else np.zeros(len(rows), bool)
    return {"requested": len(f), "answered": len(rows), "wrong": int(wrong.sum()), "vetoed_right": int((~free & ~wrong).sum()), "vetoed_wrong": int((~free & wrong).sum()),
            "chosen": (int(on.sum()), int(wrong[on].sum()), int(strict[on].sum())), "held_out": held_out(rows, score, free, wrong, strict, target)}


def crops(f: Frame) -> str:
    """What the closer look did, before any decision."""
    asked = [i for i, r in enumerate(f.rows) if r.read_crop is not None or "crop_diff" in r.after.signals and r.after.signals["crop_diff"]]
    new = [i for i, r in enumerate(f.rows) if r.after.value != r.before.value]
    right = lambda key: int(sum(f.right[key][i] for i in new))
    return (f"{len(asked)} of {len(f)} values have a crop answer that says something. A crop replaced {len(new)} values: {right('before')} were right before, {right('after')} after.")


def dataset(pool, f: Frame) -> str:
    protocol.gate_active(f)
    pick = choose_version(f)
    of = lambda x, n: f"{x[0] / n:.1%} ({x[0]}/{n})"
    out = [f"## {config.TITLES[f.dataset]}: fit split, {len(f.pages)} pages, {len(f)} values", "",
           f"Read right the first time: {int(f.right['before'].sum())} of {int(f.present.sum())} printed values. {crops(f)}", ""]
    jobs = [(f"{LABELS[OURS]}, {name}" + (" (chosen)" if name == pick["chosen"] else ""), pool.submit(look, gated(SYSTEMS[OURS], gate), g))
            for name, (g, gate) in versions(f).items()]
    g = as_chosen(f, pick)
    jobs += [(LABELS[n] + (" (baseline)" if n == PRIMARY_BASELINE else ""), pool.submit(look, gated(SYSTEMS[n], run.gate_of(pick)), g)) for n in TRUST if n != OURS]
    rows = [[name, of(x["chosen"], x["requested"]), *x["chosen"][1:], of(x["held_out"], x["requested"]), *x["held_out"][1:], x["vetoed_right"], x["vetoed_wrong"]]
            for name, j in jobs if (x := j.result())]
    a, b = pick["versions"].values()
    out += [table(["System", "Accepted", "Wrong", "Strict", "Accepted, threshold from other documents", "Wrong", "Strict", "Correct values held by a veto", "Wrong values held by a veto"], rows), "",
            f"Version: **{pick['chosen']}**. {' against '.join(pick['versions'])}: {a['coverage']:.1%} against {b['coverage']:.1%}; the looser one needs {100 * config.VERSION_MARGIN:g} points more.", ""]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", choices=["S", "M", "L"], required=True, help="the tier the fit queue was built for")
    ap.add_argument("--only", nargs="+", choices=SETS, default=list(SETS))
    ap.add_argument("--cache", type=Path, default=config.CACHE)
    ap.add_argument("--jobs", type=Path, default=Path("jobs"))
    ap.add_argument("--backend", choices=["cpu", "cuda"], help="answer what is missing here, then go on")
    ap.add_argument("--model", type=Path)
    ap.add_argument("--kv-gb", type=float)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    if a.backend and not a.model:
        ap.error("--backend needs --model")
    sys.stdout.reconfigure(encoding="utf-8")
    cache = a.cache.expanduser()
    config.CACHE, config.EVIDENCE = cache, cache / "evidence"
    try:
        for turn in range(6):
            state = collect.collect(a.only, a.tier, ("fit",), cache, a.jobs, a.workers)
            print(f"pass {turn + 1}: " + ", ".join(f"{n} {d} pages done, {w} waiting" for n, (d, w) in state.items()), flush=True)
            waiting = any(w for _, w in state.values())
            if not waiting or not a.backend:
                break
            from pakka.reader import batch

            batch.main([str(a.jobs), "--backend", a.backend, "--model", str(a.model), "--cache", str(cache)] + (["--kv-gb", str(a.kv_gb)] if a.kv_gb else []))
        from pakka.reader.cache import Cache

        answers = Cache(cache)
        if waiting:
            from pakka.reader import JobQueue

            print(f"\n{len(JobQueue(a.jobs).pending())} requests wait in {a.jobs}. Answer them into {cache} with the same engine as the answers there "
                  f"({', '.join(answers.sources()) or 'none yet'}), then run this command again.")
        ready = [n for n in a.only if not state[n][1]]
        frames = {n: run.load_fit(n, a.tier, answers) for n in ready}
        if frames:
            engine, revision = protocol.one_engine({n: f.cost for n, f in frames.items()})
            print(f"\nTier {a.tier}, engine {engine}, model revision {revision[:10]}. Fit split only, {config.TARGET:.0%} target. These numbers guide the choice of a policy. They are "
                  "not a result: weights, threshold and version were chosen on the same pages.\n")
            with ProcessPoolExecutor(a.workers) as pool:
                for f in frames.values():
                    print(dataset(pool, f), flush=True)
    except truth.IntegrityError as e:
        print(f"\nSTOPPED\n{e}", file=sys.stderr)
        return 1
    return 3 if waiting else 0


if __name__ == "__main__":
    sys.exit(main())
