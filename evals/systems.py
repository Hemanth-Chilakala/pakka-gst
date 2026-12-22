"""The systems that are compared.

Trust ranking: the same Patram answers, ranked by different signals. All of them, baselines included, go through the same
code in `pakka.trust`: weights and candidate thresholds from `fit`, one test on `calibrate`, one use on `test`.
End to end: different ways of asking, with their extra calls shown.
"""
from __future__ import annotations

import numpy as np

from pakka.trust import SYSTEMS, Policy, System, certify, fit, freeze, plan_thresholds, without
from pakka.trust.model import answered, vetoes

from . import config
from .frame import Frame, Output

PRIMARY_BASELINE, OURS = "token_rules", "ours"
TRUST = ("token", "agreement", "rules", "token_rules", "ours_no_crop", "ours")
END_TO_END = ("accept_all", "native", "ours_no_crop", "ours")
ABLATIONS = ("belief", "agreement", "evidence", "rules", "crop", "quality")
LABELS = {
    "accept_all": "Accept everything", "native": "Patram's own abstention", "token": "Token probability",
    "agreement": "Agreement of two reads", "rules": "Rules only", "token_rules": "Token probability + rules",
    "ours_no_crop": "Pakka without crop re-read", "ours": "Pakka", "tesseract": "Tesseract + field rules (not Patram)",
    **{f"ours_without_{g}": f"Pakka without {t}" for g, t in
       (("belief", "token beliefs"), ("agreement", "second read"), ("evidence", "label evidence"), ("rules", "rules"),
        ("crop", "crop re-read (refitted)"), ("quality", "image quality"))},
}


def has_signals(system: System, f: Frame) -> bool:
    """False when none of its signals ever differs on this benchmark (for example GST rules on DUDE)."""
    seen: dict[str, set] = {}
    for r in f.rows:
        for name in system.features:
            seen.setdefault(name, set()).add(round(x, 6) if (x := getattr(r, system.stage).signals.get(name)) == x
                                             and x is not None else None)
    return any(len(v) > 1 for v in seen.values())


def learn(system: System, f_fit: Frame, f_cal: Frame, target: float = config.TARGET) -> tuple[Policy, object]:
    """The one recipe for every system. If nothing certifies, all systems alike use the loosest planned threshold with at
    most `target` unsafe accepts on `calibrate`; that is a point estimate and is reported as not certified."""
    model = fit(f_fit.rows, system)
    plan = plan_thresholds(model, f_fit.rows, target=target, k=f_fit.k)
    cert = certify(model, plan, f_cal.rows)
    policy = freeze(model, plan, cert, f_cal.rows)
    if not cert.passed:
        score = model.score(f_cal.rows)
        free = np.array([answered(r, system) and not vetoes(r, system) for r in f_cal.rows], bool)
        unsafe = np.array([not (r.safe if system.stage == "after" else r.safe_before) for r in f_cal.rows], bool)
        for t in sorted(plan.thresholds):
            a = free & (score >= t)
            if a.any() and (a & unsafe).sum() <= target * a.sum():
                policy.threshold = t
                break
        policy.note = "empirical, not certified" if policy.threshold is not None else "no threshold meets the target"
    return policy, cert


def apply(policy: Policy, f: Frame) -> Output:
    system, reading = policy.model.system, policy.model.system.stage
    has = f.has[reading] & ~np.array([r.abstained for r in f.rows], bool)
    free = np.array([not vetoes(r, system) for r in f.rows], bool)
    score = policy.model.score(f.rows)
    accept = has & free & (score >= policy.threshold) if policy.threshold is not None else np.zeros(len(f), bool)
    abstain = np.array([r.abstained for r in f.rows], bool)
    right = f.right[reading] & has
    p = np.where(has, policy.trust(f.rows), np.nan)
    return Output(system.name, has & free, accept, abstain, right, right & f.exportable, p, policy.threshold,
                  policy.certified, policy.note, ("page", "crop") if system.stage == "after" else ("page",), policy)


def wanted(names=TRUST, ablations: bool = True) -> list[System]:
    return [SYSTEMS[n] for n in names] + ([without(g) for g in ABLATIONS] if ablations else [])


def run_one(system: System, f_fit: Frame, f_cal: Frame, tests: list[Frame]) -> list[Output] | None:
    """Fit and freeze once, then score each test frame. None when the benchmark gives this system no signal."""
    if not has_signals(system, f_fit):
        return None
    policy, _ = learn(system, f_fit, f_cal)
    return [apply(policy, t) for t in tests]


def trust_systems(frames: dict[str, Frame], names=TRUST, ablations: bool = True) -> dict[str, Output]:
    done = {s.name: run_one(s, frames["fit"], frames["calibrate"], [frames["test"]]) for s in wanted(names, ablations)}
    return {k: v[0] for k, v in done.items() if v}


def accept_everything(f: Frame, reading: str = "before", name: str = "accept_all", p: np.ndarray | None = None) -> Output:
    """Every value is used as it is. Broken output still goes to a person: there is no value to accept."""
    has = f.has[reading]
    if reading == "native":
        broken = np.array([bool(f.cost.get(f.pages[i].doc_id, {}).get("native_error")) for i in f.page_of], bool)
        stages = ("native",)
    else:
        broken, stages = np.array([not r.abstained and r.before.value is None for r in f.rows], bool), ("page",)
        has = has & ~np.array([r.abstained for r in f.rows], bool)
    right = f.right[reading] & has
    return Output(name, has, has, ~has & ~broken, right, right & f.exportable,
                  np.where(has, 1.0 if p is None else p, np.nan), None, None, "no threshold", stages)
