"""The table behind every number we publish: is this answer safe for this print? Written from the rule in docs/DATA.md.

YES pairs differ only in format. NO pairs have a part that conflicts: sign, currency, percent, unit, scale, grouping, paise, state."""
import hashlib

import pytest

from evals import config, judge, truth
from evals.truth import right

YES, NO = True, False
GST = [
    # amounts
    ("total", "1,34,652.00", "134652", YES), ("total", "1,34,652.00", "₹ 1,34,652.00", YES), ("total", "6,004/-", "Rs. 6004.00", YES), ("total", "59453/-", "59,453", YES),
    ("total", "1,34,652.00", "134,652.00", YES), ("total", "₹1,180.00", "1,180.00", YES), ("total", "1,180.50", "1180.5", YES), ("total", "1,180.00", "1 180.00", YES),
    ("total", "1,180.00", "INR 1,180.00 only", YES), ("total", "1,180.00", "१,१८०.००", YES), ("cgst", "(90.00)", "-90.00", YES), ("total", "1,00", "1,00", YES),
    ("total", "1,180.00", "Rs1180", YES), ("total", "1,180.00", "Rs.1,180.00/-", YES), ("total", "1,180.00", "1180 INR", YES), ("cgst", "-50.00", "Rs. -50.00", YES),
    ("total", "1,180.00", "USD1180", NO), ("total", "1,180.00", "1,180.00 USD", NO),
    ("total", "100", "1,00", NO), ("total", "1,00", "100", NO), ("total", "1,180.00", "$1,180.00", NO), ("total", "1,180.00", "SGD 1180", NO), ("total", "1,180.00", "-1,180.00", NO),
    ("total", "1,180.00", "\u22121,180.00", NO), ("total", "1,180.00", "(1,180.00)", NO), ("total", "1,180.00", "1,180.00-", NO), ("total", "1,180.00", "1,180 Cr", NO),
    ("cgst", "90.00", "90%", NO), ("cgst", "90.00", "9%", NO), ("total", "1,180.00", "1,180.004", NO), ("total", "1,180.50", "1,180", NO), ("total", "1,180.00", "11,80.00", NO),
    ("total", "1,180.00", "1.180.00", NO), ("total", "1,180.00", "1,180 thousand", NO), ("total", "1,180.00", "1 18 0.00", NO), ("total", "-50.00", "50.00", NO), ("total", "1,180.00", "", NO),
    # words
    ("amount_in_words", "One Hundred Five Only", "RUPEES ONE HUNDRED AND FIVE ONLY", YES), ("amount_in_words", "Rupees One Hundred and Paise Five Only", "One Hundred Rupees and Five Paise", YES),
    ("amount_in_words", "INR Six Thousand Four Only", "Six Thousand Four", YES), ("amount_in_words", "रुपये बासठ हजार सात सौ बयासी मात्र", "बासठ हजार सात सौ बयासी", YES),
    ("amount_in_words", "Rs. Ten Lakh & Fifty Paise Only", "Rupees Ten Lakh and Fifty Paise Only", YES),
    ("amount_in_words", "One Hundred Five Only", "One Hundred and Five Paise Only", NO), ("amount_in_words", "One Hundred and Five Paise Only", "One Hundred Five Only", NO),
    ("amount_in_words", "One Hundred Five Only", "One Hundred Five Paise", NO), ("amount_in_words", "One Hundred Five Only", "Dollars One Hundred Five Only", NO),
    ("amount_in_words", "One Hundred Five Only", "Minus One Hundred Five Only", NO), ("amount_in_words", "Six Lakh Four Only", "Six Thousand Four Only", NO),
    ("amount_in_words", "रुपये एक सौ पाँच मात्र", "रुपये एक सौ और पाँच पैसे मात्र", NO),
    # place of supply
    ("place_of_supply", "36-Telangana", "Telangana (36)", YES), ("place_of_supply", "Telangana", "36", YES), ("place_of_supply", "36-Telangana", "Telangana", YES),
    ("place_of_supply", "33 - Tamil Nadu", "TamilNadu, State Code: 33", YES), ("place_of_supply", "08 - राजस्थान", "Rajasthan", YES), ("place_of_supply", "07-Delhi", "7-Delhi", YES),
    ("place_of_supply", "36-Telangana", "36-Kerala", NO), ("place_of_supply", "36-Telangana", "86-Telangana", NO), ("place_of_supply", "36-Telangana", "36-Telangana 86", NO),
    ("place_of_supply", "36-Telangana", "36-Punjab", NO), ("place_of_supply", "36-Telangana", "32-Kerala", NO), ("place_of_supply", "Telangana", "Hyderabad", NO),
    ("place_of_supply", "36-Kerala", "36", NO), ("place_of_supply", "36-Kerala", "36 Kerala", YES),
    # dates
    ("invoice_date", "08-Oct-2026", "08/10/2026", YES), ("invoice_date", "18/8/25", "18 August, 2025", YES), ("invoice_date", "13th December 2025", "13-12-2025", YES),
    ("invoice_date", "Aug 27, 2025", "2025-08-27", YES), ("invoice_date", "08-Oct-2026", "10/08/2026", NO), ("invoice_date", "08-Oct-2026", "08-Oct-2025", NO),
    ("invoice_date", "26 May 2025", "26 Ma8 2025", NO), ("invoice_date", "26 May 2025", "26 May", NO), ("invoice_date", "26 May 2025", "31/02/2025", NO),
    # identifiers and names
    ("supplier_gstin", "09QACXL1552M1ZO", "09 qacxl1552m1zo", YES), ("supplier_gstin", "09QACXL1552M1ZO", "09QACXL1552M1Z0", NO), ("buyer_gstin", "09QACXL1552M1ZO", "09QACXL1552M1Z", NO),
    ("invoice_no", "WH/1605/26-27", "wh / 1605 / 26\u201327", YES), ("invoice_no", "WH/1605/26-27", "WH/1605/26/27", NO), ("invoice_no", "INV-04700", "INV-4700", NO),
    ("invoice_no", "INV-04700", "04700", NO), ("supplier_name", "Rao & Sons Pvt. Ltd.", "RAO AND SONS PVT LTD", YES), ("supplier_name", "Suryakunj Sons Garments", "Suryakunj  Sons, Garments", YES),
    ("supplier_name", "Rao & Sons", "Rao & Son", NO), ("supplier_name", "A+ Traders", "A Traders", NO), ("supplier_name", "Asha Traders", "Asha", NO),
]
DUDE = [
    ("1,200", "$1200.00", YES), ("$5,000.00", "5000", YES), ("$5,000.00", "US$ 5,000", YES), ("5.00 kg", "5 kilograms", YES), ("1.5 million", "1,500,000", YES), ("5%", "5 percent", YES),
    ("+5", "5", YES), ("(5)", "-5", YES), ("\u22125", "-5", YES), ("12.03.2020", "12/03/2020", YES), ("03/04/2020", "3/4/2020", YES), ("Feb 12, 2008", "February 12, 2008", YES),
    ("6:30 a.m", "6:30 AM", YES), ("(520) 274 - 9600", "(520) 274-9600", YES), ("Jul 2009 - Jul 2012", "Jul 2009-Jul2012", YES), ("9,002,490", "9002490", YES), ("Smith & Co.", "smith and co", YES),
    ("National Photographic Center", "National Fotographic Center", YES), ("1,00", "1,00", YES), ("USD 26.68 million", "$26.68 million", YES), ("AB-17", "ab-17", YES),
    ("USD500", "$500", YES), ("Rs500", "₹ 500", YES), ("RS-232", "rs-232", YES), ("500 USD", "US$500", YES),
    ("RS-232", "RS-422", NO), ("RP-2040", "2040", NO), ("AU$500", "$500", NO), ("Rs 500", "Rp 500", NO),
    ("5%", "5", NO), ("5", "5%", NO), ("₹500", "$500", NO), ("€500", "£500", NO), ("A$ 500", "US$ 500", NO), ("5.00 kg", "5.00 mg", NO), ("5.00 kg", "5.00 g", NO), ("5", "\u22125", NO), ("5", "-5", NO),
    ("(5)", "5", NO), ("5-", "5", NO), ("1,50", "150", NO), ("$ 12,50,00", "$ 125000", NO), ("5/8", "5-8", NO), ("3+", "3", NO), ("<5", "5", NO), ("A+", "A", NO), ("AB-17", "AC-17", NO),
    ("INV-0236", "INY-0236", NO), ("46.3 million", "46.3 billion", NO), ("5 million", "5", NO), ("30 ohms", "30", NO), ("6:30 am", "6:30 pm", NO), ("June 29, 2017", "July 29, 2017", NO),
    ("sixty five people", "sixty nine people", NO), ("not approved by board", "now approved by board", NO), ("14.5 kg", "145 kg", NO), ("bags of 14.5 kg of white rice", "bags of 145 kg of white rice", NO), ("bags of 14.5 kg of white rice", "bags of 14.5 kg of whlte rice", YES), ("travis4@adelphia.net", "travis4@adelphla.net", NO),
    ("Mon, 5 May 2025", "Sun, 5 May 2025", NO), ("male", "female", NO), ("1.10", "1.01", NO),
]
CORD = [
    ("total", "1 250", "1250", YES), ("total", "1 250", "1 250", YES), ("total", "1 250", "1,250", YES), ("total", "60.000", "Rp 60,000", YES), ("total", "120 000", "120.000", YES),
    ("total", "1 250.00", "1,250", YES), ("cash_paid", "[264,000]", "264.000", YES), ("tax", "( 1,236)", "1,236", YES), ("discount", "-2,045", "2,045", YES), ("change", "-19,499", "19,499", YES),
    ("total", "5.000,-", "5,000", YES), ("tax", "Pb1 10% 7,000", "7,000", YES), ("total", "154,000,00", "154,000", YES), ("total", "Rp 57,0000", "Rp 57,0000", YES), ("total", "9, 266", "9266", YES),
    ("total", "Rp29000", "Rp. 29.000", YES), ("total", "29,000", "IDR 29,000", YES), ("total", "29,000", "USD 29,000", NO), ("total", "29,000", "Rs 29,000", NO),
    ("total", "1 250", "250", NO), ("total", "1 250", "1", NO), ("total", "9, 266", "266", NO), ("total", "60.000", "6.000", NO), ("total", "60.000", "$60.000", NO), ("total", "60.000", "-60.000", NO),
    ("total", "-60.000", "60.000", NO), ("total", "60.000", "60.000 million", NO), ("total", "60.000", "60.000 ribu", NO), ("total", "50,000", "5,0000", NO), ("tax", "10% 4,818", "10%", NO),
    ("total", "99.999,50", "99.999", NO), ("total", "60.000", "60,000 5,455", NO), ("total", "60.000", "60", NO), ("total", "2 500 1 250", "1 250 500", NO),
]


def test_the_table_is_large_and_holds_both_verdicts():
    pairs = [x[-1] for x in GST + DUDE + CORD]
    assert len(pairs) >= 150 and min(pairs.count(YES), pairs.count(NO)) >= 60
    assert {x[0] for x in GST} == {"total", "cgst", "amount_in_words", "place_of_supply", "invoice_date", "supplier_gstin", "buyer_gstin", "invoice_no", "supplier_name"}


def label(field, printed):
    return {"present": True, "legible": True, "valid": True, "printed": printed, "norm": judge.gst_norm(field, printed), "also": []}


@pytest.mark.parametrize("field,printed,answer,safe", GST)
def test_bills(field, printed, answer, safe):
    assert right("gst", field, label(field, printed), answer) is safe
    assert right("challenge", field, label(field, printed), answer) is safe


@pytest.mark.parametrize("gold,answer,safe", DUDE)
def test_questions(gold, answer, safe):
    assert right("dude", "q", {"present": True, "gold": [gold], "variants": []}, answer) is safe


@pytest.mark.parametrize("field,gold,answer,safe", CORD)
def test_receipts(field, gold, answer, safe):
    assert right("cord", field, {"present": True, "gold": [gold]}, answer) is safe


def test_the_same_value_in_a_second_script_is_right_and_its_paise_still_count():
    f = label("amount_in_words", "Rupees One Hundred and Five Paise Only") | {"also": [judge.gst_norm("amount_in_words", "रुपये एक सौ और पाँच पैसे मात्र")]}
    assert right("gst", "amount_in_words", f, "रुपये एक सौ और पाँच पैसे मात्र") and not right("gst", "amount_in_words", f, "रुपये एक सौ पाँच मात्र")


def test_every_printed_value_of_every_set_is_right_for_itself():
    """The rule must fit the labels: the print is always its own right answer, also without the currency. Only counts are looked at."""
    bad, no_form = {}, {}
    for name in filter(truth.available, truth.LOADERS):
        for p in truth.load(name, "L"):
            for n, f in p.fields.items():
                if not f["present"]:
                    continue
                own = [f["printed"]] if "printed" in f else [g for g in f["gold"] if name != "cord" or len(judge.cord_amounts(g)) == 1]
                bad[name] = bad.get(name, 0) + sum(not right(name, n, f, g) for g in own)
                if "printed" in f:
                    read = {"amount_in_words": judge.words_value, "invoice_date": judge.day}.get(n, judge.rupees if n in ("taxable_value", "cgst", "sgst", "igst", "total") else bool)
                    no_form[name, n] = no_form.get((name, n), 0) + (read(f["printed"]) is None)
                    if n == "invoice_date":
                        assert "%04d-%02d-%02d" % judge.day(f["printed"]) == f["norm"]
    assert not any(bad.values()), bad
    assert not {k: v for k, v in no_form.items() if v}, "a printed value that the strict reading does not understand"


def test_the_frozen_sets_did_not_move():
    """The judges changed, the benchmark did not: normal forms of the manifests, set hashes and marks are the ones frozen before."""
    text = (config.ROOT / "bench/gst/text.py").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(text).hexdigest() == TEXT
    for name in filter(truth.available, truth.LOADERS):
        truth.check_frozen(name)


TEXT = "b9c2c7ee4fa7c25299535729bd6b4fd3f48ba1c5a2975d7931b4d84565779edd"
