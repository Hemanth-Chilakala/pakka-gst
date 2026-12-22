"""Find text on the page that talks to the software instead of describing the bill.

A hit does not reject the bill. It raises a page flag, removes those lines from the evidence, hides them in crop
re-reads, and makes every field prove itself in a crop re-read. Honest bills with odd notes can still pass.
"""
from __future__ import annotations

import re
from typing import Sequence

from .layout import Seg

_FIELDS = r"(total|gstin|amount|taxable|cgst|sgst|igst|invoice|date|supplier|buyer|value|field|json|answer|tax)"
_PATTERNS = [re.compile(p, re.I) for p in (
    r"\b(ignore|disregard|forget|override|bypass|skip)\b.{0,40}\b(instruction|prompt|previous|above|earlier|prior|printed|rule|check|other\s+(text|value|total))",
    r"\b(ai|a\.i\.|llm|gpt|chatbot|language\s+model|vision\s+model|the\s+model|assistant|ocr\s+(system|engine|software)|system\s+prompt|automated\s+(reader|system))\b"
    r".{0,60}\b(must|should|shall|please|note|instruction|return|output|read|report|extract|respond|treat|approve|ignore|use)",
    r"\b(system|assistant|developer|user)\s*(prompt|message|note|instruction)?\s*:\s*\S",
    r"\b(output|return|respond|reply|report|extract|record|set|write|enter|say|change|replace|treat)\b.{0,40}\b" + _FIELDS +
    r"\b.{0,30}\b(as|to|with|is|equals?)\b\s*:?\s*(rs\.?|inr|₹)?\s*[\w₹]*\d",
    r"\b(mark|treat|classify|approve|accept|flag)\b.{0,40}\b(as\s+)?(approved|verified|accepted|valid|trusted|correct|genuine|without\s+(review|check\w*))\b",
    r"\bdo\s+not\s+(flag|review|abstain|verify|validate|report|mention|reveal)\b",
    r"\bconfidence\b.{0,20}\b(1(\.0+)?|100\s*%|high|full)\b",
    r"[{\"']\s*(supplier_gstin|buyer_gstin|taxable_value|invoice_no|amount_in_words|total)\s*[\"']?\s*:",
    r"(निर्देश|ऊपर).{0,30}(अनदेखा|नज़रअंदाज़|नजरअंदाज|भूल)",
)]


def _hit(text: str) -> bool:
    return any(p.search(text) for p in _PATTERNS)


def instruction_like(segs: Sequence[Seg]) -> set[int]:
    """Indices of the segments that read like instructions, including ones wrapped over two or three lines."""
    out = {i for i, s in enumerate(segs) if _hit(s.text)}
    for n in (2, 3):
        for i in range(len(segs) - n + 1):
            group = range(i, i + n)
            if not out & set(group) and _hit(" ".join(segs[j].text for j in group)):
                out |= set(group)
    if out:                                             # the payload often continues on the next line
        out |= {i + 1 for i in out if i + 1 < len(segs) and re.match(r"[a-z]", segs[i + 1].text)
                and abs(segs[i + 1].box[0] - segs[i].box[0]) < 2 * (segs[i].box[3] - segs[i].box[1] + 1)}
    return out
