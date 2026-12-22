"""GST bill rules.

Each rule returns pass, fail, not_applicable or unavailable (an input was not read) and names the fields
it involves. A failed rule proves that something is wrong, not which field: `blame` spreads suspicion, and
`blocked` stops every field a hard failure touches from being accepted automatically.

Arithmetic is careful in both directions. A difference that rounding fully explains is a pass. A larger
difference that is still under one rupee is not_applicable: it does not show a misread, but it must not
count as support for the paise either. Discounts, freight, several rates, tax-inclusive prices and reverse
charge also make a simple sum not_applicable. Only an unexplained difference is a fail.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Iterable, Mapping

from ..types import RuleOutcome as Outcome
from . import gstin as g
from .parse import (STATES, date_parts, grouping_ok, parse_amount, parse_amount_words, parse_date,
                    parse_state, state_in)

AMOUNTS = ("taxable_value", "cgst", "sgst", "igst", "total")
# Total GST rates in per cent. 12 and 28 mostly ended on 22 Sep 2025 but remain on older bills.
GST_RATES = tuple(Decimal(r) for r in ("0", "0.1", "0.25", "1", "1.5", "3", "5", "6", "7.5", "12", "18", "28", "40"))
GST_START = date(2017, 7, 1)
PAISE = Decimal("0.02")
RUPEE = Decimal("1.00")


@dataclass(frozen=True)
class RuleResult:
    rule: str
    outcome: Outcome
    fields: tuple[str, ...] = ()
    detail: str = ""           # for a bookkeeper
    hard: bool = True          # a hard FAIL blocks automatic acceptance
    informative: bool = False  # a PASS is real evidence that the characters are right


@dataclass(frozen=True)
class Evidence:
    """Context from the second read. It explains sums; it never supplies a field value."""
    line_amounts: tuple[Decimal, ...] = ()
    line_rates: tuple[Decimal, ...] = ()       # per line, same order as line_amounts, or empty
    printed_rates: tuple[Decimal, ...] = ()    # distinct total GST rates printed on the bill
    adjustments: tuple[Decimal, ...] = ()      # signed: freight +, discount -, round off +/-
    other_charges: bool = False                # such a line is printed, whether or not we could read it
    tax_inclusive: bool = False


def _money(d: Decimal) -> str:
    return f"{d:,.2f}"


def _compare(rule, fields, got: Decimal, want: Decimal, tight: Decimal, message: str, hard=True) -> RuleResult:
    diff = abs(got - want)
    if diff <= tight:
        return RuleResult(rule, Outcome.PASS, fields, informative=True, hard=hard)
    if diff < RUPEE:
        return RuleResult(rule, Outcome.NOT_APPLICABLE, fields, "Differs by less than a rupee, so rounding may explain it.", hard)
    return RuleResult(rule, Outcome.FAIL, fields, message, hard, True)


def gstin_rules(name: str, value) -> list[RuleResult]:
    who = "supplier's" if name.startswith("supplier") else "buyer's"
    if not value:
        return [RuleResult(f"{name}:{r}", Outcome.UNAVAILABLE, (name,)) for r in ("format", "state", "checksum")]
    fmt, state = g.format_ok(value), g.state_ok(value)
    out = [RuleResult(f"{name}:format", Outcome.PASS if fmt else Outcome.FAIL, (name,),
                      "" if fmt else f"The {who} GSTIN does not have the 15-character GSTIN pattern."),
           RuleResult(f"{name}:state", Outcome.PASS if state else Outcome.FAIL, (name,),
                      "" if state else f"The {who} GSTIN starts with a state code that does not exist.")]
    if not fmt:
        return out + [RuleResult(f"{name}:checksum", Outcome.NOT_APPLICABLE, (name,), informative=True)]
    holder = g.clean_gstin(value)[5]
    if holder not in g.PAN_HOLDER_TYPES:       # a note for the reader: no signal or decision uses it
        out.append(RuleResult(f"{name}:holder_type", Outcome.NOT_APPLICABLE, (name,),
                              f"Note: '{holder}' is not an assigned PAN holder type.", hard=False))
    ok = g.checksum_ok(value)
    return out + [RuleResult(f"{name}:checksum", Outcome.PASS if ok else Outcome.FAIL, (name,),
                             "" if ok else f"The {who} GSTIN fails its check digit: a character was misread, "
                                           "or the bill is printed wrong.", informative=True)]


def gstins_differ(v) -> RuleResult:
    a, b = v.get("supplier_gstin"), v.get("buyer_gstin")
    f = ("supplier_gstin", "buyer_gstin")
    if not a or not b:
        return RuleResult("gstins_differ", Outcome.UNAVAILABLE, f)
    same = g.clean_gstin(a) == g.clean_gstin(b)
    return RuleResult("gstins_differ", Outcome.FAIL if same else Outcome.PASS, f,
                      "The supplier and the buyer have the same GSTIN." if same else "")


def tax_type(v) -> RuleResult:
    """Same state: CGST + SGST. Different state: IGST. Never both on one bill."""
    cgst, sgst, igst = (parse_amount(v.get(k)) for k in ("cgst", "sgst", "igst"))
    charged = tuple(k for k in ("cgst", "sgst", "igst") if parse_amount(v.get(k)))
    local, inter = bool(cgst or sgst), bool(igst)
    if not charged:
        return RuleResult("tax_type", Outcome.NOT_APPLICABLE)
    if local and inter:
        return RuleResult("tax_type", Outcome.FAIL, charged, "The bill shows both IGST and CGST/SGST.")
    supplier = v.get("supplier_gstin")
    pos = parse_state(v.get("place_of_supply"))
    if not supplier or not g.format_ok(supplier) or not g.state_ok(supplier) or pos is None:
        return RuleResult("tax_type", Outcome.UNAVAILABLE, charged)
    fields = ("supplier_gstin", "place_of_supply") + charged
    same = g.clean_gstin(supplier)[:2] == pos
    if same == local:
        return RuleResult("tax_type", Outcome.PASS, fields)
    if same:
        # Supplies to SEZ units and exports carry IGST even inside one state, so this is not proof.
        return RuleResult("tax_type", Outcome.FAIL, fields, "The supplier and the place of supply are in the same "
                          "state, but the bill charges IGST.", hard=False)
    return RuleResult("tax_type", Outcome.FAIL, fields, f"The supplier is in {STATES[g.clean_gstin(supplier)[:2]][0]} "
                      f"and the place of supply is {STATES[pos][0]}, but the bill charges CGST/SGST.")


def cgst_equals_sgst(v) -> RuleResult:
    c, s = parse_amount(v.get("cgst")), parse_amount(v.get("sgst"))
    f = ("cgst", "sgst")
    if not c and not s:
        return RuleResult("cgst_equals_sgst", Outcome.NOT_APPLICABLE, f)
    if c is None or s is None:
        return RuleResult("cgst_equals_sgst", Outcome.UNAVAILABLE, f)
    return _compare("cgst_equals_sgst", f, c, s, PAISE, f"CGST ({_money(c)}) and SGST ({_money(s)}) should be equal.")


def _tax(v) -> tuple[Decimal, tuple[str, ...]] | None:
    """Total tax charged and the fields that make it up. A lone CGST or SGST is incomplete: None."""
    c, s, i = (parse_amount(v.get(k)) for k in ("cgst", "sgst", "igst"))
    if (c is None) != (s is None) and not i:
        return None
    if c is None and i is None:
        return None
    return sum(x for x in (c, s, i) if x is not None), tuple(k for k in ("cgst", "sgst", "igst") if parse_amount(v.get(k)) is not None)


def rate_times_taxable(v, ev: Evidence | None) -> RuleResult:
    name = "taxable_x_rate"
    base, tax = parse_amount(v.get("taxable_value")), _tax(v)
    if not base or base < 0 or tax is None:
        return RuleResult(name, Outcome.UNAVAILABLE)
    amount, tax_fields = tax
    fields = ("taxable_value",) + tax_fields
    if amount == 0 or (ev and ev.tax_inclusive):
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields)
    lines = ev.line_amounts if ev else ()
    tight = max(PAISE, Decimal("0.01") * max(1, len(lines)))
    if ev and ev.line_rates and len(ev.line_rates) == len(lines) and abs(sum(lines) - base) <= tight:
        want = sum(a * r / 100 for a, r in zip(lines, ev.line_rates))
        if abs(want - amount) <= tight:
            return RuleResult(name, Outcome.PASS, fields, informative=True)
    # Try the bill's own rates first. A tax that fits no legal rate at all is suspicious; a tax that fits
    # another legal rate than the printed one is a real contradiction.
    rates = [r for r in (ev.printed_rates if ev else ()) if r in GST_RATES and r > 0]
    if len(rates) == 1:
        want = base * rates[0] / 100
        return _compare(name, fields, amount, want, tight, f"{rates[0]}% of {_money(base)} is {_money(want)}, "
                        f"but the tax shown is {_money(amount)}.", hard=not ev.other_charges)
    near = min(abs(amount - base * r / 100) for r in GST_RATES if r)
    if near <= tight:
        return RuleResult(name, Outcome.PASS, fields, informative=True)
    if len(rates) > 1 or near < RUPEE:
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields, "Several tax rates may be mixed on this bill.")
    if ev is None:
        return RuleResult(name, Outcome.UNAVAILABLE, fields)
    return RuleResult(name, Outcome.FAIL, fields, f"The tax is {amount / base * 100:.2f}% of the taxable value, which "
                      "is not a GST rate. The bill may mix rates, or a figure is wrong.", False, True)


def lines_sum(v, ev: Evidence | None) -> RuleResult:
    name, f = "lines_sum", ("taxable_value",)
    base = parse_amount(v.get("taxable_value"))
    if base is None or ev is None or not ev.line_amounts:
        return RuleResult(name, Outcome.UNAVAILABLE, f)
    got, tight = sum(ev.line_amounts), Decimal("0.01") * len(ev.line_amounts)
    if abs(got - base) <= tight or (ev.adjustments and _explained(base - got, ev.adjustments, tight)):
        return RuleResult(name, Outcome.PASS, f, informative=True, hard=False)
    total = parse_amount(v.get("total"))
    if ev.tax_inclusive or ev.other_charges or (total is not None and abs(got - total) < RUPEE):
        return RuleResult(name, Outcome.NOT_APPLICABLE, f, "The line amounts include tax, discount or charges.")
    # The lines come from the second read only, so a mismatch may be that read's own mistake: soft.
    return _compare(name, f, got, base, tight, f"The item lines add up to {_money(got)}, not the taxable value of "
                    f"{_money(base)}.", hard=False)


def _explained(diff: Decimal, adjustments, tight: Decimal) -> bool:
    """True if the difference is the sum of one or more printed adjustments."""
    sums = {Decimal(0)}
    for a in adjustments[:8]:
        sums |= {s + a for s in sums}
    return any(abs(diff - s) <= tight for s in sums if s)


def parts_sum(v, ev: Evidence | None) -> RuleResult:
    name = "parts_sum"
    base, total, tax = parse_amount(v.get("taxable_value")), parse_amount(v.get("total")), _tax(v)
    if base is None or total is None or tax is None:
        return RuleResult(name, Outcome.UNAVAILABLE)
    amount, tax_fields = tax
    fields = ("taxable_value",) + tax_fields + ("total",)
    want = base + amount
    tight = Decimal("0.50") if total == total.to_integral_value() else PAISE
    if ev and ev.adjustments and _explained(total - want, ev.adjustments, tight):
        return RuleResult(name, Outcome.PASS, fields, informative=True)
    r = _compare(name, fields, total, want, tight,
                 f"Taxable value plus tax is {_money(want)}, but the total shown is {_money(total)}.")
    if r.outcome is not Outcome.FAIL:
        return r
    if ev is None:
        return RuleResult(name, Outcome.UNAVAILABLE, fields, "We could not check for freight or discounts.")
    if ev.other_charges or ev.tax_inclusive:
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields, "The bill has other charges, discounts or tax-inclusive prices.")
    if total == base:
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields, "The tax is not in the total. This may be a reverse-charge bill.")
    return r


def words_equal_figures(v) -> RuleResult:
    total, words = parse_amount(v.get("total")), parse_amount_words(v.get("amount_in_words"))
    f = ("total", "amount_in_words")
    if total is None or words is None:
        return RuleResult("words_equal_figures", Outcome.UNAVAILABLE, f)
    if words == words.to_integral_value() != total and abs(total - words) < RUPEE:
        return RuleResult("words_equal_figures", Outcome.NOT_APPLICABLE, f, "The words leave out the paise.")
    return RuleResult("words_equal_figures", Outcome.PASS if words == total else Outcome.FAIL, f,
                      "" if words == total else f"The amount in words is {_money(words)}, but the total is {_money(total)}.",
                      informative=True)


def date_valid(v, today: date | None = None) -> RuleResult:
    text, f = v.get("invoice_date"), ("invoice_date",)
    if not text:
        return RuleResult("date_valid", Outcome.UNAVAILABLE, f)
    if date_parts(text) is None:
        return RuleResult("date_valid", Outcome.FAIL, f, "The invoice date is not in a date format we know.", hard=False)
    d = parse_date(text)
    if d is None:
        return RuleResult("date_valid", Outcome.FAIL, f, "The invoice date is not a real calendar date.")
    if d < GST_START:
        return RuleResult("date_valid", Outcome.FAIL, f, "The invoice date is before GST began (1 July 2017).")
    if d.year > 2100 or (today and d > today):
        return RuleResult("date_valid", Outcome.FAIL, f, "The invoice date is in the future.")
    return RuleResult("date_valid", Outcome.PASS, f)


def amount_format(name: str, value) -> RuleResult:
    if not value:
        return RuleResult(f"{name}:format", Outcome.UNAVAILABLE, (name,))
    label = name.replace("_", " ")
    if parse_amount(value) is None:
        return RuleResult(f"{name}:format", Outcome.FAIL, (name,), f"The {label} is not a readable amount.")
    if not grouping_ok(value):
        return RuleResult(f"{name}:format", Outcome.FAIL, (name,),
                          f"The commas in the {label} are in unusual places, so a digit may be missing.")
    return RuleResult(f"{name}:format", Outcome.PASS, (name,))


def place_consistent(v) -> RuleResult:
    f = ("place_of_supply",)
    code, name = state_in(v.get("place_of_supply"))
    if not code or not name:
        return RuleResult("place_consistent", Outcome.NOT_APPLICABLE, f)
    ok = code == name or {code, name} <= {"25", "26"} or {code, name} <= {"28", "37"}
    return RuleResult("place_consistent", Outcome.PASS if ok else Outcome.FAIL, f,
                      "" if ok else f"State code {code} does not match {STATES[name][0]}.", informative=True)


def invoice_no_format(v) -> RuleResult:
    """CGST Rule 46(b): at most 16 characters, letters, digits, '-' and '/'. Often broken, so soft."""
    f, text = ("invoice_no",), v.get("invoice_no")
    if not text:
        return RuleResult("invoice_no_format", Outcome.UNAVAILABLE, f)
    ok = bool(re.fullmatch(r"[A-Za-z0-9/\-]{1,16}", re.sub(r"\s", "", str(text)))) and bool(re.search(r"\d", str(text)))
    return RuleResult("invoice_no_format", Outcome.PASS if ok else Outcome.FAIL, f,
                      "" if ok else "The invoice number breaks the GST pattern (up to 16 letters, digits, - and /).", hard=False)


def run_rules(values: Mapping[str, str | None], evidence: Evidence | None = None,
              today: date | None = None) -> list[RuleResult]:
    """`evidence=None` means the second read is missing: sums that need context become unavailable."""
    ev = evidence
    return [*gstin_rules("supplier_gstin", values.get("supplier_gstin")),
            *gstin_rules("buyer_gstin", values.get("buyer_gstin")),
            gstins_differ(values), tax_type(values), cgst_equals_sgst(values), rate_times_taxable(values, ev),
            lines_sum(values, ev), parts_sum(values, ev), words_equal_figures(values), date_valid(values, today),
            place_consistent(values), invoice_no_format(values), *(amount_format(k, values.get(k)) for k in AMOUNTS)]


def passes(results: Iterable[RuleResult], name: str) -> int:
    """How many informative rules support this field."""
    return sum(r.outcome is Outcome.PASS and r.informative and name in r.fields for r in results)


def blame(results: Iterable[RuleResult]) -> dict[str, float]:
    """Suspicion per field, 0 to 1. One failure shared by k fields gives each about 1/k.

    A field that another informative rule supports (say, a total that matches the amount in words) takes
    a quarter share. It is still not cleared: that other rule may pass by accident."""
    results = list(results)
    out: dict[str, float] = {}
    for r in results:
        if r.outcome is not Outcome.FAIL:
            continue
        weight = {f: 0.25 if passes(results, f) else 1.0 for f in r.fields}
        total = sum(weight.values())
        for f, w in weight.items():
            share = (w if len(weight) == 1 else w / total) * (1.0 if r.hard else 0.5)
            out[f] = max(out.get(f, 0.0), share)
    return out


def blocked(results: Iterable[RuleResult]) -> dict[str, list[str]]:
    """Fields that may not be accepted automatically, with the reasons."""
    out: dict[str, list[str]] = {}
    for r in results:
        if r.outcome is Outcome.FAIL and r.hard:
            for f in r.fields:
                out.setdefault(f, []).append(r.detail)
    return out
