"""Render the split train_b: 8 more layouts (60% of the bills) and the 10 of the split train with new bills (40%).

    python -m bench.gst2.train_b --out ~/data/gst2b --workers 5        # --bills, --seed as in generate.py

It adds the split from outside, so that generate.py, names.py and config.json, and with them the code hash of the other splits, stay as they are.
"""
from __future__ import annotations

import sys
from pathlib import Path

from bench.gst import generate as G1, templates

from . import generate as G2
from .names_b import POOL_B

HERE = Path(__file__).parent
SPLIT, NEW, OLD = "train_b", HERE / "families_train_b.py", HERE / "families_train.py"
SHARE_NEW = 0.6
# Content conditions have only 4 points of their own, so that phone, blur and clean keep their shares; more of them come inside "combined".
CONFIG = dict(role="train", bills=2500, seed=20261227, severity=[45, 35, 20],
              mix=dict(phone=25, blur=12, combined=15, skew=6, photocopy=6, occlusion=6, handwriting=6, missing=8, clean=12, bilingual=1, printed_wrong=1.5, injection=.75, benign_instruction=.75),
              combos=[["phone", "blur"], ["missing", "phone"], ["bilingual", "phone"], ["phone", "occlusion"], ["printed_wrong", "phone"], ["handwriting", "phone"], ["missing", "blur"], ["injection", "phone"],
                      ["bilingual", "blur"], ["photocopy", "skew"], ["printed_wrong", "blur"], ["blur", "skew"], ["benign_instruction", "phone"], ["bilingual", "photocopy"], ["missing", "photocopy"], ["handwriting", "blur"],
                      ["printed_wrong", "photocopy"]])
SEVERITY = {"phone": [25, 42, 33], "blur": [25, 42, 33], "combined": [35, 40, 25]}

_load, _split_config, _plan = G2.load, G2.split_config, G2.plan
G2.POOLS[SPLIT] = POOL_B


def load(families: str) -> dict:
    if families != SPLIT:
        return _load(families)
    a, b = _load(str(NEW)), _load(str(OLD))
    if clash := set(a["families"]) & set(b["families"]):
        raise SystemExit(f"layout names used twice: {sorted(clash)}")
    space = b["families"]["mart_slip"]["fn"].__globals__                    # loaded for this split only
    space["tax_summary"] = empty_when_missing(space["tax_summary"])
    own = b"".join((HERE / n).read_bytes().replace(b"\r\n", b"\n") for n in ("train_b.py", "names_b.py"))
    return dict(families={**a["families"], **b["families"]}, hand_ok=a["hand_ok"] + b["hand_ok"], swaps=a["swaps"] + b["swaps"], hand=b["hand"], extra=True, source=a["source"] + b["source"] + own)


def empty_when_missing(tax_summary):
    """With the taxable value taken out, its column must be empty for each rate too: on a bill with one rate that line is the value.

    families_train.py prints it there; it stays as it is, because the split train is made and used.
    """
    def fixed(p, *a, **k):
        slabs = p.d["slabs"]
        if not p.has("taxable_value"):
            p.d["slabs"] = [dict(s, base=None) for s in slabs]
        try:
            return tax_summary(p, *a, **k)
        finally:
            p.d["slabs"] = slabs
    return fixed


def split_config(split: str) -> dict:
    return dict(CONFIG) if split == SPLIT else _split_config(split)


def plan(families: str, split: str, bills: int | None = None) -> list[dict]:
    if split != SPLIT:
        return _plan(families, split, bills)
    G2.install(families, split)
    n, every = bills or CONFIG["bills"], dict(templates.FAMILIES)
    n_new, parts = round(SHARE_NEW * n), []
    new = set(_load(str(NEW))["families"])
    for names, k in ((new, n_new), (set(every) - new, n - n_new)):          # each part has the whole mix, spread over its own layouts
        templates.FAMILIES.clear()
        templates.FAMILIES.update({f: every[f] for f in every if f in names})
        parts.append(G1.plan("train", {"train": CONFIG}, k) if k else [])
    templates.FAMILIES.clear()
    templates.FAMILIES.update(every)
    jobs, deal = [], {c: G1.Mix(dict(zip((1, 2, 3), w))) for c, w in SEVERITY.items()}
    for i in range(n):
        j = parts[0 if len(parts[0]) * n >= n_new * (n - i) and parts[0] else 1].pop(0)
        cond, sev = j["versions"][0]
        jobs.append(dict(j, split=split, i=i, versions=[(cond, deal[cond].next() if cond in deal else sev)]))
    return jobs


G2.load, G2.split_config, G2.plan = load, split_config, plan


def work(args):
    return _work(args)


_work = G2.work

if __name__ == "__main__":
    G2.work = work                                         # the workers then import this file, and with it the split
    sys.argv[1:1] = ["--families", SPLIT, "--split", SPLIT]
    G2.main()
