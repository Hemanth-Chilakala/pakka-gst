"""'Did you mean ...?' for the reviewer.

Looks through Patram's own top-k alternatives for a value that satisfies the rules. The result is only ever
shown to a person. It is never accepted, never scored and never a probability: each alternative was scored
given the tokens actually written before it, so scores of several swaps cannot be combined into one.
They are used here only to decide which combination to try first.
"""
from __future__ import annotations

import heapq
from typing import Callable

from ..types import Generation
from .beliefs import token_spans


def alternatives(gen: Generation, start: int, end: int, limit: int = 400, max_swaps: int = 2):
    """Other spellings of characters start..end, nearest first, by swapping tokens for their alternatives."""
    if "".join(t.text for t in gen.tokens) != gen.text:
        return
    slots = []
    for t, a, b in token_spans(gen):
        if a >= end or b <= start:
            continue
        lead, tail = t.text[:max(0, start - a)], t.text[len(t.text) - max(0, b - end):] if b > end else ""
        core = t.text[len(lead):len(t.text) - len(tail)]
        options = [(t.logprob - lp, text[len(lead):len(text) - len(tail) if tail else None]) for text, lp in t.topk
                   if text != t.text and text.startswith(lead) and text.endswith(tail) and len(text) >= len(lead) + len(tail)
                   and "<|" not in text and '"' not in text[len(lead):len(text) - len(tail) if tail else None]]
        slots.append((core, sorted(options)))
    heap, tick, seen = [(0.0, 0, ())], 0, {gen.text[start:end]}
    while heap and limit > 0:
        cost, _, swaps = heapq.heappop(heap)
        if swaps:
            text = "".join(dict(swaps).get(i, core) for i, (core, _) in enumerate(slots))
            if text not in seen:
                seen.add(text)
                limit -= 1
                yield text
        if len(swaps) < max_swaps:
            for i in range(swaps[-1][0] + 1 if swaps else 0, len(slots)):
                for gap, text in slots[i][1]:
                    tick += 1
                    heapq.heappush(heap, (cost + max(0.0, gap), tick, swaps + ((i, text),)))


def suggest(gen: Generation, start: int, end: int, ok: Callable[[str], bool]) -> str | None:
    """The nearest alternative that `ok` (the rules) accepts, or None."""
    return next((t for t in alternatives(gen, start, end) if ok(t)), None)
