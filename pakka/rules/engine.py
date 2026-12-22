"""GST bill rules.

Each rule returns pass, fail, not_applicable or unavailable (an input was not read) and names the fields
it involves. A failed rule proves that something is wrong, not which field: `blame` spreads suspicion, and
`blocked` stops every field a hard failure touches from being accepted automatically.

Arithmetic gives four answers. A difference that rounding or the complete set of printed charges fully explains is a
pass. A figure that is merely plausible (several rates mixed, a rate that is unusual for the date) is not_applicable:
no support, no blame. A contradiction is a fail. And a difference that we cannot explain because part of the bill was
not read is `unresolved`: nothing is proven, but a person has to look, whatever the score.
"""
from __future__ import annotations

import re
from bisect import bisect_left
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from itertools import product
from typing import Iterable, Mapping

from ..types import RuleOutcome as Outcome
from . import gstin as g
from .parse import (STATES, date_parts, grouping_ok, parse_amount, parse_amount_words, parse_date,
                    parse_state, state_in, state_problem)

AMOUNTS = ("taxable_value", "cgst", "sgst", "igst", "total")
# Total GST rates in per cent. 12 and 28 mostly ended on 22 Sep 2025 but remain on older bills.
GST_RATES = tuple(Decimal(r) for r in ("0", "0.1", "0.25", "1", "1.5", "3", "5", "6", "7.5", "12", "18", "28", "40"))
MAIN_RATES = frozenset(Decimal(r) for r in ("0.25", "1.5", "3", "5", "18"))      # usual before and after the change
REFORM = date(2025, 9, 22)
GST_START = date(2017, 7, 1)
PAISA, PAISE = Decimal("0.01"), Decimal("0.02")
RUPEE = Decimal("1.00")


@dataclass(frozen=True)
class RuleResult:
    rule: str
    outcome: Outcome
    fields: tuple[str, ...] = ()
    detail: str = ""           # for a bookkeeper
    hard: bool = True          # a hard FAIL blocks automatic acceptance
    informative: bool = False  # a PASS is real evidence that the characters are right
    unresolved: bool = False   # not proven wrong, but unexplained: a person must look
    loose: tuple[str, ...] = ()     # fields whose last digits a PASS does not settle, because sums allow for rounding


@dataclass(frozen=True)
class Adjustment:
    """An amount printed between the taxable value and the total, or already inside the taxable value."""
    amount: Decimal                 # signed: freight +, discount -
    kind: str = "charge"            # charge, discount, cess or round_off
    outside: bool | None = None     # printed after the taxable value, so it comes on top; None: cannot tell
    either_sign: bool = False       # a round-off printed without a sign
    explicit: bool = False          # printed with "Add" or "Less": it certainly belongs in the sum


@dataclass(frozen=True)
class Evidence:
    """Context from the second read. It explains sums; it never supplies a field value."""
    line_amounts: tuple[Decimal, ...] = ()
    line_rates: tuple[Decimal, ...] = ()       # per line, same order as line_amounts, or empty
    printed_rates: tuple[Decimal, ...] = ()    # distinct total GST rates printed on the bill
    adjustments: tuple[Adjustment, ...] = ()
    lines_taxable: bool = True                 # their column says "taxable", not just "amount"
    rates_complete: bool = True                # False: some lines have no readable rate
    unknown_charges: bool = False              # freight or cess is printed, but its amount or its place in the sum was not read
    line_discounts: bool = False               # a discount column in the item table
    tax_inclusive: bool = False
    nil_rated: bool = False                    # exempt or nil-rated goods are mentioned
    reverse_charge: bool = False               # stated in words, not guessed from the sums
    composition: bool = False                  # the supplier says it may not collect tax
    special_supply: bool = False               # SEZ or export is stated
    by_rate: tuple[tuple[Decimal, Decimal], ...] = ()       # (taxable amount, rate) per row of a tax summary


def _money(d: Decimal) -> str:
    return f"{d:,.2f}"


def _compare(rule, fields, got: Decimal, want: Decimal, tight: Decimal, message: str, hard=True) -> RuleResult:
    diff = abs(got - want)
    if diff <= tight:
        return RuleResult(rule, Outcome.PASS, fields, informative=True, hard=hard)
    if diff >= RUPEE:
        return RuleResult(rule, Outcome.FAIL, fields, message, hard, True)
    if got == got.to_integral_value():
        return RuleResult(rule, Outcome.NOT_APPLICABLE, fields, "Differs by less than a rupee, so rounding may explain it.", hard)
    return RuleResult(rule, Outcome.NOT_APPLICABLE, fields, f"Unexplained difference of {_money(diff)}. " + message, hard, unresolved=True)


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


def tax_type(v, ev: Evidence | None = None) -> RuleResult:
    """Same state: CGST + SGST. Different state: IGST. Never both on one bill."""
    cgst, sgst, igst = (parse_amount(v.get(k)) for k in ("cgst", "sgst", "igst"))
    charged = tuple(k for k in ("cgst", "sgst", "igst") if parse_amount(v.get(k)))
    local, inter = bool(cgst or sgst), bool(igst)
    if not charged:
        return RuleResult("tax_type", Outcome.NOT_APPLICABLE)
    if local and inter:
        return RuleResult("tax_type", Outcome.FAIL, charged, "The bill shows both IGST and CGST/SGST.")
    supplier, buyer = v.get("supplier_gstin"), v.get("buyer_gstin")
    pos = parse_state(v.get("place_of_supply"))
    if pos is None and inter and all(x and g.format_ok(x) for x in (supplier, buyer)) and not (ev and ev.special_supply) \
            and g.clean_gstin(supplier)[:2] == g.clean_gstin(buyer)[:2]:
        return RuleResult("tax_type", Outcome.UNAVAILABLE, ("supplier_gstin", "buyer_gstin", "igst"), "The supplier and the buyer are in "
                          "the same state, but the bill charges IGST and no other place of supply was read.", unresolved=True)
    if not supplier or not g.format_ok(supplier) or not g.state_ok(supplier) or pos is None:
        return RuleResult("tax_type", Outcome.UNAVAILABLE, charged)
    fields = ("supplier_gstin", "place_of_supply") + charged
    same = g.clean_gstin(supplier)[:2] == pos
    if same == local:
        return RuleResult("tax_type", Outcome.PASS, fields)
    if same:
        if ev and ev.special_supply:           # supplies to SEZ units and exports count as interstate
            return RuleResult("tax_type", Outcome.NOT_APPLICABLE, fields, "IGST inside one state: the bill mentions SEZ or export.")
        return RuleResult("tax_type", Outcome.FAIL, fields, "The supplier and the place of supply are in the same state, but the bill "
                          "charges IGST and does not mention SEZ or export.")
    return RuleResult("tax_type", Outcome.FAIL, fields, f"The supplier is in {STATES[g.clean_gstin(supplier)[:2]][0]} "
                      f"and the place of supply is {STATES[pos][0]}, but the bill charges CGST/SGST.")


def composition_tax(v, ev: Evidence | None) -> RuleResult:
    """A composition dealer gives a bill of supply and may not charge tax on it."""
    charged = tuple(k for k in ("cgst", "sgst", "igst") if parse_amount(v.get(k)))
    if ev is None or not ev.composition:
        return RuleResult("composition_tax", Outcome.NOT_APPLICABLE)
    return RuleResult("composition_tax", Outcome.FAIL if charged else Outcome.PASS, charged,
                      "The bill says the supplier may not collect tax (composition scheme), but it charges tax." if charged else "")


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


def usual_rates(day: date | None) -> frozenset[Decimal]:
    """Rates that a bill of this date normally carries. A match with any other rate proves nothing about the digits.

    12% and 28% mostly ended, and 40% began, on 22 Sep 2025. Without a readable date only the rates common to both count."""
    if day is None:
        return MAIN_RATES
    return MAIN_RATES | ({Decimal(12), Decimal(28)} if day < REFORM else {Decimal(40)})


def _extras(ev: Evidence | None) -> list[set[Decimal]]:
    """Complete sets of printed adjustments that may lie between "taxable value + tax" and the total.

    First the set the layout supports: what is printed after the taxable value. Then the two other complete readings, all
    of them or none. Never some of them: a sum that needs a hand-picked subset is not explained. Cess and round-off always count."""
    items = ev.adjustments if ev else ()
    fixed = {Decimal(0)}
    for a in items:
        if a.kind in ("cess", "round_off"):
            fixed = {x + d for x in fixed for d in ({a.amount, -a.amount} if a.either_sign else {a.amount})}
    free = [a for a in items if a.kind not in ("cess", "round_off")]
    known = all(a.outside is not None for a in free)
    every, after = sum((a.amount for a in free), Decimal(0)), sum((a.amount for a in free if a.outside), Decimal(0))
    options = [{after}, {Decimal(0), every}] if known else [{Decimal(0), every}]
    return [{x + f for x in o for f in fixed} for o in options]


def _halves(v) -> bool:
    """CGST and SGST are the same to the paisa, or not both there."""
    c, s = parse_amount(v.get("cgst")), parse_amount(v.get("sgst"))
    return c == s or c is None or s is None


def _loose_rate(v, fields: tuple[str, ...], gap: Decimal) -> tuple[str, ...]:
    """A rate settles the tax to the paisa when only the rounding of each tax remains. It never settles the paise of the taxable value."""
    return fields[:1] if gap <= PAISA / 2 * (len(fields) - 1) and _halves(v) else fields


@lru_cache(maxsize=4096)
def _mixed_rates(lines: tuple[Decimal, ...], tax: Decimal, tight: Decimal, rates: tuple[Decimal, ...]) -> tuple[bool, float]:
    """Can every line carry one of these rates so that the tax comes out? And how many ways would hit it by chance?"""
    want, near = int(tax * 1_000_000), int(tight * 1_000_000)
    units = [[int(a * r * 10_000) for r in rates] for a in lines]
    half = len(units) // 2
    left, right = ({sum(p) for p in product(*u)} for u in (units[:half], units[half:]))
    right = sorted(right)
    hit = any((i := bisect_left(right, want - near - x)) < len(right) and right[i] <= want + near - x for x in left)
    spread = sum(max(u) - min(u) for u in units)
    return hit, len(rates) ** len(lines) * 2 * near / spread if spread > 0 else float("inf")


def rate_times_taxable(v, ev: Evidence | None) -> RuleResult:
    name = "taxable_x_rate"
    base, tax = parse_amount(v.get("taxable_value")), _tax(v)
    if not base or base < 0 or tax is None:
        return RuleResult(name, Outcome.UNAVAILABLE)
    amount, tax_fields = tax
    fields = ("taxable_value",) + tax_fields
    if amount == 0 and ev and any(ev.printed_rates) and not (ev.nil_rated or ev.special_supply or ev.composition or ev.reverse_charge):
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields, f"A tax rate of {max(ev.printed_rates).normalize():f}% is printed, but the tax is zero.",
                          unresolved=True)
    if amount == 0 or (ev and ev.tax_inclusive):
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields)
    usual, lines = usual_rates(parse_date(v.get("invoice_date"))), ev.line_amounts if ev else ()
    tight = max(PAISE, Decimal("0.01") * max(1, len(lines)))
    unusual = RuleResult(name, Outcome.NOT_APPLICABLE, fields, "The tax fits a rate that is unusual for this date or kind of supply.")

    parts, rated = lines, ev.line_rates if ev else ()
    if ev and ev.by_rate and not (rated and len(rated) == len(lines) and abs(sum(lines) - base) <= tight):
        parts, rated = tuple(a for a, _ in ev.by_rate), tuple(r for _, r in ev.by_rate)
    if rated and len(rated) == len(parts) and abs(sum(parts) - base) <= tight:
        # Every line has a rate and the lines add up to the taxable value, so the tax can be worked out for certain.
        want = sum(a * r / 100 for a, r in zip(parts, rated))
        r = _compare(name, fields, amount, want, tight, f"The rates printed on the lines give a tax of {_money(want)}, "
                     f"but the tax shown is {_money(amount)}.")
        loose = () if amount == want.quantize(PAISA, ROUND_HALF_UP) and sum(parts) == base and _halves(v) else fields
        return unusual if r.outcome is Outcome.PASS and not set(rated) <= usual | {Decimal(0)} else replace(r, loose=loose)

    if amount > base * max(GST_RATES) / 100 + RUPEE:
        return RuleResult(name, Outcome.FAIL, fields, f"The tax is {amount / base * 100:.0f}% of the taxable value. No GST rate "
                          "is that high.", True, True)
    if ev and ev.printed_rates:
        # Freight can be taxed too, so the tax may be worked out on the taxable value plus the charges printed after it.
        after = sum((a.amount for a in ev.adjustments if a.kind in ("charge", "discount") and a.outside is not False), Decimal(0))
        low, high = min(ev.printed_rates), max(ev.printed_rates)
        # `want` is the possible tax closest to the tax shown.
        want = min((min(max(amount, low * b / 100), high * b / 100) for b in {base, base + after} if b > 0), key=lambda w: abs(w - amount))
        gap = abs(want - amount)
        if low == high and gap <= tight:
            return RuleResult(name, Outcome.PASS, fields, informative=True, loose=_loose_rate(v, fields, gap)) if low in usual else unusual
        if gap <= tight:
            return RuleResult(name, Outcome.NOT_APPLICABLE, fields, "Several tax rates are mixed on this bill.")
        rates = f"{low.normalize():f}%" if low == high else f"{low.normalize():f}% to {high.normalize():f}%"
        r = _compare(name, fields, amount, want, tight, f"The printed tax rate ({rates}) does not give the tax shown, {_money(amount)}.")
        sure = ev.rates_complete and not ev.unknown_charges and not ev.nil_rated
        if r.outcome is Outcome.FAIL and not sure:
            return replace(r, outcome=Outcome.NOT_APPLICABLE, informative=False, unresolved=True)
        return r
    fits = [r for r in GST_RATES if r and abs(amount - base * r / 100) <= tight]
    if fits:
        gap = min(abs(amount - base * r / 100) for r in fits)
        return RuleResult(name, Outcome.PASS, fields, informative=True, loose=_loose_rate(v, fields, gap)) if set(fits) & usual else unusual
    if 2 <= len(lines) <= 8 and min(lines) > 0 and abs(sum(lines) - base) <= tight and not (ev.unknown_charges or any(a.kind in ("charge", "discount") for a in ev.adjustments)):
        # Several items can have several rates, and many bills do not print them. But each line has one of the known rates.
        room = PAISE + tight
        known, _ = _mixed_rates(lines, amount, room, GST_RATES)
        if not known:
            return RuleResult(name, Outcome.NOT_APPLICABLE, fields, f"No mix of GST rates on the item lines gives a tax of {_money(amount)}.", unresolved=True)
        fits_usual, chance = _mixed_rates(lines, amount, room, tuple(sorted(usual | {Decimal(0)})))
        if fits_usual and chance < 0.01:
            return RuleResult(name, Outcome.PASS, fields, informative=True, loose=fields)
    return RuleResult(name, Outcome.NOT_APPLICABLE, fields, "No single tax rate gives this tax, and no printed rate was read that explains it.",
                      unresolved=len(lines) < 2)


def lines_sum(v, ev: Evidence | None) -> RuleResult:
    name, f = "lines_sum", ("taxable_value",)
    base = parse_amount(v.get("taxable_value"))
    if base is None or ev is None or not ev.line_amounts:
        return RuleResult(name, Outcome.UNAVAILABLE, f)
    got, tight = sum(ev.line_amounts), Decimal("0.01") * len(ev.line_amounts)
    if abs(got - base) <= tight:
        return RuleResult(name, Outcome.PASS, f, informative=True, loose=() if got == base else f)
    # Between the lines and the taxable value lie the adjustments printed before it.
    free = [a for a in ev.adjustments if a.kind in ("charge", "discount")]
    for part in ([a for a in free if not a.outside], free):
        if part and (gap := abs(got + sum(a.amount for a in part) - base)) <= tight:
            return RuleResult(name, Outcome.PASS, f, informative=True, loose=f if gap else ())
    total, tax = parse_amount(v.get("total")), _tax(v)
    if any(x is not None and abs(got - x) < RUPEE for x in (total, base + tax[0] if tax else None)):
        return RuleResult(name, Outcome.NOT_APPLICABLE, f, "The line amounts include the tax.")
    message = f"The item lines add up to {_money(got)}, not the taxable value of {_money(base)}."
    if ev.tax_inclusive or ev.unknown_charges or ev.line_discounts or not ev.lines_taxable:
        return RuleResult(name, Outcome.NOT_APPLICABLE, f, message + " Tax, a discount or a charge may explain it.", unresolved=True)
    return _compare(name, f, got, base, tight, message)


def parts_sum(v, ev: Evidence | None) -> RuleResult:
    name = "parts_sum"
    base, total, tax = parse_amount(v.get("taxable_value")), parse_amount(v.get("total")), _tax(v)
    untaxed = ev is not None and (ev.composition or ev.special_supply or ev.nil_rated) and not any(ev.printed_rates)
    if tax is None and untaxed and not any(v.get(k) for k in ("cgst", "sgst", "igst")):
        tax = Decimal(0), ()                            # the bill says why there is no tax
    if base is None or total is None or tax is None:
        return RuleResult(name, Outcome.UNAVAILABLE)
    amount, tax_fields = tax
    fields = ("taxable_value",) + tax_fields + ("total",)
    want, whole = base + amount, total == total.to_integral_value()
    printed_off = bool(ev) and any(a.kind == "round_off" for a in ev.adjustments)
    tight = max(PAISE, Decimal("0.01") * len(ev.line_amounts if ev else ()))
    if whole and not printed_off:
        tight = Decimal("0.50")
    options = _extras(ev)
    def loose(gap: Decimal) -> tuple[str, ...]:
        """A total rounded to the rupee is settled by the sum, but the paise of its parts are not."""
        return () if gap == 0 else fields if not whole or printed_off else fields[:-1]

    if (gap := min(abs(total - want - x) for x in options[0])) <= tight:
        if ev and ev.unknown_charges:
            return RuleResult(name, Outcome.NOT_APPLICABLE, fields, "The sum works, but a printed charge was not read.")
        return RuleResult(name, Outcome.PASS, fields, informative=True, loose=loose(gap))
    if ev and ev.reverse_charge and (gap := min(abs(total - base - x) for x in options[0])) <= tight:
        return RuleResult(name, Outcome.PASS, ("taxable_value", "total"), "The tax is payable by the buyer (reverse charge), so it is not in the total.",
                          informative=True, loose=tuple(f for f in loose(gap) if f not in tax_fields))
    if any(abs(total - want - x) <= tight for o in options[1:] for x in o):
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields, "The sum works only if a printed charge or discount is left out or placed differently.",
                          unresolved=any(a.explicit and a.outside for a in ev.adjustments))
    if ev and ev.reverse_charge and any(abs(total - base - x) <= tight for o in options for x in o):
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields, "The tax is payable by the buyer (reverse charge), so it is not in the total.")
    message = f"Taxable value plus tax is {_money(want)}, but the total shown is {_money(total)}."
    if ev is None:
        return RuleResult(name, Outcome.UNAVAILABLE, fields, message + " We could not check for freight or discounts.", unresolved=True)
    if ev.unknown_charges or ev.tax_inclusive:
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields, message + " A printed charge that was not read may explain it.", unresolved=True)
    if whole and not printed_off and min(abs(total - want - x) for x in options[0]) < RUPEE:
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields, "Differs by less than a rupee, so rounding may explain it.")
    if min(abs(total - want - x) for x in options[0]) < RUPEE:
        return RuleResult(name, Outcome.NOT_APPLICABLE, fields, message + " No printed round-off explains it.", unresolved=True)
    return RuleResult(name, Outcome.FAIL, fields, message, True, True)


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
        return RuleResult("date_valid", Outcome.FAIL, f, "The invoice date is not in a date format we know.")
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
    merged = {code, name} in ({"25", "26"}, {"28", "37"})          # an old and a new code of the same place
    if (problem := state_problem(v.get("place_of_supply"))) and not merged:
        return RuleResult("place_consistent", Outcome.FAIL, f, problem, informative=True)
    if not code or not name:
        return RuleResult("place_consistent", Outcome.NOT_APPLICABLE, f)
    return RuleResult("place_consistent", Outcome.PASS, f, informative=True)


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
    rate, parts = rate_times_taxable(values, ev), parts_sum(values, ev)
    if (rate.outcome is Outcome.FAIL or rate.unresolved) and parts.outcome is Outcome.PASS and set(parts.fields) & {"cgst", "sgst", "igst"}:
        rate = replace(rate, fields=(*rate.fields, "total", "amount_in_words"))       # that tax is in the total, so the total is in doubt as well
    return [*gstin_rules("supplier_gstin", values.get("supplier_gstin")),
           *gstin_rules("buyer_gstin", values.get("buyer_gstin")),
           gstins_differ(values), tax_type(values, ev), composition_tax(values, ev), cgst_equals_sgst(values),
           rate, lines_sum(values, ev), parts, words_equal_figures(values),
           date_valid(values, today), place_consistent(values), invoice_no_format(values),
           *(amount_format(k, values.get(k)) for k in AMOUNTS)]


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
        if r.outcome is not Outcome.FAIL and not r.unresolved or not r.fields:
            continue
        weight = {f: 0.25 if passes(results, f) else 1.0 for f in r.fields}
        total = sum(weight.values())
        for f, w in weight.items():
            share = (w if len(weight) == 1 else w / total) * (1.0 if r.outcome is Outcome.FAIL and r.hard else 0.5)
            out[f] = max(out.get(f, 0.0), share)
    return out


def blocked(results: Iterable[RuleResult]) -> dict[str, list[str]]:
    """Fields that may not be accepted automatically, with the reasons."""
    out: dict[str, list[str]] = {}
    for r in results:
        if r.outcome is Outcome.FAIL and r.hard or r.unresolved:
            for f in r.fields:
                out.setdefault(f, []).append(r.detail)
    return out
