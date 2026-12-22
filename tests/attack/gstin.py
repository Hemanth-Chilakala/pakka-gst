"""Indian GST state table and independent Mod-36 GSTIN generator/validator."""
from __future__ import annotations

import random
import re

GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

# Active Indian GST state/UT codes: (code, English name, Hindi name)
STATES: tuple[tuple[str, str, str], ...] = (
    ("01", "Jammu and Kashmir", "जम्मू और कश्मीर"),
    ("02", "Himachal Pradesh", "हिमाचल प्रदेश"),
    ("03", "Punjab", "पंजाब"),
    ("04", "Chandigarh", "चंडीगढ़"),
    ("05", "Uttarakhand", "उत्तराखंड"),
    ("06", "Haryana", "हरियाणा"),
    ("07", "Delhi", "दिल्ली"),
    ("08", "Rajasthan", "राजस्थान"),
    ("09", "Uttar Pradesh", "उत्तर प्रदेश"),
    ("10", "Bihar", "बिहार"),
    ("11", "Sikkim", "सिक्किम"),
    ("12", "Arunachal Pradesh", "अरुणाचल प्रदेश"),
    ("13", "Nagaland", "नागालैंड"),
    ("14", "Manipur", "मणिपुर"),
    ("15", "Mizoram", "मिजोरम"),
    ("16", "Tripura", "त्रिपुरा"),
    ("17", "Meghalaya", "मेघालय"),
    ("18", "Assam", "असम"),
    ("19", "West Bengal", "पश्चिम बंगाल"),
    ("20", "Jharkhand", "झारखंड"),
    ("21", "Odisha", "ओडिशा"),
    ("22", "Chhattisgarh", "छत्तीसगढ़"),
    ("23", "Madhya Pradesh", "मध्य प्रदेश"),
    ("24", "Gujarat", "गुजरात"),
    ("26", "Dadra and Nagar Haveli and Daman and Diu", "दादरा और नगर हवेली"),
    ("27", "Maharashtra", "महाराष्ट्र"),
    ("29", "Karnataka", "कर्नाटक"),
    ("30", "Goa", "गोवा"),
    ("32", "Kerala", "केरल"),
    ("33", "Tamil Nadu", "तमिलनाडु"),
    ("34", "Puducherry", "पुडुचेरी"),
    ("36", "Telangana", "तेलंगाना"),
    ("37", "Andhra Pradesh", "आंध्र प्रदेश"),
    ("38", "Ladakh", "लद्दाख"),
)

COMMON_STATES: tuple[tuple[str, str, str], ...] = tuple(
    s for s in STATES
    if s[0] in {"03", "05", "06", "07", "08", "09", "10", "18", "19", "20", "21", "23", "24", "27", "29", "32", "33", "36", "37"}
)

STATE_BY_CODE: dict[str, tuple[str, str]] = {code: (en, hi) for code, en, hi in STATES}
CODE_BY_NAME: dict[str, str] = {en.lower(): code for code, en, _ in STATES} | {hi: code for code, _, hi in STATES}


def gstin_check_digit(prefix14: str) -> str:
    """Compute the 15th GSTIN check character via official Mod-36 weighted sum."""
    s = prefix14.upper()
    if len(s) != 14 or any(c not in GSTIN_CHARS for c in s):
        raise ValueError(f"Expected 14 alphanumeric characters, got {prefix14!r}")
    total = 0
    for idx, ch in enumerate(s):
        val = GSTIN_CHARS.index(ch)
        factor = 1 if idx % 2 == 0 else 2
        prod = val * factor
        total += (prod // 36) + (prod % 36)
    return GSTIN_CHARS[(36 - (total % 36)) % 36]


def is_valid_gstin(gstin: str) -> bool:
    """Return True iff gstin matches format, active state code, and Mod-36 check digit."""
    s = gstin.strip().upper()
    if not GSTIN_RE.match(s):
        return False
    if s[:2] not in STATE_BY_CODE:
        return False
    return gstin_check_digit(s[:14]) == s[14]


def make_gstin(rng: random.Random, state_code: str) -> str:
    """Generate a synthetic valid-checksum GSTIN with unassigned PAN 4th char 'X'."""
    if state_code not in STATE_BY_CODE:
        raise ValueError(f"Unknown GST state code: {state_code!r}")
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    pan = (
        "".join(rng.choice(letters) for _ in range(3))
        + "X"
        + rng.choice(letters)
        + "".join(str(rng.randrange(10)) for _ in range(4))
        + rng.choice(letters)
    )
    entity = rng.choice("12345")
    prefix14 = f"{state_code}{pan}{entity}Z"
    return prefix14 + gstin_check_digit(prefix14)


def corrupt_gstin_digit(rng: random.Random, gstin: str, *, preserve_checksum: bool = False) -> str:
    """Mutate a GSTIN by changing a digit/char (optionally recomputing checksum)."""
    chars = list(gstin.upper())
    if preserve_checksum:
        # Change one digit in positions 7..10 (the 4 numeric PAN digits) and update check digit
        pos = rng.choice([7, 8, 9, 10])
        old = chars[pos]
        chars[pos] = rng.choice([d for d in "0123456789" if d != old])
        chars[14] = gstin_check_digit("".join(chars[:14]))
        return "".join(chars)
    pos = rng.choice([2, 3, 4, 6, 7, 8, 9, 10, 11, 14])
    old = chars[pos]
    pool = "0123456789" if old.isdigit() else "ABCDEFGHJKLMNPQRSTUVWXYZ"
    chars[pos] = rng.choice([c for c in pool if c != old])
    return "".join(chars)


def pick_other_state(rng: random.Random, exclude_code: str) -> tuple[str, str, str]:
    """Pick a common GST state different from exclude_code."""
    choices = [s for s in COMMON_STATES if s[0] != exclude_code]
    return rng.choice(choices)


def format_place_of_supply(rng: random.Random, state_code: str, *, bilingual: bool = False) -> str:
    """Format place of supply in realistic Indian invoice styles."""
    en, hi = STATE_BY_CODE[state_code]
    if bilingual:
        return rng.choice([
            f"{hi}, Code: {state_code}",
            f"{state_code}-{en}",
            f"{hi} ({state_code})",
            f"{en} ({state_code})",
        ])
    return rng.choice([
        f"{state_code}-{en}",
        f"{state_code} - {en}",
        f"{en} ({state_code})",
        f"{en}, Code: {state_code}",
        f"{en} - {state_code}",
    ])
