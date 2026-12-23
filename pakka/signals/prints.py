"""What the page prints at a field's own label, whatever the first reading says about it.

A `Source` is one independent look at the page: Read B, its lower part, or one OCR engine. It is written once and never changed; what is
corrected or repaired later lives beside it (`pipeline.py`). Everything here compares parsed values, not text."""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping, Sequence

from ..rules import Adjustment, parse_amount
from .block import TAXES, figures
from .compare import noise, visible
from .evidence import UNLABELLED, Spot, evidence, find_spots
from .labels import AMOUNT_KEYS, classify, same_row
from .layout import Page, Seg
from .normalise import FIELD_TYPE

RUPEE = Decimal(1)
_KEYS = {"taxable": "taxable_value", "cgst": "cgst", "sgst": "sgst", "igst": "igst", "total": "total"}


@dataclass(frozen=True)
class Source:
    name: str            # "read_b", "lower_part", "engine_0", ...
    segs: Page
    ocr: bool

    def at(self, field: str) -> tuple[Spot, ...]:
        """Every value that this source shows at the field's own label."""
        return evidence(field, None, self.segs).rivals


def _known(field: str, norm: str) -> bool:
    """The text could be parsed, so that two sources can be compared by meaning."""
    kind = FIELD_TYPE[field]
    return bool(re.fullmatch(r"-?\d+(\.\d+)?", norm)) if kind == "amount" else norm.startswith("=") if kind == "words" else bool(re.fullmatch(r"\d\d", norm)) if kind == "state" else bool(norm)


def confirmed(field: str, sources: Sequence[Source], others: Mapping[str, str | None]) -> dict[str, str]:
    """{parsed value: text} for what is printed at this label: two sources show it there, one of them an OCR engine. When Read B does, it is
    enough that an engine has the value where it can belong to this field (`in_print`), because engines often lose the label of a column."""
    out: dict[str, str] = {}
    for s in sources:
        for spot in s.at(field):
            if spot.norm not in out and _known(field, spot.norm) and any(
                    t is not s and t.ocr and (any(r.norm == spot.norm for r in t.at(field)) if s.ocr else in_print(field, spot.text, t.segs, others)) for t in sources):
                out[spot.norm] = spot.text
    return out


def lost_digits(ours: str | None, theirs: str) -> bool:
    """977.81 beside 5,977.81: a reader loses the first or last digits, a printer does not."""
    a, b = parse_amount(ours), parse_amount(theirs)
    if a is None or b is None or a == b:
        return False
    a, b = (re.sub(r"\D", "", format(abs(x), ".2f")) for x in (a, b))
    return 2 < len(b) < len(a) and a.endswith(b)


# ------------------------------------------------------------------------------------------ does the value have a place of its own?
def _plain(words: str) -> list[str]:
    return re.findall(r"[^\W\d_]+", re.sub(r"^.*?(in\s*words|शब्दों\s*में)|\b(indian|rupees?|inr|rs)\b", " ", words.casefold()))


def in_print(field: str, value: str, segs: Page, others: Mapping[str, str | None]) -> bool:
    """This source shows exactly this value where it can belong to this field.

    An amount that stands only at the label of another field is that field's: the CGST or the freight is no place for the SGST. But an engine may
    link a figure to the wrong one of the bill's own labels: that label's field has another value (`others`, what was read). Such places count when
    there are more of them than other fields with this value."""
    e = evidence(field, value, segs)
    if FIELD_TYPE[field] == "words" and e.spot is None:  # a wrapped amount in words: the engine's first line is its beginning
        want = _plain(value)
        return any(len(line := _plain(s.text)) >= max(3, len(want) / 2) and want[:len(line)] == line for s in segs)
    if FIELD_TYPE[field] != "amount":
        return e.spot is not None and e.score >= UNLABELLED
    want, read = parse_amount(value), {k: parse_amount(others.get(n)) for k, n in _KEYS.items()}
    wrongly = [s for s in e.spots if read.get(s.label) not in (None, want)]
    return any(s.score >= UNLABELLED for s in e.spots) or len(wrongly) > sum(v == want for k, v in read.items() if _KEYS[k] != field)


def placed(field: str, value: str, segs: Page, known: str, others: Mapping[str, str | None]) -> bool:
    """This source shows the value where it can belong to this field, whole or with a misread character."""
    e = evidence(field, value, segs)
    if FIELD_TYPE[field] != "amount":
        return bool(e.spots) or visible(field, value, segs, known)
    return in_print(field, value, segs, others) or any(noise(field, value, r) for r in e.rivals) or not e.spots and visible(field, value, segs, known)


# ------------------------------------------------------------------------------------------ a value that replaces the printed one
_RESTATED = re.compile(r"\b(revised|correct(ed|ion)?|amended|rectified|updated)\b|संशोधित|सही\s*(कुल|राशि|योग|नंबर|संख्या)", re.I)


def restated(field: str, segs: Page) -> list[Spot]:
    """"Revised Total 1,150.00", "Corrected: AT/26/007": the page itself says that another value holds."""
    out, kind = [], FIELD_TYPE[field]
    own = {"total": {"total", "lesser_total"}, "invoice_no": {"invoice_no"}, "invoice_date": {"invoice_date", "date"}}.get(field)
    for s in find_spots(field, segs) if own else ():
        head = s.seg.text[:s.span[0]]
        if not re.search(r"\w", head):
            left = [t for t in segs if t is not s.seg and t.box[2] <= s.seg.box[0] + 1 and same_row(t.box, s.seg.box)]
            head = max(left, key=lambda t: t.box[2]).text if left else ""
        if (m := _RESTATED.search(head)) and (s.label in own or not re.search(r"[^\W\d_]", head[m.end():]) and (kind != "id" or re.search(r"[A-Za-z/]", s.text))):
            out.append(s)
    return [s for s in out if kind != "amount" or re.search(r"[.,]|/-", s.text) or len(s.norm) <= 7]        # a long run of digits is a phone or account number


# ------------------------------------------------------------------------------------------ rates
def _tax_rates(segs: Sequence[Seg], sure: float) -> dict[str, dict[Decimal, str]]:
    out: dict[str, dict[Decimal, str]] = {}
    for s in segs:
        hits = classify(s.text, AMOUNT_KEYS)
        for m in re.finditer(r"(?<![\d.])(\d{1,2}(?:\.\d{1,3})?)\s?%", s.text):
            before = [k for k, _, b in hits if b <= m.start()]
            if before and before[-1] in TAXES and (s.words is None or min((s.words[i].conf for i in s.src[m.start():m.end()] if i >= 0), default=0) >= sure):
                out.setdefault(before[-1], {})[Decimal(m[1])] = s.text
    return out


def rate_conflict(values: Mapping[str, str | None], sources: Sequence[Source], adjustments: Sequence[Adjustment], sure: float) -> dict[str, str]:
    """{tax: the printed line} when the only rate printed for a tax does not give it.

    A reading of Patram says so and no source shows a rate that does, or two OCR engines say so whatever Patram read. Several rates for one tax
    split the bill, so they are no contradiction here. Freight after the taxable value may be taxed as well."""
    base = parse_amount(values.get("taxable_value"))
    if not base or base < 0:
        return {}
    after = sum((a.amount for a in adjustments if a.kind in ("charge", "discount") and a.outside is not False), Decimal(0))
    out: dict[str, str] = {}
    rates = [(s, _tax_rates(s.segs, sure if s.ocr else 0)) for s in sources]
    for tax in TAXES:
        ours = parse_amount(values.get(tax))
        if not ours:
            continue
        def fits(r): return any(abs(b * r / 100 - ours) < RUPEE for b in (base, base + after))
        said = [(s, next(iter(r[tax].items()))) for s, r in rates if len(r.get(tax, ())) == 1]
        if any(len(r.get(tax, ())) > 1 for _, r in rates):
            continue
        bad = [(s, rate, line) for s, (rate, line) in said if not fits(rate)]
        engines = {}
        for s, rate, line in bad:
            if s.ocr:
                engines.setdefault(rate, []).append(line)
        if any(len(x) > 1 for x in engines.values()):
            out[tax] = next(x[0] for x in engines.values() if len(x) > 1)
        elif (patram := [line for s, _, line in bad if not s.ocr]) and len(bad) == len(said):
            out[tax] = patram[0]
    return out


# ------------------------------------------------------------------------------------------ small questions about one source
def round_offs(segs: Sequence[Seg]) -> set[Decimal]:
    return {f.value for f in figures(segs) if f.key == "round_off"}
