"""When do two readings say the same thing? Formatting is ignored; characters of identifiers never are."""
from __future__ import annotations

import re
import unicodedata

from ..rules import clean_gstin, parse_amount, parse_amount_words, parse_date, parse_state
from ..rules.parse import ascii_digits

FIELD_TYPE = {
    "supplier_name": "name", "supplier_gstin": "gstin", "buyer_gstin": "gstin", "invoice_no": "id",
    "invoice_date": "date", "place_of_supply": "state", "taxable_value": "amount", "cgst": "amount",
    "sgst": "amount", "igst": "amount", "total": "amount", "amount_in_words": "words", "answer": "text",
}
_COMPANY = {"private": "pvt", "limited": "ltd", "company": "co", "corporation": "corp", "brothers": "bros", "and": "&"}


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("&", " and ")
    return " ".join(re.sub(r"[^\w\s\u0900-\u097f]", " ", text).split())


def normalise(field: str, value: str | None) -> str:
    """A comparable form of a value. Two readings agree when their normal forms are equal.

    GSTIN and invoice number: only case, spaces and dash style are ignored, so O/0 or 1/I stays a difference.
    (Invoice numbers are compared without case; everything else about them counts, including leading zeros.)
    Amounts, dates and places are compared by meaning, falling back to plain text when they cannot be parsed."""
    if value is None or not str(value).strip():
        return ""
    text, kind = str(value).strip(), FIELD_TYPE.get(field, "text")
    if kind == "gstin":
        return clean_gstin(text)
    if kind == "id":
        return re.sub(r"\s", "", ascii_digits(unicodedata.normalize("NFKC", text))).casefold().strip(".:")
    if kind == "amount":
        d = parse_amount(text)
        return format(d.normalize(), "f") if d is not None else re.sub(r"\s", "", text)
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
    d = parse_amount(text)                             # free answers: "1,234.00" and "1234" agree
    return format(d.normalize(), "f") if d is not None else _plain(text)


def same(field: str, a: str | None, b: str | None) -> bool:
    return bool(normalise(field, a)) and normalise(field, a) == normalise(field, b)
