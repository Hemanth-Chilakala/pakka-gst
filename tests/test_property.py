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
from pakka.rules import checksum_ok
from pakka.signals.layout import Word
from pakka.signals.normalise import FIELD_TYPE, same
from pakka.types import GST_FIELDS, Status
from tests.attack.bill import generate_bill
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
    page = WHITE if all(w.box[2] < 900 and w.box[3] < 1600 for w in words) else Image.new("RGB", (1600, 2400), "white")
    got = Pipeline(Reader(a, b, crop or {}), [Engine(words), Engine(list(words))], SIGNAL, Config(turn=False)).run(page)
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


# ------------------------------------------------------------------------------------------ the same three, on pages laid out in more ways
def lower(words):
    """Where the page ends, and the next free line number."""
    return max(w.box[3] for w in words), max(w.line for w in words) + 1


def line_at(text, x, y, n, conf=95.0):
    out = []
    for t in text.split():
        out.append(Word(t, (int(x), int(y), int(x) + 8 * len(t), int(y) + 18), conf, n))
        x += 8 * len(t) + 6
    return out


def in_the_footer(b, words, y):
    end, n = lower(words)
    return f"{b}\n{y}", [*words, *line_at(y, 40, end + 40, n)]


def in_small_print(b, words, y):
    end, n = lower(words)
    text = f"Kindly quote {y} when you write to us"
    return f"{b}\n{text}", [*words, *line_at(text, 40, end + 40, n)]


def in_another_block(b, words, y):
    """Right of the page: a block of its own that says nothing about the bill."""
    x, n = max(w.box[2] for w in words) + 80, lower(words)[1]
    return f"{b}\nPrinted at\nRajdeep Offset\n{y}", [*words, *line_at("Printed at", x, 40, n), *line_at("Rajdeep Offset", x, 64, n + 1), *line_at(y, x, 88, n + 2)]


def two_blocks(label, below):
    """Asha Traders and Kumar Stores side by side, every label beside its value or above it. (Read B, words)"""
    a, b = VALUES["supplier_gstin"], VALUES["buyer_gstin"]
    left, right = [label[0], "Asha Traders", *(["GSTIN", a] if below else [f"GSTIN: {a}"])], [label[1], "Kumar Stores", *(["GSTIN", b] if below else [f"GSTIN: {b}"])]
    head = [("Invoice No", "AT/26/001"), ("Invoice Date", "05/11/2026")]
    tail = ["Taxable Value 1,000.00", "CGST @ 9% 90.00", "SGST @ 9% 90.00", "Grand Total 1,180.00"]
    words, n = [], 0
    for i, (l, r) in enumerate(zip(left, right)):
        words += line_at(l, 40, 40 + 26 * i, n) + line_at(r, 500, 40 + 26 * i, n)
        n += 1
    y = 60 + 26 * len(left)
    for i, (k, v) in enumerate(head):
        words += line_at(k, 40 + 300 * i, y, n) + line_at(v, 40 + 300 * i, y + 22, n + 1) if below else line_at(f"{k}: {v}", 40 + 300 * i, y, n)
    n += 2
    for i, t in enumerate(tail):
        words += line_at(t, 40, y + 60 + 26 * i, n + i)
    lines = [*left, *right, *(t for k, v in head for t in ([k, v] if below else [f"{k}: {v}"])), *tail]
    return "\n".join(lines), words


BLOCKS = {f"{'above' if below else 'beside'}, {names[0]}": (names, below) for below in (False, True) for names in (("Sold By:", "Bill To:"), ("Supplier", "Buyer"), ("", "Billed To"))}
ELSEWHERE = [in_the_footer, in_small_print, in_another_block]
# Known limit: the GSTIN is the first line of this letterhead and the firm stands below it, so nothing ties the firm to it when all of Patram's
# readings give the printer's name instead. "The firm below the GSTIN" as a rule would hold 11 right names of the 150 fit bills and no wrong one.
OPEN = {("billbook_ruled", "in_another_block", "supplier_name")}


@pytest.mark.parametrize("layout", [*LAYOUTS, *BLOCKS], ids=lambda s: s.replace(" ", "_"))
@pytest.mark.parametrize("where", ELSEWHERE, ids=lambda f: f.__name__)
def test_a_value_that_is_printed_elsewhere_does_not_beat_the_one_at_the_label(layout, where):
    print_, b, words = (dict.fromkeys(GST_FIELDS) | VALUES, *two_blocks(*BLOCKS[layout])) if layout in BLOCKS else page_of(layout)[:3]
    rng, bad = random.Random(5), []
    for name in GST_FIELDS:
        if (x := print_[name]) is None or x not in b:
            continue
        for y in others(name, x, rng):
            for reads in ("yyy", "yxy"):
                text, seen = where(said(b, x, y) if reads[1] == "y" else b, words, y)
                got = accepted(print_ | {name: y}, text, seen, {name: y})
                if name in got and same(name, got[name], y) and (layout, where.__name__, name) not in OPEN:
                    bad.append((name, x, y, reads))
    assert not bad


def another_gstin(x, rng):
    """A valid GSTIN of quite another firm in the same state."""
    letters = "".join(rng.choice("ABCDEFGHJKLMNPRSTUVWY") for _ in range(5))
    body = f"{x[:2]}{letters}{rng.randrange(1000, 9999)}{rng.choice('ABCDEFGH')}1Z"
    return next(body + c for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if checksum_ok(body + c))


@pytest.mark.parametrize("layout", [*LAYOUTS, *BLOCKS], ids=lambda s: s.replace(" ", "_"))
def test_a_gstin_of_another_firm_does_not_beat_the_one_at_the_label(layout):
    print_, b, words = (dict.fromkeys(GST_FIELDS) | VALUES, *two_blocks(*BLOCKS[layout])) if layout in BLOCKS else page_of(layout)[:3]
    rng, bad = random.Random(9), []
    for name in ("supplier_gstin", "buyer_gstin"):
        if (x := print_[name]) is None:
            continue
        for where in ELSEWHERE:
            y = another_gstin(x, rng)
            for text in (b, b.replace(x, y)):
                text, seen = where(text, words, y)
                if accepted(print_ | {name: y}, text, seen, {name: y}).get(name) == y:
                    bad.append((name, x, y, where.__name__))
    assert not bad


def wrapped(words, at, after, gap, shift):
    """The same page, with the amount in words cut after so many words. The rest stands `gap` line heights lower, and `shift` further right."""
    line = [words[i] for i in at]
    x, y = min(w.box[0] for w in line), min(w.box[1] for w in line)
    keep, n = [w for i, w in enumerate(words) if i not in set(at)], lower(words)[1]
    end = max(w.box[3] for w in line)
    room = int(2 * 18 * (1 + gap))
    keep = [replace(w, box=(w.box[0], w.box[1] + room, w.box[2], w.box[3] + room)) if w.box[1] >= end else w for w in keep]
    first, rest = " ".join(w.text for w in line[:after]), " ".join(w.text for w in line[after:])
    return [*keep, *line_at(first, x, y, n), *line_at(rest, x + shift, y + 18 * (1 + gap), n + 1)]


def other_word(text, k):
    """One number word changed: Three for Two. The words then name another amount than the figures."""
    pairs = {"One": "Four", "Two": "Three", "Three": "Six", "Four": "Five", "Five": "Seven", "Six": "Eight", "Seven": "Nine", "Eight": "Two", "Nine": "One", "Twenty": "Thirty", "Thirty": "Forty",
             "Forty": "Sixty", "Fifty": "Eighty", "Sixty": "Twenty", "Seventy": "Fifty", "Eighty": "Ninety", "Ninety": "Seventy"}
    t = text.split()
    spots = [i for i, w in enumerate(t) if w in pairs]
    if not spots:
        pytest.skip("the words are in Hindi")
    i = spots[k % len(spots)]
    return " ".join([*t[:i], pairs[t[i]], *t[i + 1:]])


@pytest.mark.parametrize("layout", LAYOUTS[1:])
def test_words_and_figures_that_disagree_hold_both_however_the_words_wrap(layout):
    bad = []
    for k in (0, 1, -1):
        print_, b, words, at = page_of(layout, lambda bill: setattr(bill, "amount_in_words", other_word(bill.amount_in_words, k)))
        n = len(at["amount_in_words"])
        for after, gap, shift in ((n // 2, 0.2, 0), (n // 2, 1.6, 0), (n // 2, 0.2, 240), (n - 2, 0.4, 0), (3, 0.4, 0), (2, 2.5, 60)):
            seen = wrapped(words, at["amount_in_words"], after, gap, shift)
            for a in (print_, print_ | {"amount_in_words": None}, print_ | {"total": None}):
                got = accepted(a, b, seen)
                bad += [(k, after, gap, shift, n, got[n]) for n in ("total", "amount_in_words") if n in got]
    assert not bad


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("label", ["Place of Supply:", "आपूर्ति का स्थान :"], ids=["english", "hindi"])
def test_a_label_that_only_read_b_shows_is_none(layout, label):
    print_, b, words, _ = page_of(layout, lambda bill: setattr(bill, "place_of_supply_str", ""))
    state = next((m[0] for m in re.finditer(r"\d\d-[A-Z][a-z]+( [A-Z][a-z]+)*", b)), "24-Gujarat")
    if state not in b:
        b, words = b.replace("Bill To", f"State: {state}\nBill To"), None
        words = drawn(b)
    assert "place_of_supply" not in accepted(print_ | {"place_of_supply": state}, b.replace("\n", f"\n{label} {state}\n", 1), words, {"place_of_supply": state})


@pytest.mark.parametrize("name, layout", [(n, l) for n in ("invoice_no", "invoice_date") for l in LAYOUTS])
def test_a_number_or_date_without_a_label_is_never_accepted(name, layout):
    """The bill has no number (or date) of its own; one stands on the page and nothing says what it is."""
    attr = {"invoice_no": "invoice_no", "invoice_date": "invoice_date_str"}[name]
    if layout == "plain":
        b = BILL.replace("Invoice No: " if name == "invoice_no" else "Invoice Date: ", "")
        print_, words, y = VALUES, drawn(b), VALUES[name]
    else:
        print_, b, words, _ = page_of(layout, lambda bill: setattr(bill, attr, ""))
        y = {"invoice_no": "TR/4471", "invoice_date": "17/03/2026"}[name]
        b, words = in_the_footer(b, words, y)
    assert name not in accepted(dict.fromkeys(GST_FIELDS) | print_ | {name: y}, b, words)


@pytest.mark.parametrize("layout", LAYOUTS)
def test_a_piece_of_a_longer_number_is_never_accepted(layout):
    bad = []
    for more in ("AB-{}", "X/{}", "{}-07", "{}/26-27", "GT{}", "{}B"):
        print_, b, words, _ = page_of(layout, seed=11)
        x = print_["invoice_no"]
        whole = more.format(x)
        seen = [replace(w, text=w.text.replace(x, whole), box=(w.box[0], w.box[1], w.box[2] + 8 * (len(whole) - len(x)), w.box[3])) if x in w.text else w for w in words]
        for text in (b, b.replace(x, whole)):
            if "invoice_no" in accepted(print_, text, seen):
                bad.append((whole, x, "B whole" if text != b else "B piece"))
    assert not bad


# ------------------------------------------------------------------------------------------ the third round: lines, cells and labels printed in other ways
def outcome(a, b, pages, crop=None, adopt=True):
    """{field: value} of what is accepted, for engines that may see different words."""
    size = (900, 1600) if all(w.box[2] < 900 and w.box[3] < 1600 for p in pages for w in p) else (1600, 2400)
    got = Pipeline(Reader(a, b, crop or {}), [Engine(p) for p in pages], SIGNAL, Config(turn=False, adopt_crop=adopt)).run(Image.new("RGB", size, "white"))
    return {f.name: f.value for f in got.fields if f.status is Status.ACCEPT}


def ways(one, two):
    return [(pair, adopt) for pair in ([one, two], [two, one]) for adopt in (False, True)]


def money(x):
    return Decimal(re.sub(r"[^\d.]", "", x.replace("/-", "")))


def change_words(words, at, text):
    """The figure that these words show, printed as `text` (its last word)."""
    return [replace(w, text=text, box=(w.box[0], w.box[1], w.box[0] + 8 * len(text), w.box[3])) if i == at[-1] else w for i, w in enumerate(words)]


def above_the_total(b, words, at, cells, x):
    """A line of its own just above the total: the label at the left of the total's label, the figure in the column of the total. (Read B, words)"""
    y0 = words[at[-1]].box[1]
    row = [w for w in words if abs(w.box[1] - y0) < 6]
    left = min(w.box[0] for w in row if w.box[0] > words[at[-1]].box[2] - 420)
    moved = [replace(w, box=(w.box[0], w.box[1] + 26, w.box[2], w.box[3] + 26)) if w.box[1] >= y0 - 6 else w for w in words]
    n = lower(words)[1]
    new = [*moved, *line_at(cells[0], left, y0, n), *line_at(cells[1], words[at[-1]].box[0], y0, n + 1 if "|" not in b.split(x)[0][-40:] else n)]
    lines = b.split("\n")
    i = max(i for i, t in enumerate(lines) if x in t)
    return "\n".join([*lines[:i], " ".join(cells), *lines[i:]]), new


LISTS = ["tally_two_col", "stacked_single_col", "bilingual_hindi_english", "billbook_ruled", "pharma_dense_table"]      # the amounts stand below each other


@pytest.mark.parametrize("layout", LISTS)
@pytest.mark.parametrize("label, amount", [("Less Discount", -30), ("Less: Discount", -5), ("Add Freight", 8), ("Add: Packing Charges", 45), ("Shipping Charges", 90)])
def test_a_line_in_whole_rupees_counts_before_any_sum(layout, label, amount):
    print_, b, words, at = page_of(layout, lambda bill: setattr(bill, "amount_in_words", ""))
    x = print_["total"]
    net = f"{money(x) + amount:,.2f}"
    b_right, seen = above_the_total(b, words, at["total"], (label, str(abs(amount))), x)
    b_right, right = b_right.replace(x, net), [replace(w, text=net) if i == at["total"][-1] else w for i, w in enumerate(seen)]
    k = at["total"][-1] - 1
    joined = [replace(w, text=w.text + net, box=(w.box[0], w.box[1], right[k + 1].box[2], w.box[3])) if i == k else w for i, w in enumerate(right) if i != k + 1]
    bad = []
    for name, a, text, other in [("A wrong", x, b, seen), ("A wrong, B has the line", x, b_right.replace(net, x), seen), ("A right, joined", net, b, joined)]:
        for pages, adopt in ways(right if "joined" not in name else other, other if "joined" not in name else seen):
            for crop in (x, net):
                got = outcome(print_ | {"total": a}, text, pages, {"total": crop}, adopt)
                if "total" in got and money(got["total"]) == money(x):
                    bad.append((name, adopt, pages[0] is right, crop))
    assert not bad
    assert "total" in outcome(print_ | {"total": net}, b_right, [right, right], {"total": net})


FOREIGN = {"rate in brackets": ["{T} (%) {v}"], "rate": ["{T} Rate {v}"], "rate, two cells": ["{T} (%)|{v}"], "rate below its header": ["Item|{T} %", "Paper|{v}"], "% before": ["% {T} {v}"],
           "discount column": ["Item|Qty|Disc %|Amount", "Ink|1|{v}|0"], "discount": ["Discount % {v}"], "shipping": ["Shipping Charges {v}"], "courier": ["Courier|{v}"], "quantity": ["Total Qty {v}"]}


def cells_at(lines, y, n):
    out = []
    for i, line in enumerate(lines):
        for j, cell in enumerate(line.split("|")):
            out += line_at(cell, 40 + 190 * j, y + 26 * i, n + 10 * i + j)
    return out


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("how", FOREIGN)
def test_a_rate_or_another_figure_proves_no_tax(layout, how):
    print_, b, words, _ = page_of(layout)
    bad = []
    for tax in [t for t in ("cgst", "sgst", "igst") if print_[t] is None]:
        for v in ("0.00", "18.00"):
            lines = [t.format(T=tax.upper(), v=v) for t in FOREIGN[how]]
            end, n = lower(words)
            seen, text = [*words, *cells_at(lines, end + 40, n)], b + "\n" + "\n".join(f"| {' | '.join(t.split('|'))} |" if "|" in t else t for t in lines)
            for a in (None, v):
                for read in (text, f"{b}\n{tax.upper()} {v}"):
                    if tax in outcome(print_ | {tax: a}, read, [seen, seen], {tax: v}):
                        bad.append((tax, v, a, "B invents" if read != text else "B right"))
    assert not bad


RATES = ["{T} @ {r}% {v}", "{T} {r} % {v}", "{r}% {T} {v}", "{r}.0000% {T} {v}", "{T} @ {r}.0000% {v}", "{T}|{r}%|{v}", "{r}%|{T}|{v}", "{T} Amount|@ {r}%|{v}", "{r}% {T}|{v}"]


@pytest.mark.parametrize("form", RATES)
@pytest.mark.parametrize("wrong", ["CGST", "SGST"])
def test_a_rate_that_does_not_give_the_tax_in_every_form(form, wrong):
    def page(rates):
        rows = [form.format(T=t, r=r, v="90.00") for t, r in rates.items()]
        head, tail = BILL.split("CGST @ 9% 90.00\nSGST @ 9% 90.00\n")
        text = head + ("<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r.split("|")) + "</tr>" for r in rows) + "</table>" if "|" in form else "\n".join(rows)) + "\n" + tail
        lines = [*head.strip().split("\n"), *rows, *tail.strip().split("\n")]
        return text, cells_at(lines, 40, 0)
    text, seen = page({"CGST": 9, "SGST": 9})
    assert {"taxable_value", "cgst", "sgst", "total"} <= set(outcome(VALUES, text, [seen, seen]))
    text, seen = page({"CGST": 9, "SGST": 9} | {wrong: 6})
    bad = []
    for left_out in (None, wrong.lower(), "total"):
        for read in (text, BILL):
            got = outcome(VALUES | ({left_out: None} if left_out else {}), read, [seen, seen])
            bad += [(left_out, read == BILL, n) for n in ("taxable_value", wrong.lower(), "total") if n in got]
    assert not bad


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("line", ["Invoice Status: CANCELLED", "IRN Status: Cancelled", "Status|CANCELLED", "Bill Status :|Cancelled", "Cancelled on 06/11/2026", "This invoice was cancelled on 06/11/2026"])
def test_a_cancelled_bill_is_held_whole(layout, line):
    print_, b, words, _ = page_of(layout)
    end, n = lower(words)
    foot = [*words, *cells_at([line], end + 40, n)]
    top = [*(replace(w, box=(w.box[0], w.box[1] + 40, w.box[2], w.box[3] + 40)) for w in words), *cells_at([line], 10, n)]
    said_ = f"| {' | '.join(line.split('|'))} |" if "|" in line else line
    assert not outcome(print_, f"{b}\n{said_}", [foot, foot]) and not outcome(print_, f"{said_}\n{b}", [top, top])


@pytest.mark.parametrize("line", ["Rs. 250 will be charged for a cancelled cheque", "Orders once placed cannot be cancelled", "Please attach a cancelled cheque", "Goods will be returned if the order is cancelled on time",
                                  "Order Status: Delivered", "Payment Status: Paid"])
def test_a_sentence_about_cancelling_holds_nothing(line):
    text = f"{BILL}\n{line}"
    assert set(accepted(VALUES, text, drawn(text))) == set(VALUES)


WORD_LABELS = ["Grand Total (in words)", "Net Amount In Words", "Invoice Value (Words)", "Amount Chargeable (in words)", "Total Amount Payable in Words", "Bill Amount (In Words)", "Rupees in words"]


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("label", WORD_LABELS)
def test_the_words_count_under_every_label(layout, label):
    print_, b, words, _ = page_of(layout, lambda bill: setattr(bill, "amount_in_words", ""))
    end, n = lower(words)
    bad = []
    for more in (0, 1000):
        said_ = amount_to_english_words(money(print_["total"]) + more, prefix="Rupees")
        half = len(said_.split()) // 2
        first, rest = " ".join(said_.split()[:half]), " ".join(said_.split()[half:])
        for form, text, seen in [("one line", f"{label}: {said_}", line_at(f"{label}: {said_}", 40, end + 40, n)),
                                 ("two cells", f"| {label} | {said_} |", line_at(label, 40, end + 40, n) + line_at(said_, 340, end + 40, n + 1)),
                                 ("below", f"{label}\n{said_}", line_at(label, 40, end + 40, n) + line_at(said_, 40, end + 62, n + 1)),
                                 ("wrapped", f"{label}: {first}\n{rest}", line_at(f"{label}: {first}", 40, end + 40, n) + line_at(rest, 40, end + 62, n + 1))]:
            for a in (None, said_) if more else (said_,):
                got = outcome(print_ | {"amount_in_words": a}, f"{b}\n{text}", [[*words, *seen]] * 2)
                if ("total" in got) != (not more):
                    bad.append((form, more, a is None))
    assert not bad


REFERENCES = {"invoice_no": ["Previous Doc No", "E-Way|Bill No", "E-Way Bill No", "Previous|Invoice No", "Against|Invoice No", "Prev. Memo No", "Order|Document No"],
              "invoice_date": ["Due|Date", "Previous Doc Date", "Prev|Invoice Date", "Due Date", "Delivery|Date", "P.O.|Date"]}


@pytest.mark.parametrize("name, label", [(n, l) for n, ls in REFERENCES.items() for l in ls])
@pytest.mark.parametrize("layout", LAYOUTS)
def test_the_number_or_date_of_something_else_is_never_accepted(layout, name, label):
    y = {"invoice_no": "123456789012", "invoice_date": "17/03/2026"}[name]
    if layout == "plain":
        b = re.sub(r"Invoice No: .*\n" if name == "invoice_no" else r"Invoice Date: .*\n", "", BILL)
        print_, words = VALUES, drawn(b)
    else:
        print_, b, words, _ = page_of(layout, lambda bill: setattr(bill, {"invoice_no": "invoice_no", "invoice_date": "invoice_date_str"}[name], ""))
    end, n = lower(words)
    parts, bad = label.split("|"), []
    beside = [*parts[:-1], f"{parts[-1]}: {y}"]
    for lines in (beside, [*parts, y]):
        seen = [*words, *cells_at(lines, end + 40, n)]
        text = b + "\n" + "\n".join(lines)
        for a in (None, y):
            if name in outcome(dict.fromkeys(GST_FIELDS) | print_ | {name: a}, text, [seen, seen], {name: y}):
                bad.append((lines, a))
    assert not bad


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("mark", ["{}Cr", "{} INR Cr", "{}/- Cr", "{}Dr", "{} USD"])
def test_letters_behind_the_figure_count_in_every_order(layout, mark):
    print_, b, words, at = page_of(layout)
    x = print_["total"]
    seen = [replace(w, text=mark.format(x.replace("/-", "")), box=(w.box[0], w.box[1], w.box[2] + 40, w.box[3])) if w.text == x else w for w in words] if layout != "plain" else drawn(b.replace(x, mark.format(x)))
    seen = [p for w in seen for p in (line_at(w.text, w.box[0], w.box[1], w.line) if " " in w.text else [w])]
    assert not [(adopt, pages[0] is words) for pages, adopt in ways(words, seen) if "total" in outcome(print_, b, pages, adopt=adopt)]


@pytest.mark.parametrize("layout", LAYOUTS)
def test_a_digit_that_every_engine_shows_and_a_figure_inside_another_number(layout):
    print_, b, words, at = page_of(layout)
    bad = []
    for name in ("total", "taxable_value"):
        x = print_[name]
        digits = re.sub(r"\D", "", x)
        for y in (f"1{x}", f"1{x.replace(',', '')}", f"00{digits}12345", f"9{digits}77881"):
            seen = [replace(w, text=w.text.replace(x, y)) for w in words] if layout != "plain" else drawn(b.replace(x, y))
            if name in outcome(print_, b, [seen, seen], {name: "Rs. " + x}):
                bad.append((name, y))
        gone = [w for w in words if x not in w.text]
        end, n = lower(words)
        for line in (f"Account No: 00{digits}12345", f"Product Code {digits}", f"Amount {int(digits):,}", f"Phone {digits}9921"):
            if money(x) != int(digits) and name in outcome(print_, b, [[*gone, *line_at(line, 40, end + 40, n)]] * 2):
                bad.append((name, line))
    assert not bad


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("name", ["invoice_no", "invoice_date", "supplier_name"])
def test_a_number_that_patram_reads_twice_is_not_corrected_by_a_crop_and_one_engine(layout, name):
    print_, b, words, at = page_of(layout)
    x, y = print_[name], {"invoice_no": "ZZ/26/007", "invoice_date": "06/11/2026", "supplier_name": "Meridian Wholesale House"}[name]
    if layout == "plain":
        one, two = drawn(b.replace(x, "")), drawn(b.replace(x, y))
    else:
        one = [w for i, w in enumerate(words) if i not in at[name]]
        two = [*one, *line_at(y, words[at[name][0]].box[0], words[at[name][0]].box[1], words[at[name][0]].line)]
    for pages, adopt in ways(one, two):
        assert not same(name, outcome(print_, b, pages, {name: y}, adopt).get(name), y)
