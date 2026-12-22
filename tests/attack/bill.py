"""Plain-Python Indian GST purchase bill model with exact Decimal arithmetic."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import random

from tests.attack.gstin import (
    COMMON_STATES,
    STATE_BY_CODE,
    format_place_of_supply,
    make_gstin,
    pick_other_state,
)
from tests.attack.words import amount_to_english_words, amount_to_hindi_words

Q = Decimal("0.01")


def d2(val: Decimal | int | str) -> Decimal:
    return Decimal(str(val)).quantize(Q, rounding=ROUND_HALF_UP)


def format_indian_amount(val: Decimal, *, style: str = "comma") -> str:
    """Format a Decimal in Indian grouping (1,23,456.00) or plain styles."""
    q = d2(val)
    neg = q < 0
    q = abs(q)
    whole, frac = f"{q:.2f}".split(".")
    if style == "plain":
        s = f"{whole}.{frac}"
    elif style == "slash" and frac == "00":
        s = f"{_indian_group(whole)}/-"
    elif style == "rs":
        s = f"Rs. {_indian_group(whole)}.{frac}"
    else:
        s = f"{_indian_group(whole)}.{frac}"
    return f"-{s}" if neg else s


def _indian_group(whole: str) -> str:
    if len(whole) <= 3:
        return whole
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.append(head[-2:])
        head = head[:-2]
    if head:
        groups.append(head)
    groups.reverse()
    return ",".join(groups) + "," + tail


def format_date(d: date, style: str) -> str:
    if style == "dmy_slash":
        return d.strftime("%d/%m/%Y")
    if style == "dmy_dash":
        return d.strftime("%d-%m-%Y")
    if style == "dmy_dot":
        return d.strftime("%d.%m.%Y")
    if style == "d_mon_yy":
        return d.strftime("%d-%b-%y")
    if style == "d_mon_yyyy":
        return d.strftime("%d-%b-%Y")
    if style == "iso":
        return d.strftime("%Y-%m-%d")
    if style == "dmy_short":
        return d.strftime("%d/%m/%y")
    return d.strftime("%d/%m/%Y")


@dataclass
class Party:
    name: str
    address: str
    state_code: str
    state_name: str
    gstin: str | None
    phone: str = ""
    pan: str = ""


@dataclass
class LineItem:
    description: str
    hsn: str
    qty: Decimal
    unit: str
    rate: Decimal
    gst_rate: Decimal
    discount: Decimal = Decimal("0.00")

    @property
    def gross(self) -> Decimal:
        return d2(self.qty * self.rate)

    @property
    def taxable(self) -> Decimal:
        return d2(self.gross - self.discount)

    @property
    def tax_amount(self) -> Decimal:
        return d2(self.taxable * self.gst_rate / Decimal("100"))


@dataclass
class Bill:
    supplier: Party
    buyer: Party
    invoice_no: str
    invoice_date: date
    invoice_date_str: str
    place_of_supply_code: str
    place_of_supply_str: str
    items: list[LineItem]
    taxable_value: Decimal
    cgst: Decimal | None
    sgst: Decimal | None
    igst: Decimal | None
    freight: Decimal
    extra_discount: Decimal
    round_off: Decimal
    total: Decimal
    amount_in_words: str
    amount_style: str = "comma"
    bilingual_words: bool = False
    # Optional realistic extras on Indian bills
    po_no: str | None = None
    po_date_str: str | None = None
    due_date_str: str | None = None
    challan_no: str | None = None
    eway_bill_no: str | None = None
    ack_no: str | None = None
    consignee: Party | None = None
    transporter: Party | None = None
    previous_balance: Decimal | None = None
    extra_notes: list[str] = field(default_factory=list)
    title: str = "TAX INVOICE"

    @property
    def is_interstate(self) -> bool:
        return self.supplier.state_code != self.place_of_supply_code

    def fmt(self, val: Decimal, *, allow_slash: bool = False) -> str:
        style = self.amount_style if (allow_slash or self.amount_style != "slash") else "comma"
        return format_indian_amount(val, style=style)

    def truth_dict(self) -> dict[str, str | None]:
        """Return the 12 GST fields as printed truth strings (None when absent)."""
        return {
            "supplier_name": self.supplier.name,
            "supplier_gstin": self.supplier.gstin,
            "buyer_gstin": self.buyer.gstin,
            "invoice_no": self.invoice_no,
            "invoice_date": self.invoice_date_str,
            "place_of_supply": self.place_of_supply_str,
            "taxable_value": self.fmt(self.taxable_value),
            "cgst": self.fmt(self.cgst) if self.cgst is not None else None,
            "sgst": self.fmt(self.sgst) if self.sgst is not None else None,
            "igst": self.fmt(self.igst) if self.igst is not None else None,
            "total": self.fmt(self.total, allow_slash=True),
            "amount_in_words": self.amount_in_words,
        }


_NAME_PREFIXES = (
    "Shree", "Sri", "Mahalaxmi", "Navratna", "Suryodaya", "Annapurna",
    "Bharat", "Deccan", "Kaveri", "Narmada", "Vindhya", "Pragati",
    "Asha", "Kiran", "Mehta", "Sharma", "Patel", "Agarwal", "Rathore",
    "Jain", "Kulkarni", "Reddy", "Nair", "Goyal", "Bansal", "Verma",
    "Harishikhar", "Suryakunj", "Amritpath", "Lakshmi", "Ganesh", "Om",
)
_NAME_CORES = (
    "Traders", "Enterprises", "Industries", "Agencies", "Distributors",
    "Hardware", "Steels", "Textiles", "Electricals", "Pharma",
    "Components", "Packaging", "Polymers", "Chemicals", "Metals",
    "Motors", "Foods", "Paper Mills", "Building Materials", "Tools",
    "Logistics", "Supplies", "Impex", "Agro", "Solutions",
)
_NAME_SUFFIXES = ("", "Pvt Ltd", "LLP", "Co", "& Sons", "Brothers", "Corporation")

_STREETS = (
    "MIDC Industrial Area", "GIDC Estate", "Ring Road", "Station Road",
    "Gandhi Nagar", "Nehru Market", "Peenya Phase II", "Okhla Industrial Area",
    "Nariman Point", "Bada Bazar", "Transport Nagar", "Jawahar Chowk",
)

_CITIES_BY_STATE: dict[str, str] = {
    "03": "Ludhiana", "05": "Dehradun", "06": "Gurugram", "07": "New Delhi",
    "08": "Jaipur", "09": "Noida", "10": "Patna", "18": "Guwahati",
    "19": "Kolkata", "20": "Ranchi", "21": "Bhubaneswar", "23": "Indore",
    "24": "Ahmedabad", "27": "Pune", "29": "Bengaluru", "32": "Kochi",
    "33": "Chennai", "36": "Hyderabad", "37": "Vijayawada",
}

_ITEMS: tuple[tuple[str, str, str, int, int, int], ...] = (
    ("MS Hex Bolts M12", "7318", "Kg", 85, 220, 18),
    ("PVC Insulated Cable 2.5mm", "8544", "Mtr", 24, 65, 18),
    ("Corrugated Carton Box 5-Ply", "4819", "Nos", 28, 75, 18),
    ("Portland Cement 50kg", "2523", "Bag", 340, 460, 18),
    ("Cotton Twill Fabric", "5208", "Mtr", 110, 290, 5),
    ("Stainless Steel Sheet 304", "7219", "Kg", 190, 340, 18),
    ("Paracetamol 500mg Box", "3004", "Box", 120, 480, 5),
    ("LED Flood Light 50W", "9405", "Pcs", 420, 950, 18),
    ("Industrial Lubricant Oil", "2710", "Ltr", 180, 420, 18),
    ("Refined Sunflower Oil Tin", "1512", "Tin", 1650, 2400, 5),
    ("A4 Copier Paper Ream", "4802", "Ream", 210, 320, 18),
    ("Hydraulic Hose Assembly", "4009", "Nos", 650, 1850, 18),
    ("TMT Steel Bars 12mm", "7214", "Kg", 54, 72, 18),
    ("HDPE Woven Sacks", "3923", "Nos", 14, 32, 18),
    ("Basmati Rice 25kg", "1006", "Bag", 1800, 2900, 5),
    ("Copper Winding Wire", "7408", "Kg", 740, 980, 18),
    ("Bearing SKF 6205", "8482", "Pcs", 260, 620, 18),
    ("Industrial Adhesive 5kg", "3506", "Can", 520, 1150, 18),
)


def make_party(rng: random.Random, state_code: str, *, include_gstin: bool = True, exclude_name: str = "") -> Party:
    for _ in range(10):
        p = rng.choice(_NAME_PREFIXES)
        c = rng.choice(_NAME_CORES)
        s = rng.choice(_NAME_SUFFIXES)
        name = f"{p} {c} {s}".strip() if s else f"{p} {c}"
        if name != exclude_name:
            break
    city = _CITIES_BY_STATE.get(state_code, STATE_BY_CODE[state_code][0])
    plot = rng.randint(12, 498)
    pin = rng.randint(110001, 799999)
    addr = f"Plot {plot}, {rng.choice(_STREETS)}, {city} - {pin}"
    gstin = make_gstin(rng, state_code) if include_gstin else None
    pan = gstin[2:12] if gstin else ""
    phone = f"9{rng.randint(100000000, 999999999)}"
    return Party(
        name=name,
        address=addr,
        state_code=state_code,
        state_name=STATE_BY_CODE[state_code][0],
        gstin=gstin,
        phone=phone,
        pan=pan,
    )


def make_invoice_no(rng: random.Random, d: date) -> str:
    fy_start = d.year % 100 if d.month >= 4 else (d.year - 1) % 100
    fy_end = (fy_start + 1) % 100
    num = rng.randint(101, 9899)
    prefix = rng.choice(["INV", "TI", "GST", "SB", "AT", "MN", "BILL", "SI"])
    return rng.choice([
        f"{prefix}/{fy_start:02d}-{fy_end:02d}/{num:04d}",
        f"{prefix}-{d.year}-{num:04d}",
        f"{prefix}/{num:04d}",
        f"{prefix}{num}",
        f"{prefix}/{fy_start:02d}/{num:03d}",
    ])


def generate_bill(
    rng: random.Random,
    *,
    interstate: bool | None = None,
    with_round_off: bool | None = None,
    bilingual: bool = False,
    min_items: int = 1,
    max_items: int = 3,
    allow_freight: bool = True,
    allow_extra_discount: bool = True,
) -> Bill:
    """Generate a mathematically consistent, realistic Indian GST purchase bill."""
    sup_state = rng.choice(COMMON_STATES)
    if interstate is None:
        interstate = rng.random() < 0.45
    if interstate:
        buy_state = pick_other_state(rng, sup_state[0])
    else:
        buy_state = sup_state

    supplier = make_party(rng, sup_state[0])
    buyer = make_party(rng, buy_state[0], exclude_name=supplier.name)

    # Date between 2024-04-01 and 2026-12-15 (valid historical/current before Config.today)
    start = date(2024, 4, 1)
    inv_date = start + timedelta(days=rng.randint(0, 985))
    date_style = rng.choice(["dmy_slash", "dmy_dash", "dmy_dot", "d_mon_yy", "d_mon_yyyy", "iso", "dmy_short"])
    inv_date_str = format_date(inv_date, date_style)
    inv_no = make_invoice_no(rng, inv_date)

    pos_code = buy_state[0]
    pos_str = format_place_of_supply(rng, pos_code, bilingual=bilingual)

    # Pick 1..max_items distinct items; mostly single rate, sometimes multi-rate
    n_items = rng.randint(min_items, max_items)
    multi_rate = n_items >= 2 and rng.random() < 0.25
    chosen_pool = list(_ITEMS)
    rng.shuffle(chosen_pool)
    if not multi_rate:
        target_rate = rng.choice([5, 18])
        pool = [it for it in chosen_pool if it[5] == target_rate]
        if len(pool) < n_items:
            pool = chosen_pool
    else:
        pool = chosen_pool

    items: list[LineItem] = []
    for desc, hsn, unit, r_lo, r_hi, rate_pct in pool[:n_items]:
        qty = Decimal(rng.randint(2, 60))
        # Use occasional fractional rates for realistic paise
        rate_paise = rng.randint(r_lo * 100, r_hi * 100)
        if rng.random() < 0.6:
            rate_paise = (rate_paise // 50) * 50
        rate = (Decimal(rate_paise) / Decimal(100)).quantize(Q)
        gross = d2(qty * rate)
        disc = Decimal("0.00")
        if rng.random() < 0.2:
            disc = d2(gross * Decimal(rng.choice(["0.02", "0.05"])))
        items.append(LineItem(
            description=desc,
            hsn=hsn,
            qty=qty,
            unit=unit,
            rate=rate,
            gst_rate=Decimal(rate_pct),
            discount=disc,
        ))

    taxable_value = d2(sum((it.taxable for it in items), Decimal("0.00")))

    if interstate:
        igst = d2(sum((it.tax_amount for it in items), Decimal("0.00")))
        cgst = None
        sgst = None
        tax_total = igst
    else:
        half_sum = d2(sum((d2(it.taxable * (it.gst_rate / Decimal("2")) / Decimal("100")) for it in items), Decimal("0.00")))
        cgst = half_sum
        sgst = half_sum
        igst = None
        tax_total = d2(cgst + sgst)

    freight = Decimal("0.00")
    if allow_freight and rng.random() < 0.12:
        freight = d2(Decimal(rng.choice([150, 250, 350, 500, 750])))

    extra_discount = Decimal("0.00")
    if allow_extra_discount and freight == 0 and rng.random() < 0.10:
        cand = d2(Decimal(rng.choice([50, 100, 200])))
        if cand < taxable_value * Decimal("0.1"):
            extra_discount = cand

    pre_round = d2(taxable_value + tax_total + freight - extra_discount)
    if with_round_off is None:
        with_round_off = rng.random() < 0.55

    if with_round_off and pre_round != pre_round.quantize(Decimal("1"), rounding=ROUND_HALF_UP):
        rounded = pre_round.quantize(Decimal("1"), rounding=ROUND_HALF_UP).quantize(Q)
        round_off = d2(rounded - pre_round)
        total = rounded
    else:
        round_off = Decimal("0.00")
        total = pre_round

    bilingual_words = bilingual and (rng.random() < 0.6)
    if bilingual_words:
        words_str = amount_to_hindi_words(total)
    else:
        prefix = rng.choice(["Indian Rupees", "Rupees", "INR"])
        words_str = amount_to_english_words(total, prefix=prefix)

    amount_style = rng.choice(["comma", "comma", "comma", "plain", "slash"])

    return Bill(
        supplier=supplier,
        buyer=buyer,
        invoice_no=inv_no,
        invoice_date=inv_date,
        invoice_date_str=inv_date_str,
        place_of_supply_code=pos_code,
        place_of_supply_str=pos_str,
        items=items,
        taxable_value=taxable_value,
        cgst=cgst,
        sgst=sgst,
        igst=igst,
        freight=freight,
        extra_discount=extra_discount,
        round_off=round_off,
        total=total,
        amount_in_words=words_str,
        amount_style=amount_style,
        bilingual_words=bilingual_words,
    )
