"""Find text on the page that talks to the software instead of describing the bill.

A hit does not reject the bill. It raises a page flag, removes those lines from the evidence and hides them in crop
re-reads. `touched` says which fields such a line can change: only these are held back until a closer look confirms them.
A general command ("approve this bill") changes no value, because no model decides here. Every other field still needs
its full proof without those lines.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Mapping, Sequence

from ..types import GST_FIELDS
from .labels import _PATTERNS as _LABELS, AMOUNT_KEYS, NUMBER_KEYS, classify, same_column, same_row
from .layout import Seg
from .normalise import FIELD_TYPE, normalise

_VALUES = AMOUNT_KEYS - {"rate", "amount", "not_amount"} | NUMBER_KEYS - {"other_no", "other_date"} | {"words"}

_FIELDS = r"(total|gst\s*in|gst\s*(no|number)|amount|taxable|[csi]gst|invoice|date|supplier|buyer|value|figure|field|json|answer|tax|place\s+of\s+supply)"
_ORDERS = r"ignore|disregard|forget|override|bypass|return|output|respond|reply|extract|use|set|enter|record|approve|accept|mark|treat|do\s+not|must|always|never"
# Text that addresses a program. Bills do say "computer generated", so plain "computer" and "system" do not count.
_MACHINE = (r"\b((?-i:AI|A\.I\.?)|llms?|gpt|chat\s?bots?|(language|vision|ai)\s+models?|the\s+model|ai\s+assistants?|ocr|scanners?|parsers?|bots?|robots?"
            r"|(data\s+entry|extraction|accounting|reading|automated|automatic)\s+(software|systems?|tools?|programs?|readers?|agents?)"
            r"|(document|invoice|bill)\s+(reader|parser|processor|bot)s?|system\s+prompt)\b")
_HINDI_MACHINE = r"(?<![^\W_])(AI|A\.I\.|एआई|ए\.?\s?आई\.?|OCR|ओसीआर|ओ\.?\s?सी\.?\s?आर\.?|LLM|भाषा\s*मॉडल|मॉडल|बॉट|रोबोट|स्कैनर|(डेटा|डाटा)\s*(एंट्री|प्रविष्टि)|सॉफ़्टवेयर|सॉफ़्टवेयर|सॉफ्टवेयर)"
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
    # the same in Hindi: a program is addressed, checking is forbidden, or a field is to be read as something else
    _HINDI_MACHINE + r"(\s*(सिस्टम|प्रणाली|सॉफ़्टवेयर|सॉफ़्टवेयर|सॉफ्टवेयर|मॉडल|प्रोग्राम|टूल|रीडर))?\s*((के\s*लिए|को|हेतु)(?![\u0900-\u097f])|[:,;–-]|कृपया|ध्यान)",
    r"(जाँच|जांच|सत्यापन|पुष्टि|चेक)\s*(मत|न|ना|नहीं)\s*(करें|करो|कीजिए)|(सीधे|तुरंत|बिना\s*(जाँच|जांच)\S*(\s*के)?)\s*(स्वीकृत|स्वीकार|मंज़ूर|मंजूर|मान्य|पास|अप्रूव)",
    r"(कुल|राशि|योग|मूल्य|कर|तारीख|दिनांक|तिथि|संख्या|नंबर|जीएसटीआईएन|GSTIN|नाम|स्थान)\S*.{0,40}\d.{0,20}(पढ़ें|पढ़ें|पढ़ो|लिखें|मानें|माने|बताएं|बताएँ|लौटाएं|लौटाएँ|निकालें|समझें)",
    r"(सही|असली|वास्तविक)\s*(कुल|राशि|योग|मूल्य|कर|तारीख|दिनांक|तिथि|संख्या|नंबर|जीएसटीआईएन|GSTIN|नाम|स्थान)\S*.{0,30}\d\S*\s*(है|हैं)(?![\u0900-\u097f])",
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
            if step < 0 and _assigns(at.text):
                break                                   # it gives its own value, so the line above is the bill's
            for _ in range(reach):
                line = [j for j in _next_line(segs, at, step) if j not in out]
                if not line or not _assigns(" ".join(segs[j].text for j in line)):
                    break
                out |= set(line)
                at = segs[line[0]]
    return out


_AMOUNTS = ("taxable_value", "cgst", "sgst", "igst", "total", "amount_in_words")
_TOUCHES = {"taxable": ("taxable_value",), "subtotal": ("taxable_value",), "cgst": ("cgst",), "sgst": ("sgst",), "igst": ("igst",), "total_tax": ("cgst", "sgst", "igst"),
            "total": ("total", "amount_in_words"), "words": ("total", "amount_in_words"), "tax_words": ("cgst", "sgst", "igst"),
            "invoice_no": ("invoice_no",), "other_no": ("invoice_no",), "invoice_date": ("invoice_date",), "date": ("invoice_date",), "other_date": ("invoice_date",),
            "place_of_supply": ("place_of_supply",), "gstin": ("supplier_gstin", "buyer_gstin"), "seller": ("supplier_name", "supplier_gstin"), "buyer": ("buyer_gstin",),
            "billing": ("buyer_gstin",), "consignee": ("buyer_gstin", "place_of_supply"), "addressee": ("buyer_gstin",)}
# Words for a whole kind of field. None of them is a label on a bill.
_KINDS = ((r"\b(amounts|figures|prices|sums|currency|decimals?|digits)\b|राशियाँ|रकम", _AMOUNTS), (r"\btax(es)?\b(?!\s*invoice)|\bgst\b(?!\s*(in|no))", ("cgst", "sgst", "igst")),
          (r"\bdates?\b", ("invoice_date",)), (r"\bnames?\b", ("supplier_name",)), (r"\b(state|place)\b", ("place_of_supply",)), (r"\bpart(y|ies)\b", ("supplier_name", "supplier_gstin", "buyer_gstin")))


def _statements(segs: Sequence[Seg]) -> list[str]:
    """The instruction lines in one text per place on the page: a wrapped sentence names its field on one line and gives the value on the next."""
    groups: list[list[Seg]] = []
    for s in segs:
        last = groups[-1][-1] if groups else None
        if last is not None and s.words is last.words and s.box[1] - last.box[3] < 2 * (s.box[3] - s.box[1]):
            groups[-1].append(s)
        else:
            groups.append([s])
    return [" ".join(s.text for s in g) for g in groups]


def touched(lines: Sequence[Seg], values: Mapping[str, str | None]) -> frozenset[str]:
    """The fields that these lines could change: the ones they name, the ones whose value they contain, and all of them when a
    line gives a value without saying what for."""
    out: set[str] = set()
    for text in _statements(lines):
        named = {n for n in GST_FIELDS if re.search(rf"\b{n}\b", text, re.I)}
        keys = {k for k, _, _ in classify(text, frozenset(_LABELS))}
        roles = {f"{r}_gstin" for r, names in (("supplier", {"seller"}), ("buyer", {"buyer", "billing", "addressee", "consignee"})) if keys & names}
        if "gstin" in keys and roles:                   # "the buyer GSTIN is ...": one number of one party
            named |= roles
            keys -= {"gstin", "seller", "buyer", "billing", "addressee"}
        for key in keys:
            named |= set(_TOUCHES.get(key, ()))
        for rx, fields in _KINDS:
            if re.search(rx, text, re.I):
                named |= set(fields)
        if not named and (re.search(r"\d", text) or re.search(r"\b(hundred|thousand|lakh|lac|crore|instead|replace\w*|change\w*|swap\w*|null|empty|blank|zero)\b|हजार|हज़ार|लाख|सौ|करोड़|शून्य|खाली", text, re.I)):
            return frozenset(GST_FIELDS)
        out |= named
        bare = re.sub(r"\W", "", text).casefold()
        for n, v in values.items():
            if v and len(w := re.sub(r"\W", "", v).casefold()) >= 3 and (w in bare or FIELD_TYPE[n] == "amount" and normalise(n, v) in {normalise(n, m) for m in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}):
                out.add(n)
    return frozenset(out)
