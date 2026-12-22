"""Same policy, other engine (optional). How many decisions would another way of running the model have changed?

    python evaluate.py --other-engine DIR

DIR is a second cache folder with answers of another engine and the evidence made from them (`evals.collect --cache DIR`). It may
hold only some sets, splits or pages; the same pages are compared. Nothing is fitted or chosen here: both sides use the frozen
policy of the released engine. The table goes to files of its own and never changes the results.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from pakka.reader.cache import Cache

from . import config, evidence, protocol, truth
from .analysis import _norm
from .frame import Frame, build, split
from .report import table
from .systems import LABELS, OURS, PRIMARY_BASELINE, apply, as_chosen
from .truth import IntegrityError


def _frame(name: str, tier: str, pages: list, docs: dict, cache: Cache, pick: dict | None) -> Frame:
    f = build(name, config.k_of(name, tier), pages, docs, evidence.verify(name, pages, docs, cache))
    protocol.gate_active(f)
    return as_chosen(f, pick)


def changes(f: Frame, g: Frame, policy) -> dict:
    """`f` and `g`: the same pages, answered by the released and by the other engine."""
    a, b = apply(policy, f), apply(policy, g)
    stage = policy.model.system.stage
    value = lambda h: np.array([_norm(h.dataset, r.name, getattr(r, stage).value) for r in h.rows], object)
    other = value(f) != value(g)
    bad_a, bad_b = a.accept & ~a.safe, b.accept & ~b.safe
    strict = lambda o: int((o.accept & ~o.strict).sum())
    return {"pages": len(f.pages), "values": len(f), "read_differently": int(other.sum()),
            "decision_changed": int(((a.accept != b.accept) | (a.abstain != b.abstain)).sum()),
            "accepted_with_another_value": int((a.accept & b.accept & other).sum()),
            "accepted": int(a.accept.sum()), "accepted_other": int(b.accept.sum()),
            "wrong": int(bad_a.sum()), "wrong_other": int(bad_b.sum()), "wrong_only_other": int((bad_b & ~bad_a).sum()),
            "strict": strict(a), "strict_other": strict(b)}


def compare(names: list[str], tier: str, cache: Cache, root: Path, outs: dict[str, dict], plan: dict, folder: Path) -> str:
    second, rows, costs = Cache(root), [], {}
    for name in names:
        path = Path(root) / "evidence" / f"{name}.jsonl.gz"
        if not path.exists():
            continue
        theirs, ours = evidence.read(path), evidence.read(config.EVIDENCE / f"{name}.jsonl.gz")
        pages = [p for p in truth.load(name, tier) if p.doc_id in theirs]
        if not pages:
            continue
        pick = plan["sets"]["gst" if name in config.BORROWED else name]["version"]
        f, g = _frame(name, tier, pages, ours, cache, pick), _frame(name, tier, pages, theirs, second, pick)
        costs[name] = g.cost
        for role in config.ROLES:
            if any(p.role == role for p in pages):
                rows += [{"set": name, "split": role, "system": s} | changes(split(f, role), split(g, role), outs[name][s][0].policy)
                         for s in (OURS, PRIMARY_BASELINE) if outs[name].get(s)]
    if not rows:
        raise IntegrityError(f"{root}: no evidence for any page of these sets, so there is no other engine to compare with")
    engine, revision = protocol.one_engine(costs)
    if engine == plan["engine"]:
        raise IntegrityError(f"{root}: these answers come from {engine} too, the engine of the released results")
    if revision != plan["model_revision"]:
        raise IntegrityError(f"{root}: these answers come from another model revision, {revision}")
    of = lambda n, d: f"{n} of {d}"
    text = "\n".join([
        "## Same policy, other engine (optional)", "",
        f"The policy frozen on {plan['engine']} is applied to the answers of {engine} for the same pages. Not part of the results above; they come from "
        f"{plan['engine']} only. Fit and calibrate pages helped to make the policy, test pages did not. \"Wrong\" is the headline definition of an error; \"strict\" also counts right values of fields labelled not legible.", "",
        table(["Set", "Split", "System", "Pages", "Read differently", "Decision changed", "Accepted by both, other value", "Accepted, released", "Accepted, other", "Wrong, released",
               "Wrong, other", "... not wrong in the released", "Strict, released", "Strict, other"],
              [[r["set"], r["split"], LABELS[r["system"]], r["pages"], of(r["read_differently"], r["values"]), of(r["decision_changed"], r["values"]),
                r["accepted_with_another_value"], r["accepted"], r["accepted_other"], r["wrong"], r["wrong_other"], r["wrong_only_other"], r["strict"], r["strict_other"]] for r in rows])])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "other_engine.md").write_text(text + "\n", encoding="utf-8", newline="\n")
    (folder / "other_engine.json").write_text(json.dumps({"released": plan["engine"], "other": engine, "rows": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return text
