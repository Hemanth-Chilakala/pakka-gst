"""GSTIN construction and checks. Every GSTIN made here has 'X' as the PAN holder type.

A PAN's 4th character states the holder type (P, C, H, F, A, T, B, L, J, G). 'X' is not assigned, so a number
built here passes the public checksum yet cannot belong to a real taxpayer.
"""
from __future__ import annotations

import re

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
STATES = {
    "05": ("Uttarakhand", "उत्तराखंड"), "06": ("Haryana", "हरियाणा"), "07": ("Delhi", "दिल्ली"),
    "08": ("Rajasthan", "राजस्थान"), "09": ("Uttar Pradesh", "उत्तर प्रदेश"), "10": ("Bihar", "बिहार"),
    "19": ("West Bengal", "पश्चिम बंगाल"), "20": ("Jharkhand", "झारखंड"), "21": ("Odisha", "ओडिशा"),
    "22": ("Chhattisgarh", "छत्तीसगढ़"), "23": ("Madhya Pradesh", "मध्य प्रदेश"), "24": ("Gujarat", "गुजरात"),
    "27": ("Maharashtra", "महाराष्ट्र"), "29": ("Karnataka", "कर्नाटक"), "32": ("Kerala", "केरल"),
    "33": ("Tamil Nadu", "तमिलनाडु"), "36": ("Telangana", "तेलंगाना"), "37": ("Andhra Pradesh", "आंध्र प्रदेश"),
}
PATTERN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def check_char(first14: str) -> str:
    total = 0
    for i, c in enumerate(first14):
        p = ALPHABET.index(c) * (2 if i % 2 else 1)
        total += p // 36 + p % 36
    return ALPHABET[(36 - total % 36) % 36]


def valid(gstin: str) -> bool:
    return bool(PATTERN.match(gstin)) and check_char(gstin[:14]) == gstin[14]


def make_pan(rng) -> str:
    # O and I are left out of the letters: a random O or I in a code is needlessly cruel in some fonts.
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    pick = lambda n: "".join(rng.choice(letters) for _ in range(n))
    return pick(3) + "X" + pick(1) + f"{rng.randrange(1000, 9999)}" + pick(1)


def make_gstin(state: str, pan: str, entity: str = "1") -> str:
    body = f"{state}{pan}{entity}Z"
    return body + check_char(body)


def corrupt(gstin: str, rng) -> str:
    """One realistic printing mistake that breaks the checksum but keeps the format and the X marker."""
    while True:
        s = list(gstin)
        if rng.random() < 0.5:                       # one wrong digit in the PAN number
            i = rng.choice([7, 8, 9, 10])
            s[i] = rng.choice([d for d in "0123456789" if d != s[i]])
        elif rng.random() < 0.6:                     # two neighbouring digits swapped
            i = rng.choice([7, 8, 9])
            s[i], s[i + 1] = s[i + 1], s[i]
        else:                                        # wrong check character
            s[14] = rng.choice([c for c in ALPHABET if c != s[14]])
        out = "".join(s)
        if out != gstin and PATTERN.match(out) and not valid(out):
            return out
