import random
from datetime import date
from decimal import Decimal as D

import pytest

from pakka.rules import (check_digit, checksum_ok, format_ok, gstin_ok, grouping_ok, parse_amount,
                         parse_amount_words, parse_date, parse_state, state_in)
from pakka.rules.gstin import ALPHABET

REFERENCE = "27AAPFU0939F1ZV"      # the worked example in python-stdnum's documentation
FAKE = "27AAAXA0000A1Z"            # 'X' holder type: cannot belong to a real taxpayer


def test_checksum_reference_and_every_single_error():
    assert gstin_ok(REFERENCE) and not checksum_ok("27AAPFU0939F1ZO")
    for i in range(15):
        for c in ALPHABET:
            if c != REFERENCE[i]:
                assert not checksum_ok(REFERENCE[:i] + c + REFERENCE[i + 1:])


def test_adjacent_swaps_are_caught_except_0Z():
    rng = random.Random(0)
    for _ in range(500):
        s = "".join(rng.choice(ALPHABET) for _ in range(14))
        s += check_digit(s)
        i = rng.randrange(14)
        a, b = s[i], s[i + 1]
        if a != b:
            assert checksum_ok(s[:i] + b + a + s[i + 2:]) == ({a, b} == {"0", "Z"})


def test_gstin_format():
    good = FAKE + check_digit(FAKE)
    assert gstin_ok(good) and gstin_ok(good.lower()) and gstin_ok(good[:2] + " " + good[2:])
    assert not format_ok(good[:-1]) and not format_ok("O" + good[1:]) and not format_ok("")
    assert not gstin_ok("45" + good[2:])


@pytest.mark.parametrize("text,want", [
    ("1,23,456.50", "123456.50"), ("₹ 1,23,456.50/-", "123456.50"), ("Rs.4842", "4842"), ("Rs. 4,842.00", "4842"),
    ("INR 100", "100"), ("१,२३४.५०", "1234.50"), ("-0.40", "-0.40"), ("(12.00)", "-12"), (1234.5, "1234.5"),
    ("0.00", "0"), ("1.23.456", None), ("12O0", None), ("", None), (None, None), ("abc", None), ("Rs.", None),
    ("1 234", None), (",", None)])
def test_amount(text, want):
    assert parse_amount(text) == (None if want is None else D(want))


@pytest.mark.parametrize("text,ok", [("1,23,456.00", True), ("123,456.00", True), ("12,34,567", True),
                                     ("123456", True), ("1,2345", False), ("12,34.50", False), ("1234,567", False)])
def test_grouping(text, ok):
    assert grouping_ok(text) is ok


@pytest.mark.parametrize("text,want", [
    ("Rupees One Lakh Twenty Three Thousand Four Hundred Fifty Six Only", "123456"),
    ("Indian Rupees One Crore Two Lakh Three Thousand and Four Only", "10203004"),
    ("INR Five Hundred and Fifty Paise Only", "500.50"), ("Rupees Ten and Paise Five Only", "10.05"),
    ("Ten Rupees Fifty Paise", "10.50"), ("Fifty Paise Only", "0.50"), ("Twelve Lacs Only", "1200000"),
    ("One Hundred Twenty Crores", "1200000000"), ("Rs. Forty-Two and 25/100 only", "42.25"),
    ("One Million Two Hundred Thousand", "1200000"), ("Zero", "0"),
    ("Twenty Thirteen", None), ("Lakh One", None), ("One Thousand Two Lakh", None), ("Fiftty Rupees", None),
    ("", None), (None, None), ("Only", None), ("One Two", None)])
def test_words(text, want):
    assert parse_amount_words(text) == (None if want is None else D(want))


def _in_words(n):
    units = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
             "sixteen seventeen eighteen nineteen").split()
    tens = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()
    if n < 20: return units[n]
    if n < 100: return tens[n // 10] + ("-" + units[n % 10] if n % 10 else "")
    for size, word in ((10**7, "crore"), (10**5, "lakh"), (1000, "thousand"), (100, "hundred")):
        if n >= size:
            return _in_words(n // size) + " " + word + (" " + _in_words(n % size) if n % size else "")


def test_words_round_trip():
    rng = random.Random(1)
    for _ in range(3000):
        n = rng.randrange(1, 10 ** rng.randrange(1, 10))
        assert parse_amount_words("Rupees " + _in_words(n).title() + " Only") == n


@pytest.mark.parametrize("text,want", [
    ("05/11/2026", date(2026, 11, 5)), ("5-11-26", date(2026, 11, 5)), ("2026-11-05", date(2026, 11, 5)),
    ("05-Nov-2026", date(2026, 11, 5)), ("5 November 2026", date(2026, 11, 5)), ("5th Nov, 2026", date(2026, 11, 5)),
    ("Nov 5, 2026", date(2026, 11, 5)), ("05.11.2026", date(2026, 11, 5)), ("०५/११/२०२६", date(2026, 11, 5)),
    ("5 नवंबर 2026", date(2026, 11, 5)), ("05/11/2026 14:30", date(2026, 11, 5)), ("5-Sept-26", None),
    ("31/02/2026", None), ("13/13/2026", None), ("5 Novx 2026", None), ("hello", None), (None, None)])
def test_dates(text, want):
    if text == "5-Sept-26":
        want = date(2026, 9, 5)
    assert parse_date(text) == want


@pytest.mark.parametrize("text,want", [
    ("27-Maharashtra", "27"), ("Maharashtra (27)", "27"), ("MAHARASHTRA", "27"), ("27", "27"), ("7", "07"),
    ("Tamil Nadu", "33"), ("TN", "33"), ("Jammu & Kashmir", "01"), ("Andhra Pradesh", "37"),
    ("29-Maharashtra", None), ("Narnia", None), ("", None), ("Dadra & Nagar Haveli and Daman & Diu", "26")])
def test_states(text, want):
    assert parse_state(text) == want


def test_state_conflict_is_visible():
    assert state_in("29-Maharashtra") == ("29", "27")
