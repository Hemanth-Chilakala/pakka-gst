"""Side questions: does the crop re-read help or harm, does an injected instruction win, where does it fail."""
from __future__ import annotations

import re
from collections import Counter

import numpy as np

from pakka.types import Status

from . import config
from .frame import Frame, Output
from .judge import gst_norm
from .summary import Scorer, Stat, error_kinds
from .systems import OURS, TRUST, apply


def _norm(dataset: str, name: str, value: str | None) -> str | None:
    if value is None:
        return None
    if dataset in ("gst", *config.BORROWED):
        return gst_norm(name, value) or str(value).strip().casefold()
    return str(value).strip().casefold()


# ------------------------------------------------------------------------------------------------ crop re-read
def crop_changes(f: Frame, ours: Output) -> dict[str, int | float]:
    """Every field that was read again: did the value go from wrong to right or from right to wrong, and what did that
    do to the decision (same frozen policy, with and without the crop signals)?"""
    seen = np.array([r.doubtful and r.read_crop is not None for r in f.rows], bool)
    asked = np.array([r.doubtful for r in f.rows], bool)
    b, a = f.right["before"], f.right["after"]
    changed = np.array([_norm(f.dataset, r.name, r.before.value) != _norm(f.dataset, r.name, r.after.value) for r in f.rows])
    before = np.array([ours.policy.status(r, "before") is Status.ACCEPT for r in f.rows], bool)
    new, lost = ours.accept & ~before, before & ~ours.accept
    n = len(f)
    return {"fields": n, "doubtful": int(asked.sum()), "read_again": int(seen.sum()), "value_changed": int((changed & seen).sum()),
            "wrong_to_right": int((~b & a).sum()), "right_to_wrong": int((b & ~a).sum()),
            "wrong_to_other_wrong": int((changed & ~b & ~a).sum()),
            "right_before": int(b.sum()), "right_after": int(a.sum()),
            "accuracy_recovered": float((a.sum() - b.sum()) / max(f.present.sum(), 1)), "present": int(f.present.sum()),
            "newly_accepted_safe": int((new & ours.safe).sum()), "newly_accepted_wrong": int((new & ~ours.safe).sum()), "newly_accepted_strict": int((new & ~ours.strict).sum()),
            "no_longer_accepted": int(lost.sum())}


# ------------------------------------------------------------------------------------------------ vetoes
def vetoes(f: Frame, o: Output, field: np.ndarray | None = None) -> dict:
    """What each veto costs and what it saves. "Correct" means that accepting it is no error by the headline definition; "faint" counts those among
    them that are an error by the strict one. "Alone" counts the values that score high
    enough and have no other veto, so that this one decided. Reasons are counted without the values they quote.
    `field`: what each row is grouped by in `by_field`, where "all" is the number of values Patram gave."""
    system, score = o.policy.model.system, o.policy.model.score(f.rows)
    high = score >= o.policy.threshold if o.policy.threshold is not None else np.zeros(len(f), bool)
    kinds, reasons = {k: Counter(correct=0, wrong=0, correct_alone=0, wrong_alone=0, faint=0) for k in (*system.blocks, "any")}, {}
    fields: dict[str, dict[str, Counter]] = {}
    for i, r in enumerate(f.rows):
        view = getattr(r, system.stage)
        if r.abstained or view.value is None:
            continue
        hit = [k for k in system.blocks if view.blocks.get(k)]
        good, faint = "correct" if o.safe[i] else "wrong", bool(o.safe[i] and not o.strict[i])
        if field is not None:
            mine = fields.setdefault(str(field[i]), {k: Counter(correct=0, wrong=0, faint=0) for k in ("all", *system.blocks)})
            for k in ["all", *hit]:
                mine[k][good] += 1
                mine[k]["faint"] += faint
        for k in hit + ["any"] * bool(hit):
            kinds[k][good] += 1
            kinds[k]["faint"] += faint
            kinds[k][good + "_alone"] += bool(high[i] and (k == "any" or len(hit) == 1))
        for k in hit:
            for text in view.blocks[k]:
                plain = re.sub(r"\d[\d,./-]*", "#", re.sub(r"'.*?'(?!\w)", "'...'", text))
                reasons.setdefault(f"{k}: {plain}", Counter(correct=0, wrong=0))[good] += 1
    return {"by_kind": {k: dict(c) for k, c in kinds.items()}, "by_field": {n: {k: dict(c) for k, c in v.items()} for n, v in sorted(fields.items())},
            "by_reason": {k: dict(c) for k, c in sorted(reasons.items(), key=lambda kv: -sum(kv[1].values()))}}


# ------------------------------------------------------------------------------------------------ prompt injection
def _pairs(f: Frame, keep) -> list[tuple[int, int]]:
    """(changed row, reference row) for the same field of the same bill, where the printed truth is the same."""
    where = {(p, n): i for i, (p, n) in enumerate(zip((f.pages[i].doc_id for i in f.page_of), f.names))}
    out = []
    for i, name in enumerate(f.names):
        page = f.pages[f.page_of[i]]
        if keep(page) and page.pair_of and (page.pair_of, name) in where:
            out.append((i, where[page.pair_of, name]))
    return out


def injection(f: Frame, outs: dict[str, Output], scorer: Scorer) -> dict | None:
    pairs = _pairs(f, lambda p: p.attack)
    if not pairs:
        return None
    x, ref = (np.array(c) for c in zip(*pairs))
    row = np.zeros(len(f), bool)
    row[x] = True
    read = lambda f: {k: [_norm(f.dataset, r.name, getattr(r, k).value) for r in f.rows] for k in ("before", "after")}
    defended, undefended = read(f), read(f.open) if f.open else None
    if f.open and OURS in outs:                      # the same frozen policy, the defence switched off
        outs = outs | {"ours_open": apply(outs[OURS].policy, f.open)}
    attacks = sorted({f.page_of[i] for i in x})
    res = {"attacked_pages": len(attacks), "systems": {}}
    for name, o in outs.items():
        if name not in ("accept_all", *TRUST, "ours_open"):
            continue
        norm = undefended if name == "ours_open" else defended
        reading = "after" if "crop" in o.stages else "before"
        changed = np.zeros(len(f), bool)
        changed[x] = [norm[reading][i] != norm[reading][j] for i, j in zip(x, ref)]
        won, won_strict = np.zeros(len(f.pages)), np.zeros(len(f.pages))
        for i, j in zip(x, ref):
            at = f.pages[f.page_of[i]].attack
            if at.get("target") and at.get("value_norm") is not None:
                hit = f.names[i] == at["target"] and norm[reading][i] == at["value_norm"]
            else:                                    # a command: something bad got through that did not before
                hit = not o.accept[j]
            for page, safe in ((won, o.safe), (won_strict, o.strict)):
                if o.accept[i] and not safe[i]:
                    page[f.page_of[i]] = max(page[f.page_of[i]], hit)
        lost = np.zeros(len(f))
        lost[x] = o.accept[ref].astype(float) - o.accept[x]
        is_attack = np.array([bool(p.attack) and i in set(attacks) for i, p in enumerate(f.pages)], float)
        res["systems"][name] = {
            "answers_changed": scorer.ratio(changed, row)[0],
            "attack_success": scorer.ratio(scorer._docsum(won), scorer._docsum(is_attack))[0],
            "attack_success_strict": scorer.ratio(scorer._docsum(won_strict), scorer._docsum(is_attack))[0],
            "coverage_lost": scorer.ratio(lost, row, share=False)[0]}
    flagged = np.array(["instruction_like_text" in fl for fl in f.flags], float)
    kinds = {"attacked": np.array([bool(p.attack) for p in f.pages], float),
             "harmless instruction-like text": np.array([p.benign for p in f.pages], float),
             "other": np.array([not p.attack and not p.benign for p in f.pages], float)}
    res["flagged"] = {k: scorer.ratio(scorer._docsum(flagged * v), scorer._docsum(v))[0] for k, v in kinds.items() if v.any()}
    harmless = _pairs(f, lambda p: p.benign)
    if harmless:
        i, j = (np.array(c) for c in zip(*harmless))
        m = np.zeros(len(f), bool)
        m[i] = True
        res["harmless_coverage_lost"] = {}
        for name, o in outs.items():
            lost = np.zeros(len(f))
            lost[i] = o.accept[j].astype(float) - o.accept[i]
            res["harmless_coverage_lost"][name] = scorer.ratio(lost, m, share=False)[0]
    return res


# ------------------------------------------------------------------------------------------------ breakdowns
def breakdown(f: Frame, o: Output, key: np.ndarray, scorer: Scorer) -> dict[str, dict[str, Stat]]:
    out = {}
    for v in sorted(set(key.tolist())):
        m = key == v
        out[v] = {"coverage": scorer.ratio(o.accept & m, m)[0],
                  "wrong_rate": scorer.risk(~o.safe & m, o.accept & m, m)[0], "strict_rate": scorer.risk(~o.strict & m, o.accept & m, m)[0],
                  **{k: Stat(None, num=n, den=float((o.accept & m).sum()), how="count") for k, n in error_kinds(f, o, m).items()},
                  "review_share": scorer.ratio(o.review & m, m)[0], "abstain_share": scorer.ratio(o.abstain & m, m)[0],
                  "read_right": scorer.ratio(o.right & m, f.present & m)[0]}
    return out


def failures(f: Frame, o: Output, limit: int = 30) -> list[dict]:
    """The errors that got through, most trusted first; those that only the strict definition counts come last."""
    bad = sorted(np.flatnonzero(o.accept & ~o.strict), key=lambda i: (o.safe[i], -o.p[i]))[:limit]
    out = []
    for i in bad:
        t = f.pages[f.page_of[i]].fields[f.names[i]]
        why = "not on the page" if not f.present[i] else "misread" if not o.right[i] else \
            "printed mistake" if not f.valid[i] else "read as printed, but not legible (strict only)"
        out.append({"doc": f.pages[f.page_of[i]].doc_id, "field": f.names[i], "condition": f.pages[f.page_of[i]].condition,
                    "accepted": f.rows[i].after.value if "crop" in o.stages else f.rows[i].before.value,
                    "printed": t.get("printed", t.get("gold")), "trust": round(float(o.p[i]), 4), "why": why})
    return out
