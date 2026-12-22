"""Adapter between the app's 'Only accept proven values' switch and pakka.trust.model policy modes.

`pakka.trust.model` exposes two policy modes via `Policy.with_mode(mode)`:
  - `GATE`:   only accept values that pass the positive-proof gate
  - `SIGNAL`: use proof as a continuous signal in the score (contradictions still veto)

When a loaded policy was fitted with `SIGNAL` (`by_signal(system)` is True), toggling the switch
calls `Policy.with_mode(GATE)` (adds the `"proof"` veto and marks the narrowed policy uncertified)
or `Policy.with_mode(SIGNAL)` (restores the fitted SIGNAL policy). A policy fitted with the `"proof"`
veto keeps that veto in both modes, and the adapter states this clearly.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PolicySelection:
    policy: Any
    only_proven: bool
    connected: bool
    mode_label: str
    note: str


def has_dual_policy_support() -> bool:
    """Return True when pakka.trust.model exposes GATE, SIGNAL, and Policy.with_mode."""
    try:
        from pakka.trust import model as trust_model
    except Exception:
        return False
    return (
        hasattr(trust_model, "GATE")
        and hasattr(trust_model, "SIGNAL")
        and hasattr(trust_model.Policy, "with_mode")
    )


def select_policy_for_mode(
    base_policy: Any,
    *,
    only_proven: bool = True,
    gate_policy: Any | None = None,
    signal_policy: Any | None = None,
) -> PolicySelection:
    """Select the policy matching the 'Only accept proven values' switch."""
    if gate_policy is not None and signal_policy is not None:
        chosen = gate_policy if only_proven else signal_policy
        label = "GATE (proven only)" if only_proven else "SIGNAL (score-based)"
        return PolicySelection(
            policy=chosen,
            only_proven=bool(only_proven),
            connected=True,
            mode_label=label,
            note=f"Policy mode: {label}.",
        )

    if has_dual_policy_support() and base_policy is not None and hasattr(base_policy, "with_mode"):
        from pakka.trust import model as trust_model

        target_kind = trust_model.GATE if only_proven else trust_model.SIGNAL
        chosen = base_policy.with_mode(target_kind)
        is_signal_base = bool(
            hasattr(trust_model, "by_signal")
            and hasattr(base_policy, "model")
            and trust_model.by_signal(base_policy.model.system)
        )
        if only_proven:
            note = (
                "Policy mode: GATE (proven values only; narrowed from the SIGNAL policy, so no longer certified)."
                if is_signal_base
                else "Policy mode: GATE (accepting proven values only)."
            )
            return PolicySelection(
                policy=chosen,
                only_proven=True,
                connected=True,
                mode_label="GATE (proven only)",
                note=note,
            )
        if is_signal_base:
            return PolicySelection(
                policy=chosen,
                only_proven=False,
                connected=True,
                mode_label="SIGNAL (score-based)",
                note="Policy mode: SIGNAL (proof lowers trust when missing; contradictions still veto).",
            )
        return PolicySelection(
            policy=chosen,
            only_proven=False,
            connected=True,
            mode_label="GATE (fitted with proof veto)",
            note="This policy was fitted with the proof veto (GATE) and keeps it; load a SIGNAL-fitted policy to accept unproven values.",
        )

    if only_proven:
        return PolicySelection(
            policy=base_policy,
            only_proven=True,
            connected=has_dual_policy_support(),
            mode_label="GATE (proven only)",
            note="Accepting proven values only (GATE mode).",
        )
    return PolicySelection(
        policy=base_policy,
        only_proven=False,
        connected=has_dual_policy_support(),
        mode_label="SIGNAL (demo / no live policy loaded)",
        note="No live SIGNAL policy is loaded in this mode; stored sample results stay unchanged.",
    )
