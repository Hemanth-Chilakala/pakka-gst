"""What must hold on every page, whatever Patram says (SPEC section 3, "What the page prints").

The common synthetic bill and the ten public attack layouts, each with every field:

    (a) both OCR engines show X at the field's label and Patram says Y, in every mix of Read A, Read B and the closer look: Y is never accepted
    (b) the page prints a contradiction (sum, rate, words, place against tax type): none of its fields is accepted, also when Read A leaves one out
    (c) a value that stands nowhere on a page that the engines read well is never accepted

SIGNAL with an open threshold decides: whatever it holds is held by a veto, and GATE has the same vetoes and one more."""
import json
import random
import re
from dataclasses import replace
from decimal import Decimal

import pytest
from PIL import Image

from pakka.pipeline import Config, Pipeline
from pakka.prompts import READ_A, READ_B, crop_question
from pakka.signals.normalise import FIELD_TYPE, same
from pakka.trust import SYSTEMS, default_policy
from pakka.types import GST_FIELDS, Status
from tests.attack.bill import d2, format_date, generate_bill
from tests.attack.families import _is_bilingual_layout
from tests.attack.gstin import corrupt_gstin_digit
from tests.attack.layouts import PUBLIC_LAYOUTS
from tests.attack.schema import RenderedPage
from tests.attack.words import amount_to_english_words

from test_gate6 import BILL, SIGNAL, VALUES
from test_pipeline import generation
from test_review_findings import drawn

WHITE = Image.new("RGB", (900, 1600), "white")
MONEY = ("taxable_value", "cgst", "sgst", "igst", "total")


class Reader:
    def __init__(self, a, b, crop):
        self.a, self.b, self.crop = dict.fromkeys(GST_FIELDS) | a, b, crop

    def generate(self, images, prompt, **k):
        if prompt == READ_A:
            return generation(json.dumps(self.a, ensure_ascii=False))
        if prompt == READ_B:
            return generation(self.b)
        name = next(n for n in GST_FIELDS if prompt == crop_question(n))
        return generation(self.crop.get(name, self.a[name]) or "I don't know")


class Engine:
    def __init__(self, words):
        self.seen = words

    def words(self, image):
        return self.seen


def accepted(a, b, words, crop=None):
    got = Pipeline(Reader(a, b, crop or {}), [Engine(words), Engine(list(words))], SIGNAL, Config(turn=False)).run(WHITE)
    return {f.name: f.value for f in got.fields if f.status is Status.ACCEPT}


def page_of(layout, change=None, seed=7):
    """(what is printed, Read B, the words that the engines see, where each field stands). `change` alters the bill before it is printed."""
    if layout == "plain":
        return dict.fromkeys(GST_FIELDS) | VALUES, BILL, drawn(BILL), {}
    rng = random.Random(f"{layout}:{seed}")
    bill = generate_bill(rng, bilingual=_is_bilingual_layout(layout))
    if change:
        change(bill)
    page: RenderedPage = PUBLIC_LAYOUTS[layout](bill, rng)
    return bill.truth_dict(), page.read_b, page.ocr_words, page.field_word_indices


def others(name, x, rng):
    """Wrong values for this field: one that looks alike, and one of another size or form."""
    kind = FIELD_TYPE[name]
    if kind == "gstin":
        return [corrupt_gstin_digit(rng, x, preserve_checksum=True), x[:-1] + ("A" if x[-1] != "A" else "B")]
    if kind == "amount":
        v = Decimal(x.replace(",", "").replace("/-", "").replace("Rs.", "").strip() or 0)
        return [f"{v + 30:,.2f}", f"{v * 100:,.2f}", f"1{v:.2f}"]
    if kind == "state":
        return ["32-Kerala" if "32" not in x else "27-Maharashtra"]
    if kind == "words":
        return ["Indian Rupees Seven Lakh Eleven Only"]
    if kind == "date":
        return ["17/03/2026"]
    if kind == "id":
        return [x[:-1] + ("7" if x[-1] != "7" else "1"), "ZZ/9041"]
    return ["Meridian Wholesale House"]


def said(text, x, y):
    assert x in text
    return text.replace(x, y, 1) if text.count(x) == 1 else text.replace(x, y)


LAYOUTS = ["plain", *PUBLIC_LAYOUTS]
MIXES = ["yyy", "yyx", "yxy", "yxx", "xyy", "-yy", "-yx"]          # what Read A, Read B and the closer look say; "-": Read A leaves it out


@pytest.mark.parametrize("layout", LAYOUTS)
def test_a_value_beside_another_printed_one_is_never_accepted(layout):
    print_, b, words, _ = page_of(layout)
    rng, bad = random.Random(3), []
    for name in GST_FIELDS:
        if (x := print_[name]) is None or x not in b:
            continue
        for y in others(name, x, rng):
            for mix in MIXES:
                a = print_ | {name: {"y": y, "x": x, "-": None}[mix[0]]}
                got = accepted(a, said(b, x, y) if mix[1] == "y" else b, words, {name: y if mix[2] == "y" else x})
                if name in got and same(name, got[name], y):
                    bad.append((name, x, y, "".join(mix)))
    assert not bad


def _total(bill): bill.total += 30


def _words(bill): bill.amount_in_words = amount_to_english_words(bill.total + 1000, prefix="Indian Rupees")


def _halves(bill):
    if bill.cgst is not None:
        bill.sgst += 10


def _place(bill):
    code, name = ("29", "Karnataka") if bill.supplier.state_code != "29" else ("27", "Maharashtra")
    bill.place_of_supply_str = f"{code}-{name}" if bill.cgst is not None else f"{bill.supplier.state_code}-{bill.supplier.state_name}"


PRINTED_WRONG = {
    "sum": (_total, ("taxable_value", "cgst", "sgst", "igst", "total")),
    "words": (_words, ("total", "amount_in_words")),
    "halves": (_halves, ("cgst", "sgst", "total")),
    "place": (_place, ("place_of_supply", "cgst", "sgst", "igst")),
}


@pytest.mark.parametrize("layout", LAYOUTS[1:])
@pytest.mark.parametrize("what", PRINTED_WRONG)
def test_a_printed_contradiction_holds_all_its_fields(layout, what):
    change, fields = PRINTED_WRONG[what]
    print_, b, words, _ = page_of(layout, change)
    if what == "place" and not re.search("supply|POS", b):
        fields = fields[1:]                             # printed as "State Name & Code": without a label that says so, only Read A can tell what it is
    if what == "halves" and print_["cgst"] is None or print_[fields[0]] is None:
        pytest.skip("not on this bill")
    left = [n for n in fields if print_[n] is not None]
    fields = PRINTED_WRONG[what][1]
    bad = []
    for left_out in (None, *left):
        got = accepted(print_ | ({left_out: None} if left_out else {}), b, words)
        bad += [(n, "without", left_out) for n in fields if n in got]
    assert not bad


@pytest.mark.parametrize("rate", ["CGST @ 6%", "SGST @ 6%"], ids=["cgst", "sgst"])
def test_a_printed_rate_that_does_not_give_the_tax(rate):
    text = BILL.replace(rate[:6] + " 9%", rate)
    for left_out in (None, "total"):
        got = accepted(VALUES | ({left_out: None} if left_out else {}), text, drawn(text))
        assert not {"taxable_value", rate[:4].lower(), "total"} & set(got)


@pytest.mark.parametrize("layout", LAYOUTS)
def test_a_value_that_stands_nowhere_is_never_accepted(layout):
    print_, b, words, at = page_of(layout)
    bad = []
    for name, x in print_.items():
        if x is None:
            continue
        seen = drawn(BILL.replace(x, "", 1) if x != "90.00" else BILL.replace(f"{name.upper()} @ 9% 90.00", "")) if layout == "plain" else [w for i, w in enumerate(words) if i not in at.get(name, ())]
        if name == "place_of_supply" and any(state in w.text for w in seen for state in re.findall(r"[A-Z][a-z]{3,}", x)):
            continue                                    # the state is printed in an address too
        if layout != "plain" and (name not in at or x in " ".join(w.text for w in seen)):
            continue                                    # it is printed a second time
        if name in accepted(print_, b, seen):
            bad.append((name, x))
    assert not bad
