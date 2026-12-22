"""GSTIN, Indian currency formatting, state codes, and exact arithmetic utilities."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import random
import re

GSTIN_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

STATE_CODES: dict[str, str] = {
    "03": "Punjab",
    "06": "Haryana",
    "07": "Delhi",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "19": "West Bengal",
    "21": "Odisha",
    "22": "Chhattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "27": "Maharashtra",
    "29": "Karnataka",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "36": "Telangana",
    "37": "Andhra Pradesh",
}

GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def d2(value: Decimal | str | int | float) -> Decimal:
    """Quantize a value to 2 decimal places using commercial half-up rounding."""
    if not isinstance(value, Decimal):
        value = Decimal(str(value))
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def gstin_check_char(first14: str) -> str:
    """Compute the official Indian GSTIN base-36 Luhn mod-36 check character."""
    if len(first14) != 14:
        raise ValueError(f"Expected 14 characters, got {len(first14)}: {first14!r}")
    total = 0
    for idx, ch in enumerate(first14):
        code = GSTIN_ALPHABET.index(ch)
        factor = 1 if idx % 2 == 0 else 2
        prod = code * factor
        total += (prod // 36) + (prod % 36)
    rem = total % 36
    check_idx = (36 - rem) % 36
    return GSTIN_ALPHABET[check_idx]


def validate_gstin(gstin: str) -> tuple[bool, str]:
    """Validate format, state code, safety X marker at index 5, and check character."""
    if not isinstance(gstin, str) or len(gstin) != 15:
        return False, f"length != 15 ({gstin!r})"
    if not GSTIN_RE.match(gstin):
        return False, f"regex mismatch ({gstin!r})"
    if gstin[:2] not in STATE_CODES:
        return False, f"unknown state code {gstin[:2]!r}"
    if gstin[5] != "X":
        return False, f"4th PAN char (index 5) must be 'X', got {gstin[5]!r}"
    expected = gstin_check_char(gstin[:14])
    if gstin[14] != expected:
        return False, f"check char mismatch: got {gstin[14]}, expected {expected}"
    return True, "ok"


def make_safe_gstin(
    state_code: str,
    rng: random.Random,
    entity_letter: str | None = None,
    entity_num: str = "1",
    corrupt_check: bool = False,
) -> str:
    """Generate a synthetic GSTIN with unassigned 'X' as the 4th PAN character."""
    if state_code not in STATE_CODES:
        raise ValueError(f"Unsupported state code: {state_code}")
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    p012 = "".join(rng.choice(letters) for _ in range(3))
    p3 = "X"  # 4th PAN character (6th GSTIN char) — unassigned taxpayer type
    p4 = (entity_letter or rng.choice(letters)).upper()
    if not ("A" <= p4 <= "Z"):
        p4 = "A"
    digits = "".join(str(rng.randint(0, 9)) for _ in range(4))
    p9 = rng.choice(letters)
    first14 = f"{state_code}{p012}{p3}{p4}{digits}{p9}{entity_num}Z"
    chk = gstin_check_char(first14)
    if corrupt_check:
        # Choose a visually plausible wrong check character
        swaps = {"0": "O", "O": "0", "5": "S", "S": "5", "8": "B", "B": "8", "1": "I", "I": "1", "2": "Z", "Z": "2"}
        alt = swaps.get(chk)
        if not alt or alt == chk:
            alt = GSTIN_ALPHABET[(GSTIN_ALPHABET.index(chk) + 7) % 36]
        chk = alt
    return first14 + chk


def format_indian_number(amount: Decimal, comma_style: str = "indian") -> str:
    """Format a Decimal amount with Indian (1,23,456.78), international (123,456.78), or plain style."""
    q = d2(amount)
    neg = q < 0
    s = f"{abs(q):.2f}"
    int_part, dec_part = s.split(".")
    if comma_style == "plain":
        formatted = int_part
    elif comma_style == "intl":
        formatted = f"{int(int_part):,}"
    else:
        if len(int_part) <= 3:
            formatted = int_part
        else:
            last3 = int_part[-3:]
            rest = int_part[:-3]
            chunks = []
            while len(rest) > 2:
                chunks.append(rest[-2:])
                rest = rest[:-2]
            if rest:
                chunks.append(rest)
            chunks.reverse()
            formatted = ",".join(chunks) + "," + last3
    return f"{'-' if neg else ''}{formatted}.{dec_part}"


_ONES = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen",
]
_TENS = [
    "", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety",
]


def _two_digit_words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    t, o = divmod(n, 10)
    return f"{_TENS[t]} {_ONES[o]}".strip()


def _three_digit_words(n: int) -> str:
    h, rem = divmod(n, 100)
    parts = []
    if h:
        parts.append(f"{_ONES[h]} Hundred")
    if rem:
        parts.append(_two_digit_words(rem))
    return " ".join(parts)


def int_to_indian_words(n: int) -> str:
    """Convert a non-negative integer to Indian English words (Crore/Lakh/Thousand)."""
    if n == 0:
        return "Zero"
    parts: list[str] = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1_000)
    if crore:
        parts.append(f"{int_to_indian_words(crore)} Crore")
    if lakh:
        parts.append(f"{_two_digit_words(lakh)} Lakh")
    if thousand:
        parts.append(f"{_two_digit_words(thousand)} Thousand")
    if n:
        parts.append(_three_digit_words(n))
    return " ".join(parts)


def amount_to_indian_words(amount: Decimal, prefix: str = "Rupees") -> str:
    """Convert a Rupee amount to standard Indian invoice words."""
    q = d2(amount)
    if q < 0:
        raise ValueError("Negative invoice amount not supported")
    rupees = int(q)
    paise = int((q - Decimal(rupees)) * 100)
    rupee_words = int_to_indian_words(rupees)
    if paise:
        paise_words = _two_digit_words(paise)
        return f"{prefix} {rupee_words} and {paise_words} Paise Only"
    return f"{prefix} {rupee_words} Only"


def parse_printed_amount(s: str) -> Decimal:
    """Parse a printed amount string (stripping commas, currency symbols, spaces)."""
    cleaned = re.sub(r"[₹RsINR\s,/-]", "", s).strip()
    return d2(Decimal(cleaned))
