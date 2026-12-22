"""Is an answer right? One stated rule per benchmark (docs/DATA.md, "When is an answer right?"), plus the official DUDE score.

`transcription_correct` compares with what is printed. `safe_to_export` also needs the value to be present, legible
and free of a known printed inconsistency; the benchmarks supply those flags.

Every rule has two halves. The values must be equal after harmless differences of format are taken away. And no part of the answer
may conflict with the print: sign, currency, percent, unit, scale, digit grouping, paise, state name and state code. A part that
conflicts is never normalised away. A currency sign that is only missing is no conflict.
"""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation
from functools import lru_cache

TEXT_ANLS = 0.8  # stricter than the official 0.5, which would call "male" right when the answer is "female"


# ------------------------------------------------------------------------------------------------ DUDE, official
def levenshtein(a: str, b: str) -> int:
    if len(a) > len(b):
        a, b = b, a
    row = list(range(len(a) + 1))
    for i, cb in enumerate(b, 1):
        prev, row = row, [i]
        for j, ca in enumerate(a, 1):
            row.append(prev[j - 1] if ca == cb else 1 + min(prev[j - 1], prev[j], row[-1]))
    return row[-1]


def anls(gold: list[str], answer: str | None, threshold: float = 0.5) -> float:
    """Official DUDE score for one non-list question. `gold` is empty for an unanswerable one; None is "no answer"."""
    answer, scores = answer or "", []
    for g in gold or [""]:
        a, b = (" ".join(s.strip().lower().split()) for s in (g, answer))
        longest = max(len(g), len(answer))  # the official script measures the untrimmed strings
        scores.append(1 - (levenshtein(a, b) / longest if longest else 0.0))
    best = max(scores)
    return best if best >= threshold else 0.0


# ------------------------------------------------------------------------------------------------ numbers, for all sets
MINUS = "-\u2212\u2010\u2011\u2012\u2013\ufe63\uff0d"
_NEXT = r"\.?(?=\s?[-:]?\s?\.?\d)"                                   # "Rs1180" and "Rp 50" are money, "RS-232A" is not


def _code(*names: str) -> str:
    return "|".join(rf"(?<![a-z\d]){n}{_NEXT}|(?<=\d)\s?{n}(?![a-z\d])\.?" for n in names)


CURRENCIES = {"inr": rf"₹|{_code('rs', 'inr')}|\brupees?\b|रुपये|रुपए|रु\.?", "aud": rf"(?<![a-z])au?\$|{_code('aud')}", "cad": rf"(?<![a-z])ca?\$|{_code('cad')}",
              "sgd": rf"(?<![a-z])s\$|{_code('sgd')}", "usd": rf"(?<![a-z])us\$|\$|{_code('usd')}|\b(?:us )?dollars?\b", "eur": rf"€|{_code('eur')}|\beuros?\b",
              "gbp": rf"£|{_code('gbp')}", "jpy": rf"¥|{_code('jpy')}|\byen\b", "idr": rf"{_code('idr', 'rp')}|\brupiah\b"}
_CURRENCY = re.compile("|".join(f"(?P<{k}>{p})" for k, p in CURRENCIES.items()))
WHOLE = re.compile(r"\d+|\d{1,3}(,\d{3})+|\d{1,2}(,\d{2})*,\d{3}")          # no grouping, thousands, or lakh


def _clean(s: str) -> str:
    """One script for digits, one minus, one kind of space."""
    s = unicodedata.normalize("NFKC", str(s)).casefold()
    s = "".join(str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() and unicodedata.digit(c, None) is not None else c for c in s)
    return " ".join(re.sub(f"[{MINUS}]", "-", re.sub("[\u200b-\u200d\u2060\ufeff]", "", s)).split())


def _decimal(s: str) -> Decimal | None:
    """A number with valid grouping or none: 1,00 is no number, 1 250 and 1, 250 are 1,250."""
    s = re.sub(r"\s*,\s*", ",", s.strip()).replace(" ", ",")
    whole, dot, part = s.partition(".")
    if not (WHOLE.fullmatch(whole) or not whole and part) or part and not part.isdigit():
        return None
    return Decimal((whole.replace(",", "") or "0") + ("." + part if part else ""))


# ------------------------------------------------------------------------------------------------ DUDE, right or wrong
def _table(words: str) -> dict[str, str]:
    """"kg kilogram kilograms, g gram grams" -> every spelling to the first one."""
    return {w: line.split()[0] for line in words.split(",") for w in line.split()}


SCALES = {"hundred": 10**2, "thousand": 10**3, "k": 10**3, "lakh": 10**5, "million": 10**6, "crore": 10**7, "billion": 10**9, "trillion": 10**12}
_SCALE = _table("hundred, thousand, k, lakh lakhs lac lacs, million millions mn mio, crore crores cr, billion billions bn, trillion trillions tn")
_UNIT = _table("kg kgs kilo kilos kilogram kilograms, g gm gms gram grams, mg milligram milligrams, mcg microgram micrograms µg μg, lb lbs pound pounds, oz ounce ounces, "
               "ton tons tonne tonnes t, km kilometer kilometers kilometre kilometres, m meter meters metre metres, cm centimeter centimeters centimetre centimetres, "
               "mm millimeter millimeters millimetre millimetres, inch inches, ft foot feet, yd yard yards, mile miles mi, l liter liters litre litres, ml milliliter milliliters, "
               "gallon gallons gal, second seconds sec secs s, minute minutes min mins, hour hours hr hrs h, day days, week weeks, month months, year years yr yrs, "
               "v volt volts, kv, mv, a amp amps ampere amperes, ma, w watt watts, kw kilowatt kilowatts, mw megawatt megawatts, kwh, hz hertz, khz, mhz, ghz, ohm ohms, "
               "kb, mb, gb, tb, cent cents, degree degrees °, °c c, °f f, mph, kmh, psi, cal calories, kcal, acre acres, hectare hectares ha, sqft, dozen, pcs piece pieces")
_ONLY_AFTER_A_NUMBER = {w for d in (_SCALE, _UNIT) for w in d if len(w) < 3} | {"min", "sec", "cal", "gal", "foot"}
_MONTHS = _table("january jan, february feb, march mar, april apr, may, june jun, july jul, august aug, september sep sept, october oct, november nov, december dec")
_CLOSED = _MONTHS | _table(
                 "monday mon, tuesday tue tues, wednesday wed, thursday thu thur thurs, friday fri, saturday sat, sunday sun, am, pm, "
                 "zero, one, two, three, four, five, six, seven, eight, nine, ten, eleven, twelve, thirteen, fourteen, fifteen, sixteen, seventeen, eighteen, nineteen, "
                 "twenty, thirty, forty, fifty, sixty, seventy, eighty, ninety, first, second, third, fourth, fifth, sixth, seventh, eighth, ninth, tenth, "
                 "not, no, non, never, without, except")                 # one letter more or less and it is another value
_MONTH = re.compile(r"(?<![a-z])(" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")(?=\d|\b)\.?")
_SIGNS = {"%": "percent", "<": "less", ">": "more", "≤": "atmost", "≥": "atleast", "±": "plusminus", "~": "about", "≈": "about", "&": "and"}


@lru_cache(4096)
def _parts(s: str) -> dict:
    """What a value is made of. `words` is the text without case and punctuation, but with the meaning of its signs kept as words."""
    s = re.sub(r"\bper\s?cent\b|\bpercentage\b|\bpct\b", "%", _clean(s))
    s = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", re.sub(r"(?<=\d)\s?/[-=](?!\w)", "", s))
    currency = {k for m in _CURRENCY.finditer(s) for k in [m.lastgroup]}
    s = _CURRENCY.sub(" ", s).strip()
    if m := re.fullmatch(r"\(\s*(\d[\d.,]*\s*%?)\s*\)|(\d[\d.,]*\s*%?)\s*-", s):              # (5) and 5- are printed forms of -5
        s = "-" + (m[1] or m[2])
    s = re.sub(r"(^|[\s(])-\s?(?=[\d.])", lambda m: m[1] + " minus ", s) if not re.search(r"[\w)] - ?\d", s) else s
    s = re.sub(r"(?<=[\w)])\+|\+(?=\s*$)", " plus ", re.sub(r"(^|\s)\+(?=\d)", r"\1", s))    # +5 is 5, but 3+ is not 3 and A+ is not A
    s = _MONTH.sub(r" \1 ", re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", s))
    for sign, word in _SIGNS.items():
        s = s.replace(sign, f" {word} ")
    if m := re.fullmatch(r"\D*?(\d{1,2})\s?([/-])\s?(\d{1,2})\D*", s):
        s = s.replace(m[2], " over " if m[2] == "/" else " to ")                              # 5/8 is not 5-8
    s = re.sub(r"\b\d{1,4}([/.-])\d{1,2}\1\d{1,4}\b", lambda m: " ".join(x.lstrip("0") or "0" for x in m[0].split(m[1])), s)      # dates: 03/04/2020
    exact = "".join(re.sub(r"[^\w@]", "", w) for w in s.split() if any(c.isdigit() for c in w) or "@" in w)       # numbers, codes, addresses
    decimals = re.findall(r"(?<![\d.])\d+\.\d+(?![\d.])", s)
    words, bad = [], []

    def number(m) -> str:
        x = m[0].rstrip(".,")
        if (d := _decimal(x)) is None and "," in x:
            bad.append(x)
        return f" {x.replace(',', '') if d is not None else x.replace(',', 'c')}{m[0][len(x):]} "

    s = re.sub(r"\d[\d.,]*", number, s)                                                       # 1,50 is not 150
    tokens = re.sub(r"(?<!\d)\.|\.(?!\d)|[^\w\s.@°]|_", " ", s).split()
    closed = []
    for i, w in enumerate(tokens):
        after = i > 0 and (tokens[i - 1][-1].isdigit() or tokens[i - 1] in _SCALE)
        table = {**(_SCALE | _UNIT if after else {k: v for k, v in (_SCALE | _UNIT).items() if k not in _ONLY_AFTER_A_NUMBER}), **_CLOSED}
        w = table.get(w, w)
        words.append(w)
        if w in table.values() or w in ("percent", "minus", "plus", "over", "to", *_SIGNS.values()) and w != "and":
            closed.append(w)
    return {"words": words, "closed": sorted(closed), "currency": currency, "exact": (exact, bad, decimals), "bad": bad}


def _quantity(p: dict) -> tuple | None:
    """(value, unit) when the text is one number with at most a sign, a scale and a unit."""
    words = list(p["words"])
    minus = words[:1] == ["minus"]
    words = words[minus:]
    try:
        value = Decimal(words[0]) if words and re.fullmatch(r"\d*\.?\d+", words[0]) and not p["bad"] else None
    except InvalidOperation:
        value = None
    if value is None:
        return None
    rest = words[1:]
    while rest and rest[0] in SCALES:
        value *= SCALES[rest.pop(0)]
    return (-value if minus else value, rest[0] if rest else None) if len(rest) < 2 and (not rest or rest[0] in _UNIT or rest[0] == "percent") else None


def dude_right(gold: list[str], answer: str | None) -> bool:
    """Right when it is the same quantity, the same words, or nearly the same words (ANLS of at least 0.8) with every number, identifier,
    unit, month, number word and negation identical. A one-digit slip is an error, however long the string."""
    if not answer or not answer.strip():
        return False
    y = _parts(answer)
    for g in gold:
        if _clean(g) == _clean(answer):
            return True
        x = _parts(g)
        if x["currency"] and y["currency"] and x["currency"] != y["currency"]:
            continue
        a, b = _quantity(x), _quantity(y)
        if a and b:
            if a == b:
                return True
            continue
        if x["words"] and x["words"] == y["words"]:
            return True
        if x["closed"] == y["closed"] and x["exact"] == y["exact"] and anls([g], answer) >= TEXT_ANLS:
            return True
    return False


# ------------------------------------------------------------------------------------------------ CORD
_GROUPED = re.compile(r"(?<![\w.,])\d{1,3}(?:(?: \d{3})+|(?:[.,] ?\d{3})*[.,] \d{3}(?:[.,] ?\d{3})*)(?:[.,]\d{1,2})?(?![.,]?\d)")
_FORM = re.compile(r"\d+(?:[.,]\d{1,2})?|\d{1,3}(?:(?:,\d{3})+|(?:\.\d{3})+|(?: \d{3})+)(?:[.,]\d{1,2})?")


def _cord_text(text: str) -> str:
    """Spaces inside a grouped number are taken out, rates and the currency too: "1 250" is one amount, not 1 and 250."""
    s = re.sub(r"\d[\d.,]*\s*%", " ", re.sub(CURRENCIES["idr"], " ", _clean(text)))
    return _GROUPED.sub(lambda m: re.sub(r"([.,]) | ", lambda k: k[1] or ",", m[0]), s)


def cord_amounts(text: str) -> set[Decimal]:
    """The amounts in a printed string. Dots, commas and spaces followed by three digits separate thousands (Indonesian
    receipts use all of them); one or two digits after the last separator are decimals. Percentages and signs are dropped."""
    out = set()
    for t in re.findall(r"(?<![A-Za-z\d.,])\d[\d.,]*", _cord_text(text)):  # not the 1 of "PB1", the name of a tax
        t = t.rstrip(".,")
        m = re.fullmatch(r"(.*?)(?:[.,](\d{1,2}))?", t)
        whole, cents = re.sub(r"[.,]", "", m[1]), m[2]
        if whole:
            out.add(Decimal(whole + ("." + cents if cents else "")).normalize())
    return out


def cord_present(gold: list[str]) -> bool:
    """A printed dash, or a rate with no amount, is not an amount."""
    return any(cord_amounts(g) for g in gold)


def _cord_minus(text: str) -> bool:
    """A minus in front. Brackets and a dash behind ("5.000,-") are only ways to print an amount on receipts."""
    return re.match(r"\D*-\s?(rp\.?|idr)?\s?\d", _clean(text)) is not None


def cord_right(gold: list[str], answer: str | None, field: str | None = None) -> bool:
    """Right when the answer is exactly one amount, it is one of those annotated for the field, and its sign, currency, scale and
    digit grouping do not conflict with the print. The minus of a discount or of change says what the label says already."""
    got = cord_amounts(str(answer)) if answer else set()
    if len(got) != 1:
        return False
    said = _clean(answer)
    for g in gold:
        if not got <= cord_amounts(g):
            continue
        if said == _clean(g):
            return True
        foreign = {m.lastgroup for m in _CURRENCY.finditer(said)} - {"idr"} - {m.lastgroup for m in _CURRENCY.finditer(_clean(g))}
        scale = {w for w in re.findall(r"[^\W\d_]+", said) if w in _SCALE or w in ("ribu", "rb", "juta", "jt")} - set(re.findall(r"[^\W\d_]+", _clean(g)))
        minus = _cord_minus(answer) and not _cord_minus(g) or _cord_minus(g) and not _cord_minus(answer) and field not in ("discount", "change")
        form = _FORM.fullmatch(re.findall(r"\d(?:[\d.,]*\d)?", _cord_text(answer))[-1])
        if not (foreign or scale or minus) and form:
            return True
    return False


# ------------------------------------------------------------------------------------------------ GST
def gst_norm(field: str, answer: str | None) -> str | None:
    """The benchmark's own normal form, not the pipeline's. None when the answer is no such value, as in "26 Ma8 2025"."""
    from bench.gst.text import normalise

    try:
        return normalise(field, str(answer)) if answer else None
    except (ValueError, InvalidOperation):
        return None


def rupees(s: str) -> Decimal | None:
    """The amount in the way bills print it, or None if anything else is there: another currency or unit, "Cr", a percent sign, a
    grouping that does not exist. Paise are never rounded away."""
    s = _clean(s)
    negative = bool(re.fullmatch(r"\(.*\)", s))
    s = re.sub(r"\s*(/-|/=|=|\bonly)+(?=\s*\)?$)", "", s.strip("() ") if negative else s)
    m = re.fullmatch(rf"(-?)\s*(?:{CURRENCIES['inr']})?\s*:?\s*(-?)\s*(\.?\d[\d., ]*?)\.?\s*(?:{CURRENCIES['inr']})?\s*(-?)", s)
    value = _decimal(m[3]) if m else None
    return value if value is None or not (negative or m[1] or m[2] or m[4]) else -value


def _bare(s: str) -> str:
    return re.sub(rf"\s|{CURRENCIES['inr']}", "", _clean(s))


def _number_words() -> dict[str, int]:
    from bench.gst.text import HI, ONES, TENS

    out = {w.lower(): i for i, w in enumerate(ONES) if w} | {w.lower(): 10 * i for i, w in enumerate(TENS) if w}
    return out | {w.replace("\u0901", "\u0902"): i for i, w in enumerate(HI)} | {"zero": 0, "nil": 0}


_TIMES = {"hundred": 100, "सौ": 100, "thousand": 1000, "हजार": 1000, "हज़ार": 1000, "lakh": 10**5, "lakhs": 10**5, "lac": 10**5, "lacs": 10**5, "लाख": 10**5, "crore": 10**7,
          "crores": 10**7, "करोड़": 10**7, "करोड़": 10**7}


def _count(words: list[str]) -> int | None:
    known, total, last = _number_words(), 0, 0
    for w in (w.replace("\u0901", "\u0902") for w in words):       # पाँच is also written पांच
        if w in _TIMES:
            if _TIMES[w] == 100:
                last = (last or 1) * 100
            else:
                total, last = total + (last or 1) * _TIMES[w], 0
        elif w in known:
            last += known[w]
        else:
            return None
    return total + last


def words_value(s: str) -> tuple[int, int] | None:
    """(rupees, paise) of an amount in words. None when it does not say clearly which words are the paise."""
    s = re.sub(r"[^\w\s\u0900-\u097f]", " ", unicodedata.normalize("NFC", s).lower().replace("&", " and "))
    words = [w for w in s.split() if w not in ("only", "मात्र", "indian", "inr", "rs")]
    link, rupee, paise = ("and", "और"), ("rupees", "rupee", "रुपये", "रुपए"), [i for i, w in enumerate(words) if w in ("paise", "paisa", "पैसे")]
    small: list[str] = []
    if len(paise) > 1:
        return None
    if paise:
        at = paise[0]
        if words[at + 1:]:                           # Rupees Ten and Paise Five
            words, small = words[:at], words[at + 1:]
        else:                                        # Ten Rupees and Five Paise
            cut = max((i for i, w in enumerate(words[:at]) if w in link + rupee), default=None)
            if cut is None or not words[cut + 1:at]:
                return None
            words, small = words[:cut + 1], words[cut + 1:at]
    a, b = (_count([w for w in x if w not in link + rupee]) for x in (words, small))
    return (a, b) if a is not None and b is not None and b < 100 and (words or small) else None


def places(s: str) -> tuple[set[str], set[str]]:
    """(state codes that the text gives, by number or by name; words that are neither)"""
    from bench.gst.gstin import STATES

    s, out = _clean(s), set()
    for code, names in sorted(STATES.items(), key=lambda kv: -len(kv[1][0])):
        for n in names:
            pattern = r"\s?".join(re.escape(w) for w in _clean(n).split())
            s, hits = re.subn(pattern if not n.isascii() else rf"(?<![a-z]){pattern}(?![a-z])", " ", s)
            out |= {code} if hits else set()
    out |= {d.zfill(2) for d in re.findall(r"\d+", s)}
    rest = set(re.sub(r"[^\w\u0900-\u097f]|\d|_", " ", s).split())
    return out, rest - {"code", "state", "place", "of", "supply", "no", "कोड", "राज्य"}


_NUMERIC = {m: i for i, m in enumerate(dict.fromkeys(_MONTHS.values()), 1)}


def day(s: str) -> tuple[int, int, int] | None:
    """(year, month, day). Numbers alone are day first, as on Indian bills, unless the year leads."""
    s = _MONTH.sub(lambda m: f" {_CLOSED[m[1]]} ", re.sub(r"(?<=\d)\s?(st|nd|rd|th)\b", "", _clean(s)))
    x = re.fullmatch(r"([a-z]+|\d+)[\s,./-]+([a-z]+|\d+)[\s,./-]+(\d+)", s.strip())
    if not x:
        return None
    a, b, c = x.groups()
    if a in _NUMERIC and b.isdigit():
        d, m, y = b, _NUMERIC[a], c
    elif len(a) == 4 and a.isdigit():
        y, m, d = a, _NUMERIC.get(b, b), c
    else:
        d, m, y = a, _NUMERIC.get(b, b), c
    try:
        from datetime import date

        got = date(int(y) + (2000 if len(y) == 2 else 0), int(m), int(d))
        return (got.year, got.month, got.day) if len(y) in (2, 4) and len(d) < 3 else None
    except ValueError:
        return None


_KEPT = {"&": "and", "+": "plus", "%": "percent", "@": "at", "$": "dollar", "₹": "rupee", "#": "number"}


def _name(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    for sign, word in _KEPT.items():
        s = s.replace(sign, f" {word} ")
    return re.sub(r"[^\w\u0900-\u097f]+", " ", s).strip().lower()


def gst_right(field: str, truth: dict, answer: str | None) -> bool:
    """Equal in the benchmark's normal form or a harmless variant of it, and without a part that conflicts with the print."""
    if not answer or not truth["present"]:
        return False
    answer, printed, norms = str(answer), str(truth.get("printed") or truth["norm"]), [truth["norm"], *truth.get("also", [])]
    if _clean(answer) == _clean(printed):
        return True
    got = gst_norm(field, answer)
    if field in ("taxable_value", "cgst", "sgst", "igst", "total"):
        value, want = rupees(answer), rupees(printed)
        return value == want if value is not None and want is not None else want is None and _bare(answer) == _bare(printed)
    if field == "amount_in_words":
        value, want = words_value(answer), words_value(printed)
        return got in norms and (value == want if want is not None else value is None or got == truth["norm"])
    if field == "place_of_supply":
        (a, extra), (b, known) = places(answer), places(printed)
        return extra <= known and (a <= b and (len(b) == 1 or a == b) if a else bool(extra))
    if field == "invoice_date":
        return day(answer) is not None and "%04d-%02d-%02d" % day(answer) in norms
    if field == "supplier_name":
        return _name(answer) == _name(printed) or got in norms and not any(c in answer or c in printed for c in _KEPT)
    return re.sub(r"\s", "", _clean(answer)) in {re.sub(r"\s", "", _clean(x)) for x in (printed, *norms)}
