"""What to expect from certification on GST, estimated from the fit split alone.

    python -m evals.odds --tier M --cache ~/work/D/release

It makes the plan of each system as `--freeze-plan` would, draws many calibrate sets of 400 bills from the fit bills, and runs the test of every
planned threshold on each. It loads no other split, writes nothing and changes no threshold. An estimate for our own planning, never a result.

What is known about the calibrate split is its mix of conditions (bench/gst/README.md) and that its templates are not those of fit. So the fit bills
are weighted to that mix, and the errors are taken twice: from models that did not see the document, and from models that did not see its template.
How often fit bills err is itself uncertain. Every draw therefore first draws a population (Bayesian bootstrap inside each condition), then its 400 bills.
Still too kind: the gate and the thresholds were made on these very bills, and an error that no fit bill shows cannot appear. A last table therefore
makes every bill on which some system accepts a wrong value twice as frequent as fit says.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import sys
from dataclasses import dataclass
from math import log
from pathlib import Path

import numpy as np

from pakka.trust import SYSTEMS, System
from pakka.trust.model import answered, cluster_of, fit, out_of_fold, vetoes

from . import config, run
from .frame import Frame
from .report import table
from .systems import LABELS, OTHER, OURS, PRIMARY_BASELINE, as_chosen, choose_version, gated, propose

# Shares of the calibrate split, from bench/gst/README.md
MIX = {"clean": .38, "blur": .08, "skew": .08, "photocopy": .08, "phone": .12, "occlusion": .05, "handwriting": .06, "bilingual": .05, "missing": .04,
       "printed_wrong": .02, "injection": .01, "benign_instruction": .02, "combined": .01}


@dataclass
class Bills:
    """Accepted and wrong values per fit bill (columns) at every threshold (rows, strict to loose)."""
    thresholds: np.ndarray
    planned: list[int]              # rows of the plan, in the order of the tests
    accepted: np.ndarray
    wrong: np.ndarray
    factor: np.ndarray              # log of each bill's factor in each planned test


def per_bill(entry: dict, score: np.ndarray, free: np.ndarray, wrong: np.ndarray, bill: np.ndarray, n: int) -> Bills:
    levels = np.array(sorted({*entry["thresholds"], *entry["candidates"]}, reverse=True))
    count = lambda t, what: np.bincount(bill, (free & (score >= t) & what).astype(float), n)
    a, w = (np.array([count(t, x) for t in levels]) for x in (np.ones(len(score), bool), wrong))
    planned, k, r = [int(np.flatnonzero(levels == t)[0]) for t in entry["thresholds"]], entry["k"], entry["target"]
    bet = np.array(entry["bets"])[:, None]
    with np.errstate(divide="ignore"):                       # the product in pakka.trust.model; -inf would make nan of 0 bills times -inf
        factor = np.maximum(np.log(np.maximum(0.0, 1 - bet * w[planned] / k + bet * r / (1 - r) * (a[planned] - w[planned]) / k)), -1e6)
    return Bills(levels, planned, a, w, factor)


def outcome(b: Bills, drawn: np.ndarray, target: float, alpha: float) -> tuple[np.ndarray, np.ndarray]:
    """For each drawn calibrate set (rows; how often each bill is in it): which planned tests are passed, and the row of the threshold in use, or -1.

    The same steps as `certify` and `freeze`: stop at the first failure; if none passes, the loosest threshold with at most the target wrong there."""
    passed = np.cumprod(drawn @ b.factor.T >= log(1 / alpha), axis=1).astype(bool)
    a, w = drawn @ b.accepted.T, drawn @ b.wrong.T
    fine = (a > 0) & (w <= target * a + 1e-9)
    loosest = np.where(fine.any(1), fine.shape[1] - 1 - np.argmax(fine[:, ::-1], axis=1), -1)
    n = passed.sum(1)
    return passed, np.where(n > 0, np.array(b.planned)[np.maximum(n, 1) - 1], loosest)


def populations(condition: np.ndarray, mix: dict[str, float] | None, draws: int, rng, times: np.ndarray | None = None) -> np.ndarray:
    """(draws, bills): the share of each fit bill in a possible population. `mix`: the share of each condition; None: as in fit.
    `times`: how much more frequent a bill is than that."""
    p = np.zeros((draws, len(condition)))
    for c in np.unique(condition):
        m = condition == c
        p[:, m] = rng.dirichlet(np.ones(m.sum()), draws) * (mix[c] if mix else m.mean())
    p = p if times is None else p * times
    return p / p.sum(1, keepdims=True)


def scores(system: System, f: Frame, by: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(rows with a value, their scores from models that did not see their document or template, no veto, wrong)"""
    at = np.array([i for i, r in enumerate(f.rows) if answered(r, system)])
    rows, safe = [f.rows[i] for i in at], "safe" if system.stage == "after" else "safe_before"
    if by == "document":
        score = out_of_fold(system, rows, fit(rows, system).ridge)
    else:
        template, score = np.array([f.pages[f.page_of[i]].template for i in at]), np.zeros(len(at))
        for t in np.unique(template):
            score[template == t] = fit([r for r, x in zip(rows, template) if x != t], system).score([r for r, x in zip(rows, template) if x == t])
    return at, np.round(score, 6), np.array([not vetoes(r, system) for r in rows], bool), np.array([not getattr(r, safe) for r in rows], bool)


def simulate(f: Frame, systems: dict[str, System], by: str, bills: int = 400, draws: int = 20000, seed: int = 0, worse: float = 1) -> dict[str, dict]:
    """The same populations and the same drawn bills for every system, so that differences are paired. `worse`: how much more frequent the bills are
    on which some system accepts a wrong value at a planned threshold."""
    names = list(dict.fromkeys(cluster_of(r) for r in f.rows))
    where = {c: i for i, c in enumerate(names)}
    bill = np.array([where[cluster_of(r)] for r in f.rows])
    if len(names) != len(f.pages):
        raise ValueError("this estimate needs one page per bill")
    condition = np.array([f.pages[f.page_of[int(np.flatnonzero(bill == i)[0])]].condition for i in range(len(names))])
    tables = {}
    for label, system in systems.items():
        entry = propose(system, f)
        at, score, free, wrong = scores(system, f, by)
        tables[label] = entry, per_bill(entry, score, free, wrong, bill[at], len(names))
    flawed = np.any([b.wrong[b.planned].max(0) > 0 for _, b in tables.values()], axis=0)
    rng = np.random.default_rng(seed)
    here = populations(condition, MIX, draws, rng, np.where(flawed, worse, 1.0))
    drawn = rng.multinomial(bills, here).astype(float)
    even, asked = np.full(len(names), 1 / len(names)), np.bincount(bill, minlength=len(names))
    out = {}
    for label, (entry, b) in tables.items():
        passed, use = outcome(b, drawn, entry["target"], entry["alpha"])
        a, w, on = here @ b.accepted.T, here @ b.wrong.T, use >= 0
        pick = lambda x: np.where(on, x[np.arange(draws), use], 0.0)
        out[label] = {"thresholds": entry["thresholds"], "bets": entry["bets"], "passed": passed.mean(0), "certified": passed[:, 0],
                      "coverage": pick(a) / (here @ asked), "fit_mix": np.where(on, (b.accepted @ even / (asked @ even))[use], 0.0),
                      "rate": np.where(on, pick(w) / np.maximum(pick(a), 1e-9), np.nan),
                      "planned_coverage": (a / (here @ asked)[:, None]).mean(0)[b.planned], "planned_rate": (w / np.maximum(a, 1e-9)).mean(0)[b.planned]}
    return out


def show(got: dict[str, dict], base: str) -> str:
    p = lambda x: "over 99.9%" if x > .999 else "under 0.1%" if x < .001 else f"{100 * x:.1f}%"
    span = lambda x: f"{100 * x.mean():.1f}% [{100 * np.quantile(x, .025):.1f}, {100 * np.quantile(x, .975):.1f}]"
    steps = [[k, f"{i + 1} of {len(x['thresholds'])}", f"{t:.3f}", f"{x['bets'][i]:g}", p(x["planned_coverage"][i]), f"{100 * x['planned_rate'][i]:.2f}%", p(x["passed"][i])]
             for k, x in got.items() for i, t in enumerate(x["thresholds"])]
    def when(x, m):
        return p(x["coverage"][m].mean()) if m.any() else "-"
    ends = [[k, p(x["certified"].mean()), span(x["coverage"]), when(x, x["certified"]), when(x, ~x["certified"]), span(x["fit_mix"]), p(float(np.nanmean(x["rate"] > config.TARGET))),
             "-" if k == base else "{:+.1f} points [{:+.1f}, {:+.1f}]".format(*(100 * v for v in (lambda d: (d.mean(), *np.quantile(d, [.025, .975])))(x["coverage"] - got[base]["coverage"])))]
            for k, x in got.items()]
    return "\n".join([table(["System", "Attempt", "Threshold", "Bet", "Accepted there", "Wrong there", "Chance to pass (all before it too)"], steps), "",
                      table(["System", "Chance that something is certified", "Coverage in use, calibrate mix", "... when certified", "... when not (empirical fallback)", "Coverage in use, fit mix",
                             "Chance that the true share of wrong is above the target", "Coverage against the baseline"], ends)])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", choices=["S", "M", "L"], required=True)
    ap.add_argument("--cache", type=Path, default=config.CACHE)
    ap.add_argument("--bills", type=int, default=400)
    a = ap.parse_args(argv)
    from pakka.reader.cache import Cache

    sys.stdout.reconfigure(encoding="utf-8")
    config.CACHE = a.cache.expanduser()
    config.EVIDENCE = config.CACHE / "evidence"
    f = run.load_fit("gst", a.tier, Cache(config.CACHE))
    pick = choose_version(f)
    f = as_chosen(f, pick)
    name = lambda gate: LABELS[OTHER[gate]] + (", " + pick["chosen"].split(", ")[1])
    systems = {name(pick["gate"]) + " (chosen)": gated(SYSTEMS[OURS], pick["gate"]), name(pick["other"]): gated(SYSTEMS[OURS], pick["other"]), LABELS[PRIMARY_BASELINE]: SYSTEMS[PRIMARY_BASELINE]}
    print(f"Estimated from {len(f.pages)} fit bills, {a.bills} calibrate bills per draw, {config.TARGET:.0%} target, headline count of errors. Not a result.\n")
    for by, worse in (("document", 1), ("template", 1), ("template", 2)):
        print(f"## Scores from models that did not see the {by}" + ", and bills with an error twice as frequent" * (worse > 1)
              + f"\n\n{show(simulate(f, systems, by, a.bills, worse=worse), LABELS[PRIMARY_BASELINE])}\n", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
