"""Which printed label does a value belong to?

`classify` names the label inside a piece of text; `label_of` looks at the text before the value, the
segments to its left, and the column header or heading above it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Sequence

from ..rules.parse import STATES
from .layout import Box, Seg, union

_ABOUT = r"(\s*(details?|particulars|info(rmation)?)\b)?"            # "Supplier Details", "From Details"
_STATE = "|".join(re.escape(n) for n, _ in STATES.values())

# label key -> what may be printed. When two overlap, the longer text wins.
_PATTERNS = {
    # amounts
    "taxable": r"(total\s*)?taxable(\s*(value|amount|amt))?|assessable\s*value|(amount|total|value)\s*before\s*tax|कर\s*योग्य(\s*(मूल्य|राशि))?",
    "subtotal": r"sub[\s\-]*total|gross\s*(total|amount|amt|value)|सकल\s*(राशि|योग)|उप\s*योग",
    "cgst": r"(add\s*:?\s*|total\s*)?c\.?\s?g\.?\s?s\.?\s?t(\s*(amount|amt))?|central\s*(gst|tax)(\s*amount)?|सीजीएसटी|केंद्रीय\s*कर|केन्द्रीय\s*कर",
    "sgst": r"(add\s*:?\s*|total\s*)?(s|ut)\.?\s?g\.?\s?s\.?\s?t(\s*/\s*utgst)?(\s*(amount|amt))?|state\s*(gst|tax)(\s*amount)?|एसजीएसटी|राज्य\s*कर",
    "igst": r"(add\s*:?\s*|total\s*)?i\.?\s?g\.?\s?s\.?\s?t(\s*(amount|amt))?|integrated\s*(gst|tax)(\s*amount)?|आईजीएसटी|एकीकृत\s*कर",
    "total_tax": r"total\s*(gst|tax)(\s*(amount|amt))?|tax\s*(amount|amt|total)|gst\s*(amount|amt|total)|कुल\s*(जीएसटी|कर(?!\s*योग्य))",
    "cess": r"(gst\s*)?(compensation\s*)?cess",
    "charge": r"freight|packing|forwarding|transport(ation)?\s*charges?|loading|insurance|handling|courier|delivery\s*charges?|cartage|hamali|postage"
              r"|(shipping|shipment|carriage|service|other|misc\w*\.?|extra|additional)\s*(charges?|fees?)|\btcs\b|\btds\b|भाड़ा|हमाली|ढुलाई|पैकिंग",
    "discount": r"(less\s*:?\s*)?(trade\s*|cash\s*)?discount|rebate|छूट",
    "round_off": r"round(ed|ing)?[\s\-]*off|rounding|\br\s*/\s*off|र\S*\s*ऑफ|पूर्णांक(न)?",
    "total": r"grand\s*total|total\s*(invoice\s*)?(amount|amt|value|payable|due)?(\s*(after|incl\w*|with)\s*(of\s*)?(tax|gst))?"
             r"|(invoice|bill)\s*(total|value|amount|amt)|(amount|amt)\s*(payable|due)|net\s*(amount|amt|payable|total)"
             r"|amount\s*after\s*tax|(amount\s*)?to\s*be\s*paid|कुल(\s*(राशि|योग))?|महायोग|(कुल\s*)?(देय|भुगतान\s*योग्य)\s*(राशि|रकम)",
    "not_amount": r"(total\s*(of\s*)?)?(qty|quantity)\b|total\s*(of\s*)?(items?|pcs|nos)\b|amount\s*paid|paid|advance|received|balance|previous|opening|saved"
                  r"|savings|mrp|hsn(/sac)?|\bsac\b|(पिछला|कुल|शेष|बाकी)?\s*(बकाया|शेष\s*राशि|बाकी)|अग्रिम|मात्रा",
    "rate": r"\brate\b|\bprice\b|gst\s*%|tax\s*%|\brate\s*%|(?<!\S)दर(?!\S)",
    "amount": r"\bamount\b|\bamt\b|\bvalue\b|राशि|रकम",
    # numbers and dates
    "invoice_no": r"(tax\s*)?(invoice|inv|bill)\s*\.?\s*((number|num|no|n०|id)\b\.?|#)|(document|doc|memo)\s*(number|no)\b\.?|invoice\s*#"
                  r"|(बिल|इनवॉइस|चालान|बीजक)\s*(नंबर|नं|संख्या|सं)\.?",
    "other_no": r"(previous|prev\.?|prior|last|earlier|old|against|linked|पिछल[ाीे]|पुरान[ाीे])\s*((tax\s*)?(invoice|inv|bill|document|doc|memo)\s*\.?\s*((number|num|no|id)\b\.?|#)|(बिल|इनवॉइस|चालान|बीजक)\s*(नंबर|नं|संख्या|सं)\.?)"
                r"|(p\.?\s?o\.?|purchase\s*order|order|challan|dc|delivery\s*note|l\.?r\.?|lorry\s*receipt|e[\s\-]*way\s*bill|ewb|ack\w*|irn"
                r"|reference|ref|vehicle|truck|a[/l|1]?c|account|bank|phone|mobile|mob|tel|contact|pan|cin|fssai|ifsc|customer|quotation|quote"
                r"|batch|serial|sr|sl|s|transport\w*\s*doc\w*|eway\s*bill)\s*\.?\s*(number|no|#|id)\b\.?|\bphone\b|\bmobile\b|\bifsc\b"
                r"|(delivery\s*)?challan|डिलीवरी\s*चालान|d\.?\s?c\.?\s*no\b\.?|order\s*ref\w*\.?|\bpan\b|\birn\b|\bpin(\s*code)?\b|(आदेश|वाहन|खाता|फोन|मोबाइल|ई-वे\s*बिल)\s*(नंबर|नं|संख्या|सं)\.?|buyer'?s?\s*order\s*(no\.?)?|delivery\s*note|(payment\s*)?terms|despatch\w*\s*(doc\w*|through)?",
    "invoice_date": r"(tax\s*)?(invoice|inv|bill|document|doc|memo)\s*\.?\s*(date|dt)|date\s*of\s*(issue|invoice)|(बिल|इनवॉइस|बीजक)\s*(की\s*)?(दिनांक|तारीख|तिथि)",
    "date": r"\bdated?\b|\bdt\b\.?|दिनांक|तारीख|तिथि",
    "other_date": r"(previous|prev\.?|prior|last|earlier|old|पिछल[ाीे]|पुरान[ाीे])\s*((tax\s*)?(invoice|inv|bill|document|doc|memo)\s*\.?\s*(date|dt)|(बिल|इनवॉइस|बीजक)\s*(की\s*)?(दिनांक|तारीख|तिथि))"
                  r"|(due|p\.?\s?o\.?|purchase\s*order|order|challan|delivery|supply|ack\w*|e[\s\-]*way\s*bill|dispatch|despatch|payment"
                  r"|valid\w*|expiry|exp|mfg|print\w*|lr|(transport|des?patch|dispatch|delivery|ship\w*|export|ref\w*)\w*\.?\s*doc\w*)\s*\.?\s*(date|dt|dated|on|until|till|upto)\b|date\s*of\s*(supply|payment|delivery|des?patch|dispatch)|(due|pay)\s*by"
                  r"|(आदेश|भुगतान|देय|डिलीवरी|चालान\s*डिलीवरी|आपूर्ति|नियत)\s*(की\s*)?(दिनांक|तारीख|तिथि)",
    "place_of_supply": r"place\s*of\s*supply|state\s*of\s*supply|supply\s*state|\bp\.?o\.?s\.?(?=\s*([:\-/|]|$)|\s+(\d\d?\s*[-–(]|" + _STATE + r"))|आपूर्ति\s*(का\s*)?स्थान",
    "words": r"((grand|net|gross|invoice|bill|amount|amt|total|value|sum|rupees|payable|chargeable)\W{0,3})*\(?\s*in\s*words\s*\)?|((grand|net|gross|invoice|bill|amount|amt|total|value|sum|rupees|payable|chargeable)\s*)+\(\s*words\s*\)|शब्दों\s*में",
    "tax_words": r"(total\s*)?(gst|tax)\s*(amount|amt|value)?\s*\(?\s*in\s*words\s*\)?",
    # parties
    "gstin": r"gst\s*in(\s*/\s*uin)?|gst\s*(reg\w*\.?\s*)?(no|number)\b\.?|जीएसटीआईएन|जीएसटी\s*(नं|नंबर|संख्या)\.?",
    "seller": r"(seller|supplier|(sold|issued|supplied|billed)\s*by|bill(ed)?\s*from|vendor|consignor|from\s*:(?!.{0,60}\bto\s*:)|विक्रेता|आपूर्तिकर्ता)" + _ABOUT +
              r"|^\W*from(\s*details)?(?=\W*$|\s+(?!(our|the|to|date|time|jan|feb|mar|apr|may|june?|july?|aug|sep|oct|nov|dec)\w*\b)(?-i:[A-Z]))(?!.{0,60}\bto\b)",
    "buyer": r"(buyer|(bill(ed)?|invoiced?|sold|sale|issued|supplied)\s*to|customer|recipient|purchaser|(purchased|ordered|bought)\s*by"
             r"|purchasing\s*(entity|party|company|firm|dealer)|m/s\s*:|party(\s*name|\s*details)?|receiver|client(\s*(name|details))?|क्रेता|खरीदार|ग्राहक)" + _ABOUT,
    "consignee": r"consignee|ship(ped|ping|ment)?[\s\-]*(to|address|add\b\.?|details|location)(\s*party)?|des?patch(ed)?[\s\-]*to|dispatch(ed)?[\s\-]*to"
                 r"|deliver(ed|y)?[\s\-]*(to|at|address|add\b\.?|location|point)|drop\s*(point|location)|unloading\s*(at|point)|(notify|delivery|shipping|receiving|consignee)\s*party",
    "billing": r"billing\s*(address|details|name)",
    # "Original for Buyer" says who keeps this sheet, not whose details follow. Longer than "buyer", so it wins.
    "copy_mark": r"(original|duplicate|triplicate|quadruplicate|extra|office|(first|second|third|fourth|1st|2nd|3rd|4th)\s*copy)(\s*copy)?\s*[-:(]*\s*"
                 r"(for|to)?\s*(the\s+)?(buyer|recipient|customer|receiver|consignee|purchaser|transporter|supplier|seller|consignor|vendor)"
                 r"|(buyer|recipient|customer|receiver|consignee|purchaser|transporter|supplier|seller|consignor|vendor)('?s)?\s*'?\s*copy"
                 r"|copy\s*(for|to|of)\s*(the\s+)?(buyer|recipient|customer|receiver|consignee|purchaser|transporter|supplier|seller|consignor|vendor)",
    "tagline": r"(थोक|फुटकर|खुदरा|रिटेल|होलसेल)[^|,:]{0,30}विक्रेता|(whole\s*sale|retail)\w*\W+((and|&)\s*)?((whole\s*sale|retail)\w*\s*)?(seller|supplier|vendor)s?",
    "addressee": r"^\s*m/s\b\.?" + _ABOUT,
    "third_party": r"transporter(\s*(name|details|id))?|transport\s*(details|name|gst\w*|id)|e[\s\-]*commerce(\s*operator)?|agent|broker|job\s*worker"
                   r"|(warehouse|carrier|courier|logistics|principal|branch|godown)\s*(details|address|name)|dispatch(ed)?\s*from",
}
_COMPILED = {k: re.compile(p, re.I) for k, p in _PATTERNS.items()}
AMOUNT_KEYS = frozenset({"taxable", "subtotal", "cgst", "sgst", "igst", "total_tax", "cess", "charge", "discount",
                         "round_off", "total", "not_amount", "rate", "amount"})
NUMBER_KEYS = frozenset({"invoice_no", "other_no", "gstin", "invoice_date", "date", "other_date", "place_of_supply"})
DATE_KEYS = frozenset({"invoice_date", "date", "other_date", "invoice_no", "other_no", "gstin", "place_of_supply"})
PARTY_KEYS = frozenset({"seller", "buyer", "billing", "consignee", "third_party", "addressee"})


@lru_cache(maxsize=20_000)
def _matches(text: str) -> tuple[tuple[str, int, int], ...]:
    found = []
    for key, rx in _COMPILED.items():
        for m in rx.finditer(text):
            a, b = m.span()
            if b == a or (a and text[a - 1].isalnum() and text[a].isalnum() and text[a].isascii()):
                continue
            if b < len(text) and text[b].isalpha() and text[b - 1].isalpha() and text[b].isascii():
                continue
            found.append((key, a, b))
    found.sort(key=lambda t: t[1] - t[2])
    kept: list[tuple[str, int, int]] = []
    for k, a, b in found:
        if all(b <= c or a >= d for _, c, d in kept):
            kept.append((k, a, b))
    return tuple(sorted(kept, key=lambda t: t[1]))


_GRAND = re.compile(r"grand|invoice|bill|महायोग", re.I)
_FINAL = re.compile(r"payable|due|net|after|incl|with", re.I)


def total_rank(label: str) -> int:
    """"Grand Total" says more than a bare "Total", which may sit under any column or before the tax."""
    return 3 if _GRAND.search(label) else 2 if _FINAL.search(label) else 1


def classify(text: str, keys: frozenset[str]) -> list[tuple[str, int, int]]:
    """Labels in reading order as (key, start, end), limited to `keys`."""
    return [m for m in _matches(text) if m[0] in keys]


def same_row(a: Box, b: Box) -> bool:
    overlap = min(a[3], b[3]) - max(a[1], b[1])
    return overlap > 0.5 * min(a[3] - a[1], b[3] - b[1])


def same_column(a: Box, b: Box) -> bool:
    overlap = min(a[2], b[2]) - max(a[0], b[0])
    return overlap > 0.3 * min(a[2] - a[0], b[2] - b[0])


def left_label(segs: Sequence[Seg], seg: Seg, start: int, box: Box, keys: frozenset[str]):
    """Nearest label before the value on its own row: (key, box, printed label) or None."""
    inline = classify(seg.text[:start], keys)
    if inline:
        k, a, b = inline[-1]
        return k, seg.span_box(a, b), seg.text[a:b]
    row = [s for s in segs if s is not seg and s.box[2] <= box[0] + 1 and same_row(s.box, box)]
    for s in sorted(row, key=lambda s: -s.box[2]):
        if hits := classify(s.text, keys):
            k, a, b = hits[-1]
            return k, s.span_box(a, b), s.text[a:b]
    return None


_FIGURE = re.compile(r"(?<![\d.,])\d[\d,]*(\.\d+)?(?![\d.,]|\s?%)")


_OPENS = re.compile(r"\W*(e[\s\-]*way|eway|due|previous|prev\.?|prior|last|earlier|old|linked|against|p\.?\s?o\.?|purchase(\s*order)?|sales?\s*order|order|challan|delivery(\s*(note|challan))?|dispatch|despatch"
                    r"|shipping|transport\w*|l\.?r\.?|ack\w*|payment|expiry|valid\w*|(previous|prev\.?|prior|last|earlier|old|due)\s*(invoice|bill|doc\w*)|पिछल[ाीे]|पुरान[ाीे]|ई[\s\-]*वे|देय|आदेश|भुगतान|डिलीवरी)\W*", re.I)


def opened_above(segs: Sequence[Seg], label: Box) -> str | None:
    """A label that was wrapped: "E-Way" on the line before "Bill No:", "Due" before "Date:". The word that says whose number or date it is, or None."""
    line = label[3] - label[1]
    above = [s for s in segs if s.box[3] <= label[1] + 0.3 * line and label[1] - s.box[3] < 1.2 * line and (_wide(label) or _wide(s.box) or abs(s.box[0] - label[0]) < 2 * line)]
    near = max(above, key=lambda s: (s.box[3], s.box[1]), default=None)
    return near.text.strip() if near and _OPENS.fullmatch(near.text) else None


def above_label(segs: Sequence[Seg], seg: Seg, box: Box, keys: frozenset[str], *, reach: float | None = None):
    """Column header above the value: skips figures, stops at the first other text. (key, box, printed label) or None."""
    column = [s for s in segs if s is not seg and s.box[3] <= box[1] + 0.3 * (box[3] - box[1])
              and same_column(s.box, box) and s.box[2] - s.box[0] < _too_wide(seg) and s.table == seg.table]
    generic = None
    for s in sorted(column, key=lambda s: -s.box[3]):
        if reach is not None and box[1] - s.box[3] > reach:
            break
        hits = [h for h in classify(s.text, keys)]
        if hits and _FIGURE.search(s.text[hits[0][2]:]):
            continue                                   # "Freight 50.00" labels its own figure, not the ones below
        if hits:
            # In an OCR row several headers can sit in one segment: take the one over the value.
            k, a, b = max(hits, key=lambda h: (_overlap(s.span_box(h[1], h[2]), box), h[0] != "rate"))
            hit = (k, s.span_box(a, b), s.text[a:b])
            if k not in ("amount", "rate"):
                return ("rate", *hit[1:]) if generic and generic[0] == "rate" else hit
            generic = generic or hit
        elif sum(c.isalpha() for c in s.text) > 3 and not any(c.isdigit() for c in s.text) and not _across(segs, s, box):
            break
    return generic


def _across(segs: Sequence[Seg], s: Seg, box: Box) -> bool:
    """A note in one cell across the whole table of a transcript, between two rows of goods, ends no column."""
    return s.table is not None and s.box[2] - s.box[0] > 3 * (box[2] - box[0]) and not any(o is not s and o.table == s.table and same_row(o.box, s.box) for o in segs)


def _too_wide(seg: Seg) -> float:
    return float("inf") if seg.words is not None or seg.box[2] > 10_000 else 50_000.0


def _overlap(a: Box, b: Box) -> float:
    return min(a[2], b[2]) - max(a[0], b[0])


@dataclass(frozen=True)
class Heading:
    role: str                  # a party key, "mixed" (the buyer and another role in one heading) or "unclear"
    box: Box
    seg: Seg
    span: tuple[int, int]


def headings(seg: Seg) -> list[Heading]:
    """The party headings in one piece of text. "Ship To (Buyer)" is one heading with two roles, "Seller     Buyer" is two."""
    groups: list[list[tuple[str, int, int]]] = []
    for hit in classify(seg.text, PARTY_KEYS):
        if groups and re.fullmatch(r"[ ()/&,:\-]{0,3}(and|or)?[ ()/&,:\-]{0,3}", seg.text[groups[-1][-1][2]:hit[1]], re.I):
            groups[-1].append(hit)
        else:
            groups.append([hit])
    out = []
    for g in groups:
        roles, a, b = {k for k, _, _ in g}, g[0][1], g[-1][2]
        role = g[0][0] if len(roles) == 1 else "unclear" if "seller" in roles else "mixed" if roles & {"buyer", "billing"} else "consignee"
        out.append(Heading(role, seg.span_box(a, b), seg, (a, b)))
    return out


def _wide(box: Box) -> bool:
    """A transcript line outside tables: it has an order from left to right, but no positions."""
    return box[2] - box[0] >= 50_000


def party_of(segs: Sequence[Seg], seg: Seg, start: int, box: Box, order: tuple[int, int] = (0, 1), first: int = 0) -> tuple[str | None, Box | None]:
    """Whose block is this value in: (role, box of its heading), or (None, None) when no heading stands before or above it.

    `order` is (index, count) of this value among its likes in the same text, `first` where its own text starts: OCR and
    transcripts often join two columns into one line. With several headings side by side the value has to belong to exactly
    one of them, by position or by order; otherwise the role is "unclear"."""
    line = box[3] - box[1]
    if inline := [h for h in headings(seg) if first <= h.span[0] and h.span[1] <= start]:
        return inline[-1].role, inline[-1].box
    own_label = bool(classify(seg.text[first:start], frozenset({"gstin"})))
    row = [s for s in segs if s is not seg and s.box[2] <= box[0] + 1 and same_row(s.box, box)]
    if row and not first:                              # "Buyer GSTIN |" in the cell before it, but not a whole block at its left
        s = max(row, key=lambda s: s.box[2])
        if (hs := headings(s)) and not re.sub(r"[\W_]|gst\s*in|\bgst\b|\bno\b|\bname\b", "", s.text[hs[-1].span[1]:], flags=re.I) \
                and (not own_label or box[0] - s.box[2] < 3 * line):
            return hs[-1].role, hs[-1].box
    a = seg.span_box(first, max(first + 1, start))
    unit = union([a, box])                             # "GSTIN: 27..." lines up with its heading as a whole
    above = [h for s in segs if s is not seg and s.box[3] <= box[1] + 0.3 * line for h in headings(s)]
    while above:
        low = max(above, key=lambda h: h.box[3])
        row = sorted((h for h in above if h is low or same_row(h.box, low.box)), key=lambda h: (h.box[0], h.span[0]))
        above = [h for h in above if h not in row]
        if len(row) > 1 and _wide(low.box):
            return (row[order[0]].role, _slot(row[order[0]])) if order[1] == len(row) else ("unclear", low.box)
        near = [h for h in row if _wide(h.box) or _wide(unit) or same_column(h.box, unit) or abs(h.box[0] - unit[0]) < 2 * line]
        if len(row) > 1 and near:
            far = sorted((min(abs(h.box[0] - unit[0]), abs(h.box[0] + h.box[2] - unit[0] - unit[2]) / 2), i) for i, h in enumerate(row))
            if len({h.role for h in row}) == 1 or far[0][0] < 0.5 * far[1][0]:
                return row[far[0][1]].role, row[far[0][1]].box
            return "unclear", low.box
        if near:
            return near[0].role, near[0].box
    return None, None


def _slot(h: Heading) -> Box:
    """Tells two headings in one transcript line apart, since both have the box of the whole line."""
    return (h.box[0] + h.span[0], h.box[1], h.box[2], h.box[3])
