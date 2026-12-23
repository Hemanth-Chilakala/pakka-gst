"""Proof before trust (SPEC section 3, step 8).

The vetoes ask "does something look wrong?". This gate asks the opposite: "what shows that this value is right?" A layout
that nobody thought of raises no veto, but it gives no proof either. In the GATE version such a value always goes to a person.
In the SIGNAL version it gets a lower score, see `pakka/trust/model.py`.

    any field        the second reading is complete and shows the same value, and
    amounts          the second reading shows it at its own label, a sum with the printed parts or rates gives this value (for the total: or the amount in words does),
                     and no tax is printed that the first reading left out. Parts in doubt prove no total. When the sum works only up to rounding, it does
                     not settle the last digits, so the OCR engine must show the exact value too
    amount in words  it equals the total, which is not in doubt itself
    GSTINs           the check digit is right, and the page allows exactly one way to tell supplier and buyer apart
    number, date,    the second reading shows the whole value at its own label, the OCR engine shows the whole value too and
    place of supply  not at another label, and neither shows another value at a label of the same kind
    supplier name    both show the whole name, at least one of them in the seller's own block and neither in another party's
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from ..rules import RuleResult, blocked
from ..signals.evidence import OTHER, OWN, UNLABELLED, Evidence
from ..signals.normalise import FIELD_TYPE
from ..types import RuleOutcome

GATE_VERSION = 8            # raised whenever the gate or the vetoes change. A policy fitted on rows of another version does not fit these rows.
SUMS = ("parts_sum", "taxable_x_rate", "lines_sum")


@dataclass(frozen=True)
class Proof:
    proven: bool
    missing: str = ""           # for the reviewer, in plain words; empty when proven


@dataclass(frozen=True)
class Facts:
    """What is known about one value."""
    complete: bool                          # the second reading has text and was not cut off
    text: Evidence                          # the value in the second reading
    page: Evidence | None                   # the value in the OCR engine's words, page or enlarged part; None without an OCR engine
    rules: Sequence[RuleResult]
    left_out: tuple[str, ...] = ()          # taxes that the page shows and the first reading does not
    around: str | None = None               # text beside the value that nothing explains (signals/closed.py)
    unlinked: str | None = None             # what keeps a GSTIN or the supplier's name from its party's block (signals/party.py)
    words_shown: bool = False               # the second reading shows the same amount in words
    other_words: str | None = None          # another amount in words that the OCR engine reads
    block: str | None = None                # the first amount line that is not understood or does not fit the sum (signals/block.py)
    located: frozenset[str] = frozenset()   # amounts that are printed at their own labels and not contradicted: only these can prove another one
    printed: bool | None = None             # the OCR engine sees this value on the page, every character or nearly so; None without an OCR engine
    notice: str | None = None               # why nothing on this page may be accepted (signals/document.py)


def prove(name: str, f: Facts) -> Proof:
    """Is there positive proof for this field, and if not, what is missing?"""
    missing = _missing(name, f)
    return Proof(missing is None, missing or "")


def _missing(name: str, f: Facts) -> str | None:
    if f.notice:
        return f.notice
    if not f.complete:
        return "The second reading of the page is missing or was cut off, so nothing confirms this value."
    if f.text.spot is None or f.text.score < UNLABELLED:
        return "The second reading does not confirm this value for this field."
    if f.around is not None:
        return f"Something printed beside this value is not understood: '{f.around[:60]}'."
    if f.printed is False:
        return "The independent check could not find this value anywhere on the page."
    kind = FIELD_TYPE[name]
    if kind == "amount":
        if f.text.score < OWN:
            return "The second reading does not show this amount at its own label."
        return _amount(name, f)
    if kind == "words":
        if not _passed(f, "words_equal_figures"):
            return "The amount in words could not be matched with the total."
        if f.other_words:
            return f"The page seems to show other words: '{f.other_words[:60]}'."
        return "The total that it should match is in doubt itself." if "total" in blocked(f.rules) else None
    if kind == "gstin":
        if not _passed(f, f"{name}:checksum"):
            return "The check digit of this GSTIN is not confirmed."
        if f.unlinked is not None:
            return f"Nothing links this GSTIN to its party for certain: '{f.unlinked[:60]}'."
        roles = [e.score for e in (f.text, f.page) if e is not None and e.spot]
        return None if OWN in roles and OTHER not in roles else "The page does not show clearly whether this GSTIN is the supplier's or the buyer's."
    if f.page is None:
        return "There was no independent check of the page."
    if f.page.spot is None or f.page.score < UNLABELLED:
        return "The independent check of the page could not find this whole value where it belongs."
    if kind == "name" and f.unlinked is not None:
        return f"The page does not show clearly that this is the supplier's name: '{f.unlinked[:60]}'."
    if kind == "name":
        return None if OWN in (f.text.score, f.page.score) else "The page does not show clearly that this is the supplier's name."
    if f.text.score < OWN:
        return "The second reading does not show this value next to its own label."
    return "Another value stands at a label of the same kind." if f.text.rivals or f.page.rivals else None


def _amount(name: str, f: Facts) -> str | None:
    doubt = blocked(f.rules).keys() - {name}
    if f.left_out:
        return f"The page shows an amount for {' and '.join(n.upper() for n in f.left_out)} that the first reading left out."
    sums = [r for r in f.rules if r.rule in SUMS and r.outcome is RuleOutcome.PASS and name in r.fields and f.located >= set(r.fields) - {name}]
    if f.block is not None:                             # the item lines above the block can still prove the taxable value
        sums = [r for r in sums if r.rule == "lines_sum"]
        if not sums:
            return f"An amount line is not understood or does not fit the sum: '{f.block[:60]}'."
    if name == "total" and f.words_shown and _passed(f, "words_equal_figures") and not f.other_words:
        return None
    if name == "total" and any(p in doubt for r in sums for p in r.fields):
        return "The amounts that add up to this total are in doubt themselves."
    if any(name not in r.loose for r in sums):
        return None
    if sums and f.page is not None and f.page.spot is not None and f.page.score >= UNLABELLED:
        return None
    if not sums and (near := [r for r in f.rules if r.rule in SUMS and r.outcome is RuleOutcome.PASS and name in r.fields]):
        weak = sorted({p for r in near for p in r.fields if p != name and p not in f.located})
        return f"The amounts that would prove this are in doubt themselves: {', '.join(p.replace('_', ' ') for p in weak)}."
    return "The sums work only up to rounding, so they do not confirm the last digits." if sums else "No sum on the bill confirms this amount."


def _passed(f: Facts, rule: str) -> bool:
    return any(r.rule == rule and r.outcome is RuleOutcome.PASS for r in f.rules)
