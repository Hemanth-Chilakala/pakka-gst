"""Classes of faults that the first real reads of the fit split showed. All bills here are invented."""
from decimal import Decimal

import pytest

from pakka.rules import run_rules
from pakka.signals.context import rule_context
from pakka.signals.layout import segments_from_transcript
from pakka.types import RuleOutcome

P, NA = RuleOutcome.PASS, RuleOutcome.NOT_APPLICABLE


def table(*rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"


def rules(text, **values):
    return {r.rule: r for r in run_rules(values, rule_context(segments_from_transcript(text)))}


HEAD = ("Sr.", "Item", "HSN", "Qty", "Rate", "Amount")
ONE, TWO = ("1", "Pen", "9608", "10", "10.00", "100.00"), ("2", "Ink", "3215", "2", "50.00", "100.00")


def bill(base, *, rows=(ONE, TWO), rate="18%", tax="36.00", summary=True):
    return table(HEAD, *rows, ("", "", "", "12", "", "200.00")) + f"\nTaxable Amount {base}\n" + (table(("GST %", "Taxable Amount", "IGST"), (rate, base, tax)) if summary else "")


# ------------------------------------------------------------------------------------- the item lines
def test_a_tax_summary_is_not_the_item_table():
    """The summary repeats the taxable value: it agrees with it whatever the lines say."""
    assert rules(bill("200.00"), taxable_value="200.00", igst="36.00", total="236.00")["lines_sum"].outcome is P
    r = rules(bill("206.00", tax="37.08"), taxable_value="206.00", igst="37.08", total="243.08")
    assert r["lines_sum"].outcome is not P and r["lines_sum"].unresolved
    assert r["taxable_x_rate"].outcome is P             # the rates in the summary still count


def test_a_last_item_without_words_in_its_row_is_an_item():
    """On narrow paper the name of the goods stands on the line above its figures."""
    rows = [("Pen", "", "", ""), ("9608", "10", "10.00", "100.00"), ("Ink", "", "", ""), ("3215", "2", "50.00", "100.00")]
    c = rule_context(segments_from_transcript(table(("HSN", "Qty", "Rate", "Amount"), *rows)))
    assert c.line_amounts == (Decimal(100), Decimal(100))
    c = rule_context(segments_from_transcript(table(("HSN", "Qty", "Rate", "Amount"), *rows, ("", "12", "", "200.00"))))
    assert c.line_amounts == (Decimal(100), Decimal(100))


def test_a_note_across_the_table_does_not_end_it():
    text = "<table><tr>" + "".join(f"<td>{h}</td>" for h in HEAD) + "</tr><tr>" + "".join(f"<td>{h}</td>" for h in ONE) + '</tr><tr><td colspan="6">Goods once sold are not taken back</td></tr><tr>' \
        + "".join(f"<td>{h}</td>" for h in TWO) + "</tr></table>"
    assert rule_context(segments_from_transcript(text)).line_amounts == (Decimal(100), Decimal(100))


@pytest.mark.parametrize("total, tax", [("236.00", "36.00"), ("200.00", "30.51")])
def test_lines_that_include_the_tax_are_no_contradiction(total, tax):
    base = str(Decimal(total) - Decimal(tax))
    rows = (ONE, TWO) if total == "200.00" else (ONE, ("2", "Ink", "3215", "2", "68.00", "136.00"))
    r = rules(table(HEAD, *rows) + f"\nTaxable Amount {base}", taxable_value=base, igst=tax, total=total)["lines_sum"]
    assert r.outcome is NA and not r.unresolved


# ------------------------------------------------------------------------------------- the tax
def test_without_printed_rates_some_mix_of_rates_must_give_the_tax():
    big = table(HEAD, ("1", "Pen", "9608", "10", "100.00", "1,000.00"), ("2", "Ink", "3215", "2", "1,500.00", "3,000.00"))
    r = rules(big, taxable_value="4000.00", igst="590.00", total="4590.00")["taxable_x_rate"]      # 5% and 18%
    assert r.outcome is P
    r = rules(bill("200.00", summary=False), taxable_value="200.00", igst="50.44", total="250.44")["taxable_x_rate"]
    assert r.unresolved and {"igst", "total", "amount_in_words"} <= set(r.fields)


def test_a_total_that_does_not_contain_the_strange_tax_stays_out_of_it():
    r = rules(bill("200.00", summary=False), taxable_value="200.00", igst="50.44", total="236.00")["taxable_x_rate"]
    assert r.unresolved and "total" not in r.fields


def test_a_rate_is_named_by_the_header_of_its_own_table():
    text = table(("CGST", "0.00"), ("IGST @ 18%", "36.00")) + table(("GST %", "Taxable Amount", "IGST"), ("18%", "200.00", "36.00"))
    assert rule_context(segments_from_transcript(text)).printed_rates == (Decimal(18),)
