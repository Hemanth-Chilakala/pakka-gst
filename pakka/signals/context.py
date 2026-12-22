"""What the second read says about item lines, rates and extra charges, so that honest bills do not fail the rules."""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Sequence

from ..rules import Evidence as RuleContext, parse_amount
from .evidence import _amount_label, _AMOUNT
from .labels import AMOUNT_KEYS, classify, same_row
from .layout import Seg

_PERCENT = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d{1,3})?)\s?%")
_INCLUSIVE = re.compile(r"\b(inclusive\s+of\s+(all\s+)?(tax|gst)|incl\.?\s*(of\s*)?(tax|gst)|(tax|gst)\s+(is\s+)?included)", re.I)
_SIGN = {"charge": 1, "cess": 1, "discount": -1}


def _rate(segs: Sequence[Seg], seg: Seg) -> Decimal | None:
    """Total GST rate shown on this segment's row: CGST 9% + SGST 9% counts as 18%."""
    single = []
    for s in segs:
        if s is not seg and not same_row(s.box, seg.box):
            continue
        for m in _PERCENT.finditer(s.text):
            keys = {k for k, _, _ in classify(s.text, AMOUNT_KEYS)}
            above = ""
            if not keys:                                # a bare "9%" is named by its column headers
                above = " ".join(o.text for o in segs if o.box[3] <= s.box[1] and o.box[0] <= s.box[0] + 1 and o.box[2] >= s.box[2] - 1)
            if "discount" in keys or re.search(r"\bdisc", above, re.I):
                continue
            half = bool(keys & {"cgst", "sgst"}) or bool(re.search(r"\b[CS]GST\b", above) and not re.search(r"\bIGST\b", above))
            single.append((Decimal(m[1]), half))
    if not single:
        return None
    halves = [r for r, h in single if h]
    if halves:
        return sum(halves) if len(halves) == 2 else 2 * halves[0] if len(halves) == 1 else None
    if len(single) == 2 and single[0][0] == single[1][0]:
        return 2 * single[0][0]
    return single[0][0] if len(single) == 1 else None


def rule_context(segs: Sequence[Seg]) -> RuleContext:
    lines: dict[tuple, list[tuple[Decimal, Seg]]] = {}
    adjustments: list[Decimal] = []
    charges, rates = False, set()
    for seg in segs:
        for m in _AMOUNT.finditer(seg.text):
            a, b = m.span(1)
            value = parse_amount(m[1])
            if value is None:
                continue
            box = seg.span_box(a, b)
            key, hit, strong = _amount_label(segs, seg, a, box)
            if strong and key in (*_SIGN, "round_off") and value:
                negative = re.search(r"[-−(]\s*(₹|Rs\.?)?\s*$", seg.text[:a]) or re.search(r"\bless\b", seg.text, re.I)
                if key == "round_off":
                    adjustments += [-value] if negative else [value, -value]
                else:
                    adjustments.append(-value if negative else _SIGN[key] * value)
                    charges = True
            elif not strong and key in ("taxable", "amount") and hit:
                lines.setdefault((key != "taxable", hit[1]), []).append((value, seg))
        labels = classify(seg.text, AMOUNT_KEYS)
        if labels and labels[0][0] in _SIGN and not _AMOUNT.search(seg.text):
            row = [s for s in segs if s is not seg and same_row(s.box, seg.box)]
            if row and not any(_AMOUNT.search(s.text) or classify(s.text, AMOUNT_KEYS) for s in row):
                charges = True                          # a charge is printed, but its amount was not read
        if {k for k, _, _ in labels} & {"cgst", "sgst", "igst"} and _PERCENT.search(seg.text):
            r = _rate(segs, seg)
            if r is not None:
                rates.add(r)
    amounts, line_rates, named = (), (), True
    if lines:                                           # the first item table; prefer a "taxable" column
        first = min(lines, key=lambda k: (k[0], k[1][1]))
        items, named = lines[first], not first[0]
        amounts = tuple(v for v, _ in items)
        found = [_rate(segs, s) for _, s in items]
        if all(r is not None for r in found):
            line_rates = tuple(found)
            rates |= set(found)
    return RuleContext(amounts, line_rates, tuple(sorted(rates)), tuple(adjustments), named, charges,
                       any(_INCLUSIVE.search(s.text) for s in segs))
