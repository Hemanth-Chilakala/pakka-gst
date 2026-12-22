"""GSTIN structure and check digit.

15 characters: 2-digit state code, 10-character PAN, registration number (1-9, A-Z), 'Z', check digit.
The check digit is Luhn mod 36 over 0-9A-Z. The method was checked against two public descriptions:
the `stdnum.in_.gstin` module of python-stdnum ("an alphanumeric check digit calculated using Luhn mod
36 algorithm", reference number 27AAPFU0939F1ZV) and Wikipedia's "Luhn mod N algorithm".

What a pass means: one wrong character is always caught, and so is a swap of neighbours except 0<->Z.
Two or more wrong characters slip through about 1 time in 36.
"""
from __future__ import annotations

import re

from .parse import STATES

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PAN_HOLDER_TYPES = "ABCEFGHJKLPT"   # used only for a note, never for a decision
_FORMAT = re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]")


def clean_gstin(text) -> str:
    """Upper case, without spaces and hyphens. Look-alikes (O/0, I/1) are deliberately left alone."""
    return re.sub(r"[\s\-‐-―]", "", str(text or "")).upper()


def check_digit(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        p = ALPHABET.index(ch) * (1 + i % 2)      # weights 1,2,1,2,... from the left
        total += p // 36 + p % 36
    return ALPHABET[-total % 36]


def format_ok(text) -> bool:
    return bool(_FORMAT.fullmatch(clean_gstin(text)))


def state_ok(text) -> bool:
    return clean_gstin(text)[:2] in STATES


def checksum_ok(text) -> bool:
    g = clean_gstin(text)
    return len(g) == 15 and all(c in ALPHABET for c in g) and check_digit(g[:14]) == g[14]


def gstin_ok(text) -> bool:
    return format_ok(text) and state_ok(text) and checksum_ok(text)
