"""Both models on the fit bills, before part 2: the systems side by side, and whether the trust signals still work with the adapter. Fit only, not a result.

    python -m evals2.rehearse
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from evals import config, metrics as M, tune
from evals.report import table
from evals.systems import OURS, PRIMARY_BASELINE, as_chosen, choose_version, cross_validated, gated, loosest
from pakka.trust import SYSTEMS
from pakka.trust.model import answered

from . import plan as P, world

BASE, MINE = SYSTEMS[PRIMARY_BASELINE], {g: gated(SYSTEMS[OURS], v) for g, v in (("SIGNAL", "signal"), ("GATE", "proof"))}


def accepts(system, f) -> tuple[np.ndarray, np.ndarray]:
    """Per requested value: accepted at the 2% threshold by cross-validated scores, and wrong."""
    at = np.array([i for i, r in enumerate(f.rows) if answered(r, system)])
    _, score, free, wrong, _ = cross_validated(system, f)
    t, on, bad = loosest(score, free, wrong, config.TARGET), np.zeros(len(f), bool), np.zeros(len(f), bool)
    if t is not None:
        on[at] = free & (score >= t)
    bad[at] = wrong
    return on, bad


def differences(a, b, groups, samples: int = 2000) -> str:
    g, n = M.groups(groups)
    w = M.doc_weights(n, samples)[:, g]
    d = [w @ on.astype(float) / w.sum(1) for on, _ in (a, b)]
    lo, hi = M.interval(d[0] - d[1])
    return f"{100 * (a[0].mean() - b[0].mean()):+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]"


def signal(f, name: str) -> tuple[np.ndarray, np.ndarray]:
    """A signal of the first read, and whether the value is wrong, for every value it gave."""
    rows = [r for r in f.rows if r.before.value is not None and r.error is None and r.before.signals.get(name) is not None]
    return np.array([float(r.before.signals[name]) for r in rows]), np.array([not r.safe_before for r in rows], bool)


def auc(x: np.ndarray, wrong: np.ndarray) -> float:
    """How often a right value has the higher signal than a wrong one."""
    good, bad = x[~wrong][:, None], x[wrong][None]
    return float(((good > bad) + .5 * (good == bad)).mean()) if good.size and bad.size else float("nan")


def signals(frames: dict) -> list[str]:
    out = ["**Token probability of the first read** (`lp_mean`, turned into a probability), and how often the value is wrong there.", ""]
    edges = [0, .9, .97, .99, .999, 1.0001]
    rows = []
    for lo, hi in zip(edges, edges[1:]):
        row = [f"{lo:g} to {min(hi, 1):g}"]
        for f in frames.values():
            x, wrong = signal(f, "lp_mean")
            m = (np.exp(x) >= lo) & (np.exp(x) < hi)
            row.append(f"{int(wrong[m].sum())} of {int(m.sum())}" + (f" ({wrong[m].mean():.1%})" if m.any() else ""))
        rows.append(row)
    out += [table(["Mean token probability", *(f"{k}: wrong" for k in frames)], rows), "",
            "How well each signal alone puts right values above wrong ones (1 = always, 0.5 = chance):", ""]
    names = ("lp_mean", "lp_margin", "belief", "agree", "evidence", "proven", "rule_pass", "rule_fail")
    out += [table(["Signal", *frames], [[n, *(f"{auc(*signal(f, n)):.2f}" for f in frames.values())] for n in names]), "",
            "Wrong first values, and what catches them:", ""]
    rows = []
    for k, f in frames.items():
        bad = [r for r in f.rows if r.before.value is not None and r.error is None and not r.safe_before]
        rows.append([k, len(bad), sum(r.before.signals.get("agree") == 1 for r in bad), sum(r.before.signals.get("proven") == 1 for r in bad),
                     sum(bool(r.before.blocks.get("rules") or r.before.blocks.get("checks")) for r in bad), sum(r.after.value != r.before.value and r.safe for r in bad)])
    out += [table(["Model", "Wrong", "... and the second read says the same", "... and counted as proven", "... and a rule fails", "... and put right by the closer look"], rows), ""]
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    frames = {"stock": P.stock_fit(P.protocol.read(world.plan_path("stock")))}
    read = {"stock": P.reading(frames["stock"])}
    if world.ADAPTER.exists():
        frames["adapted"] = P.fit_frame("adapted")
        read["adapted"] = P.reading(frames["adapted"])
        print(f"Go or no-go: {P.go(read['stock'], read['adapted'])}\n")
    picks = {k: choose_version(f) for k, f in frames.items()}
    for k, p in picks.items():
        print(f"{k}: chosen **{p['chosen']}**. " + "; ".join(f"{n} {v['coverage']:.1%}, {v['wrong']} wrong, {v['strict']} strict" for n, v in p["versions"].items()) + "\n")
    chosen = {k: as_chosen(f, picks[k]) for k, f in frames.items()}
    jobs = [(k, n, s, f) for k, f in chosen.items() for n, s in (("token_rules", BASE), *((f"Pakka {g}", s) for g, s in MINE.items()))]
    with ProcessPoolExecutor(6) as pool:
        look, other, on = ([pool.submit(fn, s, f) for _, _, s, f in jobs] for fn in (tune.look, tune.by_template, accepts))
        rows, base = [], on[0].result()
        for (k, n, _, f), x, y, z in zip(jobs, look, other, on):
            x, y = x.result(), y.result()
            a = [sum(c) for c in zip(*y.values())]
            rows.append([f"{k}, {n}", f"{x['chosen'][0] / x['requested']:.1%}", *x["chosen"][1:], f"{x['held_out'][0] / x['requested']:.1%}", *x["held_out"][1:],
                         f"{a[1] / a[0]:.1%}", *a[2:], "-" if z is on[0] else differences(z.result(), base, f.group), x["vetoed_right"], x["vetoed_wrong"]])
    print(table(["System", "Accepted", "Wrong", "Strict", "Threshold from other bills", "Wrong", "Strict", "All from other layouts", "Wrong", "Strict",
                 "Coverage against stock token_rules, points", "Right values held by a veto", "Wrong values held by a veto"], rows), "\n")
    print("\n".join(signals(frames)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
