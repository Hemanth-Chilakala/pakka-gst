"""Token ids to text, the same way for every backend. Needs only the model's tokenizer.json."""
from __future__ import annotations

import codecs
import json
from pathlib import Path
from typing import Iterable, Sequence

from pakka.types import Token

EOS_IDS = frozenset({100257, 100265})  # generation_config.json: <|endoftext|>, <|im_end|>


def _byte_table() -> dict[str, int]:
    """GPT-2's printable stand-ins for raw bytes."""
    keep = [*range(33, 127), *range(161, 173), *range(174, 256)]
    table = {chr(b): b for b in keep}
    rest = (b for b in range(256) if b not in set(keep))
    return table | {chr(256 + n): b for n, b in enumerate(rest)}


class TokenDecoder:
    def __init__(self, tokenizer_json: str | Path):
        spec = json.loads(Path(tokenizer_json).read_text(encoding="utf-8"))
        table = _byte_table()
        self.bytes: dict[int, bytes] = {i: bytes(table[c] for c in s) for s, i in spec["model"]["vocab"].items()
                                        if all(c in table for c in s)}
        self.special: dict[int, str] = {}
        for t in spec["added_tokens"]:
            self.bytes[t["id"]] = t["content"].encode()
            if t["special"]:
                self.special[t["id"]] = t["content"]

    def pieces(self, ids: Iterable[int]) -> list[str]:
        """One string per token, joining to the full text. A character split over tokens goes to the last of them.

        Special tokens give "", as with skip_special_tokens."""
        dec = codecs.getincrementaldecoder("utf-8")("replace")
        out = ["" if i in self.special else dec.decode(self.bytes.get(i, b"")) for i in ids]
        tail = dec.decode(b"", final=True)
        if tail and out:
            out[-1] += tail
        return out

    def single(self, i: int) -> str:
        """Text of an alternative. Special tokens keep their name, so "stop here" is visible as <|im_end|>."""
        return self.special.get(i) or self.bytes.get(i, b"").decode("utf-8", "replace")

    def tokens(self, ids: list[int], steps: Sequence[tuple[float, Sequence[int], Sequence[float]]]) -> list[Token]:
        """`steps` has (log-prob of the chosen token, ids of the best tokens, their log-probs) for every id.
        A final end token is dropped."""
        if ids and ids[-1] in EOS_IDS:
            ids = ids[:-1]
        out = []
        for i, text, (lp, best, lps) in zip(ids, self.pieces(ids), steps):
            top = [(text if j == i else self.single(j), p) for j, p in zip(best, lps)]
            out.append(Token(text, lp, top, i))
        return out


# Among 859 finished answers the longest exact repetition had 367 tokens (13 empty table rows, as printed). Answers that ran
# into their limit repeated for 1,492 tokens or more. Nothing was seen in between.
LOOP_SPAN, LOOP_PERIOD, LOOP_EVERY = 768, 64, 32


def looping(ids: list[int]) -> bool:
    """The last LOOP_SPAN tokens are one piece of at most LOOP_PERIOD tokens over and over, without any change.

    Looks only at every LOOP_EVERY-th token, so where an answer stops depends on the answer alone."""
    n = len(ids)
    if n < LOOP_SPAN or n % LOOP_EVERY:
        return False
    tail = ids[-LOOP_SPAN:]
    return any(tail[p:] == tail[:-p] for p in range(1, LOOP_PERIOD + 1) if tail[-1] == tail[-1 - p])
