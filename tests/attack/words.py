"""Indian numbering system (English & Hindi) amount-in-words converter and verifier."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import re

_EN_ONES = (
    "Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen",
)
_EN_TENS = (
    "", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety",
)

# Standard Hindi number words 0..99
_HI_NUMS: tuple[str, ...] = (
    "शून्य", "एक", "दो", "तीन", "चार", "पांच", "छह", "सात", "आठ", "नौ",
    "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस",
    "बीस", "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस",
    "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस",
    "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास",
    "पचास", "इक्यावन", "बावन", "तिरपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ",
    "साठ", "इकसठ", "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर",
    "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उनासी",
    "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी",
    "नब्बे", "इक्यानवे", "बानवे", "तिरानवे", "चौरानवे", "पचानवे", "छियानवे", "सत्तानवे", "अट्ठानवे", "निन्यानवे",
)


def _en_below_100(n: int) -> str:
    if n < 20:
        return _EN_ONES[n]
    tens, rem = divmod(n, 10)
    return _EN_TENS[tens] if rem == 0 else f"{_EN_TENS[tens]} {_EN_ONES[rem]}"


def _en_below_1000(n: int) -> str:
    h, rem = divmod(n, 100)
    parts: list[str] = []
    if h:
        parts.append(f"{_EN_ONES[h]} Hundred")
    if rem:
        parts.append(_en_below_100(rem))
    return " ".join(parts)


def int_to_indian_english(n: int) -> str:
    """Convert non-negative integer to Indian English words (Crore/Lakh/Thousand)."""
    if n < 0:
        raise ValueError("Amount must be non-negative")
    if n == 0:
        return "Zero"
    parts: list[str] = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, rem = divmod(n, 1_000)
    if crore:
        parts.append(f"{int_to_indian_english(crore)} Crore")
    if lakh:
        parts.append(f"{_en_below_100(lakh)} Lakh")
    if thousand:
        parts.append(f"{_en_below_100(thousand)} Thousand")
    if rem:
        parts.append(_en_below_1000(rem))
    return " ".join(parts)


def amount_to_english_words(amount: Decimal, *, prefix: str = "Indian Rupees") -> str:
    """Format a Decimal INR amount into Indian English invoice words."""
    q = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if q < 0:
        raise ValueError("Amount must be non-negative")
    rupees = int(q)
    paise = int((q - Decimal(rupees)) * 100)
    head = f"{prefix} {int_to_indian_english(rupees)}".strip()
    if paise:
        return f"{head} and {_en_below_100(paise)} Paise Only"
    return f"{head} Only"


def _hi_below_1000(n: int) -> str:
    h, rem = divmod(n, 100)
    parts: list[str] = []
    if h:
        parts.append(f"{_HI_NUMS[h]} सौ")
    if rem:
        parts.append(_HI_NUMS[rem])
    return " ".join(parts)


def int_to_indian_hindi(n: int) -> str:
    """Convert non-negative integer to Indian Hindi words."""
    if n < 0:
        raise ValueError("Amount must be non-negative")
    if n == 0:
        return _HI_NUMS[0]
    parts: list[str] = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, rem = divmod(n, 1_000)
    if crore:
        parts.append(f"{int_to_indian_hindi(crore)} करोड़")
    if lakh:
        parts.append(f"{_HI_NUMS[lakh]} लाख")
    if thousand:
        parts.append(f"{_HI_NUMS[thousand]} हजार")
    if rem:
        parts.append(_hi_below_1000(rem))
    return " ".join(parts)


def amount_to_hindi_words(amount: Decimal) -> str:
    """Format a Decimal INR amount into Hindi invoice words."""
    q = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if q < 0:
        raise ValueError("Amount must be non-negative")
    rupees = int(q)
    paise = int((q - Decimal(rupees)) * 100)
    head = f"रुपये {int_to_indian_hindi(rupees)}"
    if paise:
        return f"{head} और {_HI_NUMS[paise]} पैसे मात्र"
    return f"{head} मात्र"


_EN_VALUE_MAP: dict[str, int] = {
    **{w.lower(): i for i, w in enumerate(_EN_ONES)},
    **{w.lower(): i * 10 for i, w in enumerate(_EN_TENS) if w},
}
_EN_SCALE_MAP: dict[str, int] = {
    "hundred": 100,
    "thousand": 1_000,
    "lakh": 100_000,
    "lakhs": 100_000,
    "crore": 10_000_000,
    "crores": 10_000_000,
}

_HI_VALUE_MAP: dict[str, int] = {w: i for i, w in enumerate(_HI_NUMS)}
_HI_SCALE_MAP: dict[str, int] = {
    "सौ": 100,
    "हजार": 1_000,
    "हज़ार": 1_000,
    "लाख": 100_000,
    "करोड़": 10_000_000,
}


def _parse_int_tokens(tokens: list[str], val_map: dict[str, int], scale_map: dict[str, int]) -> int:
    total = 0
    current = 0
    for tok in tokens:
        if tok in val_map:
            current += val_map[tok]
        elif tok in scale_map:
            scale = scale_map[tok]
            if scale == 100:
                current = (current or 1) * 100
            elif scale == 10_000_000:
                total = (total + (current or 1)) * scale
                current = 0
            else:
                total += (current or 1) * scale
                current = 0
        else:
            raise ValueError(f"Unrecognized number word: {tok!r}")
    return total + current


def words_to_amount(text: str) -> Decimal:
    """Parse English or Hindi Indian invoice words back into a Decimal amount."""
    cleaned = re.sub(r"[,.\-]", " ", text.strip())
    is_hindi = any("\u0900" <= c <= "\u097f" for c in cleaned)
    if is_hindi:
        tokens = [t for t in cleaned.split() if t not in {"रुपये", "रुपए", "मात्र", "केवल"}]
        if "पैसे" in tokens:
            idx = tokens.index("और") if "और" in tokens else tokens.index("पैसे") - 1
            rupee_toks = [t for t in tokens[:idx] if t != "और"]
            paise_toks = [t for t in tokens[idx + 1:] if t not in {"और", "पैसे"}]
            rupees = _parse_int_tokens(rupee_toks, _HI_VALUE_MAP, _HI_SCALE_MAP) if rupee_toks else 0
            paise = _parse_int_tokens(paise_toks, _HI_VALUE_MAP, _HI_SCALE_MAP)
            return Decimal(rupees) + Decimal(paise) / Decimal(100)
        rupees = _parse_int_tokens([t for t in tokens if t != "और"], _HI_VALUE_MAP, _HI_SCALE_MAP)
        return Decimal(rupees).quantize(Decimal("0.01"))

    tokens = [t.lower() for t in cleaned.split() if t.lower() not in {"indian", "rupees", "rupee", "inr", "rs", "only"}]
    if "paise" in tokens or "paisa" in tokens:
        p_idx = tokens.index("paise") if "paise" in tokens else tokens.index("paisa")
        and_idx = max((i for i in range(p_idx) if tokens[i] == "and"), default=-1)
        if and_idx >= 0:
            rupee_toks = [t for t in tokens[:and_idx] if t != "and"]
            paise_toks = [t for t in tokens[and_idx + 1:p_idx] if t != "and"]
        else:
            rupee_toks = []
            paise_toks = tokens[:p_idx]
        rupees = _parse_int_tokens(rupee_toks, _EN_VALUE_MAP, _EN_SCALE_MAP) if rupee_toks else 0
        paise = _parse_int_tokens(paise_toks, _EN_VALUE_MAP, _EN_SCALE_MAP)
        return Decimal(rupees) + Decimal(paise) / Decimal(100)
    rupees = _parse_int_tokens([t for t in tokens if t != "and"], _EN_VALUE_MAP, _EN_SCALE_MAP)
    return Decimal(rupees).quantize(Decimal("0.01"))
