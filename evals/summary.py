"""Every reported number for one system, with numerator, denominator and a 95% interval over source documents."""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from . import config, metrics as M
from .frame import Frame, Output


@dataclass
class Stat:
    value: float | None        # None = undefined, for example a risk when nothing was accepted
    lo: float | None = None
    hi: float | None = None
    num: float | None = None
    den: float | None = None
    how: str = "bootstrap"


def _f(x) -> float | None:
    return float(x) if np.isfinite(x) else None


def error_kinds(f: Frame, o: Output, among: np.ndarray | None = None) -> dict[str, float]:
    """The wrong accepts by kind; every one has exactly one. And, apart from them, the right accepts that only the strict definition counts."""
    on = o.accept if among is None else o.accept & among
    return {"misread": float((on & f.present & ~o.right).sum()), "not_printed": float((on & ~f.present).sum()),
            "printed_mistake": float((on & f.present & o.right & ~o.safe).sum()), "only_strict": float((on & o.safe & ~o.strict).sum())}


class Scorer:
    """Holds one set of resampled documents, shared by all systems so that differences are paired."""

    def __init__(self, frame: Frame, samples: int = M.SAMPLES, seed: int = 0):
        self.f = frame
        self.g, self.n = M.groups(frame.group)
        self.exportable = frame.exportable
        self.w = M.doc_weights(self.n, samples, seed)          # over groups
        self.one = np.ones((1, self.n))
        self.d, self.n_docs = frame.page_of, len(frame.pages)
        first = np.unique(self.d, return_index=True)[1]
        self.doc_group = self.g[first]                         # group of each page

    # ---- helpers
    def _sum(self, mask) -> np.ndarray:
        return np.bincount(self.g, np.asarray(mask, float), self.n)

    def _docsum(self, mask) -> np.ndarray:
        """Pages for which `mask` holds, counted per group."""
        return np.bincount(self.doc_group, np.asarray(mask, float), self.n)

    def ratio(self, num, den, share: bool = True) -> tuple[Stat, np.ndarray]:
        """`share` is False when `num` can be negative, as in a difference."""
        num, den = (np.asarray(x, float) if len(x) == self.n else self._sum(x) for x in (num, den))
        boot = M.ratio(num, den, self.w)
        s = Stat(_f(M.ratio(num, den, self.one)[0]), *(M.interval(boot) or (None, None)), float(num.sum()), float(den.sum()))
        docs = int((den > 0).sum())
        if share and s.lo is not None and s.lo == s.hi and s.value in (0.0, 1.0) and docs:   # all or nothing: resampling shows no spread
            edge = 0.05 ** (1 / docs)
            s.lo, s.hi = (0.0, 1 - edge) if s.value == 0 else (edge, 1.0)
            s.how = "one-sided 95% exact bound over source documents"
        return s, boot

    def risk(self, bad, accept, domain=None) -> tuple[Stat, np.ndarray]:
        """A rate of errors among accepted fields. Its upper limit always comes from the finite-sample test when no
        error was seen: a bootstrap of zeros would say [0, 0]. `domain` is the part of the test set in question."""
        s, boot = self.ratio(bad & accept, accept)
        if s.den == 0:
            return Stat(None, num=0, den=0, how="undefined: nothing accepted"), boot
        if s.num == 0:
            s.lo, s.hi, s.how = 0.0, self.bound(bad, accept, 0.05, domain), "one-sided 95% finite-sample bound"
        return s, boot

    def bound(self, bad, accept, alpha=0.05, domain=None) -> float:
        """Versions of one bill count as one bill, by their average, as in `pakka.trust`."""
        inside = np.ones(len(self.f), bool) if domain is None else np.asarray(domain, bool)
        per_page = np.bincount(self.d, inside, self.n_docs)
        pages = np.bincount(self.doc_group, per_page > 0, self.n)
        k = self.f.k if domain is None else int(per_page.max(initial=1))
        some = np.maximum(pages, 1)
        return M.upper_bound(self._sum(accept) / some, self._sum(bad & accept) / some, k, alpha)

    # ---- the table
    def score(self, o: Output) -> tuple[dict[str, Stat], dict[str, np.ndarray]]:
        f, everything = self.f, np.ones(len(self.f), bool)
        out, boot = {}, {}

        def put(name, pair):
            out[name], boot[name] = pair

        wrong, strict = ~o.safe, ~o.strict           # the two definitions of an error, see config.ERRORS
        put("coverage", self.ratio(o.accept, everything))
        put("useful_coverage", self.ratio(o.accept & o.strict, self.exportable))
        put("wrong_rate", self.risk(wrong, o.accept))
        put("strict_rate", self.risk(strict, o.accept))
        put("silent_error_rate", self.risk(~o.right, o.accept))
        out |= {name: Stat(None, num=n, den=float(o.accept.sum()), how="count") for name, n in error_kinds(f, o).items()}
        put("review_share", self.ratio(o.review, everything))
        put("abstain_share", self.ratio(o.abstain, everything))
        put("correct_abstentions", self.ratio(o.abstain & ~f.present, ~f.present))
        put("abstentions_right", self.ratio(o.abstain & ~f.present, o.abstain))
        put("false_abstentions", self.ratio(o.abstain & f.present, f.present))
        reviewed = np.bincount(self.d, o.review, self.n_docs) > 0
        flawed = np.bincount(self.d, (o.accept & wrong) | (o.abstain & f.present), self.n_docs) > 0
        put("straight_through", self.ratio(self._docsum(~reviewed), self._docsum(np.ones(self.n_docs))))
        put("straight_through_and_right",
            self.ratio(self._docsum(~reviewed & ~flawed), self._docsum(np.ones(self.n_docs))))
        w = self.w[:, self.g]
        # A field the system never offers counts as an error at the end of the curve, so abstaining cannot improve it.
        rank, loss = np.where(o.offered, np.nan_to_num(o.p, nan=0.0), -1.0), np.where(o.offered, wrong, True)
        put("aurc", self._curve(lambda w: M.aurc(rank, loss, w), w))
        ok = o.offered & np.isfinite(o.p)
        put("ece", self._curve(lambda w: M.ece(o.p[ok], o.safe[ok], w[..., ok]), w))
        for t in config.SHARES:
            for name, bad in (("oracle", wrong), ("strict_oracle", strict)):
                put(f"{name}_coverage_at_{100 * t:g}%", self._curve(lambda w, t=t, bad=bad: M.coverage_at_risk(rank, bad, o.offered, t, w), w))
        for name, bad in (("wrong_upper_bound", wrong), ("strict_upper_bound", strict)):
            out[name] = Stat(self.bound(bad, o.accept) if o.accept.any() else None, num=float((o.accept & bad).sum()), den=float(o.accept.sum()),
                             how="one-sided 95%, any dependence inside a document")
        for name in ("calls", "tokens_in", "tokens_out", "seconds"):
            per = [sum(f.cost.get(p.doc_id, {}).get(s, {}).get(name, 0) for s in o.stages) for p in f.pages]
            out[f"{name}_per_page"] = Stat(float(np.mean(per)) if f.cost else None, how="mean over pages")
        return out, boot

    def _curve(self, fn, w) -> tuple[Stat, np.ndarray]:
        boot = fn(w)
        ci = M.interval(boot) or (None, None)
        return Stat(_f(fn(np.ones((1, len(self.f))))[0]), *ci), boot


def difference(a: tuple[dict, dict], b: tuple[dict, dict], name: str) -> Stat:
    """a minus b on the same resampled documents."""
    x, y = a[0][name].value, b[0][name].value
    if x is None or y is None:
        return Stat(None, how="undefined in one of the two")
    return Stat(x - y, *(M.interval(a[1][name] - b[1][name]) or (None, None)), how="paired bootstrap")


def plain(stats: dict[str, Stat]) -> dict[str, dict]:
    return {k: asdict(v) for k, v in stats.items()}
