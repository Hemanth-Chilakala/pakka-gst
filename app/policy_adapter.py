"""Adapter between the app's 'Only accept proven values' switch and pakka.trust.model policy modes.

Agent B is introducing two policy versions in pakka/trust/model.py:
  - GATE:   only accept values that pass the positive-proof gate
  - SIGNAL: use proof as a continuous signal rather than a hard gate

This module detects at runtime whether pakka.trust.model exposes GATE/SIGNAL and connects them
if present; otherwise it keeps the loaded policy active and reports clearly that the switch is
awaiting the dual policy versions in pakka/trust/model.py.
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
    """Return True when pakka.trust.model exposes GATE and SIGNAL policy versions."""
    try:
        from pakka.trust import model as trust_model
    except Exception:
        return False
    return hasattr(trust_model, "GATE") and hasattr(trust_model, "SIGNAL")


def select_policy_for_mode(
    base_policy: Any,
    *,
    only_proven: bool = True,
    gate_policy: Any | None = None,
    signal_policy: Any | None = None,
) -> PolicySelection:
    """Select the policy matching the 'Only accept proven values' switch.

    When pakka.trust.model exposes GATE/SIGNAL (or explicit gate/signal policies are supplied),
    switches between them directly. Otherwise preserves `base_policy` and explains what is active.
    """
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

    if has_dual_policy_support():
        from pakka.trust import model as trust_model

        target_kind = trust_model.GATE if only_proven else trust_model.SIGNAL
        # Support either a Policy method/helper or system mapping provided by pakka.trust.model.
        if base_policy is not None and hasattr(base_policy, "with_mode"):
            chosen = base_policy.with_mode(target_kind)
            label = "GATE (proven only)" if only_proven else "SIGNAL (score-based)"
            return PolicySelection(
                policy=chosen,
                only_proven=bool(only_proven),
                connected=True,
                mode_label=label,
                note=f"Policy mode: {label}.",
            )
        if hasattr(trust_model, "select_policy"):
            chosen = trust_model.select_policy(base_policy, target_kind)
            label = "GATE (proven only)" if only_proven else "SIGNAL (score-based)"
            return PolicySelection(
                policy=chosen,
                only_proven=bool(only_proven),
                connected=True,
                mode_label=label,
                note=f"Policy mode: {label}.",
            )

    # TODO(agent-B): Connect to GATE and SIGNAL policy versions once committed in pakka/trust/model.py.
    if only_proven:
        return PolicySelection(
            policy=base_policy,
            only_proven=True,
            connected=False,
            mode_label="Proven only (GATE default)",
            note="Accepting proven values only (proof gate active).",
        )
    return PolicySelection(
        policy=base_policy,
        only_proven=False,
        connected=False,
        mode_label="SIGNAL pending",
        note=(
            "SIGNAL policy version is not yet available in pakka/trust/model.py; "
            "keeping the active proof-gate policy until GATE/SIGNAL policies are added."
        ),
    )
