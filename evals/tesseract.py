"""A reader that is not Patram, for scale: Tesseract words plus simple label rules, on receipts.

It uses the same label words as the receipt pipeline, so the comparison is about reading, not about label lists.
"""
from __future__ import annotations

from pakka.signals.layout import segments_from_words

from .judge import cord_amounts
from .receipts import _rows


def receipt(words) -> dict[str, str]:
    out: dict[str, str] = {}
    for name, row in _rows(segments_from_words(words or [])):
        amounts = [s.text for s in row if cord_amounts(s.text)]
        if name and amounts:
            last = max(row, key=lambda s: s.box[2] if s.text in amounts else -1).text
            biggest = max(cord_amounts(last))
            if name != "total" or name not in out or biggest > max(cord_amounts(out[name])):
                out.setdefault(name, "")
                out[name] = f"{biggest:f}"
    return out
