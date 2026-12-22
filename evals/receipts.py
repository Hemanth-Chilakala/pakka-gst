"""The Pakka recipe on receipts (CORD): same reads, same kinds of signals, same trust model, other labels and rules.

It reuses the pipeline's parts. Only the field list, the label words and two sums are new; nothing was tuned on results.
"""
from __future__ import annotations

import re
from decimal import Decimal
from math import log, nan

from PIL.Image import Image

from pakka.pipeline import Config, DocRows, ask_all, log_odds
from pakka.prompts import CROP_TOKENS, READ_B
from pakka.signals.beliefs import belief, field_value, is_abstention, json_values
from pakka.signals.crop import crop_box, cut
from pakka.signals.injection import instruction_like
from pakka.signals.labels import same_row
from pakka.signals.layout import Seg, segments_from_transcript, segments_from_words
from pakka.signals.quality import clarity
from pakka.trust import FieldRow, View

from .judge import cord_amounts
from .prompts import RECEIPT_A, RECEIPT_B_TOKENS, RECEIPT_TOKENS, RECEIPT_WORDS, receipt_crop

OWN, UNLABELLED, OTHER = 1.0, 0.6, 0.3
# English and Indonesian words, most specific first: a row is named by the first pattern that matches.
LABELS = [(k, re.compile(p, re.I)) for k, p in (
    ("subtotal", r"\bsub\s*-?\s*(total|ttl)|\bsubtotal"), ("change", r"\bchange\b|\bkembali(an)?\b|\bchg\b"),
    ("discount", r"\bdisc|\bdiskon|\bpotongan\b|\bpromo|\bvoucher\b"), ("service_charge", r"\bserv|\bsvc\b|\blayanan\b"),
    ("tax", r"\btax\b|\bppn\b|\bpb\s?-?1\b|\bpajak\b|\bvat\b"),
    ("card_paid", r"\bcard\b|\bdebit|\bcredit|\bkredit\b|\bvisa\b|\bmaster|\bedc\b|\bbca\b|\bmandiri\b"),
    ("cash_paid", r"\bcash\b|\btunai\b|\bbayar\b|\bpaid\b|\bpayment\b"), ("total", r"\btotal\b|\bttl\b|\bjumlah\b|\bamount\b"))]


def _name(text: str) -> str | None:
    return next((k for k, p in LABELS if p.search(text)), None)


def _rows(segs: list[Seg]) -> list[tuple[str | None, list[Seg]]]:
    """Printed rows: the segments that share a line, and the field that the row is about."""
    out, used = [], set()
    for i, s in enumerate(segs):
        if i in used:
            continue
        row = [j for j, o in enumerate(segs) if j not in used and (j == i or same_row(s.box, o.box))]
        used |= set(row)
        members = [segs[j] for j in row]
        out.append((_name(" ".join(m.text for m in members)), members))
    return out


def look(field: str, value: Decimal, segs: list[Seg]) -> tuple[float, list[Decimal], Seg | None]:
    """How the page shows this amount: next to its own label, next to none, next to another one, or not at all; plus
    other amounts next to its own label, and where it is."""
    best, where, rivals = 0.0, None, []
    for name, row in _rows(segs):
        hit = next((s for s in row if value in cord_amounts(s.text)), None)
        if hit is not None:
            score = OWN if name == field else UNLABELLED if name is None else OTHER
            if score > best:
                best, where = score, hit
        elif name == field and (found := cord_amounts(row[-1].text)):
            rivals.append(max(found))
    return best, rivals if best < OWN else [], where


def rules(v: dict[str, Decimal | None]) -> list[tuple[tuple[str, ...], bool]]:
    """Sums that must hold when all their parts are printed: (fields, holds)."""
    out, zero = [], Decimal(0)
    if v["cash_paid"] is not None and v["total"] is not None and v["change"] is not None and v["card_paid"] is None:
        out.append((("cash_paid", "total", "change"), v["cash_paid"] - v["total"] == v["change"]))
    if v["subtotal"] is not None and v["total"] is not None:
        parts = ("discount", "service_charge", "tax")
        want = v["subtotal"] - (v["discount"] or zero) + (v["service_charge"] or zero) + (v["tax"] or zero)
        inclusive = v["subtotal"] - (v["discount"] or zero) == v["total"]       # tax already inside the prices
        used = tuple(p for p in parts if v[p] is not None and not (inclusive and p != "discount"))
        out.append((("subtotal", "total", *used), inclusive or abs(want - v["total"]) <= 1))
    return out


def _one(text: str | None) -> Decimal | None:
    got = cord_amounts(text) if text else set()
    return next(iter(got)) if len(got) == 1 else None


class Receipts:
    def __init__(self, reader, witness=None, config: Config = Config()):
        self.reader, self.witness, self.config = reader, witness, config

    def examine(self, image: Image, doc_id: str, cluster: str | None = None) -> DocRows:
        page, flags = image.convert("RGB"), []
        a, b = ask_all(self.reader, [([page], RECEIPT_A, RECEIPT_TOKENS), ([page], READ_B, RECEIPT_B_TOKENS)])
        text_segs = segments_from_transcript(b.text)
        words = self.witness.words(page) if self.witness else None
        page_segs = segments_from_words(words) if words is not None else None
        hide = []
        if self.config.defend and (bad := instruction_like(page_segs or [])):
            flags.append("instruction_like_text")
            hide = [page_segs[i].box for i in bad]
            page_segs = [s for i, s in enumerate(page_segs) if i not in bad]
        found, broken = json_values(a.text)
        error = "truncated" if a.truncated else broken
        spans = {n: field_value(found, n) for n in RECEIPT_WORDS}
        values = {n: s.value if s and not is_abstention(s.value) else None for n, s in spans.items()}

        def view(n: str, value: str, now: dict[str, str | None]) -> tuple[View, Seg | None, str | None]:
            amount, checks = _one(value), rules({k: _one(x) for k, x in now.items()})
            seen, rivals, _ = look(n, amount, text_segs) if amount is not None else (0.0, [], None)
            print_, other, spot = look(n, amount, page_segs) if amount is not None and page_segs is not None else (nan, [], None)
            mine = [ok for fields, ok in checks if n in fields]
            t = belief(a, spans[n].start, spans[n].end)
            v = View(value, dict(belief=log_odds(t["lp_min"]), agree=seen, evidence=print_, rivals=float(bool(rivals or other)),
                                 rule_pass=float(sum(mine)), rule_fail=max((1 / len(f) for f, ok in checks if n in f and not ok), default=0.0),
                                 crop_same=0.0, crop_diff=0.0, crop_changed=0.0, clarity=clarity(page, spot.box if spot else None), **t))
            if error:
                v.blocks["output"] = ["Patram's answer was cut off." if error == "truncated" else "Patram's answer was not well formed."]
            elif amount is None:
                v.blocks["output"] = ["The answer is not a single amount."]
            if rivals:
                v.blocks["agreement"] = [f"Two readings disagree: '{value}' and '{rivals[0]:f}'."]
            return v, spot, next((f"{x:f}" for x in rivals), value if seen == OWN else None)

        rows, aims = [], {}
        for n in RECEIPT_WORDS:
            span, value = spans[n], values[n]
            r = FieldRow(doc_id, n, "amount", View(), View(), cluster=cluster, read_a=span.value if span else None,
                         error=error or (None if span else "missing_key"))
            r.abstained = value is None and span is not None and not error
            if value is not None:
                r.before, spot, r.read_b = view(n, value, values)
                r.after = r.before
                s = r.before.signals
                r.doubtful = not error and (bool(r.before.blocks) or s["agree"] < OWN or s["rule_fail"] > 0
                                            or not s["evidence"] >= self.config.doubt_evidence
                                            or not s["belief"] >= log_odds(log(self.config.doubt_belief)))
                aims[n] = crop_box(page.size, "total", spot.box if spot else None, None)
            rows.append(r)

        todo = [r for r in rows if r.doubtful] if self.config.crop else []
        replies = ask_all(self.reader, [([cut(page, aims[r.name], hide)], receipt_crop(r.name), CROP_TOKENS) for r in todo])
        final = dict(values)
        for r, g in zip(todo, replies):
            r.read_crop = None if g.truncated or is_abstention(g.text) else g.text.strip()
            again = _one(r.read_crop)
            if self.config.adopt_crop and again is not None and again != _one(r.before.value) and look(r.name, again, text_segs)[0] == OWN:
                final[r.name] = r.read_crop
        for r in todo:
            r.after, *_ = view(r.name, final[r.name], final)
            same, changed = _one(r.read_crop) == _one(final[r.name]) is not None, final[r.name] != values[r.name]
            s = r.after.signals
            s["crop_same"], s["crop_diff"], s["crop_changed"] = float(same and not changed), float(not same), float(changed)
            if changed:
                s.update(belief=nan, lp_min=nan, lp_mean=nan, lp_margin=nan)       # those tokens spelled the old value
            elif r.read_crop is not None and not same:
                r.after.blocks["crop"] = [f"A closer look gave '{r.read_crop}' instead of '{r.after.value}'."]
        used = [a, b, *replies]
        return DocRows(doc_id, rows, flags, len(used), sum(g.prompt_tokens + len(g.tokens) for g in used), sum(g.seconds for g in used))
