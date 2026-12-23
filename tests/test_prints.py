"""The silent errors of the review of 23 December 2026, one test for each finding. What the page prints decides, whatever Patram says."""
import json
from dataclasses import replace

import pytest
from PIL import Image

from evals.prompts import RECEIPT_A, RECEIPT_WORDS, receipt_crop
from evals.receipts import Receipts
from pakka.pipeline import Config, Pipeline, config_from, setup_of
from pakka.prompts import READ_B
from pakka.signals.document import other_document, second_document
from pakka.signals.layout import segments_from_transcript
from pakka.trust import Policy, default_policy
from pakka.types import GST_FIELDS, Status

from test_gate6 import BILL, SIGNAL, VALUES, B, Cut, Engine, Model, S
from test_pipeline import generation

PAGE = Image.new("RGB", (900, 1200), "white")
GATE = SIGNAL.with_mode("GATE")
SUM = {"taxable_value", "cgst", "sgst", "total"}


def rows(a=None, b=BILL, pages=None, crop=None, reader=None, config=Config(turn=False)):
    engines = [Engine(p) for p in (pages if pages is not None else (b, b))]
    return {r.name: r for r in Pipeline(reader or Model(VALUES | (a or {}), b, crop or {}), engines, SIGNAL, config).examine(PAGE).rows}


def taken(got, policy=SIGNAL):
    return {n for n, r in got.items() if policy.status(r) is Status.ACCEPT}


def test_the_plain_bill_passes():
    assert taken(rows()) == taken(rows(), GATE) == set(VALUES)


# ---------------------------------------------------------------------------------------- 1. an invented tax
@pytest.mark.parametrize("line", ["Freight 90.00", "", "SGST @ 9% 80.00"])
def test_a_tax_needs_a_place_of_its_own(line):
    """The CGST or the freight of 90.00 is no place for an SGST of 90.00, and the total is not proven by it."""
    page = BILL.replace("SGST @ 9% 90.00", line)
    got = rows(pages=(page, page), crop=dict(sgst="90.00"))
    assert "sgst" not in taken(got) and "total" not in taken(got, GATE)
    assert got["sgst"].after.signals["crop_same"] == got["sgst"].after.signals["proven"] == got["total"].after.signals["proven"] == 0


# ---------------------------------------------------------------------------------------- 2. Read A left the field out
@pytest.mark.parametrize("adopt", [True, False])
@pytest.mark.parametrize("line, fields", [("\nAmount in Words: Rupees One Thousand One Hundred Fifty Only", {"total", "amount_in_words"}),
                                          ("\nPlace of Supply: 29-Karnataka", {"cgst", "sgst", "supplier_gstin", "place_of_supply"})])
def test_a_printed_contradiction_counts_without_read_a(line, fields, adopt):
    assert not fields & taken(rows(b=BILL + line, config=Config(turn=False, adopt_crop=adopt)))


# ---------------------------------------------------------------------------------------- 3. the printed rate
def test_a_rate_that_does_not_give_the_tax():
    assert not {"cgst", "total", "taxable_value"} & taken(rows(b=BILL.replace("CGST @ 9%", "CGST @ 6%")))
    page = BILL.replace("@ 9%", "@ 6%")
    assert not SUM & taken(rows(b=page))
    assert not SUM & taken(rows(reader=Cut("\n".join(page.splitlines()[-4:])), pages=(page, page)))      # known from the lower part alone
    assert SUM <= taken(rows(b=BILL.replace("CGST @ 9% 90.00\nSGST @ 9% 90.00", "Freight 100.00\nCGST @ 9% 99.00\nSGST @ 9% 99.00").replace("1,180", "1,298"),
                             a=dict(cgst="99.00", sgst="99.00", total="1,298.00")))                      # freight may be taxed too


# ---------------------------------------------------------------------------------------- 4. corrections, 5. repairs
def test_a_printed_mistake_is_not_corrected():
    wrong = BILL.replace("1,180.00", "1,150.00")
    first = dict(total="1,150.00")
    got = rows(first, BILL, (wrong.replace("Grand Total", "Amount"), BILL), first)
    assert got["total"].after.value == "1,150.00" and "total" not in taken(got)
    got = rows(dict(invoice_no="AT/26/007"), BILL, (BILL.replace("AT/26/001", ""), BILL), dict(invoice_no="AT/26/007"))
    assert got["invoice_no"].after.value == "AT/26/007" and "invoice_no" not in taken(got)


def test_what_only_the_ocr_shows_frees_no_other_amount():
    wrong = BILL.replace("1,180.00", "1,150.00")
    got = rows(dict(total="1,150.00"), wrong, (wrong.replace("Grand Total", "Amount"), BILL))
    assert not SUM & taken(got)


# ---------------------------------------------------------------------------------------- 6. documents
@pytest.mark.parametrize("stamp", ["CANCELLED", "VOID", "रद्द"])
def test_a_lone_stamp(stamp):
    assert other_document(segments_from_transcript(BILL + "\n" + stamp)) == "cancelled bill" and not taken(rows(b=BILL + "\n" + stamp))


def test_an_engine_without_words_has_no_say():
    assert not taken(rows(pages=("CREDIT NOTE\n" + BILL, "")))


def test_two_whole_bills_on_one_page():
    other = BILL.replace("001", "009").replace("05/11/2026", "06/11/2026").replace("Kumar Stores", "BB Enterprises").replace(B, "27CCCXC1378C1ZM")
    assert second_document(segments_from_transcript(BILL + "\n\n" + other)) and not taken(rows(b=BILL + "\n\n" + other))


# ---------------------------------------------------------------------------------------- 7. amounts, 8. GSTIN
@pytest.mark.parametrize("seen", ["1,18,000", "11,180.00", "565", "1651", "1657", "651"])
def test_another_amount_in_both_engines(seen):
    b = BILL.replace("1,180.00", "Rs. 1,180.00") if seen == "11,180.00" else BILL
    page = BILL.replace("1,180.00", seen)
    assert "total" not in taken(rows(b=b, pages=(page, page), crop=dict(total="Rs. 1,180.00")))


def test_a_gstin_that_is_printed_wrong():
    page = BILL.replace(B, B.replace("5678", "5679"))
    assert "buyer_gstin" not in taken(rows(pages=(page, page)))


def test_read_b_stays_as_it_was_read():
    bad = B[:-1] + "B"
    got = rows(dict(buyer_gstin=bad), BILL.replace(B, bad), (BILL, ""), dict(buyer_gstin=B))["buyer_gstin"]
    assert got.after.signals["agree"] < 1 and got.after.signals["proven"] == 0


# ---------------------------------------------------------------------------------------- 9. and 15. labels
@pytest.mark.parametrize("name, label, other", [
    ("invoice_no", "Invoice No:", "Previous Invoice No:"), ("invoice_no", "Invoice No:", "Old Bill No.:"), ("invoice_date", "Invoice Date:", "Previous Invoice Date:"),
    ("invoice_date", "Invoice Date:", "पिछला बिल दिनांक:"), ("invoice_date", "Invoice Date:", "Date of Payment:")])
def test_the_number_and_date_of_another_bill(name, label, other):
    assert name not in taken(rows(b=BILL.replace(label, other)))


@pytest.mark.parametrize("label", ["Ship To", "Place of Delivery", "Consignee", "भेजने का पता", "State", "State Name & Code"])
def test_a_state_in_an_address_or_where_the_goods_go_is_not_the_place_of_supply(label):
    page = BILL.replace("Taxable", f"{label}: 27-Maharashtra\nTaxable")
    assert "place_of_supply" not in taken(rows(dict(place_of_supply="27-Maharashtra"), page))
    assert "place_of_supply" in taken(rows(dict(place_of_supply="27-Maharashtra"), page.replace(label, "Place of Supply")))


@pytest.mark.parametrize("name", ["invoice_no", "buyer_gstin", "invoice_date", "total"])
def test_a_value_that_no_engine_finds_on_a_page_they_read_well(name):
    page = BILL.replace(VALUES[name], "")
    assert name not in taken(rows(pages=(page, page)))


# ---------------------------------------------------------------------------------------- 10. signs, round-off, restated values
@pytest.mark.parametrize("pages", [(BILL, BILL + " Cr"), (BILL + " Cr", BILL), (BILL + " Cr",) * 2])
def test_cr_counts_in_every_order(pages):
    assert "total" not in taken(rows(pages=pages))


def test_a_printed_round_off_that_does_not_fit():
    page = BILL.replace("1,000.00", "1,000.10").replace("90.00", "90.01").replace("Grand", "Round Off -0.01\nGrand")
    assert "total" not in taken(rows(dict(taxable_value="1,000.10", cgst="90.01", sgst="90.01"), page))


@pytest.mark.parametrize("line, name", [("Revised Total 1,150.00", "total"), ("Correct Total: 1,150.00", "total"), ("Corrected: AT/26/007", "invoice_no")])
def test_the_page_corrects_itself(line, name):
    assert name not in taken(rows(b=BILL + "\n" + line))


# ---------------------------------------------------------------------------------------- 11. receipts
def receipt(text, **fields):
    class Reader:
        def generate(self, images, prompt, **k):
            if prompt in (RECEIPT_A, READ_B):
                return generation(json.dumps(dict.fromkeys(RECEIPT_WORDS) | fields) if prompt == RECEIPT_A else text)
            return generation(fields.get(next(n for n in RECEIPT_WORDS if prompt == receipt_crop(n))) or "null")
    return {r.name for r in Receipts(Reader(), [Engine(text), Engine(text)]).examine(PAGE, "r").rows if r.after.value and SIGNAL.status(r) is Status.ACCEPT}


@pytest.mark.parametrize("value", ["-50,000", "-Rp50,000", "- Rp. 50,000", "USD 50,000", "50,000 ribu", "50rb"])
def test_a_bare_figure_does_not_prove_another_amount(value):
    assert "total" not in receipt("TOTAL 50,000\nCASH 50,000", total=value, cash_paid="50,000")
    assert receipt("TOTAL 50,000\nCASH 50,000", total="Rp 50,000", cash_paid="50,000") == {"total", "cash_paid"}


@pytest.mark.parametrize("how", ["PAID BY UPI", "PAYMENT QRIS", "BAYAR GOPAY", "NON TUNAI", "NON CASH", "PAYMENT NON-TUNAI"])
def test_a_payment_by_phone_is_no_cash(how):
    assert receipt(f"GRAND TOTAL 50,000\n{how} 50,000", total="50,000", cash_paid="50,000") == {"total"}


@pytest.mark.parametrize("minus", ["-50,000", "-Rp50,000", "- Rp 50,000"])
def test_a_printed_minus_stays_a_minus(minus):
    assert not receipt(f"TOTAL {minus}\nCASH {minus}", total="50,000", cash_paid="50,000")


# ---------------------------------------------------------------------------------------- 12. the configuration belongs to the policy
class Broken:
    def words(self, image):
        return None


def test_a_certificate_holds_only_for_the_measured_configuration(tmp_path):
    engines, config = [Engine(BILL), Engine(BILL)], Config(turn=False)
    good = replace(SIGNAL, certified=True, note="certified", setup=setup_of(config, engines))
    good.save(tmp_path / "p.json")
    good = Policy.load(tmp_path / "p.json")
    assert config_from(good.setup, today=config.today) == config

    def run(policy, engines=engines, config=config):
        pipe = Pipeline(Model(VALUES, BILL, {}), engines, policy, config)
        return pipe.policy, pipe.run(PAGE)

    policy, doc = run(good)
    assert policy.certified and doc.certified
    for policy, doc in (run(good, config=replace(config, adopt_crop=False)), run(good, engines[:1]), run(replace(good, setup=None)), run(good.with_mode("GATE"))):
        assert not policy.certified and policy.certificate is None and policy.note.startswith("not certified") and not doc.certified
    policy, doc = run(replace(good, setup=setup_of(config, [Engine(BILL), Broken()])), [Engine(BILL), Broken()])      # an engine that does not run on this page
    assert policy.certified and not doc.certified and "ocr_missing" in doc.flags


# ---------------------------------------------------------------------------------------- 13. odd input
@pytest.mark.parametrize("size", [(1, 1), (1, 50), (4, 3), (1200, 20)])
def test_an_image_of_a_few_pixels_goes_to_a_person(size):
    doc = Pipeline(Model(VALUES, BILL, {}), [Engine(""), Engine("")], SIGNAL).run(Image.new("RGB", size))
    assert [f.name for f in doc.fields] == list(GST_FIELDS) and all(f.status is Status.REVIEW and "too small" in " ".join(f.reasons) for f in doc.fields)


@pytest.mark.parametrize("engines", [[], [Engine("")], [Engine(""), Engine("")], [Broken()]])
def test_nothing_is_accepted_without_a_second_source(engines):
    assert not {f.name for f in Pipeline(Model(VALUES, "", {}), engines, SIGNAL).run(PAGE).fields if f.status is Status.ACCEPT}


# ---------------------------------------------------------------------------------------- 14. figures and words disagree in print
@pytest.mark.parametrize("policy", [SIGNAL, GATE])
def test_figures_and_words_that_disagree_in_print(policy):
    words = "Rupees One Thousand One Hundred Fifty Only"
    assert not {"total", "amount_in_words"} & taken(rows(dict(amount_in_words=words), BILL + "\nAmount in Words: " + words), policy)


# ---------------------------------------------------------------------------------------- the second re-check
def both_orders(one, two):
    return [(pages, Config(turn=False, adopt_crop=adopt)) for pages in ((one, two), (two, one)) for adopt in (False, True)]


@pytest.mark.parametrize("line, net", [("Less Discount 30", "1,150.00"), ("Add Freight 8", "1,188.00"), ("Shipping Charges 45", "1,225.00")])
def test_a_whole_rupee_line_is_not_repaired_away(line, net):
    """Read B overlooked the line and read the total that would fit without it, and so did one engine; the other joined label and figure."""
    page = BILL.replace("Grand Total 1,180.00", f"{line}\nGrand Total {net}")
    joined, other = page.replace("Grand Total ", "Grand Total"), page.replace(net, "1,180.00")
    for pages, config in both_orders(joined, other):
        got = rows(dict(total=net), BILL, pages, config=config)["total"]
        assert got.after.value == net
    for pages, config in both_orders(page, other):
        assert "total" not in taken(rows(b=BILL, pages=pages, config=config))


@pytest.mark.parametrize("name, wrong", [("invoice_no", "AT/26/007"), ("invoice_date", "06/11/2026")])
def test_a_number_is_corrected_only_with_read_b(name, wrong):
    for pages, config in both_orders(BILL.replace(VALUES[name], ""), BILL.replace(VALUES[name], wrong)):
        assert rows(b=BILL, pages=pages, crop={name: wrong}, config=config)[name].after.value == VALUES[name]


def test_the_corrected_total_may_stand_below_its_label():
    text = BILL + "\nRevised Total\n1,150.00"
    assert "total" not in taken(rows(b=text)) and "total" in taken(rows(b=BILL + "\nThis bill is correct\n1."))


def test_a_gstin_that_every_engine_shows_too_short():
    assert "supplier_gstin" not in taken(rows(b=BILL, pages=(BILL.replace(S, S[:-1]),) * 2))


def test_a_crop_that_repeats_the_first_reading_stops_a_repair_unless_every_engine_shows_the_other():
    a = dict(total="1,150.00")
    assert rows(a, crop={"total": "1,150.00"})["total"].after.value == "1,180.00"                      # both engines and Read B
    gone = BILL.replace("Grand Total 1,180.00", "Grand Total")
    for pages, config in both_orders(BILL, gone):
        assert rows(a, pages=pages, crop={"total": "1,150.00"}, config=config)["total"].after.value == "1,150.00"
