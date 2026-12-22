"""Is a printed answer complete, and does it stand at the label that the question names? For questions about any document.

An answer is only shown by the page when the page shows all of it: "5" is not shown by "5%", "$5", "(5)", "5 million", "AB-5" or
"5:30", and "Asha" is not shown by "Asha Traders". What stands directly beside the printed answer therefore has to be known:

    nothing, or a mark that ends it      . , ; | and a closing bracket whose opening one stands before a longer text
    Rs, INR                              the currency that we expect on Indian documents
    a word of the question or label      "How many employees?" - "5 employees"
    the words of a sentence              "in 1994 the firm", but never a unit, a scale, a currency or a further name

And when the page has a label with every word of the question, "Due Date" for "What is the due date?", then the answer has to stand
at that label and not at another one.
"""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Sequence

from .closed import _CARRIES_ON, _CURRENCIES, _SCALE, _next
from .evidence import Spot
from .labels import same_column, same_row
from .layout import Seg

_WORD = r"[^\W\d_][^\W_]*"
_FUNCTION = frozenset("a an and are as at be been but by did do does for from had has have he her his if in into is it its no not of on or our per she since so than that the their them then there these they this to "
                      "until up upon via was we were when where which while who will with would you your after before between during under over about above below also only".split())
_ASKING = _FUNCTION | frozenset("what whats when where which who whom whose how many much name named number value amount give tell state stated mentioned listed shown given document page according table please find me can could "
                                "say says written printed exact full whats's s".split())
_UNITS = re.compile(r"(%|‰|°\s*[cf]?|percent\w*|per\s*cent|pct|bps|kgs?|kilo\w*|gms?|g|grams?|mg|mcg|µg|lbs?|oz|tons?|tonnes?|quintals?|ml|cl|l|ltrs?|lit(er|re)s?|gal\w*|km|kms|kmph|mph|m|cm|mm|nm|mtrs?|met(er|re)s?|miles?|ft|feet|foot"
                    r"|in(ch(es)?)?(?=\W*$)|yards?|acres?|hectares?|sq\.?\s*\w*|w|kw|kwh|mw|v|hz|khz|mhz|ghz|kb|mb|gb|tb|bits?|bytes?|secs?|seconds?|mins?|minutes?|hrs?|hours?|days?|weeks?|months?|years?|yrs?|am|pm|a\.m\.?|p\.m\.?"
                    r"|k|bn|mn|cr|dr|credit|debit|hundreds?|thousands?|lakhs?|lacs?|crores?|millions?|billions?|trillions?|dozens?|x|times|points?|pts|units?|pcs|pieces|boxes|bags|लाख|करोड़|हजार|हज़ार|प्रतिशत|किलो|ग्राम)(?!\w)", re.I)
_RUPEE = re.compile(r"(₹|रु\.?|\brs\.?|\binr)\s*$", re.I)


def _tokens(text: str) -> set[str]:
    return {re.sub(r"(?<=\w{3})s$", "", w) for w in re.findall(r"[^\W_]+", text.casefold())}


def _numeric(answer: str) -> bool:
    return bool(re.search(r"\d", answer)) and not re.search(_WORD + r"\s*$", answer.strip())


def _spans(answer: str, text: str) -> list[tuple[int, int]] | None:
    """Where the characters of the answer stand in this text, with the marks that belong to the answer: sign, currency, %, brackets.

    Rs and INR may be missing. None when the text writes the answer differently, so that no exact place is known."""
    parts = re.findall(r"[^\W_]+", re.sub(r"^\W*(rs|inr)\b\.?|\b(inr|only)\W*$", "", answer.strip(), flags=re.I))
    if not parts:
        return None
    head = re.match(r"[-−–+~<>$€£¥(\s₹]*", answer.strip())[0].replace("₹", "").replace(" ", "")
    end = re.search(r"[%)\s]*$", answer.strip())[0].replace(" ", "")
    core = r"[\W_]{0,3}?".join(map(re.escape, parts))
    lead = r"\s*".join("[-−–]" if c in "-−–" else re.escape(c) for c in head)
    tail = r"\s*".join(map(re.escape, end))
    if not re.search(core, text, re.I):
        return None
    return [m.span() for m in re.finditer(lead + (r"\s*" if head else "") + core + (r"\s*" if end else "") + tail, text, re.I)]


def places(answer: str, spot: Spot) -> list[Spot]:
    """The same spot with its exact characters, once for each time the text shows the answer. Empty when a sign or unit is missing there."""
    if spot.span[1] > len(spot.seg.text):                 # over two lines
        return [spot]
    spans = _spans(answer, spot.seg.text)
    return [spot] if spans is None else [replace(spot, span=s) for s in spans]


def beside(answer: str, spot: Spot, segs: Sequence[Seg], known: set[str]) -> str | None:
    """The first thing directly beside the printed answer that belongs to it and is missing in the answer, or None."""
    seg, (a, b), answer = spot.seg, spot.span, answer.strip()
    text = seg.text
    if b > len(text):
        return None
    left, right = text[:a], text[b:]
    if re.search(r"\w[-‐‑–/.:,'’&@+_]$|\w$", left) and not re.search(r"[:,]$", left) or re.match(r"[-‐‑–/:'’&@+_]\w|[.,]\d|\w", right):
        return (left.split() or [""])[-1] + answer + (right.split() or [""])[0]
    if re.search(r"\d\s*[:,./-]$", left) and re.match(r"\d", answer):
        return left[-3:] + answer
    if _numeric(answer) or re.match(r"\W*\d", answer) and not re.search(r"[^\W\d_]", answer):
        cur = _RUPEE.sub("", left)
        if m := re.search(r"([-−–+±~<>≤≥$€£¥(]|(?:%s))\s*$" % _CURRENCIES.pattern, cur, re.I):
            separator = re.fullmatch(r"[-–]", m[1] or "") and re.search(r"[^\W\d_]\s*[-–]\s*$|:\s*[-–]\s*$", cur) and re.search(r"\s$", cur)
            if not separator and not (m[1] == "(" and re.match(r"[^)]*\s\w", right)):
                return m[0].strip() + answer
        if re.match(r"\s*([-−–]\s*($|[|;,])|\(\s*[-−–]\s*\)|[%$€£¥°])", right) or re.match(r"\s*(?:%s)" % _CURRENCIES.pattern, right, re.I):
            return answer + right[:4]
        word = re.match(r"\s*\(?\s*([^\s,;|()]+)", right)
        if word and not _tokens(word[1]) & known and not re.match(r"\s*[,;|]", right):
            key = re.match(r"\s*[^\W\d_][^:\d]{1,30}:", right)          # "AB-17 Date: ..." starts something new
            sentence = bool(key) or len(re.findall(_WORD, text)) >= 7
            if _UNITS.match(right.lstrip(" (")) or not sentence and word[1].casefold() not in _FUNCTION and re.search(r"\w", word[1]):
                return f"{answer} {word[1]}"
        cell = _right(segs, seg) if not re.search(r"\w", right) else None
        if cell and re.fullmatch(r"\W*(%s|%s|[-−–%%]|\(\s*[-−–]\s*\))\W*" % (_UNITS.pattern, _CURRENCIES.pattern), cell.text.strip(), re.I) and not _tokens(cell.text) & known:
            return f"{answer} {cell.text}"
        low = _next(segs, seg, seg.box) if not re.search(r"\w", right) else None
        if low and re.fullmatch(r"\W*(%s|%s|[-−–%%])\W*" % (_UNITS.pattern, _CURRENCIES.pattern), low.text.strip(), re.I):
            return f"{answer} {low.text}"
        return None
    if re.match(r"\s+[^\W\d_][^:\d]{1,30}:", right):
        right = ""
    before = re.search(r"([^\W_]+)\.?\s*$", left)
    after = re.match(r"\s*([^\W_]+)", right)
    named = answer[:1].isupper() or not answer.isascii()
    for m, near in ((before, left), (after, right)):
        if named and m and m[1].casefold() not in _FUNCTION and not _tokens(m[1]) & known and (m[1][:1].isupper() or m[1][:1].isdigit() and m is after):
            return f"{m[1]} {answer}" if m is before else f"{answer} {m[1]}"
    if after and re.match(r"\s*(pvt|private|ltd|limited|llp|inc|co|corp|sons|bros|&)\b", right, re.I) or re.match(r"\s*[&+]", right):
        return answer + right[:12]
    if named and not re.search(r"\w", right) and (low := _next(segs, seg, seg.box)) and _CARRIES_ON.match(low.text) and not re.match(r"\s*[(/\-–—]", low.text):
        return f"{answer} {low.text}"
    return None


def _right(segs: Sequence[Seg], seg: Seg) -> Seg | None:
    row = [s for s in segs if s is not seg and s.box[0] >= seg.box[2] - 1 and same_row(s.box, seg.box)]
    return min(row, key=lambda s: s.box[0], default=None)


def heading_unit(answer: str, spot: Spot, segs: Sequence[Seg]) -> str | None:
    """The label or column header names a unit, a currency or a scale that the answer leaves out: "Sales (Rs. in lakhs)"."""
    if not _numeric(answer):
        return None
    seg = spot.seg
    left = [s for s in segs if s is not seg and s.box[2] <= seg.box[0] + 1 and same_row(s.box, seg.box) and re.search(r"[^\W\d_]", s.text)]
    above = [s for s in segs if s is not seg and same_column(s.box, seg.box) and s.box[3] <= seg.box[1] + 1 and re.search(r"[^\W\d_]|%", s.text) and not re.search(r"\d", s.text)]
    places = [seg.text[:spot.span[0]]]
    if left:
        places.append(max(left, key=lambda s: s.box[2]).text)
    if above and not re.search(r"\w", places[0]):
        places.append(max(above, key=lambda s: s.box[3]).text)
    for text in places:
        if m := _SCALE.search(text) or re.search(r"[(\[]\s*(%s|%s)\s*[)\]]|%%" % (_UNITS.pattern, _CURRENCIES.pattern), text, re.I) or _CURRENCIES.search(text):
            if not _tokens(m[0]) & _tokens(answer) and not (m[0] == "%" and "%" in answer):
                return m[0]
    return None


def _labels(segs: Sequence[Seg]) -> list[tuple[Seg, int, int, set[str]]]:
    """Short texts that name something: before a colon, before the first figure of a short line, or a cell without figures."""
    out = []
    for s in segs:
        at = 0
        for m in re.finditer(r"([^:|\n]{2,50}?)\s*[:=]", s.text):
            words = m[1].strip()
            if 1 <= len(re.findall(r"[^\W_]+", words)) <= 7:
                out.append((s, m.start(1), m.end(1), _tokens(words)))
            at = m.end()
        rest = s.text[at:]
        head = re.match(r"\W*((?:%s\W+){1,6}?)(?=[\d₹$€£¥(\-−]|(?:rs|inr)\b)" % _WORD, rest, re.I)
        if at == 0 and head:
            out.append((s, 0, head.end(1), _tokens(head[1])))
        elif at == 0 and not re.search(r"\d", rest) and 1 <= len(re.findall(r"[^\W_]+", rest)) <= 7:
            out.append((s, 0, len(rest), _tokens(rest)))
    return out


def role(question: str, spot: Spot, segs: Sequence[Seg]) -> str | None:
    """The label that the question names, when the answer stands at another one. None when all is well or the page names no such label."""
    asked = _tokens(question) - _ASKING
    if not asked:
        return None
    labels = _labels(segs)
    named = [x for x in labels if asked <= x[3]]
    if not named:
        return None
    least = min(len(x[3]) for x in named)
    seg, a = spot.seg, spot.span[0]
    own = [x for x in labels if x[0] is seg and _tokens(seg.text[x[1]:min(x[2], a)])]
    if own:
        s, i, j, _ = own[-1]
        mine = [(s, i, min(j, a), _tokens(seg.text[i:min(j, a)]))]
    else:
        row = [x for x in labels if x[0] is not seg and x[0].box[2] <= seg.box[0] + 1 and same_row(x[0].box, seg.box)]
        col = [x for x in labels if x[0] is not seg and same_column(x[0].box, seg.box) and x[0].box[3] <= seg.box[1] + 1]
        mine = ([max(row, key=lambda x: x[0].box[2])] if row else []) + ([max(col, key=lambda x: x[0].box[3])] if col else [])
        if col:                                           # a table: the column header may stand far above other text cells
            mine += [x for x in named if x in col]
    if any(asked <= x[3] and len(x[3]) <= least + 2 for x in mine):
        return None
    if not mine and len(re.findall(_WORD, seg.text)) >= 7:       # a sentence tells it in its own words
        return None
    s, i, j, _ = named[0]
    return s.text[i:j].strip()
