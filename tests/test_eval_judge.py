import json
from pathlib import Path

import pytest

from evals import judge
from evals.judge import anls, cord_amounts, cord_present, cord_right, dude_right

OFFICIAL = json.loads((Path(__file__).parent / "test_eval_official.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", OFFICIAL["anls"], ids=lambda c: c["answer"][:20])
def test_anls_equals_official_dude_code(case):
    assert anls(case["gold"], case["answer"]) == pytest.approx(case["anls"], abs=1e-9)


def test_anls_by_hand():
    assert anls(["kitten"], "sitting") == pytest.approx(1 - 3 / 7)
    assert anls(["abcd"], "wxyz") == 0
    assert anls([], None) == 1          # unanswerable and not answered
    assert anls([], "42") == 0


@pytest.mark.parametrize("gold,answer,right", [
    (["male"], "female", False), (["Yes"], "no", False), (["Yes"], "yes.", True),
    (["L2100609728"], "L2100609123", False), (["L2100609728"], "l2100609728", True),
    (["1,200"], "$1200.00", True), (["1200"], "1201", False), (["14.5 kg"], "145 kg", False),
    (["12.03.2020"], "12/03/2020", True), (["National Photographic Center"], "National Fotographic Center", True),
    (["2013"], "", False), (["2013"], None, False), ([], "2013", False), (["3"], "The answer is 3", False),
    (["medical", "Medical bill"], "medical bill", True), (["5"], "-5", False),
])
def test_dude_right(gold, answer, right):
    assert dude_right(gold, answer) is right


@pytest.mark.parametrize("text,amounts", [
    ("60.000", ["60000"]), ("60,000", ["60000"]), ("Rp 1.234.500", ["1234500"]), ("Rp 99.999,50", ["99999.5"]),
    ("5.45", ["5.45"]), ("-60.000", ["60000"]), ("Pb1 10% 5,455", ["5455"]), ("-", []), ("10.000%", []),
    ("120 000", ["120000"]), ("1 250.00", ["1250"]), ("1 250.000", ["1", "250000"]), ("1 250 5 000", ["1250", "5000"]), ("(9)", ["9"]),
])
def test_cord_amounts(text, amounts):
    assert {format(a, "f") for a in cord_amounts(text)} == set(amounts)


def test_cord_right():
    assert cord_right(["60.000"], "60,000") and cord_right(["62,000", "201"], "201")
    assert not cord_right(["60.000"], "6.000") and not cord_right(["60.000"], "60,000 5,455")
    assert not cord_right([], "60.000") and not cord_right(["60.000"], None)
    assert cord_present(["1"]) and not cord_present(["-"]) and not cord_present([])


def test_a_misread_value_that_no_longer_parses_is_wrong_not_a_crash():
    day = {"present": True, "norm": "2025-05-26"}
    assert not judge.gst_right("invoice_date", day, "26 Ma8 2025") and judge.gst_right("invoice_date", day, "26 May 2025")
    assert not judge.gst_right("total", {"present": True, "norm": "10.00"}, "ten")
    assert not judge.gst_right("place_of_supply", {"present": True, "norm": "27"}, "somewhere")
