"""Merge cache shards into one file.

    python -m pakka.reader.merge OUT.jsonl.gz IN [IN ...]      IN is a shard or a folder of shards
    python -m pakka.reader.merge --check IN [IN ...]           only recompute and verify every key

Earlier inputs win when two shards hold the same key. If the two texts differ, that is reported as a conflict: it means
two backends disagreed, not that the merge failed. Records from more than one backend or number type are merged only
with --mixed, so CPU and GPU answers never end up in one file by accident.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cache import read_lines, record_key, shard_files, source, write_shard


def collect(inputs: list[Path]) -> tuple[dict[str, str], dict]:
    kept: dict[str, str] = {}
    stats: dict = {"read": 0, "duplicate": 0, "conflict": 0, "bad_key": 0, "sources": {}}
    for path in (f for i in inputs for f in shard_files(Path(i))):
        for key, line in read_lines(path):
            stats["read"] += 1
            rec = json.loads(line)
            if record_key(rec) != key:
                stats["bad_key"] += 1
            elif key in kept:
                stats["duplicate"] += 1
                stats["conflict"] += json.loads(kept[key])["t"] != rec["t"]
            else:
                kept[key] = line
                stats["sources"][source(rec)] = stats["sources"].get(source(rec), 0) + 1
    return kept, stats


def merge(out: Path, inputs: list[Path], mixed: bool = False) -> dict:
    missing = [str(i) for i in inputs if not Path(i).exists()]
    if missing:
        raise FileNotFoundError(", ".join(missing))
    kept, stats = collect(inputs)
    if len(stats["sources"]) > 1 and not mixed:
        raise ValueError(f"inputs come from different backends {stats['sources']}; pass --mixed to allow that")
    write_shard(out, (kept[k] for k in sorted(kept)))
    return stats | {"written": len(kept)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--mixed", action="store_true", help="allow records from several backends in one file")
    ap.add_argument("paths", nargs="+", type=Path)
    a = ap.parse_args(argv)
    if a.check:
        stats = collect(a.paths)[1]
    else:
        if len(a.paths) < 2 or not a.paths[0].name.endswith(".jsonl.gz"):
            ap.error("need OUT.jsonl.gz and at least one input")
        stats = merge(a.paths[0], a.paths[1:], a.mixed)
    print(json.dumps(stats))
    return 1 if stats["bad_key"] else 0


if __name__ == "__main__":
    sys.exit(main())
