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
from pakka.trust.model import _folds, answered, fit, out_of_fold, vetoes

from . import collect, config, metrics as M, protocol, run, truth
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


def by_template(system: System, f: Frame, target: float = config.TARGET) -> dict[str, tuple[int, int, int, int]] | None:
    """Template -> requested, accepted, wrong, strictly unsafe, when weights, penalty and threshold all come from the other templates.

    Documents of one template look alike, so folds over documents flatter a policy. The test split has templates of its own."""
    template = np.array([f.pages[i].template for i in f.page_of])
    if len(set(template)) < 3 or not has_signals(system, f):
        return None
    safe = "safe" if system.stage == "after" else "safe_before"
    use, out = np.array([answered(r, system) for r in f.rows], bool), {}
    of = lambda at: ([f.rows[i] for i in at], np.array([not vetoes(f.rows[i], system) for i in at], bool), np.array([not getattr(f.rows[i], safe) for i in at], bool))
    for t in sorted(set(template)):
        (rest, free, wrong), here = of(np.flatnonzero(use & (template != t))), np.flatnonzero(use & (template == t))
        model = fit(rest, system)
        limit = loosest(np.round(out_of_fold(system, rest, model.ridge), 6), free, wrong, target)
        rows, free, wrong = of(here)
        on = free & (model.score(rows) >= limit) if limit is not None else np.zeros(len(rows), bool)
        out[t] = (int((template == t).sum()), int(on.sum()), int(wrong[on].sum()), int((wrong | ~f.legible[here])[on].sum()))
    return out


def template_table(got: dict[str, dict | None]) -> str:
    got = {k: v for k, v in got.items() if v}
    names = sorted({t for v in got.values() for t in v})
    cell = lambda x: f"{x[1] / x[0]:.1%} ({x[2]} / {x[3]})"
    return table(["System", "All templates", *names], [[k, cell([sum(c) for c in zip(*v.values())]), *(cell(v[t]) for t in names)] for k, v in got.items()])


def look(system: System, f: Frame, target: float = config.TARGET) -> dict | None:
    if not has_signals(system, f):
        return None
    rows, score, free, wrong, strict = cross_validated(system, f)
    t = loosest(score, free, wrong, target)
    on = free & (score >= t) if t is not None else np.zeros(len(rows), bool)
    return {"requested": len(f), "answered": len(rows), "wrong": int(wrong.sum()), "vetoed_right": int((~free & ~wrong).sum()), "vetoed_wrong": int((~free & wrong).sum()),
            "chosen": (int(on.sum()), int(wrong[on].sum()), int(strict[on].sum())), "held_out": held_out(rows, score, free, wrong, strict, target)}


def against_baseline(system: System, f: Frame, samples: int = config.SAMPLES) -> str:
    """Pakka minus the baseline on fit, paired and resampled over documents. Scores are cross-validated; the weights are not fitted again per resample."""
    n, (doc, docs) = len(f), M.groups(f.group)
    w, one, got = M.doc_weights(docs, samples)[:, doc], np.ones((1, n)), []
    for s in (system, SYSTEMS[PRIMARY_BASELINE]):
        at = np.array([i for i, r in enumerate(f.rows) if answered(r, s)])
        _, score, free, wrong, _ = cross_validated(s, f)
        rank, bad, use, t = np.zeros(n), np.ones(n, bool), np.zeros(n, bool), loosest(score, free, wrong, config.TARGET)
        rank[at], bad[at], use[at] = score, wrong, free
        got.append((lambda w, on=use & (rank >= t) if t is not None else use & False: w @ on.astype(float) / w.sum(1),
                    *(lambda w, share=share, rank=rank, bad=bad, use=use: M.coverage_at_risk(rank, bad, use, share, w) for share in config.SHARES)))
    out = []
    for how, ours, base in zip([f"at most {config.TARGET:.0%}, threshold kept in every resample", *(f"at most {100 * t:g}%, threshold picked again in every resample" for t in config.SHARES)], *got):
        lo, hi = M.interval(ours(w) - base(w))
        a, b = ours(one)[0], base(one)[0]
        out.append([how, f"{a:.1%}", f"{b:.1%}", f"{100 * (a - b):+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}] points"])
    return table(["Wrong among accepted", LABELS[OURS], LABELS[PRIMARY_BASELINE], "Difference, 95% interval over documents"], out)


def crops(f: Frame) -> str:
    """What the closer look did, before any decision."""
    asked = [i for i, r in enumerate(f.rows) if r.read_crop is not None or "crop_diff" in r.after.signals and r.after.signals["crop_diff"]]
    new = [i for i, r in enumerate(f.rows) if r.after.value != r.before.value]
    right = lambda key: int(sum(f.right[key][i] for i in new))
    return (f"{len(asked)} of {len(f)} values have a crop answer that says something. Another reading replaced or filled in {len(new)} values: {right('before')} were right before, {right('after')} after.")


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
    apart = {f"{LABELS[OURS]}, {name}": pool.submit(by_template, gated(SYSTEMS[OURS], gate), rows) for name, (rows, gate) in versions(f).items()}
    apart |= {LABELS[n]: pool.submit(by_template, SYSTEMS[n], g) for n in (PRIMARY_BASELINE,)}
    rows = [[name, of(x["chosen"], x["requested"]), *x["chosen"][1:], of(x["held_out"], x["requested"]), *x["held_out"][1:], x["vetoed_right"], x["vetoed_wrong"]]
            for name, j in jobs if (x := j.result())]
    out += [table(["System", "Accepted", "Wrong", "Strict", "Accepted, threshold from other documents", "Wrong", "Strict", "Correct values held by a veto", "Wrong values held by a veto"], rows), "",
            f"Version: **{pick['chosen']}**. " + " ".join(f"{s['strict']} against {s['loose']}: {pick['versions'][s['strict']]['coverage']:.1%} against "
                                                          f"{pick['versions'][s['loose']]['coverage']:.1%}, so {s['chosen']}." for s in pick["steps"])
            + f" The looser one needs {100 * config.VERSION_MARGIN:g} points more.", ""]
    if all(has_signals(s, g) for s in (gated(SYSTEMS[OURS], run.gate_of(pick)), SYSTEMS[PRIMARY_BASELINE])):
        out += [f"The chosen version against the baseline. The gate was made on these pages, so the interval is too kind to {LABELS[OURS]}.", "",
                against_baseline(gated(SYSTEMS[OURS], run.gate_of(pick)), g), ""]
    got = {k: j.result() for k, j in apart.items()}
    if any(got.values()):
        out += ["Each template with weights and threshold from the other templates: accepted (wrong / strict).", "", template_table(got), ""]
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
