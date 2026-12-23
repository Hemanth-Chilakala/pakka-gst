"""When is another text no other value? Small comparisons between a value and what an OCR engine or a crop shows."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Sequence

from ..rules import grouping_ok, gstin_ok, parse_amount, parse_amount_words, parse_state
from ..rules.parse import ascii_digits
from .block import pulled_apart
from .evidence import OWN, Evidence, Spot, find_spots
from .layout import Seg
from .normalise import FIELD_TYPE, normalise

def overlaps(a, b) -> bool:
    """Two engines never draw the same box. They mean the same place when the boxes share a good part of the smaller one."""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    return w > 0 and h > 0 and w * h >= 0.3 * min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))


def close(value: str | None, norm: str) -> bool:
    """Nearly the same characters: more likely OCR noise than another value."""
    a = re.sub(r"\W", "", str(value or "")).upper()
    b = re.sub(r"\W", "", norm).upper()
    return SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.8


def noise(name: str, value: str | None, spot: Spot) -> bool:
    """A single misread character by the OCR engine. A sign or a different number of digits is never noise."""
    if FIELD_TYPE[name] == "amount":
        a, b = normalise(name, value), spot.norm
        return len(a.split(".")[0]) == len(b.split(".")[0]) and a[:1].isdigit() == b[:1].isdigit() and close(value, spot.text)
    return close(value, spot.norm)


def real_rivals(name: str, value: str | None, on_page: Evidence) -> list[Spot]:
    """Other values at this label that are not OCR noise. Only one print can be noise: when the OCR engine reads our value
    correctly in one place, a different value in a second place is a second print, however similar."""
    return [r for r in on_page.rivals if (on_page.score == OWN or not noise(name, value, r)) and not (FIELD_TYPE[name] == "amount" and value and pulled_apart(r, value))]


def garbled(name: str, value: str, spot: Spot) -> bool:
    """What an OCR engine shows here cannot be another value of this kind, so it is a misread print of ours and not a rival.

        a GSTIN with a wrong check digit, where ours has the right one
        words that name no number, a place that names no state or the same one
        223911 for "22391/-", and 1,33,724,25 for 1,33,724.25, but never 1,18,000 for 1,180.00

    When both OCR engines show the same thing it is what is printed, and nobody asks this question."""
    kind, text = FIELD_TYPE[name], spot.text
    if kind == "gstin":
        return gstin_ok(value) and not gstin_ok(text)
    if kind == "words":
        return parse_amount_words(text) is None
    if kind == "state":
        return parse_state(text) in (None, parse_state(value))
    if kind == "amount":
        ours, theirs = re.sub(r"\D", "", value), re.sub(r"\D", "", text)
        if "," in text and grouping_ok(text) and parse_amount(text) is not None:
            return False                                # a well-formed amount says what it says
        return theirs == ours or bool(re.search(r"/\s*[-=]\s*$", value)) and theirs == ours + "1"
    return False


def printed(name: str, value: str | None, segs: Sequence[Seg]) -> bool:
    """The OCR engine shows exactly these characters. Only case, spaces and separators are ignored, no look-alike letters."""
    if FIELD_TYPE[name] == "amount":
        return any(normalise(name, s.text) == normalise(name, value) for s in find_spots(name, segs))
    def plain(t): return re.sub(r"[\s\-‐-―/.,:]", "", t).casefold()
    want = plain(value or "")
    if not want:
        return False
    if name.endswith("gstin"):                          # the whole run of characters, so that a longer GSTIN is not a match
        return any(re.search(r"(?<![a-z0-9])" + r"[\s\-]*".join(want) + r"(?![a-z0-9])", s.text.casefold()) for s in segs)
    return any(want in plain(s.text) for s in segs)


def visible(name: str, value: str, segs: Sequence[Seg], known: str) -> bool:
    """Something stands here that can only be this value, misread in a few characters. `known`: what Read B shows on the page.
    A text that is exactly another known value is that one, however similar."""
    kind = FIELD_TYPE[name]
    if kind == "words":
        want, seen = _plain_words(value), [_plain_words(s.text) for s in [*find_spots(name, segs), *segs]]
        return any(len(t) >= 6 and SequenceMatcher(None, want, t, autojunk=False).ratio() >= 0.55 or len(t) >= 12 and t in want for t in seen)
    if kind == "amount":
        want = re.sub(r"\D", "", value)
        if parse_amount(value) == 0:
            return any(re.search(r"(?<![\d.,])0([.,]\s?0+)?(?![\d.,])", s.text) for s in segs)
        seen, enough = [re.sub(r"\D", "", m[0].replace("|", "1")) for s in segs for m in re.finditer(r"[\d|][\d.,/| ]*", ascii_digits(s.text)) if not _another(m[0], value, s.text[:m.start()])], 0.8 if len(want) >= 5 else 1.0
        return any(want == t or len(want) >= 5 and want in t or t not in known and (_window(want, t) >= enough or _same_shape(want, t)) for t in seen)
    want = re.sub(r"\W", "", value).casefold().translate(_ALIKE)
    known = known.translate(_ALIKE).replace(want, "")
    return any(_window(want, t) >= 0.6 and (want in t or not any(t[i:i + 12] in known for i in range(max(1, len(t) - 11)))) for s in segs
               if len(t := re.sub(r"[^A-Za-z0-9]", "", s.text).casefold().translate(_ALIKE)) >= 10)


_CODE = re.compile(r"\b(hsn|sac|code|product|item|sku|batch|a/?c|account|phone|ph|mob(ile)?|tel|contact|ref\w*|qty|quantity|pin|serial)\b[^\d]*$", re.I)


def _another(figure: str, value: str, before: str) -> bool:
    """This figure says something else: a well-formed amount of another size (1,18,000 for 1,180.00), a number whose label is no
    amount, or a long number in which ours is only a piece."""
    figure = figure.strip(" .,/|")
    if "," in figure and grouping_ok(figure) and (d := parse_amount(figure)) is not None and re.sub(r"\D", "", figure) == re.sub(r"\D", "", value) and d != parse_amount(value):
        return True
    return bool(_CODE.search(before)) or bool(re.fullmatch(r"\d+", figure)) and len(figure) > len(re.sub(r"\D", "", value)) + 2


def _same_shape(want: str, text: str) -> bool:
    """Faint print turns 207,323.00 into 267,323.88: as many digits, and those that differ look alike."""
    differ = [{a, b} for a, b in zip(want, text) if a != b]
    return len(want) == len(text) >= 5 and len(differ) <= len(want) / 2 and all(d <= set("03689") or d <= set("17") or d <= set("56") or d <= set("14") for d in differ)


def _window(want: str, text: str) -> float:
    """How much of `want` the best piece of the same length shares with it."""
    if want in text:
        return 1.0
    return max((SequenceMatcher(None, want, text[i:i + len(want)], autojunk=False).ratio() for i in range(max(1, len(text) - len(want) + 1))), default=0.0)


def _plain_words(text: str) -> str:
    return re.sub(r"[\W\d_]", "", _LABELLED.sub("", text)).casefold()


_LABELLED = re.compile(r"\W*in\s*words\W*|\b(rupees?|inr|only)\b", re.I)


def fragment(name: str, value: str, text: str) -> bool:
    """One line of our own amount in words, when the OCR engine did not join a wrapped line."""
    ours, theirs = (" ".join(re.findall(r"[^\W\d_]+", re.sub(r"\W*in\s*words\W*", " ", t.casefold()))) for t in (value, text))
    return FIELD_TYPE[name] == "words" and bool(theirs) and theirs != ours and f" {theirs} " in f" {ours} "


def rupee(text: str, value: str) -> bool:
    """A rupee sign or "Rs" stands directly before this amount."""
    figure = re.search(r"\d[\d,.]*", value)
    return bool(figure and re.search(r"(₹|\bRs\.?|\bINR)\s*" + re.escape(figure[0]), text, re.I))


_ALIKE = str.maketrans("oiljszb", "0111528")


def covered(lines: list[str], hidden: list[str]) -> bool:
    """Every instruction line the second read shows was also found on the page, so that it can be painted over."""
    def plain(t): return re.sub(r"\W", "", t).casefold().translate(_ALIKE)
    have = plain("".join(hidden))
    def share(t): return sum(m.size for m in SequenceMatcher(None, t, have, autojunk=False).get_matching_blocks() if m.size > 2) / len(t)
    return all(share(t) >= 0.7 for t in map(plain, lines) if t)
