"""What the model and the gate do on the fit split, value by value. For finding faults in the code; it tunes nothing and reads no other split.

    python -m evals.fit_errors --tier M --cache ~/work/D/release --out docs/notes/fit_errors.md             # before any crop re-read
    python -m evals.fit_errors ... --crops                                                                  # with them; a value whose crop is not answered yet is held

"open" accepts every value that no veto holds back, whatever its score. A wrong value there is a hole in the vetoes and the proof gate.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path

import numpy as np

from pakka.pipeline import Config, Pipeline
from pakka.prompts import CROP_TOKENS, LOWER_TOKENS, READ_A, crop_question
from pakka.qa import QA
from pakka.reader import MissingGeneration, ReplayReader
from pakka.signals.beliefs import json_values
from pakka.signals.evidence import evidence
from pakka.signals.layout import Page as Segments, segments_from_words
from pakka.signals.upright import turned
from pakka.trust import SYSTEMS, default_policy
from pakka.trust.model import answered, vetoes
from pakka.trust.proof import SUMS
from pakka.types import Generation, RuleOutcome, Status

from . import collect, config, ocr, protocol, truth
from .frame import Frame, build
from .prompts import RECEIPT_A, receipt_crop
from .receipts import Receipts
from .report import table
from .systems import OURS, PRIMARY_BASELINE, cross_validated, gated, loosest
from .tune import held_out

SETS = ("gst", "cord", "dude")
MARK = "<!-- everything below is made by evals.fit_errors; notes above this line are kept -->"


# ------------------------------------------------------------------------------------------------ one page
class Asked:
    """Passes answers through and counts the ones that broke."""

    def __init__(self, reader, later: tuple[int, ...] = (CROP_TOKENS,)):
        """`later`: the token limits of calls that a page can be looked at without."""
        self.reader, self.seen, self.waiting, self.later = reader, Counter(), set(), later

    def generate(self, images, prompt, **kw):
        try:
            g = self.reader.generate(images, prompt, **kw)
        except MissingGeneration:
            if kw.get("max_new_tokens") not in self.later:
                raise                                # a first read of a page: there is nothing to look at without it
            self.waiting.add(prompt)
            return Generation("", [], 0, 0.0, "", backend="none")
        kind = "first read" if prompt in (READ_A, RECEIPT_A) else "transcript" if kw.get("max_new_tokens", 0) > 700 else "short answer"
        self.seen[kind, "answers"] += 1
        self.seen[kind, "cut off"] += g.truncated
        self.seen[kind, "empty"] += not g.text.strip()
        self.seen[kind, "not well formed"] += kind == "first read" and not g.truncated and bool(json_values(g.text)[1])
        return g


def one(dataset: str, cache: str, crops: bool, p) -> tuple[dict, Counter]:
    later = (CROP_TOKENS, LOWER_TOKENS) if dataset == "gst" else (CROP_TOKENS,)      # the transcript of a receipt has the limit of the lower part of a bill
    reader, witness = Asked(ReplayReader(cache), later), ocr.witnesses(dataset, Path(cache) / "witness")
    first, witness = witness[0], witness if len(witness) > 1 else witness[0]
    image, cfg = collect.image_of(dataset, p).convert("RGB"), Config(crop=crops)
    rows, flags, kept = [], [], None
    if dataset == "dude":
        for item, question in p.question.items():
            reader.waiting.clear()
            got = QA(reader, witness, config=cfg).examine(image, question, p.doc_id, p.group)
            late = {r.name for r in got.rows if reader.waiting}
            _hold(got.rows, late)
            reader.seen["crop", "not answered yet"] += len(late)
            got.rows[0].name = item
            rows, flags = rows + got.rows, flags + got.flags
    else:
        got = (Receipts if dataset == "cord" else Pipeline)(reader, witness, config=cfg).examine(image, p.doc_id, p.group)
        rows, flags = got.rows, got.flags
        ask = receipt_crop if dataset == "cord" else crop_question
        late = {r.name for r in rows if reader.waiting and ask(r.name) in reader.waiting}
        _hold(rows, late)
        if dataset == "gst" and any(r.after.value != r.before.value for r in rows):          # the same page with KEEP, as in collect.py
            kept = Pipeline(Asked(reader.reader, later), witness, config=replace(cfg, adopt_crop=False)).examine(image, p.doc_id, p.group).rows
            _hold(kept, late)
        reader.seen["crop", "not answered yet"] += len(late)
    out = {"doc_id": p.doc_id, "rows": [r.to_json() for r in rows], "flags": sorted(set(flags))}
    if kept is not None:
        out["kept_rows"] = [r.to_json() for r in kept]
    if dataset == "gst":                             # what the OCR engine has at this field, for the list
        turn = next((int(x.rsplit("_", 1)[1]) for x in flags if x.startswith("page_turned_")), 0)
        segs = Segments(segments_from_words(first.words(turned(image, turn)) or []))
        out["ocr"] = {r.name: _ocr(evidence(r.name, r.after.value, segs)) for r in rows if r.after.value}
    return out, reader.seen


def _hold(rows: list, late: set[str]) -> None:
    """Without its closer look a value is not decided, so it is held back like any value that goes to a person."""
    for r in rows:
        if r.name in late:
            r.after.blocks["crop"] = ["The closer look is not answered yet."]


def _ocr(e) -> str:
    here = f"{e.spot.text} ({e.score:g})" if e.spot else f"not found, nearest {e.near.text}" if e.near else "not found"
    return here + "".join(f"; also {r.text}" for r in e.rivals[:2])


# ------------------------------------------------------------------------------------------------ tables
def share(a: int, n: int) -> str:
    return f"{a / n:.1%} ({a}/{n})" if n else "-"


def readings(f: Frame, key: np.ndarray) -> list[list]:
    """How often the first read is right, as it is: no check, no veto."""
    has, out = f.has["before"], []
    for k in [*sorted(set(key.tolist())), None]:
        m = key == k if k is not None else np.ones(len(f), bool)
        here, gone = m & f.present, m & ~f.present
        out.append([k or "all", share(int((f.right["before"] & here).sum()), int(here.sum())), int((here & has & ~f.right["before"]).sum()),
                    int((here & ~has).sum()), share(int((gone & has).sum()), int(gone.sum()))])
    return out


def policies(f: Frame) -> list[list]:
    """Pakka under three policies and the baseline at the same share of wrong values. Scores come from models that did not see the document."""
    base_rows, base_score, base_free, base_wrong, base_strict = cross_validated(SYSTEMS[PRIMARY_BASELINE], f)
    n, out = len(f), []

    def baseline(rate: float) -> str:
        t = loosest(base_score, base_free, base_wrong, rate)
        on = base_free & (base_score >= t) if t is not None else np.zeros(len(base_rows), bool)
        return f"{share(int(on.sum()), n)}, {int(base_wrong[on].sum())} wrong, {int(base_strict[on].sum())} strict"

    def within(score, free, bad) -> np.ndarray:
        t = loosest(score, free, bad, config.TARGET)
        return free & (score >= t) if t is not None else np.zeros(len(score), bool)

    base_on = within(base_score, base_free, base_wrong)

    gone = sum(r.abstained and r.after.value is None for r in f.rows)

    def add(name: str, accepted: int, wrong: int, strict: int) -> None:
        of = lambda x: f"{x} ({x / accepted:.2%})" if accepted else "-"
        out.append([name, share(accepted, n), share(n - gone - accepted, n), of(wrong), of(strict), baseline(wrong / accepted) if accepted else "-"])

    def counts(on, wrong, strict) -> tuple[int, int, int]:
        return int(on.sum()), int(wrong[on].sum()), int(strict[on].sum())

    for title, gate in ((" (GATE)", "proof"), (" (SIGNAL)", "signal")) if f.dataset == "gst" else ((" (strict proof)", "proof"), (f" ({config.VERSIONS[f.dataset][1]} proof)", "proof_loose"),
                                                                                   *[(" (SIGNAL, not a version of this set)", "signal")] * (f.dataset == "cord")):
        ours = gated(SYSTEMS[OURS], gate)
        rows, score, free, wrong, strict = cross_validated(ours, f)
        on = within(score, free, wrong)
        add(f"Pakka{title}, loosest threshold with at most 2% wrong", *counts(on, wrong, strict))
        add(f"Pakka{title}, the same, each fifth of the pages with the threshold of the others", *held_out(rows, score, free, wrong, strict, config.TARGET))
        add(f"Pakka{title}, loosest threshold with at most 2% by the strict count", *counts(within(score, free, strict), wrong, strict))
        hand = default_policy(ours)
        on = np.array([hand.status(r) is Status.ACCEPT for r in rows], bool)
        add(f"Pakka{title}, hand-set default policy", *counts(on, wrong, strict))
        add(f"Pakka{title}, open", *counts(free, wrong, strict))
    add("token_rules, loosest threshold with at most 2% wrong", *counts(base_on, base_wrong, base_strict))
    add("token_rules, the same, each fifth of the pages with the threshold of the others", *held_out(base_rows, base_score, base_free, base_wrong, base_strict, config.TARGET))
    add("token_rules, loosest threshold with at most 2% by the strict count", *counts(within(base_score, base_free, base_strict), base_wrong, base_strict))
    add("token_rules, open", *counts(base_free, base_wrong, base_strict))
    return out


def said_absent(f: Frame) -> str:
    """The abstentions. They are the same under every policy: a missing value is Patram's answer, not a decision of the policy."""
    gone = np.array([r.abstained and r.after.value is None for r in f.rows], bool)
    return (f"Said not present, under every policy: {share(int(gone.sum()), len(f))}, rightly in {int((gone & ~f.present).sum())} cases; "
            f"{int((~f.present).sum())} of the requested values are not on the page.")


def proof_of(r) -> str:
    """What the gate relied on."""
    v = r.after
    passed = [k for k, o in v.rules.items() if RuleOutcome(o) is RuleOutcome.PASS]
    s = v.signals
    seen = f"Read B {s['agree']:g}, OCR {s['evidence']:g}"
    main = [k for k in passed if k in SUMS or k.startswith("words_equal") or k == f"{r.name}:checksum"]
    return f"{seen}; " + (", ".join(main) if main else "both show the value") + (f" (other rules passed: {', '.join(k for k in passed if k not in main)})" if set(passed) - set(main) else "")


def why_wrong(t: dict, right: bool) -> str:
    return "not on the page" if not t["present"] else "misread" if not right else "printed mistake, read as printed" if not t["valid"] else "read as printed, not legible (strict only)"


def label_error(true: str, read: str | None, other: str | None) -> str:
    """How a GSTIN went wrong."""
    bare = lambda x: re.sub(r"[\s-]", "", x or "").upper()
    true, read, other = bare(true), bare(read), bare(other)
    if not read:
        return "no value given"
    if read == other:
        return "the other party's"
    if len(read) != len(true):
        return "a character lost or added"
    n = sum(a != b for a, b in zip(true, read))
    return f"{n} character{'s' * (n > 1)} misread" if n < 4 else "4 or more characters misread"


def gstins(f: Frame) -> str:
    """Kinds of wrong GSTINs, and whether the check digit would show them."""
    from bench.gst.gstin import valid

    out = defaultdict(Counter)
    for i, r in enumerate(f.rows):
        if not r.name.endswith("_gstin") or not f.present[i] or f.right["before"][i]:
            continue
        fields = f.pages[f.page_of[i]].fields
        kind = label_error(fields[r.name]["printed"], r.before.value, fields["buyer_gstin" if r.name == "supplier_gstin" else "supplier_gstin"]["printed"])
        out[kind][r.name] += 1
        out[kind]["valid"] += bool(r.before.value) and valid(re.sub(r"[\s-]", "", r.before.value).upper())
    return table(["Error", "Supplier", "Buyer", "Check digit still valid"], [[k, c["supplier_gstin"], c["buyer_gstin"], c["valid"]] for k, c in sorted(out.items(), key=lambda kv: -sum(kv[1].values()))])


def cut_transcripts(f: Frame, family: dict) -> str:
    """Read B that never ended, by template."""
    pages = Counter(family[p.doc_id] for p in f.pages)
    cut = Counter(family[p.doc_id] for p, flags in zip(f.pages, f.flags) if "second_read_truncated" in flags)
    return table(["Template", "Pages", "Transcript cut off"], [[k, n, cut[k]] for k, n in sorted(pages.items())])


def wrong_short(f: Frame, gate: str) -> list[list]:
    system, out = gated(SYSTEMS[OURS], gate), []
    for i, r in enumerate(f.rows):
        if answered(r, system) and not r.safe and not vetoes(r, system):
            p = f.pages[f.page_of[i]]
            t = p.fields[r.name]
            out.append([p.doc_id, p.question.get(r.name, r.name)[:110], r.after.value, r.read_b or "-", " / ".join(t["gold"][:3]) or "nothing printed", f"{np.exp(r.after.signals['lp_min']):.2f}"])
    return out


def wrong_accepts(f: Frame, docs: dict, images: dict) -> list[list]:
    """Everything that no veto holds back and the strict definition calls an error; what only that one counts comes last."""
    system, out = SYSTEMS[OURS], []
    for i, r in enumerate(f.rows):
        if not answered(r, system) or r.safe and f.legible[i] or vetoes(r, system):
            continue
        p = f.pages[f.page_of[i]]
        t = p.fields[r.name]
        out.append([p.doc_id, images[p.doc_id], p.condition, r.name, why_wrong(t, bool(f.right["after"][i])), r.after.value, r.read_b or "-", docs[p.doc_id]["ocr"].get(r.name, "-"),
                    t["printed"] or "-", proof_of(r), f"{np.exp(r.after.signals['lp_min']):.2f}"])
    return sorted(out, key=lambda x: x[4].endswith("(strict only)"))


def _plain(reason: str) -> str:
    return re.sub(r"'.*'", "'...'", reason)


def reasons(f: Frame, gate: str = "proof") -> tuple[int, int, dict, dict]:
    """(right values, held back, reason -> field -> count, reason -> times it was the only one)"""
    system, n, held = gated(SYSTEMS[OURS], gate), 0, 0
    by, alone = defaultdict(Counter), Counter()
    for r in f.rows:
        if not answered(r, system) or not r.safe:
            continue
        n += 1
        found = {f"{g}: {_plain(x)}" for g in system.blocks for x in r.after.blocks.get(g, [])}
        held += bool(found)
        kinds = {x.split(":")[0] for x in found}
        for x in found:
            by[x][r.name] += 1
            alone[x] += len(kinds) == 1
    return n, held, by, alone


def reason_table(f: Frame, gate: str = "proof", top: int = 10) -> str:
    n, held, by, alone = reasons(f, gate)
    rows = [[k, sum(c.values()), alone[k], ", ".join(f"{a} {b}" for a, b in c.most_common())] for k, c in sorted(by.items(), key=lambda kv: -sum(kv[1].values()))[:top]]
    return f"{n} right values, {held} of them held back. A value can have several reasons.\n\n" + table(["Reason", "Values", "No other kind of veto", "Per field"], rows)


def per_field(f: Frame, top: int = 10) -> str:
    n, _, by, alone = reasons(f)
    out = []
    for name in dict.fromkeys(f.names):
        rows = sorted(((c[name], k) for k, c in by.items() if c[name]), reverse=True)[:top]
        safe = sum(r.safe is True and r.name == name for r in f.rows)
        free = sum(r.safe is True and r.name == name and answered(r, SYSTEMS[OURS]) and not vetoes(r, SYSTEMS[OURS]) for r in f.rows)
        out += [f"### {name}: {free} of {safe} right values pass", ""] + [f"- {c}: {k}" for c, k in rows] + [""]
    return "\n".join(out)


def families(f: Frame, family: dict) -> str:
    system, out = SYSTEMS[OURS], []
    key = np.array([family[f.pages[i].doc_id] for i in f.page_of])
    free = np.array([answered(r, system) and not vetoes(r, system) for r in f.rows], bool)
    safe = np.array([bool(r.safe) for r in f.rows], bool)
    for k in sorted(set(key.tolist())):
        m = key == k
        out.append([k, len({f.page_of[i] for i in np.flatnonzero(m)}), share(int((f.right["before"] & f.present & m).sum()), int((f.present & m).sum())),
                    share(int((free & safe & m).sum()), int((safe & m).sum())), int((free & ~safe & m).sum()), int((free & ~(safe & f.legible) & m).sum())])
    return table(["Template", "Pages", "Read right", "Right values that pass the vetoes", "Wrong values that pass", "Strict count"], out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", choices=["S", "M", "L"], required=True)
    ap.add_argument("--cache", type=Path, default=config.CACHE)
    ap.add_argument("--crops", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    cache, frames, docs, seen = str(a.cache.expanduser()), {}, {}, {}
    with ProcessPoolExecutor(a.workers) as pool:
        for name in SETS:
            pages = truth.load(name, a.tier, ("fit",))
            if name == "cord":
                collect.unpack_cord({p.doc_id for p in pages})
            got = list(pool.map(partial(one, name, cache, a.crops), pages, chunksize=2))
            docs[name], seen[name] = {d["doc_id"]: d for d, _ in got}, sum((c for _, c in got), Counter())
            frames[name] = build(name, config.k_of(name, a.tier), pages, docs[name])
            protocol.gate_active(frames[name])
    g, manifest = frames["gst"], {r["id"]: r for r in truth._rows(truth.gst_manifest("gst", "fit"))}
    stage = "with crop re-reads" if a.crops else "before any crop re-read"
    kinds = ("answers", "cut off", "not well formed", "empty", "not answered yet")
    out = [f"# Fit split, {stage}", "", "Made by `python -m evals.fit_errors`. Development data only: none of these numbers is a result.", "", "## Broken answers", "",
           table(["Set", "Kind of call", *kinds], [[n, k, *(c[k, x] for x in kinds)] for n, c in seen.items() for k in sorted({k for k, _ in c})]), "",
           table(["Set", "Pages", "Values", "Values without a usable answer", "Of these: field missing in the answer"],
                 [[n, len(f.pages), len(f), sum(r.error is not None for r in f.rows), sum(r.error == "missing_key" for r in f.rows)] for n, f in frames.items()]), "",
           "## Patram alone on GST, no checks", ""]
    head = ["Printed values read right", "Wrong", "No value given", "Value given though none is printed"]
    out += [table(["Field", *head], readings(g, np.array(g.names))), "", table(["Condition", *head], readings(g, g.condition)), "", "## Policies", "",
            "Shares of all requested values. Wrong (headline): not as printed, nothing printed, or a printed mistake. Strict: also right values of fields labelled not legible. "
            "The last column is token_rules at the loosest threshold with no larger share of wrong values. On GST another reading may replace the first one here (ADOPT).", ""]
    for n, f in frames.items():
        out += [f"### {config.TITLES[n]}", "", f"Read right: {share(int(f.right['before'].sum()), int(f.present.sum()))} of printed values. {said_absent(f)}", "",
                table(["Policy", "Accepted", "Sent to a person", "Wrong", "Strict", "token_rules at that share"], policies(f)), ""]
    print("\n".join(out))
    wrong = wrong_accepts(g, docs["gst"], {k: r["family"] for k, r in manifest.items()})
    family = {k: r["family"] for k, r in manifest.items()}
    planted = [f"- {p.doc_id}: " + "; ".join(f"{x['type']} on {', '.join(x['fields'])}" for x in manifest[p.doc_id]["planted"]) for p in g.pages
               if manifest[p.doc_id]["planted"] and any(w[0] == p.doc_id and w[4].startswith("printed") for w in wrong)]
    lists = ["## Wrong GSTINs", "", gstins(g), "", "## Transcripts that never ended", "", cut_transcripts(g, family), "", "## Per template, GST", "", families(g, {k: r["family"] for k, r in manifest.items()}), "", f"## Wrong values that no veto holds back, GST ({sum(not w[4].endswith('(strict only)') for w in wrong)}, by the strict count {len(wrong)})", "",
             "Scores: 1 at its own label, 0.6 printed without a label, 0.3 at another label.", "",
             table(["Page", "Template", "Condition", "Field", "Kind", "Read A", "Read B", "OCR", "Printed", "Proof", "Weakest token"], wrong) if wrong else "None.", "",
             *(["The printed mistakes among them:", "", *planted, ""] if planted else []), "## Why right values are held back, GST", "", reason_table(g), "", per_field(g)]
    for n in ("cord", "dude"):
        for gate, version in zip(("proof", "proof_loose"), config.VERSIONS[n]):
            lists += [f"## Why right values are held back, {n.upper()}, {version}", "", reason_table(frames[n], gate) if n == "cord" else reason_table(_merged(frames[n]), gate), ""]
    for n in ("cord", "dude"):
        for gate, version in zip(("proof", "proof_loose"), config.VERSIONS[n]):
            wrong = wrong_short(frames[n], gate)
            lists += [f"## Wrong values that no veto holds back, {n.upper()}, {version} ({len(wrong)})", "", table(["Page", "Field or question", "Read A", "Read B", "Right", "Weakest token"], wrong) if wrong else "None.", ""]
    print("\n".join(lists))
    if a.out:
        notes = a.out.read_text(encoding="utf-8").partition(MARK)[0] if a.out.exists() and MARK in a.out.read_text(encoding="utf-8") else ""
        a.out.write_text(notes + MARK + "\n" + "\n".join(out + lists).rstrip() + "\n", encoding="utf-8", newline="\n")
    return 0


def _merged(f: Frame) -> Frame:
    """The fields of DUDE are questions: count them by the kind of answer."""
    from copy import deepcopy

    g = deepcopy(f)
    for i, r in enumerate(g.rows):
        r.name = str(f.pages[f.page_of[i]].fields[r.name].get("type", "answer"))
    return g


if __name__ == "__main__":
    sys.exit(main())
