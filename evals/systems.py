"""The systems that are compared.

Trust ranking: the same Patram answers, ranked by different signals. All of them, baselines included, go through the same
code in `pakka.trust`: weights and candidate thresholds from `fit`, one test on `calibrate`, one use on `test`.
End to end: different ways of asking, with their extra calls shown.
"""
from __future__ import annotations

import json
from dataclasses import asdict, replace

import numpy as np

from pakka.trust import SYSTEMS, Plan, Policy, System, TrustModel, certify, fit, freeze, plan_thresholds, without
from pakka.trust.model import answered, cluster_of, out_of_fold, vetoes

from . import config, protocol
from .frame import Frame, Output
from .truth import IntegrityError

PRIMARY_BASELINE, OURS = "token_rules", "ours"
TRUST = ("token", "agreement", "rules", "token_rules", "token_rules_min", "ours_no_crop", "ours")
END_TO_END = ("accept_all", "native", "ours_no_crop", "ours")
ABLATIONS = ("belief", "agreement", "evidence", "rules", "crop", "quality")
LABELS = {
    "accept_all": "Accept everything", "native": "Patram's own abstention", "token": "Token probability",
    "agreement": "Agreement of two reads", "rules": "Rules only", "token_rules": "Token probability + rules",
    "token_rules_min": "... with the weakest token only",
    "ours_no_crop": "Pakka without crop re-read", "ours": "Pakka", "ours_open": "Pakka without its defence", "tesseract": "Tesseract + field rules (not Patram)",
    **{f"ours_without_{g}": f"Pakka without {t}" for g, t in
       (("belief", "token beliefs"), ("agreement", "second read"), ("evidence", "label evidence"), ("rules", "rules"),
        ("crop", "crop re-read (refitted)"), ("quality", "image quality"))},
}


def has_signals(system: System, f: Frame) -> bool:
    """False when none of its signals ever differs between answers on this benchmark (for example GST rules on DUDE)."""
    seen: dict[str, set] = {}
    for r in f.rows:
        if not answered(r, system):
            continue
        for name in system.features:
            seen.setdefault(name, set()).add(round(x, 6) if (x := getattr(r, system.stage).signals.get(name)) == x
                                             and x is not None else None)
    return any(len(v) > 1 for v in seen.values())


def gated(system: System, gate: str) -> System:
    """The same system with the chosen version of the proof gate. Systems without a proof gate stay as they are."""
    return replace(system, blocks=tuple(gate if b == "proof" else b for b in system.blocks))


def choose_proof(f_fit: Frame, target: float = config.TARGET) -> dict | None:
    """Which version of the proof gate this set uses, by the rule in docs/DATA.md. None where there is no choice."""
    if f_fit.dataset not in config.PROOF:
        return None
    strict, loose = config.PROOF[f_fit.dataset]
    system = SYSTEMS[OURS]
    rows = [r for r in f_fit.rows if answered(r, system)]
    if not any("proof" in r.after.blocks for r in rows):
        raise IntegrityError(f"{f_fit.dataset}: the stored signals say nothing about proof. Collect them again with the current code.")
    score = np.round(out_of_fold(system, rows, fit(rows, system).ridge), 6)       # the gate is a veto, so both versions share the weights
    unsafe, out = np.array([not r.safe for r in rows], bool), {}
    for name, gate in ((strict, "proof"), (loose, "proof_loose")):
        free = np.array([not vetoes(r, gated(system, gate)) for r in rows], bool)
        n = bad = 0
        for t in np.unique(score[free]):                                         # loosest first
            on = free & (score >= t)
            if unsafe[on].sum() <= target * on.sum() + 1e-9:
                n, bad = int(on.sum()), int(unsafe[on].sum())
                break
        out[name] = {"gate": gate, "accepted": n, "unsafe": bad, "requested": len(f_fit), "coverage": n / len(f_fit)}
    better = out[loose]["coverage"] - out[strict]["coverage"] >= config.PROOF_MARGIN - 1e-9
    return {"versions": out, "chosen": loose if better else strict, "gate": "proof_loose" if better else "proof"}


def propose(system: System, f_fit: Frame, target: float = config.TARGET) -> dict | None:
    """Everything that the fit split decides, as plain data. None when the benchmark gives this system no signal."""
    if not has_signals(system, f_fit):
        return None
    model = fit(f_fit.rows, system)
    plan = plan_thresholds(model, f_fit.rows, target=target, k=f_fit.k)
    return json.loads(json.dumps({"stage": system.stage, "signals": system.features, "vetoes": system.blocks,
                                  "weights": model.weights, "ridge": model.ridge, **asdict(plan)}))


def learn(system: System, frozen: dict, f_fit: Frame, f_cal: Frame) -> Policy:
    """The one recipe for every system: test the frozen thresholds on `calibrate`. If none passes, `freeze` gives all systems
    alike the loosest candidate whose unsafe share there is within the target, labelled "empirical, not certified"."""
    model = TrustModel(system, frozen["weights"], frozen["ridge"], frozenset(cluster_of(r) for r in f_fit.rows))
    plan = Plan(**{k: tuple(v) if isinstance(v, list) else v for k, v in frozen.items() if k in Plan.__dataclass_fields__})
    return freeze(model, plan, certify(model, plan, f_cal.rows), f_cal.rows)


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


def wanted(names=TRUST, ablations: bool = True, gate: str = "proof") -> list[System]:
    return [gated(s, gate) for s in [SYSTEMS[n] for n in names] + ([without(g) for g in ABLATIONS] if ablations else [])]


def run_one(system: System, f_fit: Frame, f_cal: Frame, tests: list[Frame], frozen: dict[str, dict | None] | None = None) -> list[Output] | None:
    """Certify once, then score each test frame. With `frozen`, the plan recomputed here must be the frozen one, and the frozen one is used."""
    entry = propose(system, f_fit)
    if frozen is not None:
        protocol.compare(f"{f_fit.dataset}, {system.name}", frozen.get(system.name), entry)
        entry = frozen.get(system.name)
    if entry is None:
        return None
    policy = learn(system, entry, f_fit, f_cal)
    return [apply(policy, t) for t in tests]


def trust_systems(frames: dict[str, Frame], names=TRUST, ablations: bool = True) -> dict[str, Output]:
    done = {s.name: run_one(s, frames["fit"], frames["calibrate"], [frames["test"]]) for s in wanted(names, ablations)}
    return {k: v[0] for k, v in done.items() if v}


def accept_everything(f: Frame, reading: str = "before", name: str = "accept_all", p: np.ndarray | None = None) -> Output:
    """Every value is used as it is. A failed output goes to a person here too: it is a failure, not a value."""
    failed, has = f.failed[reading], f.has[reading]
    if reading != "native":
        has = has & ~np.array([r.abstained for r in f.rows], bool)
    right = f.right[reading] & has
    return Output(name, has, has, ~has & ~failed, right, right & f.exportable, np.where(has, 1.0 if p is None else p, np.nan),
                  None, None, "no threshold", ("native",) if reading == "native" else ("page",))
