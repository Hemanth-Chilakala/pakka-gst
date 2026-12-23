"""The systems that are compared.

Trust ranking: the same Patram answers, ranked by different signals. All of them, baselines included, go through the same
code in `pakka.trust`: weights and candidate thresholds from `fit`, one test on `calibrate`, one use on `test`.
End to end: different ways of asking, with their extra calls shown.
"""
from __future__ import annotations

import json
from dataclasses import asdict, replace

import numpy as np

from pakka.pipeline import Config, setup_of
from pakka.trust import SYSTEMS, Certificate, Plan, Policy, System, TrustModel, certify, fit, freeze, plan_thresholds, without
from pakka.trust.model import FEATURES, answered, cluster_of, out_of_fold, vetoes

from . import config, ocr, protocol
from .frame import Frame, Output

PRIMARY_BASELINE, OURS = "token_rules", "ours"
OTHER = {"proof": "ours_gate", "signal": "ours_signal"}        # the gate that was not chosen on fit runs as a system of its own, so both are always shown
TRUST = ("token", "agreement", "rules", "token_rules", "token_rules_min", "ours_no_crop", "ours")
SHOWN = (*TRUST[:-1], *OTHER.values(), "ours")
END_TO_END = ("accept_all", "native", "token", "token_rules", "ours_no_crop", *OTHER.values(), "ours")
ABLATIONS = ("belief", "agreement", "evidence", "rules", "crop", "quality", "proof")
LABELS = {
    "accept_all": "Accept everything", "native": "Patram's own abstention", "token": "Token probability",
    "agreement": "Agreement of two reads", "rules": "Rules only", "token_rules": "Token probability + rules",
    "token_rules_min": "... with the weakest token only",
    "ours_no_crop": "Pakka without crop re-read", "ours": "Pakka", "ours_open": "Pakka without its defence", "tesseract": "Tesseract + field rules (not Patram)",
    "ours_gate": "Pakka with GATE", "ours_signal": "Pakka with SIGNAL",
    **{f"ours_without_{g}": f"Pakka without {t}" for g, t in
       (("belief", "token beliefs"), ("agreement", "the agreement signal"), ("evidence", "label evidence"), ("rules", "rules"),
        ("crop", "crop re-read (refitted)"), ("quality", "image quality"), ("proof", "the proof gate"))},
}


def reads(system: System, dataset: str) -> tuple[str, ...]:
    """The model calls behind a system's decision. The rules need the second read wherever they check sums: on bills it gives the tax rates and the
    other amounts of the page, on receipts the lines that belong into the sum, such as a rounding. So `rules` and `token_rules` are two-read systems
    there. On questions they use the first answer only."""
    used = {FEATURES[f].group for f in system.features} | set(system.blocks)
    second = used & {"agreement", "against", "evidence", "injection", "proof", "proof_loose"} or "rules" in used and dataset != "dude"
    return ("page", *["second"] * bool(second), *["crop"] * (system.stage == "after"))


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
    """The same system with the chosen version of the proof gate. Systems without a proof gate stay as they are.

    "proof" and "proof_loose": a veto, and no proof signal in the score. "signal": no veto, and the signals of the group "proof" are in the score."""
    if "proof" not in system.blocks:
        return system
    if gate == "signal":
        return replace(system, blocks=tuple(b for b in system.blocks if b != "proof"))
    return replace(system, blocks=tuple(gate if b == "proof" else b for b in system.blocks), features=tuple(x for x in system.features if FEATURES[x].group != "proof"))


TASKS = {"gst": "gst", "dude": "qa", "cord": "receipts"}      # what a policy is for. Names do not tell: here the answers of DUDE carry the id of their question


def versions(f: Frame) -> dict[str, tuple[Frame, str]]:
    """Version -> its rows and its proof veto, the strict one first. Empty where there is no choice."""
    if f.dataset not in config.VERSIONS:
        return {}
    strict, loose = config.VERSIONS[f.dataset]
    if f.dataset == "gst":                           # four: what a missing proof does, and whether another reading may replace the first one
        kept = f.kept if f.kept is not None else f
        return {f"{g}, {crop}": (rows, gate) for crop, rows in ((strict, kept), (loose, f)) for g, gate in zip(config.GATES["gst"], ("proof", "signal"))}
    return {strict: (f, "proof"), loose: (f, "proof_loose")}


def as_chosen(f: Frame, pick: dict | None) -> Frame:
    """The rows of the chosen version. The challenge set follows the choice made on the GST set."""
    return f.kept if pick and pick.get("config", {}).get("adopt_crop") is False and f.kept is not None else f


def loosest(score: np.ndarray, free: np.ndarray, wrong: np.ndarray, target: float) -> float | None:
    """The loosest threshold with at most `target` wrong among the accepted, or None."""
    for t in np.unique(score[free]):
        on = free & (score >= t)
        if wrong[on].sum() <= target * on.sum() + 1e-9:
            return float(t)
    return None


def cross_validated(system: System, f: Frame) -> tuple[list, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(rows with a value, their scores from models that did not see their document, no veto, wrong, unsafe by the strict definition)"""
    at = [i for i, r in enumerate(f.rows) if answered(r, system)]
    rows = [f.rows[i] for i in at]
    safe = "safe" if system.stage == "after" else "safe_before"
    wrong = np.array([not getattr(r, safe) for r in rows], bool)
    return (rows, np.round(out_of_fold(system, rows, fit(rows, system).ridge), 6), np.array([not vetoes(r, system) for r in rows], bool),
            wrong, wrong | ~f.legible[at])


def choose_version(f_fit: Frame, target: float = config.TARGET) -> dict | None:
    """Which version this set uses, by the rule in docs/DATA.md. None where there is no choice. On GST: the gate first, with KEEP, then the crop
    rule with the chosen gate."""
    out, done = {}, {}
    for name, (f, gate) in versions(f_fit).items():
        if (id(f), gate) in done:                    # nothing was replaced: KEEP and ADOPT are the same rows
            out[name] = dict(out[done[id(f), gate]])
            continue
        done[id(f), gate] = name
        _, score, free, wrong, strict = cross_validated(gated(SYSTEMS[OURS], gate), f)
        t = loosest(score, free, wrong, target)
        on = free & (score >= t) if t is not None else np.zeros(len(score), bool)
        out[name] = {"gate": gate, "accepted": int(on.sum()), "wrong": int(wrong[on].sum()), "strict": int(strict[on].sum()), "requested": len(f), "coverage": float(on.sum() / len(f))}
    if not out:
        return None
    steps = []

    def step(strict: str, loose: str) -> str:
        better = out[loose]["coverage"] - out[strict]["coverage"] >= config.VERSION_MARGIN - 1e-9
        steps.append({"strict": strict, "loose": loose, "chosen": loose if better else strict})
        return steps[-1]["chosen"]

    if f_fit.dataset != "gst":
        chosen = step(*out)
        return {"versions": out, "steps": steps, "chosen": chosen, "gate": out[chosen]["gate"]}
    keep, adopt = config.VERSIONS["gst"]
    first = step(*(f"{g}, {keep}" for g in config.GATES["gst"]))
    chosen = step(first, first.replace(keep, adopt))
    gate = out[chosen]["gate"]
    return {"versions": out, "steps": steps, "chosen": chosen, "gate": gate, "other": "proof" if gate == "signal" else "signal",
            "config": {"adopt_crop": chosen.endswith(adopt)}}                                             # what the app has to run with


def propose(system: System, f_fit: Frame, target: float = config.TARGET) -> dict | None:
    """Everything that the fit split decides, as plain data. None when the benchmark gives this system no signal."""
    if not has_signals(system, f_fit):
        return None
    model = fit(f_fit.rows, system)
    plan = plan_thresholds(model, f_fit.rows, target=target, k=f_fit.k)
    return json.loads(json.dumps({"stage": system.stage, "signals": system.features, "vetoes": system.blocks,
                                  "weights": model.weights, "ridge": model.ridge, **asdict(plan)}))


def setup(dataset: str, pick: dict | None) -> dict | None:
    """How the rows behind the policy for bills were made. The pipeline shows a policy as certified only when it runs in exactly this way."""
    if dataset != "gst":
        return None
    return setup_of(Config(**(pick or {}).get("config", {})), ocr.witnesses(dataset, config.CACHE / "witness", live=False))


def learn(system: System, frozen: dict, f_fit: Frame, f_cal: Frame, made: dict | None = None) -> Policy:
    """The one recipe for every system: test the frozen thresholds on `calibrate`. If none passes, `freeze` gives all systems
    alike the loosest candidate whose share of wrong accepts there is within the target, labelled "empirical, not certified"."""
    model, plan = _frozen(system, frozen, f_fit)
    return freeze(model, plan, certify(model, plan, f_cal.rows), f_cal.rows, setup=made)


def strict_test(system: System, frozen: dict, f_fit: Frame, f_cal: Frame) -> Certificate:
    """The same weights, thresholds, order and bets, tested once more with the strict definition of an error. It never changes the policy."""
    model, plan = _frozen(system, frozen, f_fit)
    return certify(model, plan, f_cal.strict_rows())


def strict_verdict(o: Output) -> str:
    """Did the threshold in use pass under the strict definition too? A pass at a stricter threshold is no pass for this policy."""
    cert = o.strict_certificate
    if cert is None:
        return "not tested"
    if not cert.passed or o.threshold is None:
        return "failed"
    return "passed" if cert.threshold <= o.threshold else f"failed; it passed only down to {cert.threshold:.3f}"


def _frozen(system: System, frozen: dict, f_fit: Frame) -> tuple[TrustModel, Plan]:
    model = TrustModel(system, frozen["weights"], frozen["ridge"], frozenset(cluster_of(r) for r in f_fit.rows), TASKS.get(f_fit.dataset))
    plan = Plan(**{k: tuple(v) if isinstance(v, list) else v for k, v in frozen.items() if k in Plan.__dataclass_fields__})
    return model, plan


def apply(policy: Policy, f: Frame, strict: Certificate | None = None) -> Output:
    system, reading = policy.model.system, policy.model.system.stage
    has = f.has[reading]                              # another reading may have filled in what the first one left out
    free = np.array([not vetoes(r, system) for r in f.rows], bool)
    score = policy.model.score(f.rows)
    accept = has & free & (score >= policy.threshold) if policy.threshold is not None else np.zeros(len(f), bool)
    abstain = np.array([r.abstained for r in f.rows], bool) & ~has
    right = f.right[reading] & has
    p = np.where(has, policy.trust(f.rows), np.nan)
    return Output(system.name, has & free, accept, abstain, right, right & f.present & f.valid, p, policy.threshold,
                  policy.certified, policy.note, reads(system, f.dataset), policy, right & f.exportable, strict)


def wanted(names=TRUST, ablations: bool = True, gate: str = "proof", other: str | None = None) -> list[System]:
    """`other`: the gate that was not chosen; Pakka runs with it too, through the same recipe, under a name of its own."""
    return ([gated(s, gate) for s in [SYSTEMS[n] for n in names] + ([without(g) for g in ABLATIONS] if ablations else [])]
            + ([replace(gated(SYSTEMS[OURS], other), name=OTHER[other])] if other else []))


def run_one(system: System, f_fit: Frame, f_cal: Frame, tests: list[Frame], frozen: dict[str, dict | None] | None = None, made: dict | None = None) -> list[Output] | None:
    """Certify once, then score each test frame. `made`: see `setup`. With `frozen`, the plan recomputed here must be the frozen one, and the frozen one is used."""
    entry = propose(system, f_fit)
    if frozen is not None:
        protocol.compare(f"{f_fit.dataset}, {system.name}", frozen.get(system.name), entry)
        entry = frozen.get(system.name)
    if entry is None:
        return None
    policy, strict = learn(system, entry, f_fit, f_cal, made), strict_test(system, entry, f_fit, f_cal)
    return [apply(policy, t, strict) for t in tests]


def trust_systems(frames: dict[str, Frame], names=TRUST, ablations: bool = True) -> dict[str, Output]:
    done = {s.name: run_one(s, frames["fit"], frames["calibrate"], [frames["test"]]) for s in wanted(names, ablations)}
    return {k: v[0] for k, v in done.items() if v}


def accept_everything(f: Frame, reading: str = "before", name: str = "accept_all", p: np.ndarray | None = None) -> Output:
    """Every value is used as it is. A failed output goes to a person here too: it is a failure, not a value."""
    failed, has = f.failed[reading], f.has[reading]
    right = f.right[reading] & has
    return Output(name, has, has, ~has & ~failed, right, right & f.present & f.valid, np.where(has, 1.0 if p is None else p, np.nan),
                  None, None, "no threshold", ("native",) if reading == "native" else ("page",), strict=right & f.exportable)
