"""Which version of Pakka decides, in plain words, and the 'Only accept proven values' switch.

The switch starts where the loaded policy stands: off for a SIGNAL policy, on for a GATE policy. Turning it on over a SIGNAL
policy gives the proven-values-only policy that was frozen and tested beside it, or, without that file, `Policy.with_mode(GATE)`,
which was never measured. A GATE policy cannot be loosened.

Test figures are read from results/gst.json and shown only for exactly the policy and setup that they were measured with.

`kind` and `state` are codes. The page translates them; `LABELS` and `STATES` hold the English text for the API and the command line.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from pakka.trust.model import GATE, SIGNAL, Policy, by_signal

DEFAULT_PLAN = Path(__file__).resolve().parent.parent / "evals" / "frozen_plan.json"
RESULTS = Path(__file__).resolve().parent.parent / "results"
RESULTS_FILE = RESULTS / "gst.json"
DEFAULT_POLICY = RESULTS / "policies" / "gst_ours.json"
PROVEN_POLICY = "gst_ours_gate.json"        # lies beside the main policy

LABELS = {
    "main": "Main version, weights set on development bills",
    "gate": "Version that requires supporting evidence, weights set on development bills",
    "strict": "Stricter version: requires supporting evidence",
    "hand": "Starting version, weights set by hand",
    "custom": "Another version, not the one in the evaluation plan",
    "simulated": "Sample data, no version of Pakka decided",
    "stored": "Stored results, version not recorded",
}
RELEASE_2 = "Version 2 (Patram with our adapter). "          # before the label; version 1 has nothing there
STATES = {
    "certified": "Tested on separate bills",
    "not_confirmed": "Error limit not confirmed on separate bills",
    "fit_only": "Not yet tested on separate bills",
    "changed": "Set up differently from the tested version",
    "strict": "Not the main evaluated version",
    "untested": "Never tested",
    "": "",
}
SWITCH_NOTES = {
    "strict": (
        "Stricter version is on: only values with positive proof are accepted, so more fields come to you. "
        "This is not the main evaluated version. It applies to bills read from now on; bills already read keep their decisions."
    ),
    "stored": "Cannot be changed here: these decisions are stored.",
    "fixed": "Always on in this version.",
    "": "",
}


@dataclass(frozen=True)
class VersionInfo:
    kind: str
    state: str
    technical: str
    measured: dict[str, Any] | None = None      # its figures on the test bills, from `measured_for`
    release: int = 1                            # version 1 or 2 of Pakka

    @property
    def label(self) -> str:
        return (RELEASE_2 if self.release == 2 else "") + LABELS.get(self.kind, "")

    def as_state(self) -> dict[str, Any]:
        return {
            "policy_kind": self.kind,
            "policy_state": self.state,
            "policy_note": self.label or self.kind,
            "policy_release": self.release,
            "policy_technical": self.technical,
            "calibrated": self.state == "certified",
            "calibration_note": STATES.get(self.state, self.state),
            "measured": self.measured,
        }

    def as_meta(self) -> dict[str, Any]:
        meta = {"policy_kind": self.kind, "policy_state": self.state, "policy_version": self.technical}
        if self.release != 1:
            meta["policy_release"] = self.release
        return {**meta, "policy_measured": self.measured} if self.measured else meta

    @property
    def summary(self) -> str:
        """One line for the command line."""
        m = self.measured
        tested = (f"On {m['bills']} test bills with new layouts: {m['accepted']}% of values accepted, {m['wrong']}% of those wrong"
                  if m else STATES.get(self.state, self.state))
        return ". ".join(x for x in (self.label or self.kind, tested) if x) + f". [{self.technical}]"


def load_plan(path: str | Path | None = None) -> dict[str, Any] | None:
    """The frozen evaluation plan. A plan that was asked for and cannot be read is an error; a missing default one is None."""
    target = Path(path) if path is not None else DEFAULT_PLAN
    if path is None and not target.is_file():
        return None
    if not target.is_file():
        raise FileNotFoundError(f"Evaluation plan not found: {target}")
    try:
        plan = json.loads(target.read_text(encoding="utf-8"))
        plan["sets"]["gst"]["version"]["config"]
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"This file is not a Pakka evaluation plan: {target}") from exc
    return plan


def load_results(path: str | Path = RESULTS_FILE) -> dict[str, Any] | None:
    """The report of the scored run, or None where it is not there or cannot be read: then no figure is shown."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        return doc if doc["dataset"] == "gst" else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def measured_for(policy: Policy, entry: str | None, results: dict[str, Any] | None) -> dict[str, Any] | None:
    """The test figures of this very policy: a frozen system by content, at the threshold and with the verdict of the report."""
    def figures(name: str) -> tuple[str, str]:
        s = results["stats"][name]
        return tuple(f"{100 * s[k]['value']:.1f}" for k in ("coverage", "wrong_rate"))

    try:
        reported = results["policies"][entry]
        if policy.threshold is None or policy.certified != reported["certified"] or abs(reported["threshold"] - policy.threshold) > 1e-6:
            return None
        accepted, wrong = figures(entry)
        out = {"bills": int(results["sizes"]["test_groups"]), "accepted": accepted, "wrong": wrong}
        if entry == "ours" and results["policies"]["ours_gate"]["certified"]:
            out["proven_accepted"], out["proven_wrong"] = figures("ours_gate")
        return out
    except (KeyError, TypeError, ValueError):
        return None


def plan_name(policy: Policy, plan: dict[str, Any] | None) -> str | None:
    """Which system of this plan the policy is, or None."""
    return _plan_entry(policy, plan)


def load_proven(base: Policy, beside: Path, plan: dict[str, Any] | None) -> Policy | None:
    """The frozen proven-values-only policy that lies beside the main one, if both are the ones of the plan and made with the same setup."""
    path = beside.parent / PROVEN_POLICY
    if _plan_entry(base, plan) != "ours" or not path.is_file():
        return None
    proven = Policy.load(path, "gst")
    return proven if _plan_entry(proven, plan) == "ours_gate" and proven.setup == base.setup and proven.certified else None


def _plan_entry(policy: Policy, plan: dict[str, Any] | None) -> str | None:
    """Name of the frozen system that this policy is, compared by its content and not by its name."""
    system, model = policy.model.system, policy.model
    for name, e in ((plan or {}).get("sets", {}).get("gst", {}).get("systems") or {}).items():
        if (
            e
            and (e["stage"], list(e["signals"]), list(e["vetoes"])) == (system.stage, list(system.features), list(system.blocks))
            and list(e["weights"]) == list(model.weights)
            and e["target"] == policy.target
            and policy.threshold in {None, *e["thresholds"], *e["candidates"]}
        ):
            return name
    return None


def technical_name(policy: Policy, adopt_crop: bool) -> str:
    mode = "SIGNAL" if by_signal(policy.model.system) else "GATE"
    status = "certified" if policy.certified else (policy.note or "not certified")
    return f"{mode} (gate {policy.gate}, {'ADOPT' if adopt_crop else 'NO-ADOPT'}, {status})"


def describe(base: Policy, *, setup: dict[str, Any], plan: dict[str, Any] | None = None, strict: bool = False, setup_ok: bool = True,
             results: dict[str, Any] | None = None, release: int = 1) -> VersionInfo:
    """`base`: the policy as loaded. `setup`: `pakka.pipeline.setup_of` of this run. `setup_ok`: False when the run is known to differ from the plan."""
    used = (base.with_mode(GATE) if strict else base).check("gst").under(setup)
    technical = technical_name(used, bool(setup.get("adopt_crop")))
    if strict and by_signal(base.model.system):
        return VersionInfo("strict", "strict", technical, release=release)
    entry = _plan_entry(base, plan)
    kind = {"ours": "main", "ours_gate": "gate"}.get(entry or "", "hand" if base.task is None and base.plan is None else "custom")
    if kind == "hand":
        state = "untested"
    elif not setup_ok or (base.setup is not None and base.setup != setup):
        state = "changed"
    elif used.certified:
        state = "certified"
    elif base.certified:
        state = "changed"
    elif base.certificate is not None:
        state = "not_confirmed"
    else:
        state = "fit_only"
    measured = measured_for(base, entry, results) if state == "certified" or release == 2 and state == "not_confirmed" else None
    return VersionInfo("strict" if strict else kind, state, technical, measured, release)


@dataclass(frozen=True)
class PolicySelection:
    policy: Policy
    only_proven: bool
    locked: bool            # the switch cannot change anything
    code: str               # key of SWITCH_NOTES

    @property
    def note(self) -> str:
        return SWITCH_NOTES[self.code]


def select_policy(base: Policy, only_proven: bool | None = None, proven: Policy | None = None) -> PolicySelection:
    """`only_proven=None`: the position of the loaded policy. `proven`: the tested policy for the switch, from `load_proven`."""
    if not by_signal(base.model.system):
        if "proof" in base.model.system.blocks:
            return PolicySelection(base, True, True, "fixed")
        return PolicySelection(base, False, True, "")
    if only_proven:
        return PolicySelection(proven or base.with_mode(GATE), True, False, "strict")
    return PolicySelection(base.with_mode(SIGNAL), False, False, "")


def stored_version(doc: dict[str, Any]) -> VersionInfo:
    """The version that made a stored result. Results written before `policy_kind` existed only carry the technical name."""
    meta = doc.get("meta") or {}
    technical = str(meta.get("policy_version") or doc.get("policy") or "")
    if doc.get("simulated"):
        return VersionInfo("simulated", "", technical)
    if meta.get("policy_kind"):
        return VersionInfo(str(meta["policy_kind"]), str(meta.get("policy_state") or ""), technical, meta.get("policy_measured"), int(meta.get("policy_release") or 1))
    kind = {"SIGNAL": "main", "GATE": "gate"}.get(str(meta.get("policy_mode")))
    if kind is None:
        return VersionInfo("stored", "", technical)
    state = "certified" if meta.get("policy_certified") else "fit_only" if "fitted on fit" in technical else "not_confirmed"
    return VersionInfo(kind, state, technical)


def stored_state(bills: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """The part of the app state that describes stored decisions. The switch shows how they were made and cannot be moved."""
    info = next((stored_version(b) for b in bills), VersionInfo("stored", "", ""))
    known = info.kind in ("main", "gate", "strict")
    return {
        **info.as_state(),
        "only_proven": info.kind in ("gate", "strict"),
        "only_proven_available": known,
        "only_proven_locked": True,
        "only_proven_code": "stored" if known else "",
        "only_proven_note": SWITCH_NOTES["stored"] if known else "",
        "ocr_engines": [],
        "ocr_warning": "",
    }
