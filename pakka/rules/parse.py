"""Readers for the formats printed on Indian bills. Every function returns None when it is not sure."""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import lru_cache

_DEVANAGARI = str.maketrans("०१२३४५६७८९", "0123456789")
_DASHES = str.maketrans({c: "-" for c in "‐‑‒–—−"})

# --------------------------------------------------------------------------- amounts
_CURRENCY = re.compile(r"(₹|\bRs\s\.(?=\d{1,3},|\d+\.)|\bRs\b\.?|\bINR\b|\bRupees\b|रु\.?|रुपये)", re.I)
_WESTERN = re.compile(r"\d{1,3}(,\d{3})*$")
_INDIAN = re.compile(r"\d{1,2}(,\d{2})*,\d{3}$")
_PLAIN = re.compile(r"\d+$")


def ascii_digits(text: str) -> str:
    return text.translate(_DEVANAGARI).translate(_DASHES)


@lru_cache(maxsize=20_000)
def _amount_body(text: str) -> tuple[int, str, str] | None:
    s = _CURRENCY.sub(" ", ascii_digits(text))
    s = re.sub(r"/-|/=|\bonly\b", " ", s, flags=re.I).strip()
    sign = 1
    if re.fullmatch(r"\(.*\)", s):
        sign, s = -1, s[1:-1].strip()
    m = re.fullmatch(r"([+-]?)\s*([\d,]+)(?:\.(\d+))?", s)
    if not m:
        return None
    if m[1] == "-":
        sign = -1
    return sign, m[2], m[3] or ""


def parse_amount(text) -> Decimal | None:
    """'₹ 1,23,456.50/-' -> Decimal('123456.50'). Commas are ignored here; see `grouping_ok`."""
    if text is None or isinstance(text, bool):
        return None
    body = _amount_body(str(text))
    if body is None or not re.search(r"\d", body[1]):
        return None
    sign, whole, frac = body
    try:
        return sign * Decimal(whole.replace(",", "") + ("." + frac if frac else ""))
    except InvalidOperation:
        return None


def grouping_ok(text) -> bool | None:
    """True if the commas follow the Indian (1,23,456) or Western (123,456) pattern."""
    body = _amount_body(str(text))
    if body is None:
        return None
    return bool(_PLAIN.match(body[1]) or _INDIAN.match(body[1]) or _WESTERN.match(body[1]))


# --------------------------------------------------------------------------- amount in words
_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
_TENS["fourty"] = 40
_SCALES = {"thousand": 10**3, "lakh": 10**5, "lac": 10**5, "million": 10**6,
           "crore": 10**7, "billion": 10**9}


# Hindi has its own word for every number up to 99. They are turned into English words, so one parser reads both.
_HINDI = {n: words.split() for n, words in enumerate(
    "शून्य|एक|दो|तीन|चार|पांच|छह छः छ छे|सात|आठ|नौ|दस|ग्यारह|बारह|तेरह|चौदह|पंद्रह पन्द्रह|सोलह|सत्रह सतरह|अठारह अट्ठारह|उन्नीस|बीस|इक्कीस|बाईस बाइस|"
    "तेईस तेइस|चौबीस|पच्चीस|छब्बीस|सत्ताईस सत्ताइस|अट्ठाईस अट्ठाइस अठ्ठाईस अठाईस|उनतीस उन्तीस|तीस|इकतीस इकत्तीस|बत्तीस|तैंतीस तेंतीस तैतीस|चौंतीस चौतीस|"
    "पैंतीस पैतीस|छत्तीस|सैंतीस सैतीस|अड़तीस|उनतालीस उन्तालीस|चालीस|इकतालीस|बयालीस ब्यालीस|तैंतालीस तेंतालीस|चौवालीस चवालीस|पैंतालीस|छियालीस|सैंतालीस|"
    "अड़तालीस|उनचास उन्चास|पचास|इक्यावन|बावन|तिरपन तिरेपन|चौवन|पचपन|छप्पन|सत्तावन|अट्ठावन अठ्ठावन अठावन|उनसठ|साठ|इकसठ|बासठ|तिरसठ तिरेसठ|चौंसठ चौसठ|"
    "पैंसठ पैसठ|छियासठ|सड़सठ सरसठ|अड़सठ|उनहत्तर उनहतर|सत्तर|इकहत्तर इकहतर|बहत्तर|तिहत्तर|चौहत्तर|पचहत्तर|छिहत्तर|सतहत्तर|अठहत्तर|उनासी उन्यासी|अस्सी|"
    "इक्यासी|बयासी|तिरासी|चौरासी|पचासी|छियासी|सत्तासी सतासी|अट्ठासी अठ्ठासी अठासी|नवासी|नब्बे|इक्यानवे इक्यानबे|बानवे बानबे|तिरानवे तिरानबे|चौरानवे चौरानबे|"
    "पचानवे पंचानवे पचानबे|छियानवे छियानबे|सत्तानवे सत्तानबे|अट्ठानवे अट्ठानबे अठानवे|निन्यानवे निन्यानबे".split("|"))}
_HINDI_WORDS = {"सौ": "hundred", "हजार": "thousand", "लाख": "lakh", "करोड": "crore", "रुपये": "rupees", "रुपए": "rupees", "रूपये": "rupees",
                "रुपया": "rupees", "पैसे": "paise", "पैसा": "paise", "मात्र": "only", "केवल": "only", "और": "and", "एवं": "and", "व": "and"}


def _plain_hindi(text: str) -> str:
    """Without the dots below (ड़ and ड) and with one nasal sign (पाँच and पांच), which print and models mix freely."""
    return re.sub("\u093c", "", unicodedata.normalize("NFD", text)).replace("\u0901", "\u0902")


_ONES, _TENS_BACK = {v: k for k, v in _UNITS.items()}, {v: k for k, v in _TENS.items() if k != "fourty"}
_HINDI_WORDS = {_plain_hindi(k): v for k, v in _HINDI_WORDS.items()} | {
    _plain_hindi(w): _ONES[n] if n < 20 else (_TENS_BACK[n - n % 10] + (" " + _ONES[n % 10] if n % 10 else ""))
    for n, words in _HINDI.items() for w in words}


def _words_int(words: list[str]) -> int | None:
    total, current, last_scale, seen = 0, 0, None, False
    for w in words:
        if w in _UNITS:
            v = _UNITS[w]
            if (v == 0 and len(words) > 1) or current % 10 or (v >= 10 and current % 100):
                return None
            if 10 <= current % 100 < 20:
                return None
            current += v
        elif w in _TENS:
            if current % 100:
                return None
            current += _TENS[w]
        elif w == "hundred":
            if not 0 < current < 100:
                return None
            current *= 100
        else:
            scale = _SCALES.get(w)
            if scale is None or current == 0 or (last_scale and scale >= last_scale):
                return None
            total, current, last_scale = total + current * scale, 0, scale
        seen = True
    return total + current if seen else None


def parse_amount_words(text) -> Decimal | None:
    """'Rupees One Lakh Two Thousand and Fifty Paise Only' -> Decimal('102000.50').

    Strict: an unknown word gives None (rule not applicable), never a guess."""
    if not text:
        return None
    s = re.sub(r"[\u0900-\u0963\u0970-\u097f]+", lambda m: " " + _HINDI_WORDS.get(_plain_hindi(m[0]), "?") + " ", ascii_digits(str(text)).lower())
    if "?" in s:                                       # a Hindi word that we do not know
        return None
    s = s.replace("&", " and ")
    frac = re.search(r"\b(\d{1,2})\s*/\s*100\b", s)
    if frac:
        s = s[:frac.start()] + " " + s[frac.end():]
    in_figures = re.search(r"\b(\d{1,2})\s*(paise|paisa)\b|\b(paise|paisa)\s*(\d{1,2})\b", s)       # "... and 50 Paise"
    if in_figures and frac:                            # two statements of the paise
        return None
    if in_figures:
        s = s[:in_figures.start()] + " " + s[in_figures.end():]
    if re.search(r"\d", s):                            # any other figure means that this is more than an amount in words
        return None
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(lakhs|lacs)\b", "lakh", s)
    s = re.sub(r"\b(crore|thousand|hundred|million|billion)s\b", r"\1", s)
    words = [w for w in s.split() if w not in ("only", "indian", "inr", "rs", "in", "words", "amount", "total")]
    paise: list[str] = []
    marks = [i for i, w in enumerate(words) if w in ("paise", "paisa")]
    if len(marks) > 1:
        return None
    if marks:
        i = marks[0]
        rupee = [j for j, w in enumerate(words) if w in ("rupee", "rupees")]
        before, after = words[:i], words[i + 1:]
        if after and all(w in _UNITS or w in _TENS for w in after):        # "... and Paise Fifty"
            paise, words = after, before
        elif not after:                                                    # "... and Fifty Paise"
            ands = [j for j, w in enumerate(before) if w == "and"]
            if ands:
                paise, words = before[ands[-1] + 1:], before[:ands[-1]]
            elif rupee and 0 < rupee[-1] < i - 1:                          # "Ten Rupees Fifty Paise"
                paise, words = before[rupee[-1] + 1:], before[:rupee[-1]]
            elif not rupee:                                                # "Fifty Paise"
                paise, words = before, ["zero"]
            else:
                return None
        else:
            return None
    if paise and (frac or in_figures):
        return None
    while words and words[-1] == "and":
        words.pop()
    if any(w in ("rupee", "rupees") for w in words[1:-1]):      # "Fifty Rupees One Hundred" is not 5100
        return None
    words = [w for w in words if w not in ("and", "rupee", "rupees")]
    whole = _words_int(words)
    if whole is None:
        return None
    cents = 0
    if paise:
        cents = _words_int([w for w in paise if w != "and"])
        if cents is None or cents > 99:
            return None
    elif frac or in_figures:
        cents = int(frac[1] if frac else in_figures[1] or in_figures[4])
    return Decimal(whole) + Decimal(cents) / 100


# --------------------------------------------------------------------------- dates
_MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), start=1)}
_MONTH_FULL = "january february march april may june july august september october november december".split()
_HINDI_MONTHS = {"जनवरी": 1, "फरवरी": 2, "फ़रवरी": 2, "मार्च": 3, "अप्रैल": 4, "मई": 5, "जून": 6, "जुलाई": 7,
                 "अगस्त": 8, "सितंबर": 9, "सितम्बर": 9, "अक्टूबर": 10, "नवंबर": 11, "नवम्बर": 11,
                 "दिसंबर": 12, "दिसम्बर": 12}
_MON = r"([A-Za-z]{3,9}|[ऀ-ॿ]{2,8})\.?"
_SEP = r"\s*[-/. ,]\s*"


def _month(word: str) -> int | None:
    if word in _HINDI_MONTHS:
        return _HINDI_MONTHS[word]
    w = word.lower()
    if w == "sept":
        return 9
    return _MONTHS.get(w[:3]) if len(w) == 3 or w in _MONTH_FULL else None


def date_parts(text) -> tuple[int, int, int] | None:
    """(year, month, day) as written, day first as in India. The numbers may not form a real date."""
    if not text:
        return None
    s = ascii_digits(str(text)).strip()
    for m in re.finditer(r"(\d+)(st|nd|rd|th)\b", s, re.I):      # "2rd" is 2 or 3: nobody can tell
        n = int(m[1])
        if m[2].lower() != ("th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")):
            return None
    s = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", s, flags=re.I)
    s = re.sub(r"[T ]([01]?\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d+)?)?\s*([ap]\.?m\.?|hrs|ist|z|\+05:?30)?$", "", s, flags=re.I).strip()
    if m := re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s):
        return int(m[1]), int(m[2]), int(m[3])
    if m := re.fullmatch(rf"(\d{{1,2}}){_SEP}(\d{{1,2}}){_SEP}(\d{{4}}|\d{{2}})", s):
        y = int(m[3])
        return (y + 2000 if y < 100 else y), int(m[2]), int(m[1])
    if m := re.fullmatch(rf"(\d{{1,2}})(?:{_SEP})?{_MON}(?:{_SEP})?'?(\d{{4}}|\d{{2}})", s):
        d, mon, y = int(m[1]), _month(m[2]), int(m[3])
    elif m := re.fullmatch(rf"{_MON}\s*(\d{{1,2}})\s*,?\s+(\d{{4}})", s):
        d, mon, y = int(m[2]), _month(m[1]), int(m[3])
    else:
        return None
    return ((y + 2000 if y < 100 else y), mon, d) if mon else None


def parse_date(text) -> date | None:
    parts = date_parts(text)
    try:
        return date(*parts) if parts else None
    except ValueError:
        return None


# --------------------------------------------------------------------------- states
STATES = {
    "01": ("Jammu and Kashmir", "JK"), "02": ("Himachal Pradesh", "HP"), "03": ("Punjab", "PB"),
    "04": ("Chandigarh", "CH"), "05": ("Uttarakhand", "UK"), "06": ("Haryana", "HR"), "07": ("Delhi", "DL"),
    "08": ("Rajasthan", "RJ"), "09": ("Uttar Pradesh", "UP"), "10": ("Bihar", "BR"), "11": ("Sikkim", "SK"),
    "12": ("Arunachal Pradesh", "AR"), "13": ("Nagaland", "NL"), "14": ("Manipur", "MN"), "15": ("Mizoram", "MZ"),
    "16": ("Tripura", "TR"), "17": ("Meghalaya", "ML"), "18": ("Assam", "AS"), "19": ("West Bengal", "WB"),
    "20": ("Jharkhand", "JH"), "21": ("Odisha", "OD"), "22": ("Chhattisgarh", "CG"), "23": ("Madhya Pradesh", "MP"),
    "24": ("Gujarat", "GJ"), "25": ("Daman and Diu", "DD"),
    "26": ("Dadra and Nagar Haveli and Daman and Diu", "DN"), "27": ("Maharashtra", "MH"),
    "28": ("Andhra Pradesh (before division)", ""), "29": ("Karnataka", "KA"), "30": ("Goa", "GA"),
    "31": ("Lakshadweep", "LD"), "32": ("Kerala", "KL"), "33": ("Tamil Nadu", "TN"), "34": ("Puducherry", "PY"),
    "35": ("Andaman and Nicobar Islands", "AN"), "36": ("Telangana", "TS"), "37": ("Andhra Pradesh", "AP"),
    "38": ("Ladakh", "LA"), "97": ("Other Territory", ""), "99": ("Centre Jurisdiction", ""),
}
_ALIASES = {"orissa": "21", "chattisgarh": "22", "pondicherry": "34", "new delhi": "07", "nct of delhi": "07",
            "uttaranchal": "05", "tamilnadu": "33", "jammu kashmir": "01", "dadra and nagar haveli": "26",
            "andaman and nicobar": "35", "महाराष्ट्र": "27", "दिल्ली": "07", "उत्तर प्रदेश": "09", "गुजरात": "24",
            "राजस्थान": "08", "हरियाणा": "06", "मध्य प्रदेश": "23", "बिहार": "10", "पंजाब": "03",
            "आंध्र प्रदेश": "37", "कर्नाटक": "29", "तमिलनाडु": "33", "तमिल नाडु": "33", "तेलंगाना": "36", "केरल": "32", "पश्चिम बंगाल": "19",
            "ओडिशा": "21", "असम": "18", "झारखंड": "20", "झारखण्ड": "20", "छत्तीसगढ़": "22", "उत्तराखंड": "05", "उत्तराखण्ड": "05",
            "हिमाचल प्रदेश": "02", "गोवा": "30", "चंडीगढ़": "04", "जम्मू और कश्मीर": "01", "लद्दाख": "38", "त्रिपुरा": "16", "मणिपुर": "14",
            "मेघालय": "17", "मिजोरम": "15", "नागालैंड": "13", "सिक्किम": "11", "अरुणाचल प्रदेश": "12", "पुडुचेरी": "34"}


def _plain_name(s: str) -> str:
    return " ".join(re.sub(r"[^\w\s\u0900-\u097f]", " ", s.lower().replace("&", " and ")).split())


STATE_NAMES = {_plain_name(n): c for c, (n, _) in STATES.items() if c != "28"} | _ALIASES


def state_in(text) -> tuple[str | None, str | None]:
    """(code from digits, code from name) found in a place-of-supply string. Either may be None.

    Only what is recognised. `state_problem` says whether the rest contradicts it."""
    return _state_in(str(text)) if text else (None, None)


@lru_cache(maxsize=20_000)
def _state_in(text: str) -> tuple[str | None, str | None]:
    s = ascii_digits(text)
    digits = re.findall(r"(?<!\d)\d{1,2}(?!\d)", s)
    by_code = digits[0].zfill(2) if len(digits) == 1 and digits[0].zfill(2) in STATES else None
    plain = " " + _plain_name(re.sub(r"\d+", " ", s)) + " "
    hits = [(len(n), c) for n, c in STATE_NAMES.items() if f" {n} " in plain]
    by_name = max(hits)[1] if hits else None
    if by_name is None:
        abbr = {a: c for c, (_, a) in STATES.items() if a}
        words = [w for w in re.findall(r"\b[A-Z]{2}\b", s) if w in abbr]
        by_name = abbr[words[0]] if len(words) == 1 else None
    return by_code, by_name


_STATE_FILLER = set("state code no name ut union territory of the place supply pos india in gst st and राज्य कोड आपूर्ति का स्थान".split())


def state_problem(text) -> str | None:
    """A part of a place of supply that cannot be true together with the rest, in plain words. None when all parts agree."""
    if not text:
        return None
    s = ascii_digits(str(text))
    code, name = state_in(s)
    for d in re.findall(r"\d+", s):
        if len(d) <= 2 and d.zfill(2) not in STATES:
            return f"State code {d} does not exist."
        if len(d) != 6 and (len(d) > 2 or d.zfill(2) != code):     # six digits are a PIN code
            return f"It is not clear which state code '{text}' means."
    if code and name and code != name:
        return f"State code {code} does not match {STATES[name][0]}."
    plain = " " + _plain_name(re.sub(r"\d+", " ", s)) + " "
    named = set()
    for n in sorted(STATE_NAMES, key=len, reverse=True):           # the longest first, so that "Delhi" in "New Delhi" is not a second one
        if f" {n} " in plain:
            plain = plain.replace(f" {n} ", "  ")
            named.add(STATE_NAMES[n])
    abbr = {a: c for c, (_, a) in STATES.items() if a}
    named |= {abbr[w] for w in re.findall(r"\b[A-Z]{2}\b", s) if w in abbr and f" {w.lower()} " in plain}
    if len(named) > 1:
        return f"'{text}' names more than one state."
    if code and not named and set(plain.split()) - _STATE_FILLER:
        return f"The name beside state code {code} is not a state that we know."
    return None


def parse_state(text) -> str | None:
    """Two-digit GST state code, or None when it is absent or when any part of the text contradicts it."""
    if state_problem(text):
        return None
    code, name = state_in(text)
    return code or name
