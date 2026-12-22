"""Is everything around a value understood?

The evidence module looks for what supports a value. This one looks for what is left over. A value counts as understood only
if its line reads completely as

    [other known label and its value]  label  separator  value  [harmless qualifier]

and neither the next cell nor the next line could carry the value on. Anything else stays unexplained and is returned as text,
so that a new way to qualify a value ("1180 Cr", "A-17 - B", "Telangana (Code: 86)", "and Sons") needs no rule of its own.

What is harmless is a short list, and each entry says why:

    separators              : . | / = # and one dash; they carry no meaning between a label and its value
    Rs, INR, "/-", "only"   the currency we expect, and the two ways of closing an amount
    a rate next to a tax    "CGST @ 9%": says how the tax was worked out
    time and weekday        "05/11/2026 10:30", "Thursday", if it is the right weekday: the date stays the same
    (DD/MM/YYYY)            says what we assume anyway
    code and name of one state, in any order and more than once
    an address after a name, behind a comma, bracket or bar

From OCR words only text that the engine is sure of counts, because it sees specks and ruled lines as characters.
"""
from __future__ import annotations

import re
from typing import Sequence

from ..rules import parse_date, parse_state, state_in
from ..rules.parse import STATE_NAMES, STATES, _STATE_FILLER, _month, _plain_name, ascii_digits
from .evidence import OWN, Spot, amount_label, is_title
from .labels import _PATTERNS, PARTY_KEYS, classify, same_column, same_row
from .layout import Box, Seg, union
from .normalise import FIELD_TYPE, normalise

SURE = 60                  # OCR confidence from which an unexplained word counts
ALL = frozenset(_PATTERNS)
_OWN_KEYS = {"invoice_no": {"invoice_no"}, "invoice_date": {"invoice_date", "date"}, "place_of_supply": {"place_of_supply"},
             "supplier_gstin": {"gstin"}, "buyer_gstin": {"gstin"}, "taxable_value": {"taxable", "subtotal"}, "cgst": {"cgst"}, "sgst": {"sgst"},
             "igst": {"igst"}, "total": {"total"}}

_GAP = re.compile(r"[\s:.|/=#*]*(\(?\s*(state|code|name|no|number|राज्य|नं|संख्या)\s*\.?\s*\)?)?[\s:.|/=#*]*[-–—]?[\s:.|]*(₹|rs\.?|inr)?\s*\(?", re.I)
_PREFIX = re.compile(r"\W*(\(?\d{1,2}[.)])?\W*(our|tax|gst|no\.?)?\W*", re.I)
_RATE = r"@?\s*\(?\s*\d{1,2}(\.\d{1,3})?\s*%\s*\)?"
_END = r"[\s.,;:|)\]*]*"
_TIME = r"([,\s]*(at\s*)?([01]?\d|2[0-3])[:.][0-5]\d([:.][0-5]\d)?\s*([ap]\.?\s?m\.?|hrs?\.?|ist)?)"
_CLOCK = re.compile(_TIME + r"[\s.]*$", re.I)
_TAIL = {
    "id": re.compile(_END), "gstin": re.compile(_END),
    "date": re.compile(_TIME + "?" + r"(\W*(mon|tues?|wed(nes)?|thu(rs)?|fri|sat(ur)?|sun)(day)?\b)?" + _TIME + "?" + r"(\s*\(?\s*dd?\W?mm?\W?yy(yy)?\s*\)?)?" + _END, re.I),
    "amount": re.compile(r"(\s*(/[-=]|only|inr|rupees|मात्र|रुपये))*" + _END, re.I),
}
_WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_KEYED = re.compile(r"^\W*[^\W\d_][\w .'’/&()|\-]{1,45}?\s*:(?!//)")
_HEADERS = re.compile(r"^\W*(s\.?\s?no|sr|sl|si|sno|no|item|particulars|description|product|details|goods|hsn|sac|qty|quantity|unit|uom|rate|price|per|disc|batch|expiry|value"
                      r"|amount|क्रम|माल|विवरण|एचएसएन|मात्रा|इकाई|दर)\b|^\W*(क्रम|माल|विवरण|एचएसएन|मात्रा|इकाई|दर|रकम|राशि)", re.I)
_FURNITURE = re.compile(r"page\s*\d+(\s*(of|/)\s*\d+)?|\W*(synthetic\s+specimen|this\s+is\s+a\s+(computer|system)|e\s*&\s*o|thank\s+you|terms|bank\s+details|declaration|credit$|cash$"
                        r"|subject\s+to|(for\s+)?auth|proprietor|partner|manager|(शुभ|श्री)\b|नियम|बैंक|हस्ताक्षर|अधिकृत)", re.I)
_CARRIES_ON = re.compile(r"\s*([(\[&+/,\-–—−]|(and|or|&|sons?|bros|brothers|co|company|pvt|private|ltd|limited|llp|inc|corp|corporation|group|enterprises?|industries|traders|trading"
                         r"|associates|agencies|एंड|और|एवं|या)\b)", re.I)
CONTACT = re.compile(r"\b(ph|phone|tel|mob|mobile|contact|cell|fax|e-?mail|web(site)?|www|pan|cin|fssai|d\.?\s?l|udyam|msme|lic(en[sc]e)?|state(\s*name)?|code|pin(\s*code)?|address|add|regd|"
                     r"registered)\b|@|\bwww\.|(राज्य|फोन|मो|मोबाइल|पता|पिन|कोड|ईमेल)(?![\u0900-\u097f])", re.I)
_TRADE = re.compile(r"\b(contractors?|owners|dealers?|dealing|deals|manufacturers?|mfrs?|suppliers?|distributors?|stockists?|exporters?|importers?|specialists?|wholesalers?|retailers?"
                    r"|wholesale|consultants?|since|est)\b|विक्रेता|निर्माता", re.I)
_CURRENCIES = re.compile(r"\b(usd|eur|gbp|aed|sgd|cad|aud|nzd|jpy|cny|chf|hkd|npr|lkr|bdt|pkr|btn|myr|thb|idr|zar|sar|qar|omr|kwd|bhd|rub|krw|sek|nok|dkk|us\s?\$|dollars?|euros?|pounds?"
                         r"|dirhams?|riyals?|yen)\b|[$€£¥]|डॉलर|यूरो|पाउंड", re.I)
_PLACES = re.compile(r"\b(road|rd|street|st|lane|marg|nagar|colony|chowk|bazaa?r|market|mandi|building|bldg|floor|plot|shop|unit|near|opp|opposite|behind|beside|estate|area|phase|sector"
                     r"|block|gali|galli|path|vihar|enclave|layout|extn|extension|complex|tower|towers|dist|district|city|town|village|post|taluka?|tehsil|industrial|park|gate|station"
                     r"|house|apartments?|circle|cross|main|bagh|peth|pura?m?|ganj|wadi|khurd|india)\b|(रोड|मार्ग|नगर|कॉलोनी|चौक|बाजार|बाज़ार|मंडी|दुकान|प्लॉट|गली|विहार|जिला|भवन|सड़क)", re.I)
# Numbers and dates that bills carry and that are neither the bill's number nor its date.
REFERENCE = re.compile(r"\b(category|type|mode|status|grade|size|brand|make|colou?r|voucher|vch|lut|arn|bond|udyam|msme|cin|pan|tan|iec|esi|epf|pf|token|table|counter|cashier|user|operator|salesm[ae]n|executive|route|beat|area|project|site|job|indent|grn|gate\s*pass"
                        r"|estimate|enquiry|inquiry|contract|agreement|tender|policy|warranty|model|engine|chassis|imei|meter|consumer|member(ship)?|loyalty|card|cheque|chq|utr|txn|transaction|upi|swift|micr|branch"
                        r"|licen[cs]e|lic|drug|dl|fssai|seal|container|bilty|l\.?\s?r|r\.?\s?r|g\.?\s?r|consignment|docket|awb|tracking|driver|page|copy|sheet|line|item|hsn|sac|lot|batch|roll|bundle|packages?|jurisdiction|section|rule|act|form|iso"
                        r"|validity|valid|period|expiry|exp|mfg|mfd|best\s+before|from|to|till|upto|until|received|receipt|paid|payment|delivered|supply|printed|print|checked|verified|approved|stamp|register(ed)?|established|estd|since)\b"
                        r"|वाउचर|लाइसेंस|वाहन|पंजीकरण|भुगतान|प्राप्त", re.I)


# ------------------------------------------------------------------------------------- pieces
def without_time(text: str) -> str:
    """"16/09/2026 15:31" is the date 16/09/2026. Only a time of day goes, and only behind a whole date; any other rest stays and holds the field."""
    m = _CLOCK.search(text)
    head = text[:m.start()].rstrip(" ,") if m else ""
    return head if head and parse_date(head) else text


def sure_text(seg: Seg, a: int = 0, b: int | None = None) -> str:
    """Characters a..b. OCR words that the engine is not sure of are left out, and so are single marks without a letter or digit."""
    b = len(seg.text) if b is None else b
    if seg.words is None:
        return seg.text[a:b]
    out = ""
    for i in range(a, b):
        w = seg.src[i]
        ok = w < 0 or seg.words[w].conf >= SURE and (re.search(r"[\w%$€£¥]", seg.words[w].text) or seg.words[w].conf >= 90 and re.search(r"[-−–(]", seg.words[w].text))
        out += seg.text[i] if ok else " "
    return out


def address_like(text: str) -> bool:
    """A line of an address or of contact details. It belongs to the party above it and starts nothing new."""
    return bool(re.search(r"\d", text) or CONTACT.search(text) or _PLACES.search(text) or any(state_in(text)) or re.fullmatch(r"\W*[A-Z][\w ]+,\s*[A-Z][\w ]+\W*", text))


def _next(segs: Sequence[Seg], seg: Seg, box: Box) -> Seg | None:
    """The text directly below, if it is close enough to belong together."""
    line = box[3] - box[1]
    near = [s for s in segs if s is not seg and s.table == seg.table and same_column(s.box, box) and -0.4 * line <= s.box[1] - box[3] < (0.5 if seg.words is None else 1.3 * line)]
    return min(near, key=lambda s: (s.box[1], abs(s.box[0] - box[0])), default=None)


def _beside(segs: Sequence[Seg], seg: Seg, box: Box) -> Seg | None:
    """The text directly to the right, in the next cell or a short gap away."""
    near = [s for s in segs if s is not seg and s.table == seg.table and s.box[0] >= box[2] - 1 and same_row(s.box, box)
            and (seg.words is None or s.box[0] - box[2] < 4 * (box[3] - box[1]))]
    return min(near, key=lambda s: s.box[0], default=None)


def _has_header(segs: Sequence[Seg], seg: Seg) -> bool:
    """A header stands directly above this cell, so it is a value of its own."""
    line = seg.box[3] - seg.box[1]
    above = [s for s in segs if s is not seg and s.table == seg.table and same_column(s.box, seg.box) and -0.4 * line <= seg.box[1] - s.box[3] < 1.5 * line]
    return any(classify(s.text, ALL) or _HEADERS.match(s.text) for s in above)


def _has_label(segs: Sequence[Seg], seg: Seg, kind: str) -> bool:
    """A label stands to the left of this text: "Add: CGST | -" below another amount says that there is no CGST."""
    line = seg.box[3] - seg.box[1]
    left = [s for s in segs if s is not seg and s.table == seg.table and s.box[2] <= seg.box[0] + 1 and same_row(s.box, seg.box) and s.box[3] - s.box[1] < 3 * line]
    if not left:
        return False
    text = max(left, key=lambda s: s.box[2]).text
    if kind == "state" and re.search(r"code|state|supply|कोड|राज्य", text, re.I):
        return False
    return bool(classify(text, ALL) or _KEYED.match(text))


def starts_new(text: str, kind: str) -> bool:
    """This piece of text begins something of its own and cannot carry on a value of this kind."""
    t = text.strip()
    if not re.search(r"\w", t):
        return t not in ("-", "−", "–", "(-)", "%")
    if kind == "state" and re.match(r"\W*(state\s*)?(code|कोड)\b", t, re.I):
        return False
    if kind == "amount":                              # figures below figures are normal; a sign, unit or currency alone is not
        return not (_CURRENCIES.match(t) or re.fullmatch(r"\W*((?i:cr|dr|credit|debit|lakhs?|lacs?|crores?|thousands?|millions?)|(?!GST|TAX|HSN|SAC|QTY)[A-Z]{3})?\W*", t))
    if kind == "gstin":                               # its length and check digit say where it ends; only a remark could follow
        return not re.match(r"\s*([(\[/\-–—]|[a-z]{3})", t)
    if kind == "date" and re.fullmatch(_TIME, t, re.I):
        return True
    if _CARRIES_ON.match(t):
        return False
    if re.match(r"(as|of|for|by|in|on|to|through)\s+(?!(?i:auth))", t):
        return False
    hits = classify(t, ALL)
    if hits and (len(re.sub(r"\W", "", t[:hits[0][1]])) <= 3 or hits[0][0] in PARTY_KEYS and len(t.split()) <= 4) or CONTACT.match(t) or _KEYED.match(t) or _HEADERS.match(t) or _FURNITURE.match(t) or is_title(t):
        return True
    if re.match(r"[a-z]", t) and not re.match(r"\S+@|www\.|for\s+auth", t):
        return False
    if kind == "id" and re.match(r"[\u0900-\u097f]", t) and not re.search(r"\d", t):      # numbers are printed in Latin letters
        return True
    if kind == "name":
        return address_like(t) or len(t.split()) >= 3 and bool(_TRADE.search(t))
    if kind == "date":
        return not re.search(r"\d|\b(dd?|mm?|yy+)\b", t, re.I) and not any(_month(w) for w in re.findall(r"[^\W\d_]+", t))
    if kind == "state":
        return state_in(t)[1] is None and not re.match(r"\W*\d{1,2}\W*$", t)
    return len(re.findall(r"[^\W\d_]{3,}", t)) >= 2   # an id is never carried on by two words


# ------------------------------------------------------------------------------------- one line
def _hits(text: str) -> list[tuple[str, int, int]]:
    """Known labels, contact details included: "GSTIN: 21... Mob. 57..."."""
    found = classify(text, ALL)
    more = [("contact", *m.span()) for m in CONTACT.finditer(text) if m[0] != "@" and all(m.end() <= a or m.start() >= b for _, a, b in found)]
    return sorted(found + more, key=lambda h: h[1])


def _label_run(text: str, own: set[str], stop: int | None = None) -> int | None:
    """Where the label directly before position `stop` starts, bilingual labels included. None when there is none."""
    end, start = len(text) if stop is None else stop, None
    for k, a, b in reversed([h for h in classify(text, ALL) if h[2] <= end]):
        if k not in own or not _GAP.fullmatch(re.sub(_RATE, " ", text[b:end])) or "--" in text[b:end]:
            break
        start = end = a
    return start


def _before(text: str) -> str | None:
    """What stands before the label on its line has to be other labels with their values."""
    hits = _hits(text)
    if not hits:
        return None if _PREFIX.fullmatch(text) else text
    last = text[hits[-1][2]:]
    if not _PREFIX.fullmatch(text[:hits[0][1]]) or re.search(r"\b[a-z]{3,}\b", last) or len(last.split()) > 7:
        return text
    return None


def _state_rest(text: str, want: str) -> str | None:
    """Everything after "Place of supply" has to name this one state."""
    code = parse_state(text)
    merged = {want, code} in ({"25", "26"}, {"28", "37"})
    s = " " + _plain_name(re.sub(r"\d+", lambda m: f" {m[0]} ", ascii_digits(text))) + " "
    names = set()
    for n in sorted(STATE_NAMES, key=len, reverse=True):
        if f" {n} " in s:
            s, _ = s.replace(f" {n} ", "  "), names.add(STATE_NAMES[n])
    short = {a.lower(): c for c, (_, a) in STATES.items() if a}
    left = []
    for w in s.split():
        if w in short:
            names.add(short[w])
        elif w.isdigit():
            names.add(w.zfill(2))
        elif w not in _STATE_FILLER:
            left.append(w)
    if left:
        return " ".join(left)
    same = names <= {want} or names <= {"25", "26"} and want in names or names <= {"28", "37"} and want in names
    return None if same and (code == want or merged or code is None) else text


def _tail(field: str, spot: Spot, text: str) -> str | None:
    """What stands behind the value, up to the next known label."""
    kind = FIELD_TYPE[field]
    hits = [h for h in _hits(text) if h[0] != "amount"]
    rest = text[:hits[0][1]] if hits else text
    if kind == "name":
        behind = re.match(r"\s*[,|(;–\-]\s*(.*)", rest, re.S)
        if not re.search(r"\w", rest) or behind and not _CARRIES_ON.match(behind[1]) and not re.search(r"\b(of|as|for)\b", behind[1]) and (address_like(behind[1]) or re.match(r"[\u0900-\u097f]", behind[1])):
            return None
        return rest
    if not _TAIL[kind].fullmatch(rest):
        return rest
    if kind == "date" and (d := re.search(r"\b(mon|tue|wed|thu|fri|sat|sun)", rest, re.I)):
        day = parse_date(spot.text)
        return None if day and _WEEKDAYS[day.weekday()] == d[1].lower() else rest
    return None


def _place_tail(spot: Spot, want: str) -> str | None:
    a = spot.span[0]
    text = sure_text(spot.seg, a)
    hits = [h for h in classify(text, ALL) if h[0] != "place_of_supply"]
    return _state_rest(text[:hits[0][1]] if hits else text, want)


def _other_script(value: str, text: str) -> bool:
    """The same name again in Hindi or in Latin letters: "New Himsetu Foods", then "न्यू हिमसेतु फूड्स"."""
    hindi = [bool(re.search(r"[\u0900-\u097f]", t)) for t in (value, text)]
    return hindi[0] != hindi[1] and not re.search(r"[A-Za-z]{2}" if hindi[1] else r"[\u0900-\u097f]", text) and not _CARRIES_ON.match(text)


def line(field: str, value: str, spot: Spot, segs: Sequence[Seg]) -> str | None:
    """The first thing around this printed value that is not understood, or None."""
    kind, seg, (a, b) = FIELD_TYPE[field], spot.seg, spot.span
    heard = seg.words is not None
    if b > len(seg.text) + 1:                          # a name over two lines: what follows, follows the second one
        i = next(i for i, s in enumerate(segs) if s is seg)
        if i + 1 < len(segs):
            seg, b, a = segs[i + 1], b - len(seg.text) - 1, 0
    if kind == "state":
        rest = _place_tail(spot, normalise(field, value))
    else:
        rest = _tail(field, spot, sure_text(seg, b))
    if rest is not None:
        return rest.strip()
    if kind in ("id", "date", "state", "gstin") and not heard:
        head = seg.text[:a]
        own = _OWN_KEYS[field] | (PARTY_KEYS if kind == "gstin" else set())
        at = _label_run(seg.text, own, a)
        if at is not None:
            if (rest := _before(head[:at])) is not None:
                return rest.strip()
        elif re.search(r"\w", head):
            return head.strip()
        elif kind != "gstin" and (rest := _label_elsewhere(segs, seg, own)) is not None:
            return rest.strip()
    elif heard and kind != "name" and (rest := _order(sure_text(seg, 0, a))):
        return rest.strip()
    box = seg.box if not heard else union([seg.box[:2] + seg.box[:2], seg.span_box(a, min(b, len(seg.text)))])      # a wrapped line starts below the label
    if heard and kind == "name" and re.match(r"\W*(for|कृते)\b", seg.text, re.I):                                   # below "For Asha Traders" somebody signs
        return None
    if not re.search(r"\w", seg.text[b:]) or kind == "state":
        for s in (_beside(segs, seg, seg.box), _next(segs, seg, box)):
            text = sure_text(s) if s else ""
            if s and text.strip() and not starts_new(text, kind) and not (s.box[0] >= seg.box[2] - 1 and _has_header(segs, s)) and not _has_label(segs, s, kind):
                if kind == "name" and (s.box[0] >= seg.box[2] - 1 or _other_script(value, text)) or kind == "state" and _state_rest(text, normalise(field, value)) is None:
                    continue
                return text.strip()
    return None


def _label_elsewhere(segs: Sequence[Seg], seg: Seg, own: set[str]) -> str | None:
    """The label stands in the cell before or directly above. Nothing may stand between the two, and that text has to be the label alone."""
    left = [s for s in segs if s is not seg and s.table == seg.table and s.box[2] <= seg.box[0] + 1 and same_row(s.box, seg.box)]
    above = [s for s in segs if s is not seg and s.table == seg.table and same_column(s.box, seg.box) and s.box[3] <= seg.box[1] + 0.1]
    why = "no label"
    for s in (max(left, key=lambda s: s.box[2], default=None), max(above, key=lambda s: s.box[3], default=None)):
        if s is None:
            continue
        at = _label_run(s.text, own)
        rest = s.text if at is None else _before(s.text[:at])
        if rest is None:
            return None
        why = rest
    return why


_ORDERS = re.compile(r"\b(please|kindly|enter|write|use|put|type|fill|record|set|read|note|report|return|extract|must|should|shall|always|treat|consider|for\s+(auto\w*|system|data|entry|processing)"
                     r"|processing|instead|correct(ed)?|actual)\b|कृपया|लिखें|लिखो|भरें|दर्ज|करें|मानें|डालें", re.I)


def _order(text: str) -> str | None:
    """A sentence that tells somebody what to write is no label."""
    return text if _ORDERS.search(text) else None


_MONTH_FIRST = re.compile(r"\bmm\s?[-/. ]\s?dd\s?[-/. ]\s?yy|\bmonth\s*[-/,]?\s*(first|day)\b|\bUS\s+(date\s+)?format", re.I)
_SCALE = re.compile(r"\b(in|figures|values|amounts?)\s*:?\s*\(?\s*(in\s+)?((rs|inr|rupees)\b\.?|₹)?\s*(in\s+)?(lakhs?|lacs?|crores?|thousands?|millions?|hundreds?|'?0{2,3}'?s?)\b"
                    r"|(\brs\.?|₹|\binr|\brupees)\s*\(?(in\s+)?(lakhs|lacs|crores|thousands|millions|'?000'?s?)\b|\(\s*(lakhs|lacs|crores|thousands|millions)\s*\)|(लाख|करोड़|हज़ार|हजार)\s*में", re.I)
_MONEY_WORD = re.compile(r"\b(currency|amounts?|figures|values?|prices?|rates?|payable|total)\b|मुद्रा|राशि", re.I)


def page_says(kind: str, segs: Sequence[Seg]) -> str | None:
    """What the page says anywhere about all its dates or amounts: "Dates are MM/DD/YYYY", "All amounts in USD", "Rs. in lakhs"."""
    for s in segs if kind in ("date", "amount") else ():
        text = sure_text(s)
        if m := (_MONTH_FIRST if kind == "date" else _SCALE).search(text):
            return m[0].strip()
        if kind == "amount" and _MONEY_WORD.search(text) and (m := _CURRENCIES.search(text)):
            return text.strip()
    return None


_MARKED = re.compile(r"[\s|/\-=]*(only)?[\s|]*(\(?\s*(cr|dr|credit|debit|lakhs?|lacs?|crores?|thousands?|millions?|hundreds?)\b|जमा|नामे|लाख|करोड़|हज़ार|हजार|\(\s*[-−–]\s*\))|[\s|]*(/-)?\s*[-−–]\s*($|\|)", re.I)
_MARKED_BEFORE = re.compile(r"(\b(cr|dr)\b\.?|जमा|नामे)\W*$|\((cr|dr|credit|debit|[-−–])\)\W*$", re.I)


def marked(spot: Spot, segs: Sequence[Seg]) -> str | None:
    """A sign, "Cr", "Dr", a unit or a currency at this figure, wherever its label stands: behind it, in the next cell, before it, or in its header."""
    seg, (a, b) = spot.seg, spot.span
    tail = sure_text(seg, b)
    beside = _beside(segs, seg, seg.box) if not re.search(r"\w", seg.text[b:]) else None
    apart = beside is not None and (beside.table is not None or _has_header(segs, beside) or beside.box[0] - seg.box[2] > 1.5 * (seg.box[3] - seg.box[1]))
    if beside is not None and (len(beside.text.split()) > 2 or apart and not re.search(r"\w", beside.text)):
        beside = None                                  # a dash in a column of its own stands for an empty cell
    for text in (tail, sure_text(beside) if beside else ""):
        if (m := _MARKED.match(text)) or (m := re.match(r"\W*(" + _CURRENCIES.pattern + ")", text, re.I)):
            return text.strip() or m[0]
    if m := _MARKED_BEFORE.search(sure_text(seg, 0, a)):
        return m[0].strip()
    hit = amount_label(segs, seg, a, spot.value_box)[1]
    for s in segs if hit else ():
        lab = hit[1]
        if s is not seg and s.table == seg.table and s.box[0] <= lab[0] and s.box[2] >= lab[2] - 1 and s.box[1] <= lab[1] + 1 and s.box[3] >= lab[3] - 1 \
                and re.search(r"\b(cr|dr)\b\.?|\((credit|debit)\)", sure_text(s), re.I):
            return s.text.strip()
    return None


def around(field: str, value: str, spots: Sequence[Spot], segs: Sequence[Seg]) -> str | None:
    """Every place that shows the value at its own label has to be understood. (Names: every place that is not another party's.)"""
    if spots and (rest := page_says(FIELD_TYPE[field], segs)) is not None and not (FIELD_TYPE[field] == "date" and re.search(r"[^\W\d]", value)):
        return rest
    for s in spots:
        if FIELD_TYPE[field] == "amount" and (rest := marked(s, segs)) is not None:
            return rest
        if s.score == OWN or FIELD_TYPE[field] == "name" and s.label in (None, "seller"):
            if (rest := line(field, value, s, segs)) is not None:
                return rest or s.seg.text
    return None
