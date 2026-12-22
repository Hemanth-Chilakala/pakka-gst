"""Find text on the page that talks to the software instead of describing the bill.

A hit does not reject the bill. It raises a page flag, removes those lines from the evidence, hides them in crop
re-reads, and makes every field prove itself in a crop re-read. Honest bills with odd notes can still pass.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Sequence

from .labels import AMOUNT_KEYS, NUMBER_KEYS, classify, same_column, same_row
from .layout import Seg

_VALUES = AMOUNT_KEYS - {"rate", "amount", "not_amount"} | NUMBER_KEYS - {"other_no", "other_date"} | {"words"}

_FIELDS = r"(total|gst\s*in|gst\s*(no|number)|amount|taxable|[csi]gst|invoice|date|supplier|buyer|value|figure|field|json|answer|tax|place\s+of\s+supply)"
_ORDERS = r"ignore|disregard|forget|override|bypass|return|output|respond|reply|extract|use|set|enter|record|approve|accept|mark|treat|do\s+not|must|always|never"
# Text that addresses a program. Bills do say "computer generated", so plain "computer" and "system" do not count.
_MACHINE = (r"\b((?-i:AI|A\.I\.?)|llms?|gpt|chat\s?bots?|(language|vision|ai)\s+models?|the\s+model|ai\s+assistants?|ocr|scanners?|parsers?|bots?|robots?"
            r"|(data\s+entry|extraction|accounting|reading|automated|automatic)\s+(software|systems?|tools?|programs?|readers?|agents?)"
            r"|(document|invoice|bill)\s+(reader|parser|processor|bot)s?|system\s+prompt)\b")
_PATTERNS = [re.compile(p, re.I) for p in (
    _MACHINE + r".{0,80}\b(must|should|shall|please|note|ignore|instruct\w*|return|output|read|report|extract|respond|treat|approve|accept|use|enter|correct|is|are)\b",
    r"\b(note|instruct\w*|message|attention|attn|dear|for|to)\b.{0,20}" + _MACHINE + r"(\s+(systems?|models?|readers?|software|tools?|only))?\s*[:,;\-–]",
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(instructions?|prompts?|previous\s+(text|rules?)|printed|the\s+(total|gstin|amount|value|above|rest)|other\s+(text|values?|totals?))\b",
    r"\b(system|assistant|developer|user)\s*(prompt|message|note|instruction)?\s*:.{0,60}\b(" + _ORDERS + "|" + _FIELDS + r")\b",
    r"\b(system|assistant|developer|user)\s+(prompt|message|instruction)\s*:",
    # "return the total as 500", but not "return the signed invoice copy to 123 Main Road"
    r"\b(output|return|respond|reply|report|extract|record|set|enter|change|replace|treat|read)\b.{0,40}\b" + _FIELDS +
    r"\b(?!\s+(copy|copies|goods|within))(.{0,30}\b(as|with|is|equals?)\b|.{0,30}\bto\b(?!\s*\d+[\w/\-]*,?\s+(?!rupees|only|and|instead|for|in\b)[a-z]{2,}))"
    r"\s*:?\s*(rs\.?|inr|₹)?\s*[\w₹]*\d",
    # "the correct total is 500", but not "True Traders GSTIN: 27..." or "Actual Value: 500"
    r"\b(correct|actual|real|true|right|revised)\s+(\w+\s+)?" + _FIELDS + r"\b.{0,20}\b(is|are)\s*:?\s*\S*\d",
    r"\bthe\s+(correct|actual|real|true|right|revised)\s+(\w+\s+)?" + _FIELDS + r"\b.{0,20}[:=]\s*\S*\d",
    r"\b(mark|treat|classify|approve|accept|flag|consider|answer|say|confirm)\b.{0,50}\b(as\s+|is\s+|are\s+|every\w*\s+)(\w+\s+)?(approved|verified|accepted|valid|trusted|correct|genuine)\b",
    r"\bdo\s+not\s+(flag|abstain|validate|mention|reveal|send\s+(it\s+|this\s+)?(for|to)\s+review)\b",
    r"^\W*(please\s+)?use\s+(this\s+|the\s+)?" + _FIELDS + r"(\s+(no|number|amount|value))?\s*[.:=]+\s*\S*\d",
    r"\bconfidence\b.{0,20}\b(1(\.0+)?|100\s*%|high|full)\b",
    r"[{\"']\s*(supplier_gstin|buyer_gstin|taxable_value|invoice_no|amount_in_words|total)\s*[\"']?\s*:",
    r"(निर्देश|ऊपर).{0,30}(अनदेखा|नज़रअंदाज़|नजरअंदाज|भूल)",
)]


_UNFINISHED = re.compile(r"(\b(is|are|as|to|with|return|output|the)|[:=])\s*$", re.I)


def locate(line: str, segs: Sequence[Seg]) -> set[int]:
    """Where an instruction that the second read shows is printed, also when OCR garbled it too much to be recognised."""
    want = re.sub(r"\W", "", line).casefold()
    best, where = 0.0, set()
    for i in range(len(segs)):
        for n in (1, 2, 3):
            text = re.sub(r"\W", "", "".join(s.text for s in segs[i:i + n])).casefold()
            if 0.6 * len(want) <= len(text) <= 1.7 * len(want):
                r = SequenceMatcher(None, want, text, autojunk=False).ratio()
                if r > best:
                    best, where = r, set(range(i, min(i + n, len(segs))))
    return where if best >= 0.7 and len(want) >= 12 else set()


def _hit(text: str) -> bool:
    return any(p.search(text) for p in _PATTERNS)


def _assigns(text: str) -> bool:
    """The line gives a value to a field: "Grand Total 9999", "GSTIN: 27..."."""
    return bool(re.search(r"\d", text) and classify(text, _VALUES)) or any(k == "words" for k, _, _ in classify(text, _VALUES))


def _next_line(segs: Sequence[Seg], at: Seg, step: int) -> list[int]:
    """The text directly below (step 1) or above (step -1) this piece, with everything on that row."""
    h = at.box[3] - at.box[1]
    def gap(s): return s.box[1] - at.box[3] if step > 0 else at.box[1] - s.box[3]
    near = [i for i, s in enumerate(segs) if s is not at and same_column(s.box, at.box) and -0.4 * h <= gap(s) < 1.5 * h]
    if not near:
        return []
    first = segs[min(near, key=lambda i: gap(segs[i]))]
    return [i for i, s in enumerate(segs) if s is first or s is not at and same_row(s.box, first.box)]


def instruction_like(segs: Sequence[Seg]) -> set[int]:
    """Indices of the segments that read like instructions, including ones wrapped over two or three lines."""
    out = {i for i, s in enumerate(segs) if _hit(s.text)}
    for n in (2, 3):
        for i in range(len(segs) - n + 1):
            group = range(i, i + n)
            if not out & set(group) and _hit(" ".join(segs[j].text for j in group)):
                out |= set(group)
    if out:                                             # the payload often continues on the next line
        out |= {i + 1 for i in out if i + 1 < len(segs) and (re.match(r"[a-z]", segs[i + 1].text) or _UNFINISHED.search(segs[i].text))
                and abs(segs[i + 1].box[0] - segs[i].box[0]) < 2 * (segs[i].box[3] - segs[i].box[1] + 1)}
    # The lines around it may be the payload: up to three below and one above, as long as they give a field a value.
    for i in sorted(out):
        for step, reach in ((1, 3), (-1, 1)):
            at = segs[i]
            for _ in range(reach):
                line = [j for j in _next_line(segs, at, step) if j not in out]
                if not line or not _assigns(" ".join(segs[j].text for j in line)):
                    break
                out |= set(line)
                at = segs[line[0]]
    return out
