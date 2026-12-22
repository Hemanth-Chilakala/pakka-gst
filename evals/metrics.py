"""Selective-prediction metrics, vectorised over bootstrap samples of documents.

Every function takes `w`, the weight of each item, with shape (n,) or (samples, n). Weight 1 everywhere gives the
plain estimate; document-level bootstrap counts give one value per resample. A weight of 2 is exactly the same as
listing the item twice.
"""
from __future__ import annotations

import numpy as np

from pakka.trust import log_evidence as primary

SAMPLES = 2000


# ------------------------------------------------------------------------------------------------ bootstrap
def groups(ids) -> tuple[np.ndarray, int]:
    """Document index of each item, numbered by first appearance."""
    seen: dict = {}
    g = np.array([seen.setdefault(i, len(seen)) for i in ids], dtype=np.intp)
    return g, len(seen)


def doc_weights(n_docs: int, samples: int = SAMPLES, seed: int = 0) -> np.ndarray:
    """(samples, n_docs) counts: whole documents drawn with replacement."""
    rng = np.random.default_rng(seed)
    return rng.multinomial(n_docs, np.full(n_docs, 1 / n_docs), size=samples).astype(np.float64)


def interval(values: np.ndarray, level: float = 0.95) -> tuple[float, float] | None:
    """Percentile interval. None if the metric is undefined in more than 5% of the samples."""
    ok = values[np.isfinite(values)]
    if len(ok) < 0.95 * len(values) or not len(ok):
        return None
    tail = (1 - level) / 2
    return tuple(float(x) for x in np.quantile(ok, [tail, 1 - tail]))


def ratio(num: np.ndarray, den: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Sum(num) / Sum(den); undefined (nan) when nothing is in the denominator."""
    a, b = w @ np.asarray(num, float), w @ np.asarray(den, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(b > 0, a / np.where(b > 0, b, 1), np.nan)


# ------------------------------------------------------------------------------------------------ certification
def log_evidence(accepted: np.ndarray, unsafe: np.ndarray, r: float, k: int, bet: float = 1.0) -> float:
    """Log of the product over documents of 1 + b * (r*A - W) / ((1-r)*K).

    Its expectation is at most 1 if the true unsafe rate is r or more, whatever the dependence inside a document, so
    a product of 20 rejects "rate >= r" at the 5% level (SPEC section 4)."""
    primary(np.zeros(0), np.zeros(0), r, k, bet)               # the one check of a bet, in pakka.trust: no test runs here that is refused there
    a, u = np.asarray(accepted, float), np.asarray(unsafe, float)
    if (a > k).any() or (u > a).any() or (u < 0).any():
        raise ValueError("need 0 <= unsafe <= accepted <= K in every document")
    if bet == 1 and (u >= k).any():       # K fields accepted and all wrong: the factor is exactly 0, at every r. Rounding would hide it.
        return -np.inf
    with np.errstate(divide="ignore"):
        return float(np.log1p(bet * (r * a - u) / ((1 - r) * k)).sum())


def certified(accepted, unsafe, r: float, k: int, alpha: float = 0.05, bet: float = 1.0) -> bool:
    return log_evidence(accepted, unsafe, r, k, bet) >= np.log(1 / alpha)


def upper_bound(accepted, unsafe, k: int, alpha: float = 0.05, bet: float = 1.0) -> float:
    """Smallest rate the same test rejects: a one-sided (1-alpha) upper bound. 1.0 means no bound: nothing was accepted,
    there are too few documents, or (with a bet of 1) one document was accepted whole and is wholly wrong."""
    if not np.sum(accepted):
        return 1.0
    lo, hi = 0.0, 1.0 - 1e-9
    if not certified(accepted, unsafe, hi, k, alpha, bet):
        return 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if certified(accepted, unsafe, mid, k, alpha, bet) else (mid, hi)
    return hi


# ------------------------------------------------------------------------------------------------ risk and coverage
def _tie_groups(score: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Order by falling score, and the last position of each run of equal scores."""
    order = np.argsort(-score, kind="stable")
    s = score[order]
    return order, np.flatnonzero(np.append(s[1:] != s[:-1], True))


def _cumulative(score, loss, w) -> tuple[np.ndarray, np.ndarray]:
    """Weight and loss accepted at each distinct threshold, strictest first."""
    order, ends = _tie_groups(np.asarray(score, float))
    w = np.atleast_2d(w)[:, order]
    return np.cumsum(w, 1)[:, ends], np.cumsum(w * np.asarray(loss, float)[order], 1)[:, ends]


def _harmonic(n: int) -> np.ndarray:
    return np.concatenate([[0.0], np.cumsum(1 / np.arange(1, n + 1))])


def aurc(score, loss, w=None) -> np.ndarray:
    """Area under the risk-coverage curve: mean over k of the risk among the k most trusted items.

    Items with equal scores are taken in random order, and the expected value over those orders is returned, so ties
    can neither help nor hurt. Lower is better."""
    n = len(score)
    w = np.ones(n) if w is None else w
    cw, cl = _cumulative(score, loss, w)
    pw, pl = (np.concatenate([np.zeros((len(c), 1)), c[:, :-1]], 1) for c in (cw, cl))
    size = cw - pw
    with np.errstate(divide="ignore", invalid="ignore"):
        rate = np.where(size > 0, (cl - pl) / np.where(size > 0, size, 1), 0)
    h = _harmonic(int(round(cw[:, -1].max())))
    # sum_{j=1..size} (pl + rate*j) / (pw + j)
    area = rate * size + (pl - rate * pw) * (h[np.rint(cw).astype(int)] - h[np.rint(pw).astype(int)])
    total = cw[:, -1]
    out = np.where(total > 0, area.sum(1) / np.where(total > 0, total, 1), np.nan)
    return out if np.ndim(w) == 2 else out[0]


def curve(score, loss, usable) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(coverage, risk, threshold) at each threshold that can really be set, over usable items only."""
    usable = np.asarray(usable, bool)
    if not usable.any():
        return np.zeros(0), np.zeros(0), np.zeros(0)
    s = np.asarray(score, float)[usable]
    cw, cl = _cumulative(s, np.asarray(loss, float)[usable], np.ones(usable.sum()))
    order, ends = _tie_groups(s)
    return cw[0] / len(usable), cl[0] / cw[0], s[order][ends]


def coverage_at_risk(score, loss, usable, target: float, w=None) -> np.ndarray:
    """Largest coverage on this very curve with risk <= target. It looks at the answers: descriptive only."""
    usable = np.asarray(usable, bool)
    n = len(usable)
    w2 = np.atleast_2d(np.ones(n) if w is None else w)
    if usable.any():
        cw, cl = _cumulative(np.asarray(score, float)[usable], np.asarray(loss, float)[usable], w2[:, usable])
        best = np.where(cl <= target * cw + 1e-9, cw, 0).max(1)
    else:
        best = np.zeros(len(w2))
    out = best / w2.sum(1)
    return out if w is not None and np.ndim(w) == 2 else out[0]


# ------------------------------------------------------------------------------------------------ calibration
def reliability(conf, right, w=None, bins: int = 10) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Mean confidence, accuracy and weight in equal-mass bins. The bins are fixed on the unweighted data, and items
    with the same confidence always share a bin."""
    conf, right = np.asarray(conf, float), np.asarray(right, float)
    w2 = np.atleast_2d(np.ones(len(conf)) if w is None else w)
    edges = np.unique([g[-1] for g in np.array_split(np.sort(conf), min(bins, len(conf)))])
    b = np.searchsorted(edges, conf, side="left")
    member = np.zeros((len(conf), len(edges)))
    member[np.arange(len(conf)), b] = 1
    mass = w2 @ member
    safe = np.where(mass > 0, mass, 1)
    return (w2 * conf) @ member / safe, (w2 * right) @ member / safe, mass


def ece(conf, right, w=None, bins: int = 10) -> np.ndarray:
    """Expected calibration error: mean |confidence - accuracy| over equal-mass bins."""
    if not len(conf):
        return np.full(len(np.atleast_2d(w)), np.nan) if w is not None and np.ndim(w) == 2 else np.float64(np.nan)
    c, a, mass = reliability(conf, right, w, bins)
    out = (np.abs(c - a) * mass).sum(1) / np.maximum(mass.sum(1), 1e-12)
    return out if w is not None and np.ndim(w) == 2 else out[0]


def ece_dude(conf, right) -> float:
    """ECE exactly as the DUDE competition computes it: up to 100 equal-mass bins, each compared by its upper edge.

    Follows github.com/Jordy-VL/DUDEeval and huggingface.co/spaces/jordyvl/ece. Kept only to report the official
    number; the upper edge overstates confidence, so `ece` above is the one we read."""
    conf, right = np.asarray(conf, np.float32), np.asarray(right, int)
    if len(set(conf.tolist())) == 1:
        edges = np.linspace(0, 1, min(len(conf) - 1, 100) + 1)
    else:
        parts = np.array_split(np.sort(conf), min(len(conf) - 1, 100))
        edges = np.array(sorted({float(p[-1]) for p in parts} | {1.0}))
    first = 1 if edges[0] <= 0 else 0
    b = np.digitize(conf, edges) - first  # a value equal to an edge goes to the bin above it, as in the official code
    b[conf >= edges[-1]] = len(edges) - 1 - first
    upper = edges[first:]
    total = sum(abs(right[b == i].mean() - upper[i]) * (b == i).sum() for i in np.unique(b))
    return float(total / len(conf))
