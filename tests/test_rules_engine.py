from datetime import date
from decimal import Decimal as D

import pytest

from pakka.rules import Adjustment, Evidence, Outcome, blame, blocked, check_digit, run_rules

P, F, NA, UN = Outcome.PASS, Outcome.FAIL, Outcome.NOT_APPLICABLE, Outcome.UNAVAILABLE
E = Evidence()


def gstin(state="27", body="AAAXA1234A1Z"):
    return state + body + check_digit(state + body)


def bill(**kw):
    base = dict(supplier_name="Asha Traders", supplier_gstin=gstin("27"), buyer_gstin=gstin("27", "BBBXB5678B1Z"),
                invoice_no="AT/26/001", invoice_date="05/11/2026", place_of_supply="27-Maharashtra",
                taxable_value="1,00,000.00", cgst="9,000.00", sgst="9,000.00", igst=None, total="1,18,000.00",
                amount_in_words="Rupees One Lakh Eighteen Thousand Only")
    return base | kw


def rule(name, v, ev=None, **kw):
    return next(r for r in run_rules(v, ev, **kw) if r.rule == name)


def outcomes(v, ev=None, **kw):
    return {r.rule: r.outcome for r in run_rules(v, ev, **kw)}


def test_clean_bill_has_no_failure():
    res = run_rules(bill(), Evidence((D(60000), D(40000)), (D(18), D(18)), (D(18),)))
    assert not [r for r in res if r.outcome is F]
    assert not blame(res) and not blocked(res)


def test_wrong_checksum_blocks_only_that_gstin():
    bad = gstin()[:-1] + ("A" if gstin()[-1] != "A" else "B")
    res = run_rules(bill(supplier_gstin=bad))
    assert set(blocked(res)) == {"supplier_gstin"} and blame(res)["supplier_gstin"] == 1.0


def test_tax_type():
    assert outcomes(bill())["tax_type"] is P
    inter = dict(cgst=None, sgst=None, igst="18,000.00")
    assert outcomes(bill(place_of_supply="Karnataka", **inter))["tax_type"] is P
    assert outcomes(bill(place_of_supply="Karnataka"))["tax_type"] is F
    assert outcomes(bill(igst="18,000.00"))["tax_type"] is F
    assert outcomes(bill(place_of_supply=None))["tax_type"] is UN
    # IGST inside one state is only legal for SEZ and export supplies, and the bill has to say so
    r = rule("tax_type", bill(**inter), E)
    assert r.outcome is F and r.hard and "igst" in blocked([r])
    r = rule("tax_type", bill(**inter), Evidence(special_supply=True))
    assert r.outcome is NA and not blocked([r])
    r = rule("tax_type", bill(place_of_supply=None, **inter), E)            # the GSTINs alone make it doubtful
    assert r.unresolved and "igst" in blocked([r])
    assert outcomes(bill(igst="0.00"))["tax_type"] is P


def test_cgst_equals_sgst():
    assert outcomes(bill(sgst="9,000.01"))["cgst_equals_sgst"] is P
    assert outcomes(bill(sgst="9,000.60"))["cgst_equals_sgst"] is NA
    assert outcomes(bill(sgst="9,006.00"))["cgst_equals_sgst"] is F


def test_rates():
    def rate(ev=None, **kw):
        return rule("taxable_x_rate", bill(**kw), ev)
    assert rate().outcome is P
    odd = dict(cgst="8,000", sgst="8,000")
    assert rate(E, **odd).outcome is NA                                      # 16% can be a mix of 5, 12, 18 and 28
    one = rate(Evidence(printed_rates=(D(18),), rates_complete=False), **odd)
    assert one.outcome is NA and one.unresolved                              # perhaps another rate was not read: not proven, not fine
    assert rate(Evidence(printed_rates=(D(18),), rates_complete=True), **odd).outcome is F
    known = Evidence((D(60000), D(40000)), (D(18), D(18)), (D(18),))
    assert rate(known, **odd).outcome is F and rate(known, **odd).hard       # every line has its rate: no doubt left
    mixed = Evidence((D(60000), D(40000)), (D(18), D(5)), (D(18), D(5)))
    assert rate(mixed, cgst="6,400", sgst="6,400").outcome is P
    assert rate(E, cgst="90,000", sgst="90,000").outcome is F


def test_parts_and_round_off():
    v = dict(taxable_value="999.50", cgst="89.96", sgst="89.96")
    assert outcomes(bill(total="1,179.42", **v))["parts_sum"] is P
    assert outcomes(bill(total="1,179.00", **v))["parts_sum"] is P          # rounded to the rupee
    r = rule("parts_sum", bill(total="1,179.48", **v), E)                    # paise that nothing explains
    assert r.outcome is NA and r.unresolved
    assert outcomes(bill(total="1,197.42", **v), E)["parts_sum"] is F
    for ev in (None, Evidence(unknown_charges=True)):                        # the cause may be unknown, the difference is not
        r = rule("parts_sum", bill(total="1,197.42", **v), ev)
        assert r.outcome in (NA, UN) and r.unresolved and "total" in blocked([r])
    assert outcomes(bill(sgst=None))["parts_sum"] is UN                     # a missing part is not a failure


def test_words():
    assert outcomes(bill())["words_equal_figures"] is P
    assert outcomes(bill(total="1,18,100.00"))["words_equal_figures"] is F
    assert outcomes(bill(amount_in_words="Rupees Wun Lakh"))["words_equal_figures"] is UN


def test_lines_sum():
    r = rule("lines_sum", bill(), Evidence((D(1), D(2))))
    assert r.outcome is F and r.hard
    assert outcomes(bill(), Evidence((D(1), D(2)), lines_taxable=False))["lines_sum"] is NA


@pytest.mark.parametrize("text,want", [("05/11/2026", P), ("31/02/2026", F), ("01/01/2010", F), ("??", F), (None, UN)])
def test_date(text, want):
    assert outcomes(bill(invoice_date=text))["date_valid"] is want


def test_dates_that_cannot_be_exported():
    for text in ("05-Foo-26", "31/02/2026", "05-11-2099"):
        r = rule("date_valid", bill(invoice_date=text), today=date(2026, 12, 31))
        assert r.outcome is F and r.hard and "invoice_date" in blocked([r])


def test_future_date_needs_today():
    assert outcomes(bill(), today=date(2026, 11, 1))["date_valid"] is F
    assert outcomes(bill(), today=date(2026, 12, 1))["date_valid"] is P


def test_blame_prefers_the_uncorroborated_field():
    # total matches the words, so the misread is probably in the parts
    res = run_rules(bill(taxable_value="1,00,600.00"), E)
    b = blame(res)
    assert b["taxable_value"] > b["total"] > 0
    assert {"taxable_value", "cgst", "sgst", "total"} <= set(blocked(res))   # but nobody is cleared


def test_missing_everything():
    assert not [r for r in run_rules({}) if r.outcome not in (NA, UN)]


def test_same_gstin_and_place_conflict():
    assert outcomes(bill(buyer_gstin=gstin()))["gstins_differ"] is F
    assert outcomes(bill(place_of_supply="29-Maharashtra"))["place_consistent"] is F
    assert outcomes(bill(total="1,1800.00"))["total:format"] is F
    assert outcomes(bill(invoice_no="A" * 20))["invoice_no_format"] is F


def charge(amount, kind="charge", outside=True, either_sign=False):
    return Adjustment(D(amount), kind, outside, either_sign)


def fails(v, ev):
    return [r.rule for r in run_rules(v, ev) if r.outcome is F or r.unresolved]


def test_unusual_but_valid_bills_do_not_fail():
    no_words = dict(amount_in_words=None)
    freight = Evidence(adjustments=(charge(500),))
    assert outcomes(bill(total="1,18,500.00", **no_words), freight)["parts_sum"] is P and not fails(bill(total="1,18,500.00", **no_words), freight)
    discount = Evidence((D(110000),), (), (D(18),), (charge(-10000, "discount", False),))
    assert outcomes(bill(), discount)["lines_sum"] is P and not fails(bill(), discount)
    assert not fails(bill(), Evidence((D(118000),), tax_inclusive=True))
    mixed = Evidence(printed_rates=(D(5), D(18)))
    assert not fails(bill(cgst="6,400", sgst="6,400", total="1,12,800", **no_words), mixed)


def test_reverse_charge_must_be_stated():
    v = bill(total="1,00,000.00", amount_in_words=None)
    assert "parts_sum" in fails(v, E) and "total" in blocked(run_rules(v, E))
    assert outcomes(v, Evidence(reverse_charge=True))["parts_sum"] is NA and not fails(v, Evidence(reverse_charge=True))


def test_a_pass_needs_the_complete_set_of_adjustments():
    """Discount 10 and freight 50 below the taxable value: 1180 - 10 + 50 = 1220. No other mix of the two is a pass."""
    v = dict(taxable_value="1000", igst="180", place_of_supply="29", supplier_gstin=gstin("27"))
    ev = Evidence(adjustments=(charge(-10, "discount"), charge(50)))
    assert outcomes(v | {"total": "1220"}, ev)["parts_sum"] is P
    for total in ("1170", "1230"):                       # only one of the two counted
        r = rule("parts_sum", v | {"total": total}, ev)
        assert r.outcome is not P and "total" in blocked([r]), (total, r)
    assert outcomes(v | {"total": "1180"}, ev)["parts_sum"] is NA          # both may be part of the taxable value: no support


@pytest.mark.parametrize("day,tax,want", [
    ("10/07/2024", "120", P), ("10/07/2024", "280", P), ("10/07/2024", "400", NA), ("10/07/2024", "60", NA),
    ("01/01/2026", "120", NA), ("01/01/2026", "280", NA), ("01/01/2026", "400", P), ("01/01/2026", "180", P),
    ("01/01/2026", "50", P), ("01/01/2026", "410", F)])
def test_only_rates_of_that_day_support_a_value(day, tax, want):
    """12% and 28% ended on 22 September 2025 and 40% began. An unusual rate is no support, and no failure by itself."""
    r = rule("taxable_x_rate", dict(invoice_date=day, taxable_value="1000", igst=tax))
    assert r.outcome is want and (want is F or not r.unresolved)


def test_a_composition_bill_that_collects_tax():
    v = bill()
    r = rule("composition_tax", v, Evidence(composition=True))
    assert r.outcome is F and r.hard and {"cgst", "sgst"} <= set(blocked([r]))
    plain = bill(cgst=None, sgst=None, total="1,00,000.00", amount_in_words=None)
    assert not fails(plain, Evidence(composition=True))


@pytest.mark.parametrize("known", ["parts", "words", "both"])
def test_one_wrong_digit_in_a_total(known):
    """A real slip of Patram: 76,232.68 read as 70,232.68. Either check alone finds it."""
    v = dict(taxable_value="64604.00", cgst="5814.34", sgst="5814.34", total="70,232.68",
             amount_in_words="Seventy Six Thousand Two Hundred Thirty Two and Sixty Eight Paise Only")
    if known == "parts":
        v["amount_in_words"] = None
    if known == "words":
        v["taxable_value"] = None
    assert "total" in blocked(run_rules(v, E))
    assert not blocked(run_rules(v | {"total": "76,232.68"}, E))


@pytest.mark.parametrize("bad", [lambda g: g[:4] + g[4] + g[4:], lambda g: g[:-1], lambda g: g + "0", lambda g: g[:7] + g[8:]])
def test_gstin_of_the_wrong_length_is_a_hard_failure(bad):
    """A real slip of Patram: one character twice. It is never trimmed to fit."""
    wrong = bad(gstin("27", "TSBXK0701E1Z"))
    res = run_rules(bill(buyer_gstin=wrong))
    assert len(wrong) != 15 and "buyer_gstin" in blocked(res) and rule("buyer_gstin:format", bill(buyer_gstin=wrong)).hard


def test_holder_type_is_only_a_note():
    res = run_rules(bill())
    notes = [r for r in res if r.rule.endswith("holder_type")]
    assert notes and all(r.outcome is NA and not r.hard for r in notes)
    assert not blocked(res) and not blame(res)
