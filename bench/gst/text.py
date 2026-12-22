"""Indian number formats, amounts in words, date formats, and the normal forms used for scoring."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal

from .gstin import STATES

ONES = ("", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
        "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen")
TENS = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")
HI = ("शून्य एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस "
      "तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस "
      "चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन "
      "छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर "
      "चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी "
      "नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे").split()
assert len(HI) == 100


def _en100(n):
    return ONES[n] if n < 20 else (TENS[n // 10] + (" " + ONES[n % 10] if n % 10 else ""))


def int_words(n: int, lang="en") -> str:
    if n == 0:
        return "Zero" if lang == "en" else HI[0]
    units = ((10**7, "Crore", "करोड़"), (10**5, "Lakh", "लाख"), (1000, "Thousand", "हजार"), (100, "Hundred", "सौ"))
    out = []
    for size, en, hi in units:
        q, n = divmod(n, size)
        if q:
            out.append(int_words(q, lang) if q > 99 else (_en100(q) if lang == "en" else HI[q]))
            out.append(en if lang == "en" else hi)
    if n:
        out.append(_en100(n) if lang == "en" else HI[n])
    return " ".join(out)


def amount_words(x: Decimal, style: int = 0) -> str:
    """style 0-4 English wordings seen on Indian bills, 5 Hindi."""
    rupees, paise = divmod(int((x * 100).to_integral_value()), 100)
    w, p = int_words(rupees), _en100(paise)
    if style == 5:
        return f"रुपये {int_words(rupees, 'hi')}" + (f" और {HI[paise]} पैसे" if paise else "") + " मात्र"
    if style == 0:
        return f"Indian Rupees {w}" + (f" and {p} paise" if paise else "") + " Only"
    if style == 1:
        return f"Rupees {w}" + (f" and Paise {p}" if paise else "") + " Only"
    if style == 2:
        return f"INR {w}" + (f" and {p} paise" if paise else "") + " Only"
    if style == 3:
        return (f"Rs. {w}" + (f" & {p} Paise" if paise else "") + " Only").upper()
    return f"{w} Rupees" + (f" and {p} Paise" if paise else "") + " Only"


def lakh(x, decimals=2, style="lakh") -> str:
    s = f"{abs(Decimal(x)):.{decimals}f}"
    whole, _, frac = s.partition(".")
    if style == "lakh" and len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        whole = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head) + "," + tail
    elif style == "western":
        whole = f"{int(whole):,}"
    return ("-" if Decimal(x) < 0 else "") + whole + (("." + frac) if frac else "")


def _ord(d):
    return f"{d}{'th' if 10 < d < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(d % 10, 'th')}"


DATE_STYLES = {
    "d-Mon-yy": lambda d: f"{d.day}-{d:%b-%y}", "dd-Mon-yyyy": lambda d: f"{d:%d-%b-%Y}",
    "dd/mm/yyyy": lambda d: f"{d:%d/%m/%Y}", "dd-mm-yyyy": lambda d: f"{d:%d-%m-%Y}",
    "dd.mm.yyyy": lambda d: f"{d:%d.%m.%Y}", "dd/mm/yy": lambda d: f"{d:%d/%m/%y}",
    "d/m/yy": lambda d: f"{d.day}/{d.month}/{d:%y}", "dd Mon yyyy": lambda d: f"{d:%d %b %Y}",
    "long": lambda d: f"{_ord(d.day)} {d:%B %Y}", "Mon dd, yyyy": lambda d: f"{d:%b} {d.day}, {d.year}",
    "iso": lambda d: d.isoformat(),
}


# ---- normal forms -------------------------------------------------------------------------------------------
def norm_amount(s: str) -> str:
    s = re.sub(r"(?i)rs\.?|inr|₹|/-|[\s,]|/=", "", s)
    return f"{Decimal(s):.2f}"


def norm_words(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[^\w\s\u0900-\u097f]", " ", s)
    drop = {"rupees", "rupee", "rs", "inr", "indian", "only", "and", "paise", "paisa", "रुपये", "मात्र", "और", "पैसे"}
    return " ".join(w for w in s.split() if w not in drop)


def norm_date(s: str) -> str:
    s = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", s.strip())
    for f in ("%Y-%m-%d", "%d-%b-%y", "%d-%b-%Y", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y",
              "%d %B %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s, f).date().isoformat()
        except ValueError:
            pass
    raise ValueError(s)


def norm_state(s: str) -> str:
    """Place of supply reduces to the two-digit state code."""
    m = re.search(r"\d{2}", s)
    if m:
        return m.group()
    for code, (en, hi) in STATES.items():
        if en.lower() in s.lower() or hi in s:
            return code
    raise ValueError(s)


def normalise(field: str, printed: str) -> str:
    """The normal form of a printed value. The same function should be applied to a system's answer."""
    printed = " ".join(printed.split())
    if field in ("taxable_value", "cgst", "sgst", "igst", "total"):
        return norm_amount(printed)
    if field == "invoice_date":
        return norm_date(printed)
    if field == "place_of_supply":
        return norm_state(printed)
    if field == "amount_in_words":
        return norm_words(printed)
    if field in ("supplier_gstin", "buyer_gstin"):
        return re.sub(r"\s", "", printed).upper()
    if field == "invoice_no":
        return re.sub(r"\s", "", printed).upper()
    return re.sub(r"[^\w\u0900-\u097f]+", " ", unicodedata.normalize("NFC", printed)).strip().lower()


def fy(d: date) -> str:
    y = d.year if d.month >= 4 else d.year - 1
    return f"{y % 100}-{(y + 1) % 100}"
