"""On-disk cache of generations: one JSON object per line, gzipped once a run is finished.

A record carries the whole request, so its key can be recomputed and checked:

    k   cache key          im  image hashes       p   prompt         n / tk  max_new_tokens / topk
    rev model revision     pt  prompt tokens      s   seconds        be / dt backend and number type that produced it
    t   token texts        i   token ids          l   token log-probs
    a   per token, [text, log-prob, text, log-prob, ...] best first

Log-probs are integers in units of 1e-4 nats. `"".join(t)` is the generated text. When the best alternative is the
token itself (always, for greedy decoding) it is left out of `a` and put back on reading.
"""
from __future__ import annotations

import gzip
import json
import os
from collections import Counter
from pathlib import Path
from typing import Iterable, Iterator

from pakka.types import Generation, Token

from .keys import Request, cache_key

SCALE = 10_000


def _q(x: float) -> int:
    return round(max(x, -1e4) * SCALE)


def encode(req: Request, tokens: list[Token], prompt_tokens: int, seconds: float, backend: str,
           dtype: str, stopped: str | None = None) -> dict:
    """`stopped`: why the runner ended the answer itself ("loop"). Stored as "why", and only then."""
    alts = []
    for t in tokens:
        top = t.topk[: req.topk]
        if top and top[0][0] == t.text and _q(top[0][1]) == _q(t.logprob):
            top = top[1:]
            flat: list = []
        else:
            flat = [None]  # marks a list that is stored in full
        for text, lp in top:
            flat += [text, _q(lp)]
        alts.append(flat)
    return {"k": req.key, "rev": req.revision, "im": req.image_shas, "p": req.prompt, "n": req.max_new_tokens,
            "tk": req.topk, "pt": prompt_tokens, "s": round(seconds, 3), "be": backend, "dt": dtype,
            "t": [t.text for t in tokens], "i": [t.id for t in tokens], "l": [_q(t.logprob) for t in tokens], "a": alts,
            **({"why": stopped} if stopped else {})}


def decode(rec: dict) -> Generation:
    tokens = []
    for text, i, lp, flat in zip(rec["t"], rec["i"], rec["l"], rec["a"], strict=True):
        full = bool(flat) and flat[0] is None
        pairs = flat[1:] if full else flat
        top = [(pairs[i], pairs[i + 1] / SCALE) for i in range(0, len(pairs), 2)]
        if not full:
            top.insert(0, (text, lp / SCALE))
        tokens.append(Token(text, lp / SCALE, top, i))
    return Generation("".join(rec["t"]), tokens, rec["pt"], rec["s"], rec["k"],
                      truncated=len(tokens) >= rec["n"] or "why" in rec, backend=rec["be"], dtype=rec["dt"])


def source(rec: dict) -> str:
    """Where a record came from, for example "local-cpu/bf16". Not part of the key, so always visible instead."""
    return f"{rec['be']}/{rec['dt']}"


def record_key(rec: dict) -> str:
    return cache_key(rec["im"], rec["p"], rec["n"], rec["tk"], rec["rev"])


def dumps(rec: dict) -> str:
    return json.dumps(rec, ensure_ascii=False, separators=(",", ":"))


def read_lines(path: Path) -> Iterator[tuple[str, str]]:
    """(key, raw line) for every whole record. A line cut short by an interrupted run is skipped."""
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="\n") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)["k"], line
            except (json.JSONDecodeError, KeyError, TypeError):
                continue


def shard_files(root: Path) -> list[Path]:
    """Finished shards first, then the plain files of runs that are still going (or were interrupted)."""
    root = Path(root)
    if root.is_file():
        return [root]
    return sorted(root.rglob("*.jsonl.gz")) + sorted(root.rglob("*.jsonl"))


class Cache:
    """All shards under a folder, indexed by key. On duplicates the first record found wins."""

    def __init__(self, root: str | os.PathLike):
        self.root = Path(root)
        self.lines: dict[str, str] = {}
        for path in shard_files(self.root):
            for key, line in read_lines(path):
                self.lines.setdefault(key, line)

    def __contains__(self, key: str) -> bool:
        return key in self.lines

    def __len__(self) -> int:
        return len(self.lines)

    def record(self, key: str) -> dict | None:
        line = self.lines.get(key)
        return None if line is None else json.loads(line)

    def sources(self) -> dict[str, int]:
        """How many records each backend and number type produced. Results should name them when there are several."""
        return dict(Counter(source(json.loads(line)) for line in self.lines.values()))

    def loops(self) -> list[str]:
        """Keys of the answers the runner stopped because they repeated themselves without end."""
        return [k for k, line in self.lines.items() if '"why":"loop"' in line and json.loads(line).get("why") == "loop"]

    def get(self, key: str) -> Generation | None:
        rec = self.record(key)
        return None if rec is None else decode(rec)


class Appender:
    """Crash-safe writer: one whole line per record, flushed at once."""

    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        torn = self.path.exists() and self.path.stat().st_size > 0 and self.path.read_bytes()[-1:] != b"\n"
        self.f = open(self.path, "a", encoding="utf-8", newline="\n")
        if torn:
            self.f.write("\n")

    def add(self, rec: dict) -> None:
        self.f.write(dumps(rec) + "\n")
        self.f.flush()

    def close(self) -> None:
        self.f.close()


def write_shard(path: str | os.PathLike, lines: Iterable[str]) -> None:
    """Atomic, and byte-identical for the same records (sorted, no timestamp)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
        for line in lines:
            gz.write(line.encode() + b"\n")
    os.replace(tmp, path)
