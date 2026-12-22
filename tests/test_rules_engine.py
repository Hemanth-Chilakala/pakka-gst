from datetime import date
from decimal import Decimal as D

import pytest

from pakka.rules import Evidence, Outcome, blame, blocked, check_digit, run_rules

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
    # IGST inside one state is legal for an SEZ unit: suspicious, but not a hard failure
    r = [r for r in run_rules(bill(**inter)) if r.rule == "tax_type"][0]
    assert r.outcome is F and not r.hard
    assert outcomes(bill(igst="0.00"))["tax_type"] is P


def test_cgst_equals_sgst():
    assert outcomes(bill(sgst="9,000.01"))["cgst_equals_sgst"] is P
    assert outcomes(bill(sgst="9,000.60"))["cgst_equals_sgst"] is NA
    assert outcomes(bill(sgst="9,006.00"))["cgst_equals_sgst"] is F


def test_rates():
    def rate(ev=None, **kw):
        return [r for r in run_rules(bill(**kw), ev) if r.rule == "taxable_x_rate"][0]
    assert rate().outcome is P
    odd = dict(cgst="8,000", sgst="8,000")
    assert rate(E, **odd).outcome is NA                                      # 16% can be a mix of 5, 12, 18 and 28
    assert rate(Evidence(printed_rates=(D(18),)), **odd).outcome is NA       # one rate seen does not prove it is the only one
    known = Evidence((D(60000), D(40000)), (D(18), D(18)), (D(18),))
    assert rate(known, **odd).outcome is F and rate(known, **odd).hard       # every line has its rate: no doubt left
    mixed = Evidence((D(60000), D(40000)), (D(18), D(5)), (D(18), D(5)))
    assert rate(mixed, cgst="6,400", sgst="6,400").outcome is P
    assert rate(E, cgst="90,000", sgst="90,000").outcome is F


def test_parts_and_round_off():
    v = dict(taxable_value="999.50", cgst="89.96", sgst="89.96")
    assert outcomes(bill(total="1,179.42", **v))["parts_sum"] is P
    assert outcomes(bill(total="1,179.00", **v))["parts_sum"] is P          # rounded to the rupee
    assert outcomes(bill(total="1,179.48", **v))["parts_sum"] is NA         # paise do not match: no support
    assert outcomes(bill(total="1,197.42", **v), E)["parts_sum"] is F
    assert outcomes(bill(total="1,197.42", **v))["parts_sum"] is UN         # freight cannot be ruled out
    assert outcomes(bill(total="1,197.42", **v), Evidence(other_charges=True))["parts_sum"] is NA
    assert outcomes(bill(sgst=None))["parts_sum"] is UN                     # a missing part is not a failure


def test_words():
    assert outcomes(bill())["words_equal_figures"] is P
    assert outcomes(bill(total="1,18,100.00"))["words_equal_figures"] is F
    assert outcomes(bill(amount_in_words="Rupees Wun Lakh"))["words_equal_figures"] is UN


def test_lines_sum_is_soft():
    r = [r for r in run_rules(bill(), Evidence((D(1), D(2)))) if r.rule == "lines_sum"][0]
    assert r.outcome is F and not r.hard
    assert outcomes(bill(), Evidence((D(1), D(2)), lines_taxable=False))["lines_sum"] is NA


@pytest.mark.parametrize("text,want", [("05/11/2026", P), ("31/02/2026", F), ("01/01/2010", F), ("??", F), (None, UN)])
def test_date(text, want):
    assert outcomes(bill(invoice_date=text))["date_valid"] is want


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


def test_unusual_but_valid_bills_do_not_fail():
    fails = lambda v, ev: [r.rule for r in run_rules(v, ev) if r.outcome is F]
    freight = Evidence(adjustments=(D(500),), other_charges=True)
    assert not fails(bill(total="1,18,500.00", amount_in_words=None), freight)
    assert outcomes(bill(total="1,18,500.00"), freight)["parts_sum"] is P
    unread = Evidence(other_charges=True)
    assert outcomes(bill(total="1,18,500.00"), unread)["parts_sum"] is NA
    discount = Evidence((D(110000),), (), (D(18),), (D(-10000),), other_charges=True)
    assert outcomes(bill(), discount)["lines_sum"] is P and not fails(bill(), discount)
    inclusive = Evidence((D(118000),), tax_inclusive=True)
    assert not fails(bill(), inclusive)
    reverse = bill(total="1,00,000.00", amount_in_words=None)
    assert outcomes(reverse, E)["parts_sum"] is NA
    mixed = Evidence(printed_rates=(D(5), D(18)))
    assert not fails(bill(cgst="6,400", sgst="6,400", total="1,12,800", amount_in_words=None), mixed)


def test_holder_type_is_only_a_note():
    res = run_rules(bill())
    notes = [r for r in res if r.rule.endswith("holder_type")]
    assert notes and all(r.outcome is NA and not r.hard for r in notes)
    assert not blocked(res) and not blame(res)
