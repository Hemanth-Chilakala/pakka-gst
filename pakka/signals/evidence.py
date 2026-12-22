"""Label-associated evidence: is this value printed next to the right label, and what else could it be?

"The string is somewhere on the page" is weak: a buyer's GSTIN read as the supplier's is on the page too.
So every place a value of the right kind is printed is scored against its label:

    1.0   next to the field's own label (or, for the supplier, in the letterhead)
    0.6   printed, but no label tells whose it is
    0.3   printed, but only next to another field's label
    <0.3  not printed exactly; a near match earns a little (0.3 x similarity)

The same code reads Patram's transcript (Read B) and the OCR word boxes (the witness).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from typing import Sequence

from ..rules import format_ok, parse_amount, parse_state
from ..rules.gstin import clean_gstin
from .labels import AMOUNT_KEYS, DATE_KEYS, NUMBER_KEYS, above_label, classify, left_label, party_of, same_column, same_row
from .layout import Box, Seg, union
from .normalise import FIELD_TYPE, normalise

OWN, UNLABELLED, OTHER = 1.0, 0.6, 0.3


@dataclass
class Spot:
    """One place where a value of the right kind is printed."""
    text: str
    norm: str
    score: float           # OWN, UNLABELLED or OTHER
    label: str | None      # which label it belongs to
    box: Box               # value and, when found, its label
    value_box: Box
    seg: Seg
    span: tuple[int, int]
    label_box: Box | None = None


@dataclass
class Evidence:
    score: float = 0.0
    spot: Spot | None = None          # where the value is
    rivals: tuple[Spot, ...] = ()     # different values next to this field's own label
    others: tuple[Spot, ...] = ()     # other values of the same kind elsewhere
    near: Spot | None = None          # closest text when the value itself is not found

    @property
    def conflict(self) -> bool:
        """This source shows another value at the field's own label, and not ours."""
        return self.score < OWN and bool(self.rivals)


# ---------------------------------------------------------------------------- places of each kind
AMOUNT = re.compile(r"(?<![\w.,/\-])-?(?:₹|Rs\.?|INR)?\s?(\d[\d,]*(?:\.\d{1,3})?)(?:/-)?(?![\w/]|[.,\-]\d|\s?%)", re.I)
_DATE = re.compile(r"(?<!\d)(\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}(?:st|nd|rd|th)?[-/. ]{1,2}(?:\d{1,2}|[A-Za-z]{3,9}|[ऀ-ॿ]{2,8})\.?[-/., ']{1,2}"
                   r"(?:\d{4}|\d{2})|[A-Za-z]{3,9}\.? \d{1,2},? \d{4})(?!\d)")
_GSTIN = re.compile(r"(?<![A-Za-z0-9])(?:[A-Z0-9](?: ?[A-Z0-9]){14}|[A-Z0-9]{12,17})(?![A-Za-z0-9])")
_ID = re.compile(r"(?<![\w/\-])(?=[\w/\-.#]*\d)[A-Za-z0-9][\w/\-.#]*(?<![.\-])")
_NUMBER_WORD = re.compile(r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|\w+ty(?:[\s-]\w+)?|hundred|thousand|"
                          r"lakhs?|lacs?|crores?|million|zero)\b", re.I)


_TO_DIGIT = str.maketrans("OQDILZSGB", "000112568")
_TO_LETTER = str.maketrans("0125688", "OIZSGBB")


def ocr_gstin(text: str) -> str:
    """Undo the witness's look-alike slips where the GSTIN pattern allows only a digit or only a letter (O9... is 09...).

    For OCR words only, never for anything Patram read. Positions 13 and 15 may be either, so they stay as they are."""
    g = clean_gstin(text)
    if len(g) != 15:
        return g
    return g[:2].translate(_TO_DIGIT) + g[2:7].translate(_TO_LETTER) + g[7:11].translate(_TO_DIGIT) + g[11].translate(_TO_LETTER) + \
        g[12] + g[13].replace("2", "Z") + g[14]


def _gstin_like(g: str) -> bool:
    """At most three characters away from the GSTIN pattern (one of which may be missing or extra)."""
    if not 13 <= len(g) <= 17:
        return False
    shape = "DDLLLLLDDDDLAZA"
    def off(s): return sum(not (c.isdigit() if k == "D" else c.isalpha() if k == "L" else c == "Z" if k == "Z" else True) for c, k in zip(s, shape))
    return min(off(g[i:i + 15].ljust(15, "?")) for i in range(max(1, len(g) - 14))) <= 3 or off("?" + g) <= 4


def amount_label(segs, seg, a, box):
    left = left_label(segs, seg, a, box, AMOUNT_KEYS)
    above = above_label(segs, seg, box, AMOUNT_KEYS)
    lk, ak = left and left[0], above and above[0]
    if lk in (None, "amount", "rate"):
        if lk == "rate" or ak == "rate":
            return "rate", above or left, False
        return ak, above, False                       # an item line: the column names it, but it is one line only
    if lk == "total" and ak in ("taxable", "cgst", "sgst", "igst", "total_tax", "cess", "not_amount", "rate", "discount"):
        return ak, above, True                        # the "Total" row of a table
    if lk in ("cgst", "sgst", "igst") and ak in ("taxable", "rate"):
        return ak, above, False
    return lk, left, True


def find_spots(field: str, segs: Sequence[Seg]) -> list[Spot]:
    kind = FIELD_TYPE.get(field, "text")
    if kind == "amount":
        return _amount_spots(field, segs)
    if kind == "words":
        return _word_spots(segs)
    if kind == "state":
        return _state_spots(segs)
    if kind not in ("gstin", "date", "id"):
        return []
    rx = {"gstin": _GSTIN, "date": _DATE, "id": _ID}[kind]
    out = []
    for seg in segs:
        for m in rx.finditer(seg.text.upper() if kind == "gstin" else seg.text):
            a, b = m.span()
            text = seg.text[a:b]
            norm = normalise(field, text)
            if kind == "gstin":
                norm = ocr_gstin(text) if seg.words is not None else norm
                if not _gstin_like(norm):
                    continue
            box = seg.span_box(a, b)
            if kind == "gstin":
                label, lab_box = party_of(segs, seg, a, box)
                score = _party_score(field, label, any(s.label in ("none", "seller") for s in out))
                label = label or "none"
            else:
                keys = DATE_KEYS if kind == "date" else NUMBER_KEYS
                hit = left_label(segs, seg, a, box, keys) or \
                    above_label(segs, seg, box, keys, reach=2.5 * (box[3] - box[1]) if seg.words is not None else 3)
                label, lab_box = hit if hit else (None, None)
                own = {"date": ("invoice_date", "date"), "id": ("invoice_no",)}[kind]
                score = OWN if label in own else OTHER if label else UNLABELLED
            out.append(Spot(text, norm, score, label, union([box, lab_box]) if lab_box else box, box, seg, (a, b), lab_box))
    _keep_nearest(out)
    if kind == "date":
        _settle_bare_dates(out, segs)
    return out


def _gap(a: Box, b: Box) -> float:
    """Distance between two boxes; reading along a line is cheaper than going down the page."""
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return 0.3 * dx + 3 * dy


def _keep_nearest(spots: list[Spot]) -> None:
    """One label names one value: of several values that share a label, only the nearest keeps it."""
    by_label: dict[Box, list[Spot]] = {}
    for s in spots:
        if s.score == OWN and s.label_box:
            by_label.setdefault(s.label_box, []).append(s)
    for group in by_label.values():
        group.sort(key=lambda s: (_gap(s.label_box, s.value_box), s.value_box[1], s.value_box[0], s.span[0]))
        for s in group[1:]:
            if s.norm != group[0].norm:
                s.score = UNLABELLED


def _settle_bare_dates(spots: list[Spot], segs: Sequence[Seg]) -> None:
    """Many bills say only "Date" or "Dated", several times. "Invoice date" wins; else the one nearest the invoice number."""
    bare = [s for s in spots if s.score == OWN and s.label == "date"]
    if any(s.label == "invoice_date" for s in spots):
        keep = None
    else:
        anchors = [s.span_box(a, b) for s in segs for _, a, b in classify(s.text, frozenset({"invoice_no"}))]
        if len({s.norm for s in bare}) < 2 or not anchors:
            return
        keep = min(bare, key=lambda s: min(_gap(s.label_box or s.value_box, a) for a in anchors)).norm
    for s in bare:
        if s.norm != keep:
            s.score = UNLABELLED


def _party_score(field: str, label: str | None, seen_seller: bool) -> float:
    if field.startswith("supplier"):
        if label == "seller":
            return OWN
        if label is None:
            return UNLABELLED if seen_seller else OWN  # the first one above any heading is the letterhead
        return OTHER
    return {"buyer": OWN, "consignee": UNLABELLED, None: UNLABELLED}.get(label, OTHER)


def _amount_spots(field: str, segs: Sequence[Seg]) -> list[Spot]:
    own = {"taxable_value": "taxable"}.get(field, field)
    out = []
    for seg in segs:
        for m in AMOUNT.finditer(seg.text):
            a, b = m.span(1)
            value = parse_amount(m[1])
            if value is None:
                continue
            box = seg.span_box(a, b)
            label, hit, strong = amount_label(segs, seg, a, box)
            if label == "rate":
                continue
            score = (OWN if strong else UNLABELLED) if label == own else UNLABELLED if label in (None, "amount") else OTHER
            out.append(Spot(seg.text[a:b], normalise(field, m[1]), score, label,
                            union([box, hit[1]]) if hit else box, box, seg, (a, b)))
    if field == "taxable_value" and not any(s.score == OWN for s in out):
        for s in out:                                  # "Sub total" is the taxable value when no other label says so
            if s.label == "subtotal":
                s.score = OWN
    return out


def _word_spots(segs: Sequence[Seg]) -> list[Spot]:
    out, used, keys = [], set(), frozenset({"words", "tax_words"})
    for i, seg in enumerate(segs):
        hits = list(_NUMBER_WORD.finditer(seg.text))
        if i in used or len(hits) < 2:
            continue
        text, box, last = seg.text, seg.box, seg.box
        for _ in range(2):                             # the amount in words often wraps to the next line
            line = last[3] - last[1]
            below = [(s.box[1], j) for j, s in enumerate(segs) if j != i and j not in used and same_column(s.box, last)
                     and -0.4 * line <= s.box[1] - last[3] <= 1.2 * line]
            if re.search(r"\bonly\b", text, re.I) or not below:
                break
            j = min(below)[1]
            if not _NUMBER_WORD.search(segs[j].text) and not re.fullmatch(r"\W*only\W*", segs[j].text, re.I):
                break
            used.add(j)
            last = segs[j].box
            text, box = text + " " + segs[j].text, union([box, last])
        inside = classify(text, keys)
        near = inside or [h for s in segs if s is not seg and (same_row(s.box, seg.box) and s.box[2] <= seg.box[0] + 1 or
                          same_column(s.box, seg.box) and 0 <= seg.box[1] - s.box[3] + 0.4 * (seg.box[3] - seg.box[1]) < 1.5 * (seg.box[3] - seg.box[1]))
                          for h in classify(s.text, keys)]
        a = max((e for _, _, e in classify(seg.text, keys)), default=0)
        a = min(a, hits[0].start())
        body = text[a:].strip(" :-.")
        out.append(Spot(body, normalise("amount_in_words", body), OTHER if any(k == "tax_words" for k, _, _ in near) else OWN,
                        near[0][0] if near else None, box, box, seg, (a, len(seg.text))))
    return out


def _state_spots(segs: Sequence[Seg]) -> list[Spot]:
    out, keys = [], frozenset({"place_of_supply"})
    for seg in segs:
        for _, a, b in classify(seg.text, keys):
            places = [(seg, b, len(seg.text))]
            box = seg.span_box(a, b)
            right = sorted((s for s in segs if s is not seg and s.box[0] >= box[2] - 1 and _row(s, box)), key=lambda s: s.box[0])
            below = sorted((s for s in segs if s is not seg and s.box[1] >= box[3] - 0.3 * (box[3] - box[1])
                            and min(s.box[2], box[2]) > max(s.box[0], box[0])), key=lambda s: s.box[1])
            places += [(s, 0, len(s.text)) for s in right[:1] + below[:1]]
            for s, i, j in places:
                m = re.match(r"[^,;|]*", s.text[i:j].lstrip(" :-"))
                text = m[0].strip() if m else ""
                if (code := parse_state(text)):
                    vb = s.span_box(i, j)
                    out.append(Spot(text, code, OWN, "place_of_supply", union([box, vb]), vb, s, (i, j)))
                    break
    return out


def _row(s: Seg, box: Box) -> bool:
    return min(s.box[3], box[3]) - max(s.box[1], box[1]) > 0.5 * min(s.box[3] - s.box[1], box[3] - box[1])


# ---------------------------------------------------------------------------- text search
def _squash(text: str) -> tuple[str, list[int]]:
    keep = [i for i, c in enumerate(text) if not c.isspace() and c not in "‐‑‒–—"]
    return "".join(text[i] for i in keep).casefold(), keep


def find_text(field: str, value: str, segs: Sequence[Seg]) -> list[Spot]:
    """Exact occurrences of a name, number or answer, ignoring only case, spaces and light punctuation."""
    out, kind = [], FIELD_TYPE.get(field, "text")
    want = normalise(field, value)
    if not want:
        return out
    groups = [[s] for s in segs]
    if kind in ("name", "text"):
        groups += [[a, b] for a, b in zip(segs, segs[1:]) if len(want) > 12]
    for group in groups:
        seg = group[0]
        text = " ".join(s.text for s in group)
        if kind == "id":
            flat, keep = _squash(text)
            target = _squash(value)[0]
            at = flat.find(target)
            while at >= 0:
                a, b = keep[at], keep[at + len(target) - 1] + 1
                if not (a and text[a - 1].isalnum()) and not (b < len(text) and re.match(r"[\w/\-]", text[b])):
                    out.append(_text_spot(field, segs, seg, text, a, b))
                    break
                at = flat.find(target, at + 1)
        elif f" {want} " in f" {normalise(field, text)} ":
            if len(group) == 2 and any(f" {want} " in f" {normalise(field, s.text)} " for s in group):
                continue
            first = want.split()[0]
            a = max(0, seg.text.casefold().find(first))
            box = union([s.box for s in group]) if len(group) > 1 else _text_box(seg, a, value)
            out.append(_text_spot(field, segs, seg, text, a, min(len(text), a + len(value)), box))
    return out


def _text_box(seg: Seg, a: int, value: str) -> Box:
    return seg.span_box(a, min(len(seg.text), a + len(value)))


def _text_spot(field, segs, seg, text, a, b, box=None) -> Spot:
    box = box or seg.span_box(a, b)
    kind = FIELD_TYPE.get(field, "text")
    if kind == "name":
        label, _ = party_of(segs, seg, a, box)
        top, bottom = min(s.box[1] for s in segs), max(s.box[3] for s in segs)
        head = box[1] - top < 0.35 * (bottom - top)
        score = OWN if label == "seller" or (label is None and head) else UNLABELLED if label is None else OTHER
        return Spot(text[a:b], normalise(field, text[a:b]), score, label, box, box, seg, (a, b))
    if kind == "id":
        reach = 2.5 * (box[3] - box[1]) if seg.words is not None else 3
        hit = left_label(segs, seg, a, box, NUMBER_KEYS) or above_label(segs, seg, box, NUMBER_KEYS, reach=reach)
        label = hit[0] if hit else None
        score = OWN if label == "invoice_no" else OTHER if label else UNLABELLED
        return Spot(text[a:b], normalise(field, text[a:b]), score, label, union([box, hit[1]]) if hit else box, box, seg, (a, b))
    return Spot(text[a:b], normalise(field, text[a:b]), OWN, None, box, box, seg, (a, b))


def _similar(field: str, want: str, spots: Sequence[Spot], segs: Sequence[Seg]) -> tuple[float, Spot | None]:
    best, where = 0.0, None
    pool = list(spots)
    if FIELD_TYPE.get(field, "text") in ("name", "text", "words"):
        pool += [Spot(s.text, normalise(field, s.text), UNLABELLED, None, s.box, s.box, s, (0, len(s.text))) for s in segs]
    for s in pool:
        if not s.norm or abs(len(s.norm) - len(want)) > max(3, 0.5 * len(want)):
            continue
        r = SequenceMatcher(None, want, s.norm, autojunk=False).ratio()
        if r > best:
            best, where = r, s
    return best, where


def evidence(field: str, value: str | None, segs: Sequence[Seg]) -> Evidence:
    """Where one source shows `value`, how well the label fits, and which other values compete with it."""
    spots = find_spots(field, segs)
    want = normalise(field, value) if value else ""
    mine = [s for s in spots if want and s.norm == want]
    kind = FIELD_TYPE.get(field, "text")
    if want and kind in ("id", "name", "text"):
        mine = find_text(field, value, segs) or mine
    if want and kind == "state" and not mine:
        mine = [Spot(s.text, want, UNLABELLED, None, s.box, s.box, s, (0, len(s.text)))
                for s in segs if len(s.text) > 3 and parse_state(re.sub(r"\d+", " ", s.text)) == want]
    if want and kind == "words" and not mine:
        mine = [s for s in spots if want in s.norm]

    if want and kind == "amount" and not mine:
        # The witness often reads the rupee sign as a digit: Rs 92,870.57 comes out as 392,870.57. That is weak support,
        # not a rival. It could hide a digit that Patram dropped, so it never counts as a match at the right label.
        mine = [replace(s, score=min(s.score, UNLABELLED)) for s in spots if s.seg.words is not None and "," in s.text
                and s.norm[1:] == want and len(want) >= 5]

    def overlaps(s: Spot) -> bool:
        return any(m.seg is s.seg and m.span[0] < s.span[1] and s.span[0] < m.span[1] for m in mine)

    rest = [s for s in spots if s.norm and s.norm != want and not overlaps(s)]
    rivals = tuple(s for s in rest if s.score == OWN and _plausible(kind, s))
    others = tuple(s for s in rest if s.score < OWN and _plausible(kind, s) and (kind != "id" or s.label))
    if mine:
        best = max(mine, key=lambda s: s.score)
        return Evidence(best.score, best, rivals, others)
    if not want:
        return Evidence(0.0, None, rivals, others)
    # A near figure, date or number only means something at the right label: 1,18,000 is "near" 18,000.
    ratio, near = _similar(field, want, spots if kind in ("gstin", "words", "name", "text") else rivals, segs)
    return Evidence(OTHER * ratio if ratio >= 0.6 else 0.0, None, rivals, others, near if ratio >= 0.6 else None)


def _plausible(kind: str, s: Spot) -> bool:
    """Could a person take this for the value? Stray OCR marks and lone digits are not rivals."""
    if kind == "gstin":
        return s.seg.words is None or format_ok(s.norm)
    if kind == "id":
        return len(s.norm) >= 3
    if kind == "amount":
        return bool(re.fullmatch(r"[0-9]{1,3}(,[0-9]{2,3})*(\.[0-9]+)?|[0-9]+(\.[0-9]+)?", s.text)) and (s.seg.words is None or len(s.text) >= 4)
    return True


def label_box(field: str, segs: Sequence[Seg]) -> Box | None:
    """The field's own label, used to aim a crop when the value itself was not found."""
    keys = {"supplier_gstin": ("gstin", "seller"), "buyer_gstin": ("buyer",), "supplier_name": ("seller",),
            "invoice_no": ("invoice_no",), "invoice_date": ("invoice_date", "date"), "place_of_supply": ("place_of_supply",),
            "taxable_value": ("taxable", "subtotal"), "amount_in_words": ("words",)}.get(field, (field,))
    for key in keys:
        hits = [s.span_box(a, b) for s in segs for _, a, b in classify(s.text, frozenset({key}))]
        if hits:                                       # totals sit at the bottom, everything else near the top
            return hits[-1] if FIELD_TYPE.get(field) in ("amount", "words") else hits[0]
    return None
