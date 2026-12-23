"""What the page prints at a field's own label, whatever the first reading says about it.

A `Source` is one independent look at the page: Read B, its lower part, or one OCR engine. It is written once and never changed; what is
corrected or repaired later lives beside it (`pipeline.py`). Everything here compares parsed values, not text."""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from difflib import SequenceMatcher
from typing import Mapping, Sequence

from ..rules import Adjustment, gstin_ok, parse_amount
from .block import TAXES, figures
from .closed import address_like
from .compare import fragment, noise, visible
from .evidence import OWN, UNLABELLED, Spot, _dashes, amount_label, evidence, find_spots
from .labels import AMOUNT_KEYS, NUMBER_KEYS, classify, headings, same_row
from .layout import Page, Seg
from .normalise import FIELD_TYPE, normalise
from .party import _FIRM, _column, edits, owner, seller_name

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
    return {k: t for k, t in out.items() if not any(fragment(field, u, t) for u in out.values() if u is not t)}       # one line of wrapped words names no amount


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
    if FIELD_TYPE[field] == "words" and e.spot is None:  # a wrapped amount in words: the engine's lines make it up, or one is its beginning
        want, lines = _plain(value), [line for s in segs if (line := _plain(s.text))]
        def made_up(rest): return not rest or any(rest[:len(line)] == line and made_up(rest[len(line):]) for line in lines)
        return any(len(line) >= max(3, len(want) / 2) and want[:len(line)] == line for line in lines) or bool(want) and made_up(want)
    if FIELD_TYPE[field] != "amount":
        return e.spot is not None and e.score >= UNLABELLED
    want, read = parse_amount(value), {k: parse_amount(others.get(n)) for k, n in _KEYS.items()}
    wrongly = [s for s in e.spots if read.get(s.label) not in (None, want)]
    return any(s.score >= UNLABELLED for s in e.spots) or len(wrongly) > sum(v == want for k, v in read.items() if _KEYS[k] != field)


def placed(field: str, value: str, segs: Page, known: str, others: Mapping[str, str | None]) -> bool:
    """This source shows the value where it can belong to this field, whole or with a misread character."""
    e = evidence(field, value, segs)
    if field in TAXES and parse_amount(value) == 0:     # any "0.00" on the page would do, so this one needs the label of the tax
        named = any(classify(s.text, frozenset({field})) for s in segs)
        at = {amount_label(segs, s, m.start(), s.span_box(*m.span()))[0] for s in segs for m in re.finditer(r"(?<![\d.,])0(?:[.,]\s?0+)?(?![\d.,]|\s?%)", s.text)}
        return field in at or named and bool(at & {None, "amount"})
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
        alone = re.fullmatch(r"[\W_]*((rs|inr)\b[\W_]*)?([\W_]*only[\W_]*)?", s.seg.text[:s.span[0]] + " " + s.seg.text[s.span[1]:], re.I)
        if alone and s.label in own and not re.search(r"\w", head):     # "Revised Total" on the line above its figure: `box` holds the label and the value
            head = next((t.text for t in segs if t is not s.seg and min(t.box[2], s.box[2]) > max(t.box[0], s.box[0]) and s.box[1] - 1 <= (t.box[1] + t.box[3]) / 2 < s.value_box[1]), "")
        if (m := _RESTATED.search(head)) and (s.label in own or not re.search(r"[^\W\d_]", head[m.end():]) and (kind != "id" or re.search(r"[A-Za-z/]", s.text))):
            out.append(s)
    return [s for s in out if kind != "amount" or re.search(r"[.,]|/-", s.text) or len(s.norm) <= 7]        # a long run of digits is a phone or account number


# ------------------------------------------------------------------------------------------ whose value, and is it whole?
def another_gstin(field: str, value: str, other: str | None, segs: Page, supplier: str | None, sure: float) -> str | None:
    """A GSTIN that is neither ours nor the other party's stands in this party's block, by heading or letterhead, or would be this party's if ours
    were not on the page. Only with a right check digit: an engine does not make one up. One that differs from a known number in a character or
    two is that number, misread, unless both are printed here and both are valid."""
    role, e = "seller" if field == "supplier_gstin" else "buyer", evidence(field, value, segs)
    out = {s.norm for s in find_spots(field, segs) if s.conf >= sure and gstin_ok(s.norm) and owner(s, supplier, segs)[0] == role}
    if e.spots and e.score < OWN:
        ours = [s.seg for s in e.spots]
        out |= {s.norm for s in find_spots(field, Page(t for t in segs if not any(t is o for o in ours))) if s.score == OWN and s.conf >= sure and gstin_ok(s.norm)}
    known = {normalise(field, v): v == value and bool(e.spots) and gstin_ok(v) for v in (value, other) if v}
    return next((g for g in sorted(out - known.keys()) if all(settled or edits(g, k) > 2 for k, settled in known.items())), None)


def not_the_supplier(name: str, gstin: str | None, segs: Page) -> bool | None:
    """This engine shows the name, but not as the supplier's: only inside a longer text ("Kindly quote ..."), outside the letterhead, the
    supplier's heading and the signature, or while another firm stands above the supplier's GSTIN. None when the engine does not show it."""
    e = evidence("supplier_name", name, segs)
    if e.spot is None:
        return True if e.partial else None
    if e.score < OWN and seller_name(name, e.spots, segs) is not None:
        return True
    want = normalise("supplier_name", name)
    def firm(s): return bool(_FIRM.search(s.text)) and not headings(s) and not address_like(s.text) and not classify(s.text, NUMBER_KEYS) and SequenceMatcher(None, want, normalise("supplier_name", s.text), autojunk=False).ratio() < 0.6
    for g in evidence("supplier_gstin", gstin, segs).spots if gstin else ():
        above = _column(segs, g.seg, up=True)
        if any(map(firm, above)) and not any(s.seg is t for s in e.spots for t in (*above, g.seg)):
            return True
    return False


_LABEL_LIKE = ("place of supply", "state of supply", "आपूर्ति का स्थान")


def names_the_supply(segs: Sequence[Seg]) -> bool:
    """The label "Place of Supply" stands on the page, perhaps with misread letters ("Pace of Suply")."""
    if any(classify(s.text, frozenset({"place_of_supply"})) for s in segs):
        return True
    texts = [re.sub(r"\s+", " ", s.text.casefold()) for s in segs]
    return any(SequenceMatcher(None, want, t[i:i + len(want)], autojunk=False).ratio() >= 0.8 for want in _LABEL_LIKE for t in texts for i in range(max(1, len(t) - len(want) + 1)))


def longer(value: str, segs: Sequence[Seg]) -> str | None:
    """The number of which this value is only a piece, "AB-2024-6616" for "2024-6616". None when the value also stands alone, or not at all.
    A label that the engine glued to the number ("InvoiceNo26001243") is no part of it."""
    want, found = re.sub(r"\s", "", _dashes(value)).casefold(), None
    if not want:
        return None
    for s in segs:
        for t in re.findall(r"[\w/\-]+", _dashes(s.text).casefold()):
            if (at := t.find(want)) < 0:
                continue
            before, after = t[:at], t[at + len(want):]
            glued = before.isalpha() and any(SequenceMatcher(None, before, w).ratio() >= 0.7 for w in ("invoice", "invoiceno", "bill", "billno", "no", "number"))
            if not (after or before) or glued and not after:
                return None
            found = found or s.text[max(0, s.text.casefold().find(t)):][:len(t)]
    return found


_GLUED = re.compile(r"(?<![\d.,])(\d[\d,]*(?:\.\d{1,2})?)\s*(?:/[-=]?)?\s*(?:inr|rs\.?|₹)?\s*(cr|dr|credit|debit|usd|eur|gbp|aed|lakhs?|lacs?|crores?)\b", re.I)


def glued(value: str, segs: Sequence[Seg]) -> str | None:
    """The amount with letters behind it that make it another one, also without a space: "1,180.00Cr", "1,180.00 INR Cr"."""
    want = parse_amount(value)
    return next((m[0] for s in segs for m in _GLUED.finditer(s.text) if parse_amount(m[1]) == want), None) if want else None


def joined(value: str, segs: Sequence[Seg]) -> bool:
    """The amount stands right behind the letters of its label, or the letters of a unit right behind it: "Total1,150.00"."""
    want = parse_amount(value)
    return want is not None and any(parse_amount(m[1]) == want for s in segs for m in re.finditer(r"(?<![\d.,])(\d[\d,]*(?:\.\d{1,2})?)(?![\d.,]?\d)", s.text)
                                    if re.search(r"[^\W\d_]$", s.text[:m.start()]) or re.match(r"[^\W\d_]", s.text[m.end():]))


# ------------------------------------------------------------------------------------------ rates
_RATE = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d{1,6})?)\s?%")


def _lines(segs: Sequence[Seg]) -> list[list[Seg]]:
    """The pieces of each printed line or table row, from left to right."""
    out: list[list[Seg]] = []
    for s in sorted(segs, key=lambda s: (s.box[1], s.box[0])):
        row = next((r for r in reversed(out[-3:]) if r[0].table == s.table and same_row(r[0].box, s.box)), None)
        row.append(s) if row else out.append([s])
    return [sorted(r, key=lambda s: s.box[0]) for r in out]


def _tax_rates(segs: Sequence[Seg], sure: float) -> dict[str, dict[Decimal, str]]:
    """{tax: {rate: line}}. The rate stands behind the label or in front of it, in the same cell or in one of its own: "CGST | 6% | 90.00", "6% CGST"."""
    out: dict[str, dict[Decimal, str]] = {}
    for row in _lines(segs):
        marks, line = [], " | ".join(s.text for s in row)          # labels and rates of this line in reading order
        for i, s in enumerate(row):
            marks += [(i, a, b, k) for k, a, b in classify(s.text, AMOUNT_KEYS) if k not in ("amount", "rate")]
            for m in _RATE.finditer(s.text):
                conf = min((s.words[j].conf for j in s.src[m.start():m.end()] if j >= 0), default=0) if s.words is not None else 100
                marks.append((i, m.start(), m.end(), Decimal(m[1]) if conf >= sure else None))
        marks.sort(key=lambda m: m[:2])
        def between(i, b, j, c): return row[i].text[b:c] if i == j else " ".join([row[i].text[b:], *(s.text for s in row[i + 1:j]), row[j].text[:c]])
        first = len(marks) > 1 and not isinstance(marks[0][3], str) and not re.search(r"\w", between(0, 0, *marks[0][:2]) + between(marks[0][0], marks[0][2], *marks[1][:2]))
        for (i, a, b, one), (j, c, d, two) in zip(marks, marks[1:]):
            rate, tax = (one, two) if first else (two, one)
            if tax in TAXES and isinstance(rate, Decimal):
                out.setdefault(tax, {})[rate] = line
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
