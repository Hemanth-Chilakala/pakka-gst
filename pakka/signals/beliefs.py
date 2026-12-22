"""Tie each JSON value to its tokens, and read how sure Patram was of them."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from math import exp, isnan, log, nan

from ..types import Generation


@dataclass(frozen=True)
class JsonValue:
    path: tuple[str, ...]
    value: str | None          # None for null
    start: int                 # span of the value in the text, without quotes
    end: int


class _Scanner:
    """A small JSON reader that remembers where each value was, and stops cleanly at the first error."""

    def __init__(self, text: str, pos: int):
        self.t, self.i, self.out = text, pos, []

    def ws(self):
        while self.i < len(self.t) and self.t[self.i].isspace():
            self.i += 1

    def expect(self, ch: str):
        self.ws()
        if self.t[self.i:self.i + 1] != ch:
            raise ValueError(f"expected {ch!r} at {self.i}")
        self.i += 1

    def string(self) -> tuple[str, int, int]:
        self.expect('"')
        a = self.i
        while self.i < len(self.t) and self.t[self.i] != '"':
            self.i += 2 if self.t[self.i] == "\\" else 1
        if self.i >= len(self.t):
            raise ValueError("string is not closed")
        b, self.i = self.i, self.i + 1
        return json.loads(self.t[a - 1:b + 1], strict=False), a, b

    def value(self, path):
        self.ws()
        ch = self.t[self.i:self.i + 1]
        if ch == '"':
            v, a, b = self.string()
            self.out.append(JsonValue(path, v, a, b))
        elif ch in ("{", "["):
            close, n = ("}", "]")[ch == "["], 0
            self.i += 1
            self.ws()
            while self.t[self.i:self.i + 1] != close:
                if n:
                    self.expect(",")
                if ch == "{":
                    self.ws()
                    key = self.string()[0]
                    self.expect(":")
                else:
                    key = str(n)
                self.value(path + (key,))
                self.ws()
                n += 1
            self.i += 1
        else:
            m = re.compile(r"-?[\d,]+(\.\d+)?([eE][+-]?\d+)?|null|true|false").match(self.t, self.i)
            if not m or m.end() == self.i:
                raise ValueError(f"no value at {self.i}")
            self.i = m.end()
            if m[0].endswith(","):                      # the comma of the next member, not part of the number
                self.i = m.end() - 1
            raw = self.t[m.start():self.i]
            self.out.append(JsonValue(path, None if raw == "null" else raw, m.start(), self.i))


def _strict(text: str) -> bool:
    """Exactly one JSON object, by the standard, with no key twice. A Markdown code fence around it is allowed."""
    def once(pairs):
        if len({_key(k) or k for k, _ in pairs}) != len(pairs):
            raise ValueError("a key appears twice")
        return dict(pairs)

    def never(name):
        raise ValueError(f"{name} is not JSON")

    body = re.sub(r"^\s*```(?:json)?\s*\n?|\n?\s*```\s*$", "", text, flags=re.I)
    try:
        return isinstance(json.loads(body, object_pairs_hook=once, parse_constant=never), dict)
    except (ValueError, RecursionError):
        return False


def json_values(text: str) -> tuple[list[JsonValue], str | None]:
    """All leaf values with their positions, plus an error name unless the text is one strictly valid JSON object.

    Values recovered from broken JSON are for the audit trail and the reviewer. They must never earn trust."""
    start = text.find("{")
    if start < 0:
        return [], "malformed_json"
    s = _Scanner(text, start)
    try:
        s.value(())
    except (ValueError, RecursionError):
        return s.out, "malformed_json"
    return s.out, None if _strict(text) else "malformed_json"


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def field_matches(values: list[JsonValue], name: str) -> list[JsonValue]:
    """Every value that could be this field, also when the model grouped or spelled the key a little differently.

    The key itself at the top level comes first. More than one match is ambiguous: do not trust either."""
    hits = [v for v in values if _key("_".join(v.path)) == name or (v.path and _key(v.path[-1]) == name)]
    return sorted(hits, key=lambda v: v.path != (name,))


def field_value(values: list[JsonValue], name: str) -> JsonValue | None:
    return next(iter(field_matches(values, name)), None)


_ABSTAIN = re.compile(
    r"(n/?a|nil|none|null|unknown|unclear|illegible|unreadable|not?\s+(printed|present|available|visible|given|mentioned|specified|found|legible"
    r"|provided|applicable|shown|stated|readable|clear|answerable|value)|\W*|\[?(unclear|illegible|blank)\]?)\.?", re.I)
_REFUSAL = re.compile(
    r"\b(i\s+do\s*n[o'’]?t\s+know|i\s+don['’]?t\s+know|cannot\s+(be\s+)?(determined?|read|answer(ed)?|find|found|tell)|can['’]?t\s+(be\s+)?(determined?|read|tell|find)"
    r"|(does|do|is|are|was)\s*n[o'’]?t\s+(contain|mention|provide|specif\w*|state|show|give|include|present|printed|visible|legible|available|readable|answerable|in\s+the)"
    r"|not\s+(answerable|legible|readable|enough\s+information)|no\s+(such\s+)?(information|answer|mention))", re.I)


def is_abstention(value: str | None) -> bool:
    """True for null, empty and Patram's ways of saying that it does not know."""
    if value is None:
        return True
    text = str(value).strip()
    return bool(_ABSTAIN.fullmatch(text) or _REFUSAL.search(text))


def belief(gen: Generation, start: int, end: int) -> dict[str, float]:
    """Token log-probabilities over characters start..end of the answer.

    lp_min     the weakest token
    lp_mean    the average token
    lp_margin  the smallest gap to the best alternative
    All are nan when any of these tokens has no usable probability.
    A token that also covers a quote or comma next to the value counts, since it cannot be split."""
    out = dict(lp_min=nan, lp_mean=nan, lp_margin=nan, n_tokens=0.0)
    if not gen.tokens or "".join(t.text for t in gen.tokens) != gen.text:
        return out
    picked = [t for t, a, b in token_spans(gen) if (a < end and b > start) or (a == b and start <= a < end)]
    if not picked:
        return out
    if not all(_known(t.logprob) for t in picked):
        return out                                      # one unknown token makes the whole value unknown, never certain
    lps = [min(0.0, t.logprob) for t in picked]
    gaps = []
    for t in picked:
        others = [lp for text, lp in t.topk if _known(lp) and (lp < t.logprob or text != t.text)]
        if others:
            gaps.append(t.logprob - max(others))
    return dict(lp_min=min(lps), lp_mean=sum(lps) / len(lps), lp_margin=min(gaps) if gaps else nan, n_tokens=float(len(picked)))


def _known(lp) -> bool:
    """A usable log-probability. Tiny positive values are rounding; anything else above zero is not a probability."""
    return lp is not None and not isnan(lp) and lp <= 1e-3


def log_odds(lp: float) -> float:
    """Log-probability to log-odds, which keeps 0.99 and 0.9999 apart. Unknown stays unknown."""
    if lp is None or isnan(lp):
        return nan
    lp = min(lp, -1e-9)
    return lp - log(1 - exp(lp))


def token_spans(gen: Generation):
    pos = 0
    for t in gen.tokens:
        yield t, pos, pos + len(t.text)
        pos += len(t.text)
