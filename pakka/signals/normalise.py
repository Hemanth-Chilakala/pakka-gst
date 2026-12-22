"""When do two readings say the same thing? Formatting is ignored; characters of identifiers never are."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from ..rules import clean_gstin, grouping_ok, parse_amount, parse_amount_words, parse_date, parse_state
from ..rules.parse import ascii_digits

FIELD_TYPE = {
    "supplier_name": "name", "supplier_gstin": "gstin", "buyer_gstin": "gstin", "invoice_no": "id",
    "invoice_date": "date", "place_of_supply": "state", "taxable_value": "amount", "cgst": "amount",
    "sgst": "amount", "igst": "amount", "total": "amount", "amount_in_words": "words", "answer": "text",
}
_COMPANY = {"private": "pvt", "limited": "ltd", "company": "co", "corporation": "corp", "brothers": "bros", "and": "&"}


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("&", " and ")
    return " ".join(re.sub(r"[^\w\s\u0900-\u097f\ue000\ue001]", " ", text).split())


_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?(?![.\d])|\d+")
_UNITS = {"%": " percent ", "$": " usd ", "€": " eur ", "£": " gbp ", "¥": " jpy ", "₹": " inr "}


def _plain_answer(text: str) -> str:
    """Plain text in which numbers keep what makes them different: the decimal point, a minus, the unit or currency.

    "1,234.00" and "1234" are the same number, "$5" and "5%" are not."""
    text = re.sub(r"\brs\b\.?(?=\s*\d)|\brupees\b", " inr ", unicodedata.normalize("NFKC", ascii_digits(text)), flags=re.I)
    text = re.sub(r"^\s*\(([$€£¥₹]?\s?\d[\d.,]*)\)\s*$|^\s*-\s*([$€£¥₹]?\s*\d[\d.,]*)\s*$", lambda m: "-" + (m[1] or m[2]), text)
    text = re.sub(r"(?<![\w.,/\-)])-([$€£¥₹]?)\s?(?=\d)", "\\1\ue001", text)
    for sign, word in _UNITS.items():
        text = text.replace(sign, word)

    def number(m: re.Match) -> str:
        whole, _, part = m[0].partition(".")
        if m.string[:m.start()][-1:] == "." or "," in whole and not grouping_ok(whole):      # 05.11.2026, "4, 5"
            return m[0]
        part = part.rstrip("0")
        return whole.replace(",", "") + (f"\ue000{part}" if part else "")

    return _plain(_NUMBER.sub(number, text)).replace("\ue000", ".").replace("\ue001", "-")


def normalise(field: str, value: str | None) -> str:
    """A comparable form of a value. Two readings agree when their normal forms are equal.

    GSTIN and invoice number: only case, spaces and dash style are ignored, so O/0 or 1/I stays a difference.
    (Invoice numbers are compared without case; everything else about them counts, including leading zeros.)
    Amounts, dates and places are compared by meaning, falling back to plain text when they cannot be parsed.
    A value with parts that contradict each other or cannot exist is never parsed: "86-Telangana" is not 36."""
    if value is None or not str(value).strip():
        return ""
    return _normalise(FIELD_TYPE.get(field, "text"), str(value).strip())


@lru_cache(maxsize=20_000)
def _normalise(kind: str, text: str) -> str:
    if kind == "gstin":
        return clean_gstin(text)
    if kind == "id":
        return re.sub(r"\s", "", ascii_digits(unicodedata.normalize("NFKC", text))).casefold().strip(".:")
    if kind == "amount":
        d = parse_amount(text)
        return format(d.normalize(), "f") if d is not None and grouping_ok(text) else re.sub(r"\s", "", text)
    if kind == "date":
        d = parse_date(text)
        return d.isoformat() if d else re.sub(r"\s", "", text).casefold()
    if kind == "state":
        return parse_state(text) or _plain(text)
    if kind == "words":
        d = parse_amount_words(text)
        return f"={d.normalize():f}" if d is not None else re.sub(r"\b(rupees?|only|inr|rs|indian)\b|\s", "", _plain(text))
    if kind == "name":
        text = re.sub(r"^\s*m/s\.?\s*", "", text, flags=re.I)
        return " ".join(_COMPANY.get(w, w) for w in _plain(text).split())
    return _plain_answer(text)


_TWINS = "I1L|O0Q|S5|B8|Z2|G6"


def look_alike(field: str, value: str | None) -> float:
    """1.0 when a letter and a digit meet in this number and one of the two has a twin of the other kind: S126060993 may be SI26060993.

    Every reader confuses such characters in the same way, so agreement says less here. A GSTIN has a check digit, other fields have no letters."""
    if FIELD_TYPE.get(field) != "id" or not value:
        return 0.0
    text = value.upper()
    twins = _TWINS.replace("|", "")
    return float(any((a.isdigit() and b.isascii() and b.isalpha() or b.isdigit() and a.isascii() and a.isalpha()) and (a in twins or b in twins) for a, b in zip(text, text[1:])))


def same(field: str, a: str | None, b: str | None) -> bool:
    return bool(normalise(field, a)) and normalise(field, a) == normalise(field, b)
