"""Trust score, threshold and certificate, as separate steps so that data cannot leak between splits.

    model  = fit(fit_rows, SYSTEMS["ours"])                 # weights                              (fit split)
    plan   = plan_thresholds(model, fit_rows, target=0.02)  # thresholds to try, in a fixed order  (fit split)
    cert   = certify(model, plan, calibrate_rows)           # test them                            (calibrate split)
    policy = freeze(model, plan, cert, calibrate_rows)      # freeze; also fits the display probability
    result = policy.decide(row)                             # accept / review / abstain            (anything)

What the certificate says
-------------------------
A_i fields were accepted on calibration bill i and W_i of them were unsafe to export. With K the largest
possible A_i, r the target and a bet b between 0 and 1, the product over bills of
1 + b * (r*A_i - W_i) / ((1-r)*K)  has expectation at most 1 whenever the true rate E[W]/E[A] is r or more. By
Markov's inequality it then reaches 1/alpha with probability at most alpha. So if it does reach 1/alpha,
"rate >= r" is rejected at level alpha. This holds for any finite number of bills.

Thresholds and bets are fixed on the fit split. The first threshold is the one with the largest expected evidence;
the rest only loosen it, and testing stops at the first failure. The chance of certifying any bad threshold
therefore stays below alpha (fixed-sequence testing).

Assumptions, all needed:
  1. Bills are independent draws from one population. Fields of one bill may depend on each other in any way. Versions
     of one base bill are not independent: give them the same `cluster`, and they count as one bill (their average).
     Bills that share a template are only independent given that mix of templates.
  2. The model, the thresholds and their order were fixed without looking at the calibration bills.
  3. "Unsafe" is labelled correctly.
It is a statement about the pooled rate over accepted fields in the stated calibration population. It is not a
guarantee for one bill, one field type, unseen templates, or another year's bills. The test splits measure those.

Missing signals: every signal has a known good direction, its weight cannot go against that direction, and a missing
value counts as the worst value. So losing a signal can lower trust but never raise it.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, replace
from math import inf, isnan, log
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

from ..signals.beliefs import log_odds
from ..types import GST_FIELDS, FieldResult, Status
from .proof import GATE_VERSION
from .rows import FieldRow, View

GATE, SIGNAL = "GATE", "SIGNAL"          # what a missing proof does on a bill: a veto, or a lower score
FAINT = 0.25                             # clarity below this: a person has trouble reading the print, see signals/quality.py
KINDS = ("gstin", "amount", "date", "name", "id", "state", "words", "text")


@dataclass(frozen=True)
class Feature:
    group: str
    low: float
    high: float
    sign: int                       # +1: more is better, -1: more is worse
    log_odds: bool = False          # stored as a log-probability, used as log-odds
    least: float = 0.0              # the smallest weight it may get, on the 0..1 scale


FEATURES = {
    "belief": Feature("belief", -4.0, 10.0, +1),        # log-odds of the weakest token of the value
    "lp_mean": Feature("belief", -4.0, 10.0, +1, True), # its average token
    "lp_margin": Feature("belief", 0.0, 10.0, +1),      # smallest gap between a chosen token and its best alternative
    "agree": Feature("agreement", 0.0, 1.0, +1),        # Read B shows the value at its own label
    "evidence": Feature("evidence", 0.0, 1.0, +1),      # the witness shows the value at its own label
    "both": Feature("evidence", 0.0, 1.0, +1),          # the same for the OCR engine that sees it less well
    "rivals": Feature("evidence", 0.0, 1.0, -1),        # another value sits at this field's label
    "against": Feature("evidence", 0.0, 3.0, -1),       # how many sources show another value there: Read B, each engine, the crop
    "rule_pass": Feature("rules", 0.0, 2.0, +1),        # the baselines' rules: independent rules that support it
    "rule_fail": Feature("rules", 0.0, 1.0, -1),        # its share of the blame for failed rules
    "check_pass": Feature("rules", 0.0, 2.0, +1),       # the same two after Pakka has looked for the one misread amount
    "check_fail": Feature("rules", 0.0, 1.0, -1),
    "crop_same": Feature("crop", 0.0, 1.0, +1),         # the crop re-read gives the same value
    "crop_diff": Feature("crop", 0.0, 1.0, -1),         # it gives another value, or none
    "crop_changed": Feature("crop", 0.0, 1.0, -1),      # the value was replaced after the crop re-read
    # Sharp, dark strokes at the value; above FAINT more sharpness says nothing. A value nobody can read on the page may still be right, so
    # right and wrong alone give this signal almost no weight. But then a person cannot check it, so it has to rank below the legible ones.
    "clarity": Feature("quality", 0.0, FAINT, +1, least=2.0),
    "twins": Feature("quality", 0.0, 1.0, -1),          # a number in which a letter could be a digit: S126 or SI26
    "proven": Feature("proof", 0.0, 1.0, +1),           # there is positive proof, see proof.py
}
# Vetoes. "rules" (a rule fails) and "agreement" (Read B differs) are what the baselines go by. Pakka has "checks" (the same rules, after it has
# looked for the one misread amount) and "against" (another value is really shown at the label) instead. "document": no purchase bill, or
# several. "crop": a closer look was needed and is missing. "proof": see proof.py
BLOCK_GROUPS = ("output", "belief", "rules", "agreement", "checks", "against", "document", "crop", "injection", "proof")
BASELINE_ONLY = ("rule_pass", "rule_fail", "rules", "agreement")


@dataclass(frozen=True)
class System:
    """Which signals and which vetoes a method may use. `stage` says whether it had the crop re-read."""
    name: str
    features: tuple[str, ...]
    blocks: tuple[str, ...]
    stage: str = "after"


SYSTEMS = {
    "accept_all": System("accept_all", (), ("output",), "before"),
    "token": System("token", ("belief",), ("output", "belief"), "before"),
    "agreement": System("agreement", ("agree",), ("output", "agreement"), "before"),
    "rules": System("rules", ("rule_pass", "rule_fail"), ("output", "rules"), "before"),
    # The strongest baseline without extra confidence reads, and its plainer form with the weakest token only.
    "token_rules": System("token_rules", ("belief", "lp_mean", "lp_margin", "rule_pass", "rule_fail"), ("output", "belief", "rules"), "before"),
    "token_rules_min": System("token_rules_min", ("belief", "rule_pass", "rule_fail"), ("output", "belief", "rules"), "before"),
    "ours_no_crop": System("ours_no_crop", tuple(f for f, d in FEATURES.items() if d.group != "crop" and f not in BASELINE_ONLY),
                           tuple(b for b in BLOCK_GROUPS if b not in (*BASELINE_ONLY, "crop")), "before"),
    "ours": System("ours", tuple(f for f in FEATURES if f not in BASELINE_ONLY), tuple(b for b in BLOCK_GROUPS if b not in BASELINE_ONLY), "after"),
}


VETO_OF = {"checks": "rules", "against": "evidence", "document": "evidence"}       # which signal group a veto belongs to, for the ablations


def without(group: str, base: System = SYSTEMS["ours"]) -> System:
    """The same method with one signal group switched off, vetoes included. Refit and recertify it."""
    if group not in {f.group for f in FEATURES.values()} | set(BLOCK_GROUPS):
        raise ValueError(f"unknown signal group {group!r}")
    return System(f"{base.name}_without_{group}", tuple(f for f in base.features if FEATURES[f].group != group),
                  tuple(b for b in base.blocks if VETO_OF.get(b, b) != group or b == "output"),
                  "before" if group == "crop" else base.stage)


# ----------------------------------------------------------------------------------------- helpers
def _sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -40, 40)))


def _feature(name: str, x: float | None) -> float:
    """Scaled to 0..1 with 1 = best; missing = 0 = worst."""
    f = FEATURES[name]
    if x is None or isnan(x):
        return 0.0
    if f.log_odds:
        x = log_odds(x)
    u = (min(max(x, f.low), f.high) - f.low) / (f.high - f.low)
    return u if f.sign > 0 else 1.0 - u


def _matrix(system: System, rows: Sequence[FieldRow]) -> np.ndarray:
    """Signal columns first (weights >= 0), then a level per field kind (any sign), then the intercept."""
    out = np.zeros((len(rows), len(system.features) + len(KINDS) + 1))
    for i, r in enumerate(rows):
        view: View = getattr(r, system.stage)
        out[i, :len(system.features)] = [_feature(f, view.signals.get(f)) for f in system.features]
        out[i, len(system.features) + KINDS.index(r.kind)] = 1
    out[:, -1] = 1
    return out


def cluster_of(r: FieldRow) -> str:
    return r.cluster or r.doc_id


def by_signal(system: System) -> bool:
    """The SIGNAL version: a value without proof has a lower score, and no veto. What speaks against a value stays a veto."""
    return "proof" not in system.blocks and "proven" in system.features and {"checks", "against", "document", "injection"} <= set(system.blocks)


def answered(r: FieldRow, system: System) -> bool:
    return getattr(r, system.stage).value is not None


def vetoes(r: FieldRow, system: System) -> list[str]:
    """Every reason why this value may not be accepted, whatever its score.

    A veto without a reason, or a value recorded as unproven without a veto, is a broken row: an error and never an accept."""
    view: View = getattr(r, system.stage)
    if empty := [g for g, reasons in view.blocks.items() if not reasons]:
        raise ValueError(f"{r.doc_id}/{r.name}: a veto without a reason ({', '.join(empty)})")
    for gate, signal in (("proof", "proven"), ("proof_loose", "proven_loose")):
        if gate in system.blocks and view.value is not None and view.signals.get(signal) == 0 and gate not in view.blocks:
            raise ValueError(f"{r.doc_id}/{r.name}: {signal} is 0, but nothing says what is missing")
    return [reason for g in system.blocks for reason in view.blocks.get(g, [])]


def task_of(rows: Iterable[FieldRow]) -> str | None:
    """What these rows are about: "gst" bills, "qa" questions or "receipts". None without rows; an error for a mixture."""
    tasks = {"gst" if r.name in GST_FIELDS else "qa" if r.name == "answer" else "receipts" for r in rows}
    if {"gst", "receipts"} == tasks:                      # both have a "total"; receipts have other names as well
        tasks = {"receipts"}
    if len(tasks) > 1:
        raise ValueError(f"rows of several tasks: {', '.join(sorted(tasks))}")
    return next(iter(tasks), None)


def _safe(r: FieldRow, system: System) -> bool:
    y = r.safe if system.stage == "after" else r.safe_before
    if y is None:
        raise ValueError(f"{r.doc_id}/{r.name}: set `safe` and `safe_before` on the rows before fitting or certifying")
    return bool(y)


def _logistic(X: np.ndarray, y: np.ndarray, ridge: np.ndarray, lower: np.ndarray, start: np.ndarray | None = None,
              centre: np.ndarray | None = None, steps: int = 3000) -> np.ndarray:
    """Ridge logistic regression with lower bounds, by accelerated projected gradient. Convex and deterministic."""
    w = np.zeros(X.shape[1]) if start is None else start.copy()
    centre = np.zeros(X.shape[1]) if centre is None else centre
    rate = 1 / (0.25 * np.linalg.norm(X, 2) ** 2 + ridge.max())
    z, t = w.copy(), 1.0
    for _ in range(steps):
        new = np.maximum(lower, z - rate * (X.T @ (_sigmoid(X @ z) - y) + ridge * (z - centre)))
        if (z - new) @ (new - w) > 0:                   # overshoot: restart the momentum
            t = 1.0
        t2 = (1 + (1 + 4 * t * t) ** 0.5) / 2
        z = new + (t - 1) / t2 * (new - w)
        done = np.abs(new - w).max() < 1e-7
        w, t = new, t2
        if done:
            break
    return w


# ----------------------------------------------------------------------------------------- step 1: fit
@dataclass
class TrustModel:
    system: System
    weights: list[float]
    ridge: float
    clusters: frozenset[str] = frozenset()              # the bills it has seen
    task: str | None = None                             # what they were about, see `task_of`

    def score(self, rows: Sequence[FieldRow]) -> np.ndarray:
        """Log-odds that the value is safe to export. Rows without a value get -inf."""
        s = _matrix(self.system, rows) @ np.asarray(self.weights) if rows else np.zeros(0)
        return np.where([answered(r, self.system) for r in rows], s, -np.inf)


def _train(system: System, rows: Sequence[FieldRow], ridge: float) -> TrustModel:
    X, y = _matrix(system, rows), np.array([_safe(r, system) for r in rows], float)
    n = len(system.features)
    penalty = np.r_[np.full(n, ridge), np.full(len(KINDS), max(1.0, ridge)), 1e-3]
    lower = np.r_[[FEATURES[f].least for f in system.features], np.full(len(KINDS) + 1, -np.inf)]
    return TrustModel(system, _logistic(X, y, penalty, lower).tolist(), ridge, frozenset(map(cluster_of, rows)), task_of(rows))


def _folds(rows: Sequence[FieldRow], n: int = 5) -> np.ndarray:
    names = sorted({cluster_of(r) for r in rows})
    fold = dict(zip(np.random.default_rng(0).permutation(names), np.arange(len(names)) % n))
    return np.array([fold[cluster_of(r)] for r in rows])


def out_of_fold(system: System, rows: Sequence[FieldRow], ridge: float) -> np.ndarray:
    """Scores for the fit rows from models that did not see their bill."""
    fold, out = _folds(rows), np.zeros(len(rows))
    for k in np.unique(fold):
        test = [r for r, f in zip(rows, fold) if f == k]
        train = [r for r, f in zip(rows, fold) if f != k]
        out[fold == k] = _train(system, train or test, ridge).score(test)
    return out


def fit(rows: Iterable[FieldRow], system: System = SYSTEMS["ours"], ridges: Sequence[float] = (0.1, 0.3, 1, 3, 10)) -> TrustModel:
    """Fit the weights on the fit split. The penalty is chosen by cross-validation over bills, inside that split."""
    rows = [r for r in rows if answered(r, system)]
    if not rows:
        raise ValueError("no answered rows to fit on")
    y = np.array([_safe(r, system) for r in rows], float)
    if len(ridges) > 1 and len({cluster_of(r) for r in rows}) >= 10 and 0 < y.mean() < 1:
        loss = {k: np.logaddexp(0, np.where(y > 0, -1, 1) * out_of_fold(system, rows, k)).mean() for k in ridges}
        ridge = min(ridges, key=lambda k: (loss[k], -k))
    else:
        ridge = 1.0
    return _train(system, rows, ridge)


# ----------------------------------------------------------------------------------------- step 2: plan
BETS = (1.0, 0.75, 0.5, 0.25, 0.1)


@dataclass(frozen=True)
class Plan:
    """Thresholds in the order they will be tested. Made on the fit split and not changed afterwards."""
    target: float
    alpha: float
    k: int
    thresholds: tuple[float, ...]            # tested in this order, each looser than the one before
    bets: tuple[float, ...] = ()             # bet size for each
    candidates: tuple[float, ...] = ()       # wider list, strict to loose, for the uncertified fallback only


class _Counter:
    """Accepted and unsafe accepted fields per bill at any threshold, averaged over the documents of a cluster."""

    def __init__(self, rows: Sequence[FieldRow], scores: np.ndarray, system: System):
        docs = {k: i for i, k in enumerate(dict.fromkeys((cluster_of(r), r.doc_id) for r in rows))}
        bills = {k: i for i, k in enumerate(dict.fromkeys(c for c, _ in docs))}
        self.bill_of_doc = np.array([bills[c] for c, _ in docs], int)
        self.versions = np.bincount(self.bill_of_doc, minlength=len(bills)).astype(float)
        usable = np.isfinite(scores) & np.array([not vetoes(r, system) for r in rows], bool)
        self.score = scores[usable]
        self.bill = self.bill_of_doc[np.array([docs[cluster_of(r), r.doc_id] for r in rows], int)[usable]]
        self.unsafe = np.array([not _safe(r, system) for r, u in zip(rows, usable) if u], float)

    def __call__(self, threshold: float) -> tuple[np.ndarray, np.ndarray]:
        on = self.score >= threshold
        a = np.bincount(self.bill[on], minlength=len(self.versions))
        w = np.bincount(self.bill[on], self.unsafe[on], minlength=len(self.versions))
        return a / self.versions, w / self.versions


def log_evidence(accepted: np.ndarray, unsafe: np.ndarray, target: float, k: int, bet: float = 1.0) -> float:
    """Log of the product in the module docstring."""
    if not 0 < bet <= 1:                                # also refuses nan
        raise ValueError(f"a bet must be above 0 and at most 1, not {bet}")
    if len(accepted) and (accepted.max() > k + 1e-9 or (unsafe > accepted + 1e-9).any()):
        raise ValueError("a bill has more accepted fields than K")
    # The same factor, written so that a fully wrong bill (A = W = K, bet 1) gives exactly zero for every target.
    factor = 1 - bet * unsafe / k + bet * target / (1 - target) * (accepted - unsafe) / k
    with np.errstate(divide="ignore"):
        return float(np.log(np.maximum(0.0, factor)).sum())


def plan_thresholds(model: TrustModel, fit_rows: Iterable[FieldRow], target: float = 0.02, alpha: float = 0.05,
                    k: int = 12, steps: int = 6) -> Plan:
    """Choose what to test, using out-of-fold scores on the fit split only.

    A very strict threshold accepts too little for any test to pass. So the list starts at the threshold (and bet) with
    the largest expected log-growth of the test, then loosens in equal steps of coverage, down to the point where the
    fit split itself shows more unsafe accepts than the target allows."""
    rows = [r for r in fit_rows if answered(r, model.system)]
    scores = out_of_fold(model.system, rows, model.ridge)
    free, count = np.array([not vetoes(r, model.system) for r in rows], bool), _Counter(rows, scores, model.system)
    levels = np.unique(np.round(scores[free], 6))
    if len(levels) == 0:
        return Plan(target, alpha, k, ())
    if len(levels) > 200:
        levels = np.unique(np.quantile(levels, np.linspace(0, 1, 200), method="lower"))
    counts = [count(t) for t in levels]
    growth = np.array([[log_evidence(a, w, target, k, b) for b in BETS] for a, w in counts])
    start = int(np.argmax(growth.max(axis=1)))
    accepted = np.array([a.sum() for a, _ in counts])
    loosest = min((i for i, (a, w) in enumerate(counts) if a.sum() and w.sum() <= target * a.sum()), default=start)

    def spread(first: float, last: float, n: int) -> list[int]:
        """Threshold indices at n evenly spaced coverages, strict to loose, without repeats."""
        picks = {int(np.flatnonzero(accepted >= goal - 1e-9)[-1]) for goal in np.linspace(first, last, n)}
        return sorted(picks, reverse=True)

    order = [start] + [i for i in spread(accepted[start], accepted[min(loosest, start)], steps) if i < start]
    return Plan(target, alpha, k, tuple(float(levels[i]) for i in order),
                tuple(BETS[int(np.argmax(growth[i]))] for i in order),
                tuple(float(levels[i]) for i in spread(0.05 * accepted.max(), accepted.max(), 40)))


# ----------------------------------------------------------------------------------------- step 3: certify
@dataclass
class Trial:
    threshold: float
    bet: float
    accepted: float
    unsafe: float
    log_evidence: float
    needed: float
    passed: bool
    upper_bound: float              # smallest rate this very test would reject


@dataclass
class Certificate:
    target: float
    alpha: float
    bills: int
    trials: list[Trial] = field(default_factory=list)
    threshold: float | None = None  # the loosest threshold that passed, or None: nothing was certified

    @property
    def passed(self) -> bool:
        return self.threshold is not None


def upper_bound(accepted: np.ndarray, unsafe: np.ndarray, k: int, alpha: float = 0.05, bet: float = 1.0) -> float:
    """One-sided (1-alpha) upper bound on the unsafe rate. 1.0 when nothing was accepted or the data say nothing."""
    need, lo, hi = log(1 / alpha), 0.0, 1 - 1e-6
    if not len(accepted) or accepted.sum() == 0 or log_evidence(accepted, unsafe, hi, k, bet) < need:
        return 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if log_evidence(accepted, unsafe, mid, k, bet) >= need else (mid, hi)
    return hi


def certify(model: TrustModel, plan: Plan, rows: Iterable[FieldRow]) -> Certificate:
    """Test the planned thresholds on the calibrate split, in order, stopping at the first failure."""
    rows = list(rows)
    seen = model.clusters & {cluster_of(r) for r in rows}
    if seen:
        raise ValueError(f"{len(seen)} calibration bills were also used for fitting, e.g. {sorted(seen)[0]!r}")
    count = _Counter(rows, model.score(rows), model.system)
    cert = Certificate(plan.target, plan.alpha, len({cluster_of(r) for r in rows}))
    if list(plan.thresholds) != sorted(plan.thresholds, reverse=True):
        raise ValueError("thresholds must go from strict to loose")
    if plan.bets and len(plan.bets) != len(plan.thresholds):
        raise ValueError(f"{len(plan.thresholds)} thresholds but {len(plan.bets)} bets")
    for t, bet in zip(plan.thresholds, plan.bets or [1.0] * len(plan.thresholds)):
        a, w = count(t)
        e, need = log_evidence(a, w, plan.target, plan.k, bet), log(1 / plan.alpha)
        cert.trials.append(Trial(t, bet, float(a.sum()), float(w.sum()), e, need, e >= need, upper_bound(a, w, plan.k, plan.alpha, bet)))
        if e < need:
            break
        cert.threshold = t
    return cert


# ----------------------------------------------------------------------------------------- step 4: freeze and decide
@dataclass
class Policy:
    model: TrustModel
    threshold: float | None         # None: accept nothing
    certified: bool = False
    target: float = 0.02
    slope: float = 1.0              # display probability = sigmoid(slope * score + shift); never changes the order
    shift: float = 0.0
    note: str = ""
    plan: Plan | None = None                # what was to be tested, and
    certificate: Certificate | None = None  # every test that was run, with its counts, bet and evidence
    task: str | None = None                 # "gst", "qa" or "receipts": what it was fitted on. None: hand-set weights, for any task
    gate: int = GATE_VERSION                # the version of the proof gate that made its rows
    setup: dict | None = None               # how those rows were made: `pakka.pipeline.setup_of(config, engines)`. Another one is not what was certified

    def check(self, task: str) -> "Policy":
        """Refuse to decide about another task, with another gate, or about bills without proof: as a veto (GATE) or as a signal (SIGNAL)."""
        system = self.model.system
        if self.task not in (None, task):
            raise ValueError(f"This policy was fitted for {self.task!r}, not for {task!r}.")
        if self.gate != GATE_VERSION:
            raise ValueError(f"This policy belongs to version {self.gate} of the proof gate, and this is version {GATE_VERSION}. Fit it again.")
        if system.name.startswith("ours") and "_without_proof" not in system.name:
            need = {"proof"} if task == "gst" else {"proof", "proof_loose"}
            if not need & set(system.blocks) and not (task in ("gst", "receipts") and by_signal(system)) or task == "gst" and "proof_loose" in system.blocks:
                raise ValueError(f"A {task!r} policy needs positive proof (pakka/trust/proof.py). Fit it again.")
        return self

    def with_mode(self, mode: str) -> "Policy":
        """GATE: the same policy, and it accepts proven values only. That can only remove values, but it is no longer the set that was certified.
        SIGNAL: the policy as it was fitted. One that was fitted with the veto keeps it."""
        system = self.model.system
        if mode not in (GATE, SIGNAL):
            raise ValueError(f"unknown mode {mode!r}")
        if mode == SIGNAL or not by_signal(system):
            return self
        kept = replace(self, model=replace(self.model, system=replace(system, blocks=(*system.blocks, "proof"))))
        return kept.uncertified("proven values only")

    def uncertified(self, why: str) -> "Policy":
        """The same decisions without the claim. Whatever differs from the measurement ends here, so that no wording says "certified" by mistake."""
        note = "not certified" if self.certified else self.note
        return replace(self, certified=False, certificate=None, note=f"{note}; {why}" if note else why)

    def under(self, setup: dict) -> "Policy":
        """This policy, used with this configuration. The certificate holds only for the configuration that its rows were made with."""
        if self.setup == setup or not self.certified and self.setup is None:
            return self
        if self.setup is None:
            return self.uncertified("it does not say which configuration it was measured with")
        other = sorted(k for k in self.setup.keys() | setup.keys() if self.setup.get(k) != setup.get(k))
        return self.uncertified(f"used with another configuration than the measured one ({', '.join(other)})")

    def trust(self, rows: Sequence[FieldRow]) -> np.ndarray:
        """Calibrated probability that each value is safe to export (0 when there is no value)."""
        s = self.model.score(rows)
        return np.where(np.isfinite(s), _sigmoid(self.slope * np.where(np.isfinite(s), s, 0) + self.shift), 0.0)

    def status(self, r: FieldRow, stage: str | None = None) -> Status:
        m = self.model if stage is None else replace(self.model, system=replace(self.model.system, stage=stage))
        if not answered(r, m.system):                   # the second look may have filled what the first reading left out
            return Status.ABSTAIN if r.abstained else Status.REVIEW
        ok = self.threshold is not None and m.score([r])[0] >= self.threshold and not vetoes(r, m.system)
        return Status.ACCEPT if ok else Status.REVIEW

    def decide(self, r: FieldRow) -> FieldResult:
        status, view = self.status(r), getattr(r, self.model.system.stage)
        return FieldResult(
            name=r.name, value=view.value, status=status, trust=float(self.trust([r])[0]),
            reasons=_reasons(r, view, status, vetoes(r, self.model.system)), signals=dict(view.signals), box=r.box,
            read_a=r.read_a, read_b=r.read_b, read_crop=r.read_crop,
            status_before_crop=self.status(r, "before") if self.model.system.stage == "after" and r.doubtful else None,
            suggestion=r.suggestion if status is Status.REVIEW else None, competing=list(r.competing),
            rules=dict(view.rules), error=r.error)

    def save(self, path) -> None:
        d = asdict(self)
        d["model"]["clusters"] = sorted(self.model.clusters)
        for t in (d["certificate"] or {}).get("trials", ()):
            if t["log_evidence"] == -inf:               # not valid JSON; null means that one bill ruled it out for good
                t["log_evidence"] = None
        Path(path).write_text(json.dumps(d, indent=1, allow_nan=False), encoding="utf-8")

    @classmethod
    def load(cls, path, task: str | None = None) -> "Policy":
        """`task` ("gst", "qa" or "receipts") is what the policy will be used for. A policy saved for another one is refused."""
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        s = d["model"]["system"]
        system = System(s["name"], tuple(s["features"]), tuple(s["blocks"]), s["stage"])
        if s["name"] == "ours" and not {"proof", "proof_loose"} & set(s["blocks"]) and not by_signal(system) or "gate" not in d:
            raise ValueError("This policy was made before values needed positive proof (pakka/trust/proof.py). Fit it again.")
        if d.get("task") is None and d.get("plan"):
            raise ValueError("This policy does not say what it was fitted for. Fit it again.")
        m, plan, cert = d["model"], d.get("plan"), d.get("certificate")
        if plan:
            plan = Plan(**{k: tuple(v) if isinstance(v, list) else v for k, v in plan.items()})
        if cert:
            trials = [Trial(**t | {"log_evidence": -inf if t["log_evidence"] is None else t["log_evidence"]}) for t in cert["trials"]]
            cert = Certificate(**cert | {"trials": trials})
        model = TrustModel(system, m["weights"], m["ridge"], frozenset(m["clusters"]), m.get("task"))
        policy = cls(**d | {"model": model, "plan": plan, "certificate": cert})
        return policy.check(task or policy.task or ("qa" if "proof_loose" in system.blocks else "gst"))


def freeze(model: TrustModel, plan: Plan, cert: Certificate, rows: Iterable[FieldRow] = (), *, uncertified: str = "empirical", setup: dict | None = None) -> Policy:
    """Fix the policy, given the calibrate rows.

    If nothing was certified, the threshold is the loosest candidate with at most `target` unsafe accepts among those
    rows. Such a policy has `certified=False` and the note "empirical, not certified": it is an observation on that
    split, not a tested claim. `uncertified="nothing"` accepts nothing instead.

    The rows also fit the two numbers behind the displayed probability. They cannot reorder fields or move the
    threshold, so a certificate is unaffected. `setup`: the configuration that made the rows; it travels with the policy."""
    rows = list(rows)
    threshold, note = cert.threshold, "certified"
    if threshold is None:
        note = "nothing accepted: not certified"
        if uncertified == "empirical" and rows:
            count = _Counter(rows, model.score(rows), model.system)
            for t in sorted(set(plan.candidates + plan.thresholds)):
                a, w = count(t)
                if a.sum() and w.sum() <= plan.target * a.sum() + 1e-9:
                    threshold, note = t, "empirical, not certified"
                    break
    policy = Policy(model, threshold, cert.passed, plan.target, note=note, plan=plan, certificate=cert, task=model.task or task_of(rows), setup=setup)
    rows = [r for r in rows if answered(r, model.system)]
    if rows:
        s, y = model.score(rows), np.array([_safe(r, model.system) for r in rows], float)
        w = _logistic(np.c_[s, np.ones(len(s))], y, np.array([1.0, 1.0]), np.array([0.05, -np.inf]), centre=np.array([1.0, 0.0]))
        policy.slope, policy.shift = float(w[0]), float(w[1])
    return policy


def _reasons(r: FieldRow, view: View, status: Status, vetoed: list[str]) -> list[str]:
    if status is Status.ABSTAIN:
        return ["Patram says this is not printed, or cannot be read."] + view.notes
    if status is Status.ACCEPT:
        s, out = view.signals, []
        if s.get("agree", 0) >= 1:
            out.append("Two different readings agree.")
        if s.get("evidence", 0) >= 1:
            out.append("The value is printed next to the right label.")
        if s.get("check_pass", 0) >= 1:
            out.append("It fits the GST checks.")
        if s.get("crop_same", 0) >= 1:
            out.append("A closer look gave the same value.")
        return out or ["Patram was sure of every character."]
    out = list(dict.fromkeys(vetoed + view.notes))
    return out or ["Nothing is clearly wrong, but the overall confidence is below the level set for automatic export."]


def default_policy(system: System = SYSTEMS["ours"]) -> Policy:
    """Hand-set and strict, for use before any data exist. Not fitted, not certified, and it says so."""
    want = {"belief": 3.0, "agree": 3.0, "evidence": 3.0, "rivals": 1.0, "against": 2.0, "rule_pass": 0.5, "rule_fail": 2.0,
            "check_pass": 0.5, "check_fail": 2.0,
            "crop_same": 0.5, "crop_diff": 2.0, "crop_changed": 2.0, "clarity": 0.5, "twins": 0.5, "proven": 3.0}
    calm = sum(want[f] for f in system.features if FEATURES[f].sign < 0)          # "nothing bad seen" earns no trust by itself
    good = sum(want.get(f, 0) for f in ("belief", "agree", "evidence", "proven") if f in system.features)
    w = [want.get(f, 0.0) for f in system.features] + [0.0] * len(KINDS) + [3.5 - calm - good]
    # Accept only a proven value, when belief, second read and label evidence are all close to their best, or a little less with a
    # passed rule or a confirming crop.
    return Policy(TrustModel(system, w, 1.0), 2.7, False, 0.02, note="hand-set weights, not fitted or certified")
