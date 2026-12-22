"""What the second read says about item lines, rates and extra charges, so that honest bills do not fail the rules."""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Sequence

from ..rules import Adjustment, Evidence as RuleContext, parse_amount
from .evidence import AMOUNT, amount_label, signed
from .labels import AMOUNT_KEYS, above_label, classify, same_row
from .layout import Seg

_PERCENT = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d{1,3})?)\s?%")
_INCLUSIVE = re.compile(r"\b(inclusive\s+of\s+(all\s+)?(tax|gst)|incl\.?\s*(of\s*)?(tax|gst)|(tax|gst)\s+(is\s+)?included)", re.I)
_SIGN = {"charge": 1, "cess": 1, "discount": -1}
_NO = r"\s*[:\-(]*\s*(no|n|nil|n\.?\s?/?a\.?|not\s+applicable)\b"
_REVERSE = re.compile(r"\brcm\b|reverse\s*charge(\s*(basis|mechanism))?(\s*\(?\s*(y(es)?\s*/\s*no?|rcm)\s*\)?)?", re.I)
_YES = re.compile(r"\W*(y|yes|applicable|true)\b", re.I)
_PAYABLE = re.compile(r"(payable|liable|paid|charged?)\b.{0,40}\b(on|under|by|as\s+per)\s+(the\s+)?reverse\s*charge", re.I)
_REST = r"(\s+(unit|developer|supply|supplies|invoice|dealer|scheme|person|goods|services))*"      # "Supply to SEZ Unit: No"
_COMPOSITION = re.compile(r"composition\s+(taxable|tax|dealer|scheme|levy)|not\s+(eligible|entitled|authori[sz]ed)\s+to\s+collect\s+(any\s+)?(tax|gst)", re.I)
_SPECIAL = re.compile(r"\bsez\b|special\s+economic\s+zone|\bexports?\s+(invoice|under|of\s+(goods|services)|suppl\w+|with|without)|suppl\w+\s+(meant\s+)?"
                      r"(for|to)\s+exports?|\b(under|against)\s+(lut|bond)\b|letter\s+of\s+undertaking|deemed\s+exports?", re.I)
_NIL = re.compile(r"\bexempt(ed)?\b|\b(nil|zero)[\s\-]*rated\b|\bnon[\s\-]*gst\b", re.I)


def _stated(rx: re.Pattern, segs: Sequence[Seg]) -> bool:
    """The page says so, and does not answer the point with "No" or "N.A."."""
    for s in segs:
        for m in rx.finditer(s.text):
            tail = re.sub("^" + _REST, "", s.text[m.end():], flags=re.I)
            if not re.match(_NO, tail if tail.strip(" :-") else _next_cell(segs, s), re.I):
                return True
    return False


def _next_cell(segs: Sequence[Seg], seg: Seg) -> str:
    right = [s for s in segs if s is not seg and same_row(s.box, seg.box) and s.box[0] >= seg.box[2] - 1]
    return min(right, key=lambda s: s.box[0]).text if right else ""


def _reverse_charge(segs: Sequence[Seg]) -> bool:
    """Only when the bill says so. Most bills print "Reverse charge: No"."""
    said = []
    for s in segs:
        for m in _REVERSE.finditer(s.text):
            tail = s.text[m.end():].strip() or _next_cell(segs, s)
            said.append(False if re.match(_NO, tail, re.I) else bool(_YES.match(tail) or _PAYABLE.search(s.text)
                        and not re.search(r"\b(not|whether|if|no)\b", s.text, re.I)))
    return any(said)


def _rate(segs: Sequence[Seg], seg: Seg) -> Decimal | None:
    """Total GST rate shown on this segment's row: CGST 9% + SGST 9% counts as 18%."""
    single = []
    for s in segs:
        if s is not seg and not same_row(s.box, seg.box):
            continue
        for m in _PERCENT.finditer(s.text):
            keys = {k for k, _, _ in classify(s.text, AMOUNT_KEYS)}
            above = []
            if not keys:                                # a bare "9%" is named by its column headers
                above = [o.text for o in segs if o.table == s.table and o.box[3] <= s.box[1] and o.box[0] <= s.box[0] + 1 and o.box[2] >= s.box[2] - 1]
            if "discount" in keys or any(re.search(r"\bdisc", t, re.I) for t in above):
                continue
            split = [t for t in above if re.search(r"\b[CS]GST\b", t)]
            named = bool(split)
            if any(re.search(r"\b(I?GST|tax)\b", t, re.I) for t in split):
                return None                             # this column header could mean either
            half = bool(keys & {"cgst", "sgst"}) or named
            single.append((Decimal(m[1]), half))
    if not single:
        return None
    halves = [r for r, h in single if h]
    if halves:
        return sum(halves) if len(halves) == 2 else 2 * halves[0] if len(halves) == 1 else None
    if len(single) == 2 and single[0][0] == single[1][0]:
        return 2 * single[0][0]
    return single[0][0] if len(single) == 1 else None


def _row_text(segs: Sequence[Seg], seg: Seg) -> str:
    return " | ".join(s.text for s in segs if s.table == seg.table and same_row(s.box, seg.box))


def _goods(segs: Sequence[Seg], seg: Seg) -> bool:
    """A table row with a name, a code, a quantity and a price as well as an amount. A row of totals has figures only."""
    return seg.table is not None and bool(re.search(r"[^\W\d_]{3,}", _row_text(segs, seg))) and sum(bool(re.fullmatch(r"[\d.,]+", c)) for c in _row_text(segs, seg).split(" | ")) >= 3


_QUANTITY = re.compile(r"\b(qty|quantity|nos|pcs)\b|मात्रा|परिमाण", re.I)
_ARTICLE = re.compile(r"\b(item|particulars|description|product|goods|article|commodity|service)s?\b|विवरण|वस्तु|सामान", re.I)


def _goods_table(segs: Sequence[Seg], label: tuple) -> bool:
    """Does this column header belong to the table of goods? A summary per tax rate or HSN code repeats the taxable value, so it proves no sum."""
    head = " ".join(s.text for s in segs if same_row(s.box, label))
    return bool(_QUANTITY.search(head) or _ARTICLE.search(head))


def _figures(text: str) -> list[str]:
    return [c for c in text.split(" | ") if re.fullmatch(r"[\d.,]+", c.strip())]


def _sum_row(segs: Sequence[Seg], items: list[tuple[Decimal, Seg]]) -> bool:
    """The last row is the sum of the ones above: no goods, no rate, and at most a quantity beside it."""
    value, seg = items[-1]
    text = _row_text(segs, seg)
    if re.search(r"[^\W\d_]{2,}|\d\s*%", text):
        return False
    return len(_figures(text)) < 3 or len(items) > 2 and value == sum(v for v, _ in items[:-1])


def _stacked(segs: Sequence[Seg], bases: set[Decimal]) -> tuple[Decimal, ...]:
    """Item lines of a narrow receipt that the transcript wrote one figure per line: quantity, price, amount.

    Three figures in a row belong together when the amount is quantity times price, or less by a discount. Such a guess counts only
    when these amounts add up to the printed taxable value exactly."""
    column = [None if s.table is not None or not re.fullmatch(r"\s*(₹|rs\.?)?\s*\d[\d,]*(\.\d+)?\s*", s.text, re.I) else parse_amount(s.text) for s in segs]
    out, i = [], 0
    while i + 2 < len(column):
        q, p, a = column[i:i + 3]
        if q and p and a and q * p * Decimal("0.7") <= a <= q * p + Decimal("0.01"):
            out.append(a)
            i += 3
        else:
            i += 1
    return tuple(out) if len(out) >= 2 and sum(out) in bases else ()


def rule_context(segs: Sequence[Seg]) -> RuleContext:
    lines: dict[tuple, list[tuple[Decimal, Seg]]] = {}
    found: dict[tuple, tuple[str, Decimal, bool, tuple, bool]] = {}      # adjustments, each printed charge once
    columns, rates, base_at, bases = set(), set(), None, set()
    unread, used = [], set()                            # charges without an amount beside them; labels that have one
    for seg in segs:
        for m in AMOUNT.finditer(seg.text):
            start, _, sign = signed(seg.text, m)
            value = parse_amount(m[1])
            if value is None:
                continue
            key, hit, strong = amount_label(segs, seg, m.start(1), seg.span_box(*m.span(1)))
            if strong and key in _SIGN and _goods(segs, seg):
                key, strong = "amount", False           # "Loading | 996719 | 1 | 2,133.00" is a service sold, not a charge on top
                hit = above_label(segs, seg, seg.span_box(*m.span(1)), AMOUNT_KEYS)
                if not hit or hit[0] not in ("amount", "taxable"):
                    continue
                key = hit[0]
            if strong and key == "taxable":
                bases.add(value)
            if strong and key == "taxable" and base_at is None:
                base_at = seg.box[1], seg.box[0]
            if strong and hit:
                used.add(hit[1])
            if strong and key in (*_SIGN, "round_off") and value:
                less = sign < 0 or bool(re.search(r"\bless\b", seg.text, re.I))
                explicit = bool(re.search(r"\b(add|less)\b|\(\s*[-+]\s*\)", seg.text, re.I)) and key != "round_off"
                amount = -value if less else value * _SIGN.get(key, 1)
                bare = key == "round_off" and (sign == 0 or not less) and not re.search(r"\+\s*\)?\s*(₹|Rs\.?)?\s*$", seg.text[:start])
                # A cess or round-off repeated in a table and a summary is one amount. So is a charge with the same name.
                name = key if key in ("cess", "round_off") else re.sub(r"\W", "", hit[2]).casefold()
                found.setdefault((name, value), (key, amount, bare, (seg.box[1], seg.box[0]), explicit))
            elif not strong and hit and key in _SIGN and value and seg.table is not None:
                columns.add(key)
            elif not strong and key in ("taxable", "amount") and hit:
                lines.setdefault((key != "taxable", hit[1]), []).append((value, seg))
        labels = classify(seg.text, AMOUNT_KEYS)
        if labels and labels[0][0] in _SIGN and not AMOUNT.search(seg.text):
            row = [s for s in segs if s is not seg and same_row(s.box, seg.box)]
            tail = seg.text[labels[0][2]:].strip(" :-.")
            named = labels[0][1] <= 6 and (len(tail) <= 3 or re.search(r"unclear|illegible|\?|\ufffd|_{2,}|\.{3,}", tail, re.I))
            if named and not any(AMOUNT.search(s.text) or classify(s.text, AMOUNT_KEYS) for s in row):
                unread.append(seg.span_box(*labels[0][1:]))
        if {k for k, _, _ in labels} & {"cgst", "sgst", "igst"}:
            r = _rate(segs, seg) if _PERCENT.search(seg.text) else None
            if r is None and (m := _PERCENT.fullmatch(_next_cell(segs, seg).strip(" @()"))):
                r = Decimal(m[1]) * (1 if labels[-1][0] == "igst" else 2)
            if r is not None:
                rates.add(r)
    complete, amounts, line_rates, named, by_rate = bool(rates), (), (), True, ()
    goods = [k for k in lines if _goods_table(segs, k[1])]
    if goods:                                           # the first item table; prefer a "taxable" column
        first = min(goods, key=lambda k: (k[0], k[1][1], -k[1][0]))          # the last column of amounts
        items, named = lines[first], not first[0]
        if _sum_row(segs, items):
            items = items[:-1]
        amounts = tuple(v for v, _ in items)
        each = [_rate(segs, s) for _, s in items]
        if each and all(r is not None for r in each):
            line_rates, complete = tuple(each), True
        rates |= {r for r in each if r is not None}
    if other := [k for k in lines if k not in goods and not k[0]]:       # a summary of the taxable value per tax rate
        items = lines[min(other, key=lambda k: k[1][1])]
        each = [_rate(segs, s) for _, s in items]
        if len(items) > 1 and each[-1] is None:         # its own sum
            items, each = items[:-1], each[:-1]
        if all(r is not None for r in each):
            by_rate, complete = tuple((v, r) for (v, _), r in zip(items, each)), True
        rates |= {r for r in each if r is not None}
    if not amounts:
        amounts = _stacked(segs, bases)
    kinds = {k for k, *_ in found.values()}
    return RuleContext(
        line_amounts=amounts, line_rates=line_rates, by_rate=by_rate, printed_rates=tuple(sorted(rates)), lines_taxable=named, rates_complete=complete,
        adjustments=tuple(Adjustment(v, k, None if base_at is None else y > base_at, bare, add) for k, v, bare, y, add in found.values()),
        unknown_charges=any(b not in used for b in unread) or bool(columns & {"charge", "cess"} - kinds), line_discounts="discount" in columns,
        tax_inclusive=any(_INCLUSIVE.search(s.text) for s in segs), nil_rated=any(_NIL.search(s.text) for s in segs),
        reverse_charge=_reverse_charge(segs), composition=_stated(_COMPOSITION, segs), special_supply=_stated(_SPECIAL, segs))
