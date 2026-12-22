"""Is an answer right? One stated rule per benchmark, plus the official DUDE score.

`transcription_correct` compares with what is printed. `safe_to_export` also needs the value to be present, legible
and free of a known printed inconsistency; the benchmarks supply those flags.
"""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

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


# ------------------------------------------------------------------------------------------------ DUDE, right or wrong
def _plain(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).casefold()
    return " ".join(re.sub(r"[^\w\s]", " ", re.sub(r"(?<=\d),(?=\d{2,3}(\D|$))", "", s)).split())


def _number(s: str) -> Decimal | None:
    s = re.sub(r"(?<=\d),(?=\d{2,3}(\D|$))", "", s.strip())
    s = re.sub(r"^[^\w.+-]+|[^\w%]+$", "", s)
    try:
        return Decimal(s) if re.fullmatch(r"[+-]?\d*\.?\d+", s) else None
    except InvalidOperation:
        return None


def _digits(s: str) -> tuple[str, list[str]]:
    """All digits, and the decimal numbers: "14.5 kg" and "145 kg" differ, "12.03.2020" and "12/03/2020" do not."""
    return "".join(re.findall(r"\d", s)), re.findall(r"(?<![\d.])\d+\.\d+(?![\d.])", s)


def dude_right(gold: list[str], answer: str | None) -> bool:
    """Right when, against any annotated answer or variant, the values are equal numbers or the same words; or when
    ANLS is at least 0.8 and every digit is the same. A one-digit slip is an error, however long the string."""
    if not answer or not answer.strip():
        return False
    for g in gold:
        x, y = _number(g), _number(answer)
        if x is not None and y is not None:
            if x == y:
                return True
            continue
        if _plain(g) and _plain(g) == _plain(answer):
            return True
        if _digits(g) == _digits(answer) and anls([g], answer) >= TEXT_ANLS:
            return True
    return False


# ------------------------------------------------------------------------------------------------ CORD
def cord_amounts(text: str) -> set[Decimal]:
    """The amounts in a printed string. Dots and commas followed by three digits separate thousands (Indonesian
    receipts use both); one or two digits after the last separator are decimals. Percentages and signs are dropped."""
    out = set()
    s = re.sub(r"\d[\d.,]*\s*%", " ", re.sub(r"\b(rp|idr)\.?(?=\s*\d)", " ", text, flags=re.I))
    tokens = re.findall(r"(?<![A-Za-z\d.,])\d[\d.,]*", s)  # not the 1 of "PB1", the name of a tax
    if len(tokens) > 1 and re.fullmatch(r"\D*\d{1,3}( \d{3})+\D*", s):
        tokens.append("".join(tokens))
    for t in tokens:
        t = t.rstrip(".,")
        m = re.fullmatch(r"(.*?)(?:[.,](\d{1,2}))?", t)
        whole, cents = re.sub(r"[.,]", "", m[1]), m[2]
        if whole:
            out.add(Decimal(whole + ("." + cents if cents else "")).normalize())
    return out


def cord_present(gold: list[str]) -> bool:
    """A printed dash, or a rate with no amount, is not an amount."""
    return any(cord_amounts(g) for g in gold)


def cord_right(gold: list[str], answer: str | None) -> bool:
    """Right when the answer is exactly one amount and it is one of those annotated for the field."""
    got = cord_amounts(str(answer)) if answer else set()
    return len(got) == 1 and got <= set().union(*map(cord_amounts, gold))


# ------------------------------------------------------------------------------------------------ GST
def gst_norm(field: str, answer: str | None) -> str | None:
    """The benchmark's own normal form, not the pipeline's. None when the answer is no such value, as in "26 Ma8 2025"."""
    from bench.gst.text import normalise

    try:
        return normalise(field, str(answer)) if answer else None
    except (ValueError, InvalidOperation):
        return None


def gst_right(field: str, truth: dict, answer: str | None) -> bool:
    if not answer or not truth["present"]:
        return False
    got = gst_norm(field, answer)
    return got is not None and got in {truth["norm"], *truth.get("also", [])}
