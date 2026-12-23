"""The block of amounts between the taxable value and the total, read as a whole.

A sum that happens to work proves nothing when a line of it was not understood. So every figure from the taxable value to the
total, and every later figure that could change what has to be paid, must have a label that is known word for word, a clear
direction, and its place in one running sum:

    taxable value + taxes + charges - discounts +/- round-off = total       (lesser totals must equal the sum so far)

`reconcile` returns the first line that breaks this as text, or None. What needs no explanation, and why:

    a figure equal to an amount already explained         tax summaries repeat the amounts of the bill
    a summary row: three figures, or two and a rate       it splits amounts by rate or HSN code
    advance, balance, quantity                            their labels say that they are not part of this bill's total
    account, phone and reference numbers, units, "15 days"  no money
    numbered terms, and what falls due under a condition  "Interest after 30 days", "Cheque return charges Rs. 500"

`contradictions` asks the OCR engine the opposite question: does it see, for certain, an amount line that Read B left out?
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping, Sequence

from ..rules import grouping_ok, parse_amount
from .closed import _CURRENCIES, _FURNITURE, _RATE, CONTACT, REFERENCE, address_like
from .evidence import _DATE, AMOUNT, OWN, amount_label, evidence, signed
from .labels import AMOUNT_KEYS, NUMBER_KEYS, classify, same_column, same_row
from .layout import Seg

TAXES = ("cgst", "sgst", "igst")
_ZERO = Decimal(0)
_CENT = Decimal("0.02")
_ADD = re.compile(r"\badd\b|\bplus\b|\(\s*\+\s*\)|\+\s*(₹|rs\.?|inr)?\s*$|जोड़", re.I)
_LESS = re.compile(r"\bless\b|\bminus\b|\(\s*[-−–]\s*\)|घटा", re.I)
_LABEL_WORDS = re.compile(r"\b(add|less|plus|minus|output|input|rs|inr|rupees?|amt|amount|value|total|net|tax|taxes|gst|sum|bill|invoice|charges?|fees?|exp|expenses?|cost|on|of|the|after|before|all|and|or|to|be|in"
                          r"|figures?|payable|incl(uding|usive)?|excl(uding|usive)?|adj(ustments?)?|rounding|rounded|off|for|this|current|local|special|trade|cash|other|courier|paise|a|b|c|d|e|i|ii|iii|iv|v)\b"
                          r"|जोड़े?ं?|घटाएं|घटाएँ|राशि|रकम|कर|कुल|रुपये|रुपए|योग|मूल्य|देय|शुल्क|और|एवं|व|का|की|के", re.I)
_TURNS = re.compile(r"घटा|छूट|वापस|वापिस|पिछल|पुरान|अग्रिम|बकाया|बाकी|शेष|जमा|नामे|ब्याज|जुर्माना|रिफंड|कटौती|रद्द", re.I)
_UNIT = re.compile(r"\s*(days?|hrs?|hours?|months?|years?|pcs|nos?|units?|kgs?|gms?|ltrs?|box(es)?|bags?|items?|pages?|packages?|pkgs?|cartons?|copies|km|mtrs?|दिन)\b", re.I)
_CONDITION = re.compile(r"\b(cheque|interest|late|delay\w*|overdue|penalty|within|if|minimum|p\.?a\.?|per\s+(day|annum|month)|warranty|jurisdiction)\b|^\W*\d{1,2}[.)]\s*\D", re.I)
_OWED = re.compile(r"\bbalance\b|\bdue\b|payable|शेष|बाकी|बकाया", re.I)
_OLD = re.compile(r"previous|opening|\bold\b|\blast\b|earlier|पिछला|पुराना", re.I)
_UNREAD = re.compile(r"\bunclear\b|\billegible\b|\[\s*\?+\s*\]|\ufffd|_{3,}|\?{2,}", re.I)
_TAIL = re.compile(r"\s*(/[-=])?\s*(only|inr|rs\.?|मात्र|रुपये)?[\s.,;:|)\]*]*", re.I)
_MINUS_TAIL = re.compile(r"\s*(/[-=])?\s*(\(\s*[-−–]\s*\)|[-−–])[\s|]*", re.I)


@dataclass(frozen=True)
class Figure:
    text: str                  # its line, for the reviewer
    seg: Seg
    value: Decimal
    signs: tuple[int, ...]     # (1,), (-1,) or both when the print leaves it open
    key: str | None            # its label
    label: str                 # everything printed as its label
    problem: bool = False      # what stands behind it is not understood
    at: int = 0


def _place(f) -> tuple[float, float, int]:
    return f.seg.box[1], f.seg.box[0], f.at if isinstance(f, Figure) else f.span[0]


def label_rest(text: str) -> str:
    """What is left of a label once every known word is taken away. Empty means that the label is understood completely.

    Many bills print a label twice, in English and in Hindi, and the Hindi half is often misread: "Rounded Off | गठड ऑफ". When the
    English half is a complete label, the other half may stay unread, unless it holds a word that would change the direction."""
    text = whole = re.sub(_RATE, " ", text)
    for _, a, b in reversed(classify(text, AMOUNT_KEYS)):
        text = text[:a] + " " + text[b:]
    text = _LABEL_WORDS.sub(" ", text)
    if classify(re.sub(r"[^\x00-\u024f]", " ", whole), AMOUNT_KEYS) and not re.search(r"[A-Za-z$€£¥]|\[", text) and not _TURNS.search(whole):
        return ""
    return " ".join(re.findall(r"[^\W\d_][^\s]*|\[[^\]]*\]|[$€£¥]", text))


def figures(segs: Sequence[Seg]) -> list[Figure]:
    """Every figure that could be money, with its complete label."""
    out = []
    for seg in segs:
        if classify(seg.text, frozenset({"words", "tax_words"})):
            continue
        dates = [m.span() for m in _DATE.finditer(seg.text)]
        done = 0
        for m in AMOUNT.finditer(seg.text):
            a, b = m.span(1)
            value = parse_amount(m[1])
            tail = seg.text[m.end():]
            if value is None or any(x < b and a < y for x, y in dates) or _UNIT.match(tail) or len(re.sub(r"\D", "", m[1])) >= 9 and not re.search(r"[.,]", m[1]):
                continue
            _, _, sign = signed(seg.text, m)
            key, hit, strong = amount_label(segs, seg, a, seg.span_box(a, b))
            head = seg.text[done:a]
            if key and strong and hit[2] not in head:
                near = [s for s in segs if s.box == hit[1] and hit[2] in s.text]
                label = (near[0].text if near else hit[2]) + " " + head
            else:
                label = head
                if not re.search(r"[^\W\d_]", re.sub(r"\b(rs|inr)\b", "", head, flags=re.I)):
                    left = [s for s in segs if s is not seg and s.table == seg.table and s.box[2] <= seg.box[0] + 1 and same_row(s.box, seg.box) and re.search(r"[^\W\d_]", s.text)]
                    label = max(left, key=lambda s: s.box[2]).text + " " + head if left else head
            if not strong and (named := [h for h in classify(label, AMOUNT_KEYS) if h[0] not in ("amount", "rate")]):
                key, strong = named[-1][0], True         # "CGST Amt. | 73,118.45" below a "Taxable value" is still the CGST
            nxt = AMOUNT.search(tail)
            rest = tail[:nxt.start()] if nxt else tail
            back = bool(_MINUS_TAIL.fullmatch(rest))
            understood = back or _TAIL.fullmatch(rest) or nxt or bool(re.fullmatch(r"\W*" + _RATE + r"\W*", rest))
            signs = (-1,) if back or sign < 0 else (1, -1) if sign == 0 else (1,)
            out.append(Figure(seg.text if re.search(r"[^\W\d_]{2}", seg.text) else f"{label.strip()} {m[0].strip()}".strip(), seg, value, signs, key if strong else None, label, not understood, a))
            done = m.end()
    return out


def _number_line(f: Figure) -> bool:
    """A reference, a phone number, an address or a page number: a figure, but no money."""
    if re.search(r"₹|\brs\b|\binr\b|\d,\d|\d\.\d\d$", f.text, re.I):
        return False
    if (m := re.search(r"\b(no|number|ref|po|p\.o|order|challan|invoice|bill|voucher)\b\W*$", f.label, re.I)) and (REFERENCE.search(f.label) or m[1].lower() not in ("no", "number", "bill", "invoice")):
        return True                                    # "Against PO 123", "Voucher No. 77"
    return bool(classify(f.label, NUMBER_KEYS) or CONTACT.search(f.label) or _FURNITURE.match(f.text) or address_like(re.sub(r"\d", "", f.label)))


def _split_row(f: Figure, segs: Sequence[Seg]) -> bool:
    """"5% | 28,509.89 | 1,425.50 | 1,425.50" below "GST % | Taxable Value | IGST | Total GST": one rate of a tax summary, also when the
    transcript wrote the summary and the block of amounts as one table."""
    if f.seg.table is None:
        return False
    mine = [s for s in segs if s.table == f.seg.table]
    def row(y): return sorted((s for s in mine if s.box[1] == y), key=lambda s: s.box[0])
    def rated(cells): return len(cells) >= 3 and bool(re.fullmatch(r"\s*(" + _RATE + r"|\d{4,8})\s*", cells[0].text)) and all(re.fullmatch(r"[\d.,\s₹\-]+", c.text) for c in cells[1:])
    if not rated(row(f.seg.box[1])):
        return False
    for y in sorted({s.box[1] for s in mine if s.box[1] < f.seg.box[1]}, reverse=True):
        if not rated(head := row(y)):
            return len(head) >= 3 and bool(re.search(r"%|\brate\b|hsn|sac|दर|एचएसएन", head[0].text, re.I)) and all(classify(c.text, AMOUNT_KEYS) for c in head[1:])
    return False


def _summary(f: Figure, every: Sequence[Figure]) -> bool:
    """One row of a table that splits the amounts by rate or HSN code, or one line of goods."""
    if f.seg.table is None:
        return sum(g.seg is f.seg for g in every) >= 3
    row = [g for g in every if g.seg.table == f.seg.table and same_row(g.seg.box, f.seg.box)]
    return len(row) >= 3 or len(row) == 2 and "%" in " ".join(g.text for g in row)


def reconcile(values: Mapping[str, str | None], segs: Sequence[Seg], reverse_charge: bool = False, besides: str | None = None) -> str | None:
    """The first amount line of the block that is not understood or does not fit into the sum, or None.

    `values` are the amounts of the first reading; their places in this reading mark the block. The figure
    at the label of the tax `besides` may differ: that tax is in dispute, and the sum is made with the value of the first reading."""
    known = {n: parse_amount(values.get(n)) for n in ("taxable_value", *TAXES, "total")}
    spots = {n: [s for s in evidence(n, values.get(n), segs).spots if s.score == OWN] if values.get(n) else [] for n in ("taxable_value", "total")}
    if known["total"] is None or not spots["total"]:
        return None
    pairs = [(t, b) for t in spots["total"] for b in spots["taxable_value"] if _place(b) < _place(t)]
    total, base = min(pairs, key=lambda p: (p[0].seg.box[1] - p[1].seg.box[1], _place(p[0]))) if pairs else (min(spots["total"], key=_place), None)
    every = figures(segs)
    tax = sum((known[n] for n in TAXES if known[n]), _ZERO)
    seen = {v for v in known.values() if v is not None} | {tax, known["total"] - tax, _ZERO}
    column = [s.seg.box for s in (total, base) if s]
    beside = base is not None and same_row(base.seg.box, total.seg.box) and base.seg is not total.seg      # one row of figures below its headers

    def in_column(f: Figure) -> bool:
        return f.seg.table is None or beside or any(same_column(f.seg.box, c) for c in column)

    # the block itself
    if base is not None:
        inside = [f for f in every if _place(base) < _place(f) < _place(total) and not (f.seg is base.seg and base.span[0] <= f.at < base.span[1])]
        for s in segs:
            if base.seg.box[1] <= s.box[1] <= total.seg.box[1] and _UNREAD.search(s.text):
                return s.text
        sums, taken = {known["taxable_value"]}, []
        bare = [n for n in TAXES if known[n] and not any(f.key == n for f in inside)]      # taxes whose label stands a line higher or lower
        for f in inside:
            if _split_row(f, segs):
                continue
            if f.value in seen and f.key not in ("round_off", "charge", "discount", "cess") and not in_column(f):
                continue
            if not in_column(f) and (_summary(f, every) or _number_line(f)):
                continue
            if f.key == "not_amount" and re.search(r"qty|quantity|items?|pcs|nos|मात्रा|hsn|sac", f.label, re.I):
                continue
            if f.key is None and (n := next((n for n in bare if known[n] == f.value), None)):
                bare.remove(n)
                continue
            if f.problem or f.key in (None, "not_amount", "amount", "rate") or label_rest(f.label):
                return f.text
            if f.key in TAXES:
                if _LESS.search(f.label):
                    return f.text
                if f.key == besides:
                    sums = {s + (known[besides] or _ZERO) for s in sums}
                    continue
                if f.value != (known[f.key] or _ZERO) or f.signs != (1,):
                    if f.value != (known[f.key] or _ZERO) or -1 in f.signs and f.value:
                        return f.text
                step = {f.value}
            elif f.key in ("charge", "cess", "discount", "round_off"):
                less, add = _LESS.search(f.label), _ADD.search(f.label)
                signs = set(f.signs)
                if f.key == "discount":
                    if add and f.value:
                        return f.text
                    signs = {-1}
                elif less and add or less and signs == {-1} and f.key != "round_off" and not re.search(r"[-−–]\s*\W*$", f.label):
                    return f.text
                elif less:
                    signs = {-1}
                elif f.key == "round_off" and not add and signs == {1}:
                    signs = {1, -1}                      # many bills print a round-off without its sign
                elif f.key != "round_off" and signs == {-1} and f.value:
                    return f.text                        # a charge with a minus: added or taken off?
                if f.value and any(g.key == f.key and g.value == f.value and (f.key == "round_off" or s != signs) for g, s in taken):
                    return f.text
                taken.append((f, signs))
                step = {f.value * s for s in signs}
            elif f.key == "total_tax" and not tax and not any(g.key in TAXES and g.value for g in inside):
                step = {f.value}                         # only the sum of the taxes is printed
            elif f.key == "total_tax":
                if f.value not in (tax, *(sum(known[n] or _ZERO for n in c) for c in (("cgst", "sgst"), ("igst",)))):
                    return f.text
                step = {_ZERO}
            else:                                        # taxable, subtotal or a lesser total: the sum so far, or the end of it
                if not any(abs(f.value - s) <= _CENT for s in sums | {known["taxable_value"], known["total"], known["taxable_value"] + tax}):
                    return f.text
                step = {_ZERO}
            sums = {s + x for s in sums for x in step}
        # taxes that stand elsewhere on the bill (above, or in a summary) still belong to the sum
        got = {f.key for f in inside if f.key in TAXES}
        sums = {s + sum((known[n] for n in TAXES if known[n] and n not in got), _ZERO) for s in sums}
        if reverse_charge:
            sums |= {s - tax for s in sums}
        whole = known["total"] == known["total"].to_integral_value() and not any(f.key == "round_off" for f, _ in taken)
        if min(abs(known["total"] - s) for s in sums) > (Decimal("0.50") if whole else _CENT):
            return f"{total.seg.text}: the lines above it do not add up to this"
    # the row of the total itself, and whatever follows it
    apart = _ZERO
    others: list[Decimal] = []
    for f in every:
        if _place(f) < _place(total):
            continue
        if f.seg is total.seg and total.span[0] <= f.at < total.span[1]:
            if rest := label_rest(f.label):
                return rest
            continue
        if f.value in seen or not f.value or _summary(f, every):
            continue
        explained = any(abs(f.value - known["total"] - sum(c * o for c, o in zip(cs, others))) <= _CENT for cs in _signs(len(others[:3])))
        if f.key in ("total", "not_amount") and explained:
            continue
        if f.key == "not_amount" and not (_OWED.search(f.label) and not _OLD.search(f.label)):
            others.append(f.value)
            continue
        short = len(f.label.split()) <= 3 and not re.search(r"[^\W\d_]", f.seg.text[f.at:])      # "Late fee 20.00" is a line of the bill
        if _number_line(f) or _CONDITION.search(f.text) and not short or not in_column(f) and f.key is None:
            continue
        if f.seg.table is None and f.key is None and (len(f.label.split()) > 7 or f.problem and not re.search(r"₹|\brs\b|\binr\b", f.text, re.I)):
            continue                                     # a sentence that happens to hold a number
        return f.text
    return None


def _signs(n: int):
    """Every way to add, leave out or take off n amounts."""
    combos = [()]
    for _ in range(n):
        combos = [c + (s,) for c in combos for s in (1, 0, -1)]
    return combos


def contradictions(values: Mapping[str, str | None], text: Sequence[Seg], page: Sequence[Seg], sure: float) -> str | None:
    """An amount line that the OCR engine shows for certain and Read B does not. A misread digit is no contradiction: then the
    figure of Read B that it resembles is missing on the OCR side."""
    def money(segs):
        return [(f, min((segs_conf(f)), default=100.0)) for f in figures(segs)]

    def segs_conf(f: Figure):
        if f.seg.words is None:
            return []
        return [f.seg.words[i].conf for i in {i for i in f.seg.src[f.at:f.at + len(str(f.value))] if i >= 0}]

    paise = any(re.search(r"[.,]\d\d\D*$", values.get(n) or "") for n in ("taxable_value", *TAXES))
    mine = Counter(m for s in text for m in _all_numbers(s.text))
    theirs = Counter(m for s in page for m in _all_numbers(s.text))
    free = [n for n, k in mine.items() if k > theirs[n]]
    for f, conf in money(page):
        if f.key is None or f.key in ("not_amount", "amount", "rate") or not f.value or conf < sure or label_rest(f.label):
            continue
        run = next(m for m in _RUN.finditer(f.seg.text) if m.start() <= f.at < m.end())[0]      # "52,142. 79" is one figure
        if paise and not re.search(r"[.,]\s?\d\d$", run.rstrip(" .,")) and (f.key != "total" or f.value < 100) and f.key not in ("charge", "discount"):
            continue                                     # "SGST 39": on a bill with paise this is "@ 9%" or "(IGST)", misread
        n = _digits(run)
        if n in mine or any(_alike(n, m) or len(n) >= 3 and (m.endswith(n) or m.startswith(n)) for m in free):
            continue
        return f.text
    return None


def unheard(text: Sequence[Seg], page: Sequence[Seg], sure: float) -> list[tuple[str, Decimal, bool, tuple]]:
    """(kind, signed amount, "Add" or "Less" is printed, place) of the charges and discounts that the OCR engine shows for certain and Read B does not."""
    mine, theirs = Counter(m for s in text for m in _all_numbers(s.text)), Counter(m for s in page for m in _all_numbers(s.text))
    free, every, out = [n for n, k in mine.items() if k > theirs[n]], figures(page), []
    kept = {f.value for f in figures(text) if f.key in ("charge", "discount", "cess") or f.seg.table is None and not re.search(r"[^\W\d_]", f.seg.text)}
    for f in every:
        if f.key not in ("charge", "discount", "cess") or not f.value or f.problem or label_rest(f.label) or _summary(f, every) or classify(f.label, NUMBER_KEYS):
            continue
        run = next(m for m in _RUN.finditer(f.seg.text) if m.start() <= f.at < m.end())
        conf = min((f.seg.words[i].conf for i in {i for i in f.seg.src[run.start():run.end()] if i >= 0}), default=0.0) if f.seg.words is not None else 100.0
        n = _digits(run[0])
        if "," in run[0] and not grouping_ok(run[0].strip(" .,")) or conf < sure or f.value in kept or len(n) > 4 and n in mine or any(abs(len(n) - len(m)) < 2 and _alike(n, m) or len(n) > 3 and (m.endswith(n) or m.startswith(n)) for m in free):
            continue                                     # a digit misread, or a piece of a figure that Read B has
        line = " ".join([s.text for s in page if s is not f.seg and same_row(s.box, f.seg.box) and s.box[0] < f.seg.box[0]] + [f.seg.text[:f.at]])
        less = f.key == "discount" or bool(_LESS.search(line)) or -1 in f.signs
        out.append((f.key, -f.value if less else f.value, bool(_ADD.search(line) or _LESS.search(line)), (f.seg.box[1], f.seg.box[0])))
    return out


def rate_against(values: Mapping[str, str | None], text: Sequence[Seg], page: Sequence[Seg], sure: float) -> str | None:
    """The OCR engine shows a rate at a tax that Read B did not see, and that rate does not give this tax."""
    base, mine = parse_amount(values.get("taxable_value")), {k for k, _, _ in _rates(text, 0)}
    for key, rate, printed in _rates(page, sure) if base else ():
        tax = parse_amount(values.get(key))
        if key not in mine and tax and abs(base * rate / 100 - tax) > max(_CENT, tax / 200):
            return printed
    return None


def _rates(segs: Sequence[Seg], sure: float) -> list[tuple[str, Decimal, str]]:
    out = []
    for s in segs:
        hits = classify(s.text, AMOUNT_KEYS)
        for m in re.finditer(r"(?<![\d.])(\d{1,2}(?:\.\d{1,3})?)\s?%", s.text):
            before = [k for k, _, b in hits if b <= m.start()]
            if before and before[-1] in TAXES and (s.words is None or min((s.words[i].conf for i in s.src[m.start():m.end()] if i >= 0), default=0) >= sure):
                out.append((before[-1], Decimal(m[1]), s.text))
    return out


_RUN = re.compile(r"\d[\d.,]*((?<=,)\s\d{2,3}(?!\d)[\d.,]*|(?<=\.)\s\d\d(?![\d.,])|\s[.,]\s?\d[\d.,]*)*")


def pulled_apart(spot, value: str) -> bool:
    """"1, 02,050.00": the OCR engine put a space into our own figure, and `spot` is a piece of it."""
    run = next((m[0] for m in _RUN.finditer(spot.seg.text) if m.start() <= spot.span[0] and m.end() >= spot.span[1]), "")
    return " " in run and _digits(run) == _digits(value)


def misread(spot, value: str, printed: Sequence[str]) -> bool:
    """This OCR figure is a broken or misread piece of `value`, or a figure that Read B shows elsewhere on the bill (a wrong column)."""
    run = next((m[0] for m in _RUN.finditer(spot.seg.text) if m.start() < spot.span[1] and m.end() > spot.span[0]), spot.text)
    n, ours = _digits(run), _digits(value)
    if re.search(r"[.,]\s?\d\d\D*$", value) and not re.search(r"[.,]\s?\d\d$", run.rstrip(" .,")):
        return True
    return n in printed or n != ours and len(n) == len(ours) and _alike(n, ours) or len(n) >= 3 and (ours.endswith(n) or ours.startswith(n))


def no_figure(spot, value: str) -> bool:
    """What the OCR engine shows here is no whole amount, but a piece of one or letters that it took for digits.

        38,  2,36,          no amount ends with a comma
        25  83              "2.5%", or the end of a broken figure, where our amount is longer and has paise
        33,724, 25          our own figure, broken by a space and misread: its last piece is no second amount
        (1651)  (565)       "(IGST)" and "(SGST)" in their brackets, on a bill that prints paise"""
    run = next((m[0] for m in _RUN.finditer(spot.seg.text) if m.start() < spot.span[1] and m.end() > spot.span[0]), spot.text).strip()
    paise = bool(re.search(r"[.,]\s?\d\d\D*$", value))
    if " " in run and _alike(re.sub(r"\D", "", run), re.sub(r"\D", "", value)):
        return True
    if run.endswith(",") and len(re.sub(r"\D", "", value)) >= 4:
        return True
    bracket = re.search(r"[(\[{]\s*$", spot.seg.text[:spot.span[0]] + spot.text[:1]) or re.match(r"\s*[)\]}]", spot.seg.text[spot.span[1]:])
    return paise and bool(re.fullmatch(r"\d{1,2}", run) and len(_digits(value)) > 4 or bracket and re.fullmatch(r"[0156]?65[17]?", run))


def numbers(segs: Sequence[Seg]) -> frozenset[str]:
    return frozenset(n for s in segs for n in _all_numbers(s.text))


def _digits(s: str) -> str:
    s = re.sub(r"[,\s]", "", s)
    s = s if re.search(r"\.\d+$", s) else s + ".00"      # 1,180/- and 1180.00 are the same
    return re.sub(r"\D", "", s)


def _all_numbers(text: str) -> list[str]:
    return [d for m in re.finditer(r"\d[\d,]*(\.\d{1,3})?", text) if (d := _digits(m[0]))]


def _alike(a: str, b: str) -> bool:
    """One could be a misreading of the other: a digit or two changed, lost or added. Short figures have to be the same."""
    from difflib import SequenceMatcher
    if min(len(a), len(b)) < 3:
        return False
    return SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.6
