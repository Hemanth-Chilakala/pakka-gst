"""Label-associated evidence: is this value printed next to the right label, and what else could it be?

"The string is somewhere on the page" is weak: a buyer's GSTIN read as the supplier's is on the page too.
So every place a value of the right kind is printed is scored against its label:

    1.0   next to the field's own label (for a supplier's GSTIN also: the only one left once the others are labelled)
    0.6   printed, but no label tells whose it is
    0.3   printed, but only next to another field's label
    <0.3  not printed exactly; a near match earns a little (0.3 x similarity)

Whole values only: "001" is not "AT/26/001", "1000" is not "(1000)" and "One Hundred" is not "One Hundred Thousand".
A name that is only part of the printed name is a near match.

The same code reads Patram's transcript (Read B) and the OCR word boxes (the witness).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace
from decimal import Decimal
from difflib import SequenceMatcher
from typing import Sequence

from ..rules import checksum_ok, format_ok, parse_amount, parse_amount_words, parse_state
from ..rules.gstin import clean_gstin
from .labels import AMOUNT_KEYS, DATE_KEYS, NUMBER_KEYS, PARTY_KEYS, above_label, classify, left_label, party_of, same_column, same_row, total_rank
from .layout import Box, Seg, union
from .normalise import _COMPANY, FIELD_TYPE, normalise

OWN, UNLABELLED, OTHER = 1.0, 0.6, 0.3
PARTIAL = 0.29           # only part of a longer printed name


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

    @property
    def conf(self) -> float:
        """OCR confidence of its weakest word, 0..100. A transcript has none and counts as 100."""
        if self.seg.words is None:
            return 100.0
        return min((self.seg.words[i].conf for i in {i for i in self.seg.src[self.span[0]:self.span[1]] if i >= 0}), default=0.0)


@dataclass
class Evidence:
    score: float = 0.0
    spot: Spot | None = None          # where the value is
    rivals: tuple[Spot, ...] = ()     # different values next to this field's own label
    others: tuple[Spot, ...] = ()     # other values of the same kind elsewhere
    near: Spot | None = None          # closest text when the value itself is not found
    partial: bool = False             # `near` is a longer printed value that contains ours
    slip: Spot | None = None          # the witness shows our amount with one more digit in front

    @property
    def conflict(self) -> bool:
        """This source shows another value at the field's own label, and not ours."""
        return self.score < OWN and bool(self.rivals)


# ---------------------------------------------------------------------------- places of each kind
AMOUNT = re.compile(r"(?<![\w.,/\-])-?(?:₹|Rs\.?|INR)?\s?(\d[\d,]*(?:\.\d{1,3})?)(?:/-)?(?![\w/]|[.,\-]\d|\s?%)", re.I)
_DATE = re.compile(r"(?<!\d)(\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}(?:st|nd|rd|th)?[-/. ]{1,2}(?:\d{1,2}|[A-Za-z]{3,9}|[ऀ-ॿ]{2,8})\.?[-/., ']{1,2}"
                   r"(?:\d{4}|\d{2})|[A-Za-z]{3,9}\.? \d{1,2},? \d{4})(?!\d)")
_GSTIN = re.compile(r"(?<![A-Za-z0-9])(?:[A-Z0-9](?: ?[A-Z0-9]){14}|[A-Z0-9]{12,17})(?![A-Za-z0-9])")
_HINDI_NUMBER = re.compile(r"रुपये|रुपए|रुपया|मात्र|हजार|हज़ार|सौ|लाख|करोड़|पैसे")
_CURRENCY = r"(?:₹|Rs\.?|INR)?\s?"
_ID = re.compile(r"(?<![\w/\-])(?=[\w/\-.#]*\d)[A-Za-z0-9][\w/\-.#]*(?<![.\-])")
_NUMBER_WORD = re.compile(r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(thir|four|fif|six|seven|eigh|nine)teen"
                          r"|(twen|thir|for|four|fif|six|seven|eigh|nine)ty|hundred|thousand|lakhs?|lacs?|crores?|million|zero)\b", re.I)


def signed(text: str, m: re.Match) -> tuple[int, int, int]:
    """(start, end, sign) of an AMOUNT match with its minus or brackets: "-1000", "(1000)", "(-) 1000".

    ":-" and a dash with a space on each side are separators, as in "Total :- 1,180.00"."""
    a, b = m.span(1)
    before, after = text[:a], text[b:]
    if (p := re.search(r"\(\s*" + _CURRENCY + "$", before, re.I)) and (q := re.match(r"\s*(/-)?\s*\)", after)):
        return p.start(), b + q.end(), -1
    if p := re.search(r"\(\s*[-−]\s*\)\s*" + _CURRENCY + "$", before, re.I):
        return p.start(), b, -1
    p = re.search(r"[-−–](?:₹|Rs\.?|INR)?$|[-−–](?:₹|Rs\.?|INR)\s$", before, re.I)
    if p and not re.search(r"[:\w]$", re.sub(r"(₹|Rs\.?|INR)\s*$", "", before[:p.start()], flags=re.I)):
        return p.start(), b, -1
    return a, b, 1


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
    if lk == "total" and total_rank(left[2]) == 1 and ak in ("taxable", "cgst", "sgst", "igst", "total_tax", "cess", "not_amount", "rate", "discount"):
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
        for m in rx.finditer(seg.text.upper() if kind == "gstin" else _dashes(seg.text) if kind == "id" else seg.text):
            a, b = _whole_id(seg.text, *m.span()) if kind == "id" else m.span()
            text = seg.text[a:b]
            norm = normalise(field, text)
            if kind == "gstin":
                norm = ocr_gstin(text) if seg.words is not None else norm
                if not _gstin_like(norm):
                    continue
            box = seg.span_box(a, b)
            if kind == "gstin":
                label, lab_box = party_of(segs, seg, a, box)
                score = UNLABELLED                     # settled below, for both parties together
            else:
                keys = DATE_KEYS if kind == "date" else NUMBER_KEYS
                hit = left_label(segs, seg, a, box, keys) or \
                    above_label(segs, seg, box, keys, reach=2.5 * (box[3] - box[1]) if seg.words is not None else 3)
                label, lab_box = hit[:2] if hit else (None, None)
                own = {"date": ("invoice_date", "date"), "id": ("invoice_no",)}[kind]
                score = OWN if label in own else OTHER if label else UNLABELLED
            out.append(Spot(text, norm, score, label, union([box, lab_box]) if lab_box else box, box, seg, (a, b), lab_box))
    if kind == "gstin":
        _settle_parties(field, out)
        return out
    _keep_nearest(out)
    if kind == "date":
        _settle_bare_dates(out, segs)
    return out


def _dashes(text: str) -> str:
    """One kind of dash, and no ":-" separators. Keeps every position."""
    return re.sub(r"[‐‑‒–—−]", "-", text).replace(":-", ": ")


def _whole_id(text: str, a: int, b: int) -> tuple[int, int]:
    """Widen "001" to "INV 001" or "001 / 26-27" when that is what the label is followed by."""
    if m := re.search(r"(?:^|[:.#\-])\s*([A-Z]{1,8})\s+$", text[:a]):
        if not classify(text[m.start(1):b], NUMBER_KEYS):
            a = m.start(1)
    if m := re.match(r"\s*/\s*\w[\w/\-]*", text[b:]):
        b += m.end()
    return a, b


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


def _settle_parties(field: str, spots: list[Spot]) -> None:
    """Whose GSTIN is it? Decided for both parties together, from headings only, never from the order on the page.

    A heading names the GSTIN nearest to it. A GSTIN without a heading is the supplier's in two cases: it is the only one
    on the page, or the buyer's is named and it is the only one left. Otherwise the roles stay open."""
    named: dict[tuple, list[Spot]] = {}
    for s in spots:
        if s.label_box and _entity(s, spots) is not None:
            named.setdefault((s.label, s.label_box), []).append(s)
    for group in named.values():
        group.sort(key=lambda s: (_gap(s.label_box, s.value_box), s.value_box[1], s.value_box[0], s.span[0]))
        for s in group[1:]:
            if _entity(s, spots) != _entity(group[0], spots):
                s.label = s.label_box = None
                s.box = s.value_box
    # "M/s" usually opens the customer's address, but some suppliers put it before their own name. It names the buyer only
    # when nothing else does and another GSTIN without a heading stands above it.
    explicit = any(s.label == "buyer" for s in spots)
    tops = [s.box[1] for s in spots if not s.label and _entity(s, spots) is not None]
    for s in spots:
        if s.label == "addressee":
            s.label = "buyer" if not explicit and tops and min(tops) < s.box[1] else None
    roles: dict[str, set] = {}
    loose = {_entity(s, spots) for s in spots if not s.label}
    for s in spots:
        if (who := _entity(s, spots)) is not None:
            roles.setdefault(who, set()).update([s.label] if s.label else [])
    bare = [w for w, r in roles.items() if w in loose and not r & {"seller", "buyer"}]
    buyers, sellers = ([w for w, r in roles.items() if k in r] for k in ("buyer", "seller"))
    if len(bare) == 1 and not sellers and (buyers or len(roles) == 1):
        roles[bare[0]] = {"seller"}
    own = "seller" if field.startswith("supplier") else "buyer"
    for s in spots:
        r = roles.get(_entity(s, spots), set())
        # Named as both parties somewhere on the page: open.
        s.score = OWN if own in r and not {"seller", "buyer"} <= r else UNLABELLED if not r or {"seller", "buyer"} <= r else OTHER
        if own == "buyer" and r == {"consignee"}:
            s.score = UNLABELLED
        s.label = s.label or (next(iter(sorted(r))) if r else "none")


def _entity(s: Spot, spots: list[Spot]) -> str | None:
    """OCR may print one GSTIN twice with a slip in one copy: count both as the valid one. None for stray OCR text."""
    if s.seg.words is None or checksum_ok(s.norm):
        return s.norm
    good = [t.norm for t in spots if checksum_ok(t.norm) and SequenceMatcher(None, s.norm, t.norm, autojunk=False).ratio() >= 0.8]
    return good[0] if good else s.norm if format_ok(s.norm) else None


_OLD_DEBT = re.compile(r"previous|opening|balance|advance|\bold\b|बकाया|शेष|अग्रिम", re.I)
_DUE = re.compile(r"payable|due", re.I)


def _amount_spots(field: str, segs: Sequence[Seg]) -> list[Spot]:
    own = {"taxable_value": "taxable"}.get(field, field)
    out, rank, due = [], {}, {}
    for seg in segs:
        for m in AMOUNT.finditer(seg.text):
            a, b, sign = signed(seg.text, m)
            value = parse_amount(m[1])
            if value is None:
                continue
            box = seg.span_box(*m.span(1))
            label, hit, strong = amount_label(segs, seg, m.start(1), box)
            if label == "rate":
                continue
            score = (OWN if strong else UNLABELLED) if label == own else UNLABELLED if label in (None, "amount") else OTHER
            spot = Spot(seg.text[a:b], normalise(field, str(sign * value)), score, label,
                        union([box, hit[1]]) if hit else box, box, seg, (a, b))
            rank[id(spot)], due[id(spot)] = (total_rank(hit[2]), hit[2]) if hit and label == "total" else (0, "")
            out.append(spot)
    if field == "taxable_value" and not any(s.score == OWN for s in out):
        for s in out:                                  # "Sub total" is the taxable value when no other label says so
            if s.label == "subtotal":
                s.score = OWN
    if field == "total":                               # "Grand Total" beats "Total payable", which beats a bare "Total"
        if any(k == "not_amount" and _OLD_DEBT.search(s.text) for s in segs for k, _, _ in classify(s.text, AMOUNT_KEYS)):
            for s in out:                              # with an old balance on the bill, "Total due" is not this bill's total
                if s.label == "total" and rank[id(s)] == 2 and _DUE.search(due[id(s)]):
                    rank[id(s)] = 0
        top = max((rank[id(s)] for s in out if s.score == OWN), default=0)
        for s in out:
            if s.score == OWN and rank[id(s)] < top:
                s.score, s.label = OTHER, "lesser_total"
    return out


def _without_labels(text: str) -> str:
    """A label that stands in the middle of a wrapped amount in words is not part of it."""
    for _, a, b in reversed(classify(text, AMOUNT_KEYS | {"words", "tax_words"})):
        text = text[:a] + " " + text[b:]
    return text


def _word_spots(segs: Sequence[Seg]) -> list[Spot]:
    out, used, keys = [], set(), frozenset({"words", "tax_words"})
    for seg in segs:                                   # words in Hindi: compared as text, next to the label only
        for k, _, b in classify(seg.text, keys)[-1:]:
            near = [s for s in segs if s is not seg and (same_row(s.box, seg.box) and s.box[0] >= seg.box[2] - 1
                    or same_column(s.box, seg.box) and 0 <= s.box[1] - seg.box[3] + 0.4 * (seg.box[3] - seg.box[1]) < 1.5 * (seg.box[3] - seg.box[1]))]
            for s, i in [(seg, b)] + [(s, 0) for s in sorted(near, key=lambda s: (s.box[1], s.box[0]))]:
                body = s.text[i:].strip(" :-.|/")
                if len(_HINDI_NUMBER.findall(body)) >= 2 and not _NUMBER_WORD.search(body):
                    at = s.text.find(body, i)
                    rest = [t for t in segs if t is not s and same_column(t.box, s.box) and 0 <= t.box[1] - s.box[3] + 0.4 * (s.box[3] - s.box[1])
                            < 1.5 * (s.box[3] - s.box[1]) and _HINDI_NUMBER.search(t.text)]
                    if "मात्र" not in body and rest:     # wrapped to the next line
                        body += " " + rest[0].text
                    body = re.match(r".*?मात्र|.*", body)[0]
                    out.append(Spot(body, normalise("amount_in_words", body), OTHER if k == "tax_words" else OWN, k, s.box, s.box, s, (at, len(s.text))))
                    break
    for i, seg in enumerate(segs):
        hits = list(_NUMBER_WORD.finditer(seg.text))
        if i in used or len(hits) < (1 if classify(seg.text, keys) else 2):
            continue
        box = last = seg.box
        text = _without_labels(seg.text)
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
            text, box = text + " " + _without_labels(segs[j].text), union([box, last])
        inside = classify(seg.text, keys)
        near = inside or [h for s in segs if s is not seg and (same_row(s.box, seg.box) and s.box[2] <= seg.box[0] + 1 or
                          same_column(s.box, seg.box) and 0 <= seg.box[1] - s.box[3] + 0.4 * (seg.box[3] - seg.box[1]) < 1.5 * (seg.box[3] - seg.box[1]))
                          for h in classify(s.text, keys)]
        body = text.strip(" :-./|")
        out.append(Spot(body, normalise("amount_in_words", body), OTHER if any(k == "tax_words" for k, _, _ in near) else OWN,
                        near[0][0] if near else None, box, box, seg, (0, len(seg.text))))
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
    text = _dashes(text)
    keep = [i for i, c in enumerate(text) if not c.isspace()]
    return "".join(text[i] for i in keep).casefold(), keep


_LEGAL = {"pvt", "ltd", "llp", "inc", "co", "corp", "bros", "plc", "opc", "huf"}
_BEFORE_NAME = {"for", "from", "by", "s", "to", "name", "messrs"}      # "For Asha Traders", "M/s Asha Traders", "Sold by Asha Traders"


def _name_spots(want: str, text: str, following: str = "") -> list[tuple[int, int, bool]]:
    """(start, end, whole) for each place where the name's words stand in the text, in order.

    Whole means that nothing beside it belongs to the name: the line ends there, or a comma, bracket or label does."""
    tokens = [(_COMPANY.get(w := unicodedata.normalize("NFKC", m[0]).casefold(), w), *m.span()) for m in re.finditer(r"[^\W_]+|&", text)]
    goal, out = want.split(), []
    for i in range(len(tokens) - len(goal) + 1):
        if [t[0] for t in tokens[i:i + len(goal)]] != goal:
            continue
        a, b = tokens[i][1], tokens[i + len(goal) - 1][2]
        left = i == 0 or tokens[i - 1][0] in _BEFORE_NAME or bool(re.search(r"[:,|(;–—\[]|\s-\s", text[tokens[i - 1][2]:a])) \
            or any(e >= tokens[i - 1][2] - 1 for _, _, e in classify(text[:a], PARTY_KEYS))
        after = tokens[i + len(goal)] if i + len(goal) < len(tokens) else None
        if after is None:
            first = re.match(r"\W*(\w+)", following)
            right = not (first and _COMPANY.get(w := first[1].casefold(), w) in _LEGAL) or goal[-1] in ("ltd", "llp")
        else:
            right = after[0] not in _LEGAL | {"&"} and (goal[-1] in ("ltd", "llp") or bool(re.search(r"[,|(;:–—\[]|\s-\s", text[b:after[1]])))
        out.append((a, b, left and right))
    return out


def find_text(field: str, value: str, segs: Sequence[Seg]) -> list[Spot]:
    """Exact occurrences of a name, number or answer, ignoring only case, spaces and light punctuation.

    Part of a longer name is returned with a score just under OTHER, so that it never counts as found."""
    out, kind = [], FIELD_TYPE.get(field, "text")
    want = normalise(field, value)
    if not want:
        return out
    groups = [[s] for s in segs]
    if kind in ("name", "text"):
        groups += [[a, b] for a, b in zip(segs, segs[1:]) if len(want) > 12]
    after = {id(a): b.text for a, b in zip(segs, segs[1:]) if same_column(a.box, b.box)}
    for group in groups:
        seg = group[0]
        text = " ".join(s.text for s in group)
        if kind == "id":
            flat, keep = _squash(text)
            target, clean = _squash(value)[0], _dashes(text)
            at = flat.find(target)
            while at >= 0:
                a, b = keep[at], keep[at + len(target) - 1] + 1
                if not (a and re.match(r"[\w/\-]", clean[a - 1])) and not (b < len(text) and re.match(r"[\w/\-]", clean[b])):
                    out.append(_text_spot(field, segs, seg, text, a, b))
                    break
                at = flat.find(target, at + 1)
        elif kind == "name":
            for a, b, whole in _name_spots(want, text, after.get(id(group[-1]), "")):
                if len(group) == 2 and not a < len(seg.text) < b:
                    continue                           # it stands in one of the two lines alone
                spot = _text_spot(field, segs, seg, text, a, b, union([s.box for s in group]) if len(group) > 1 else None)
                if not whole:
                    rest = text[max((e for _, _, e in classify(text[:a], PARTY_KEYS)), default=0):].strip(" :-")
                    spot = replace(spot, text=rest, norm=normalise(field, rest), score=min(spot.score, PARTIAL))
                out.append(spot)
        elif f" {want} " in f" {normalise(field, text)} ":
            if len(group) == 2 and any(f" {want} " in f" {normalise(field, s.text)} " for s in group):
                continue
            first = want.split()[0]
            a = max(0, seg.text.casefold().find(first))
            box = union([s.box for s in group]) if len(group) > 1 else _text_box(seg, a, value)
            out.append(_text_spot(field, segs, seg, text, a, min(len(text), a + len(value)), box))
    return out


def _words_inside(value: str, body: str) -> bool:
    """The amount in words stands in a longer line, and the words beside it are not part of the amount."""
    def words(t): return [w for w in re.findall(r"[a-z]+", t.lower()) if w not in ("rupees", "rupee", "only", "inr", "rs", "indian")]
    want, have = words(value), words(body)
    for i in range(len(have) - len(want) + 1):
        if want and have[i:i + len(want)] == want:
            beside = have[max(0, i - 1):i] + have[i + len(want):i + len(want) + 2]
            if not any(_NUMBER_WORD.fullmatch(w) or w in ("paise", "paisa") for w in beside):
                return True
    return False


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
        found = find_text(field, value, segs)
        if kind == "id":                               # "001" inside a printed "INV 001" is another number
            found = [f for f in found if not any(s.seg is f.seg and s.norm != want and s.span[0] <= f.span[0] and f.span[1] <= s.span[1]
                                                 and s.span != f.span for s in spots)]
        if kind == "name" and found and all(f.score <= PARTIAL for f in found):
            return Evidence(PARTIAL, None, near=found[0], partial=True)
        mine = [f for f in found if kind != "name" or f.score > PARTIAL] or mine
    if want and kind == "state" and not mine:
        mine = [Spot(s.text, want, UNLABELLED, None, s.box, s.box, s, (0, len(s.text)))
                for s in segs if len(s.text) > 3 and parse_state(re.sub(r"\d+", " ", s.text)) == want]
    if want and kind == "words" and not mine:
        mine = [s for s in spots if parse_amount_words(s.text) is None and _words_inside(value, s.text)]

    slip = None
    if want and kind == "amount" and not any(s.score == OWN for s in mine):
        # The witness often reads the rupee sign as a digit: Rs 92,870.57 comes out as 392,870.57. But it could also be a
        # digit that Patram dropped. So it is weak support and a competing value at once; the pipeline has to settle it.
        slips = [s for s in spots if s.seg.words is not None and s.norm[1:] == want and s.norm[:1].isdigit() and len(want) >= 4]
        slip = max(slips, key=lambda s: s.score, default=None)
        if slip and not mine:
            mine = [replace(slip, score=min(slip.score, UNLABELLED))]

    def overlaps(s: Spot) -> bool:
        return s is not slip and any(m.seg is s.seg and m.span[0] < s.span[1] and s.span[0] < m.span[1] for m in mine)

    rest = [s for s in spots if s.norm and s.norm != want and not overlaps(s)]
    rivals = tuple(s for s in rest if s.score == OWN and _plausible(kind, s))
    if mine and field in ("taxable_value", "cgst", "sgst", "igst") and len(rivals) > 1 \
            and want in {normalise(field, str(sum(Decimal(n) for n in ns))) for ns in ([s.norm for s in rivals], {s.norm for s in rivals})}:
        rivals = ()                                    # 90.00 at 18% and 25.00 at 5% under a CGST total of 115.00: its parts
    others = tuple(s for s in rest if s.score < OWN and _plausible(kind, s) and (kind != "id" or s.label))
    if mine:
        best = max(mine, key=lambda s: s.score)
        return Evidence(best.score, best, rivals, others, slip=slip)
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
        figure = re.sub(r"^\D+|\D+$", "", s.text)
        return bool(re.fullmatch(r"[0-9]{1,3}(,[0-9]{2,3})*(\.[0-9]+)?|[0-9]+(\.[0-9]+)?", figure)) and (s.seg.words is None or len(figure) >= 4)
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
