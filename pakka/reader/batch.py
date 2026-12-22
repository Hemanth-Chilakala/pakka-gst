"""Answer everything in a jobs folder and put the answers in the cache.

    python -m pakka.reader.batch JOBS --backend cpu    --model WEIGHTS
    python -m pakka.reader.batch JOBS --backend cuda   --model WEIGHTS
    python -m pakka.reader.batch JOBS --backend kaggle --engine vllm      (or --check CPU_ANSWERS)

Safe to interrupt and to repeat. Answers land in CACHE/<backend>-<dtype>.partial.jsonl one by one; at the end of a run
they are folded into CACHE/<backend>-<dtype>.jsonl.gz and the answered requests leave the queue.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cache import Cache
from .jobs import JobQueue
from .merge import merge
from .run import drive, todo


def settle(cache: Path, name: str, jobs: JobQueue, parts: list[Path]) -> dict:
    """Fold answer files into the backend's shard, then drop answered requests. The order matters: a crash in between
    leaves answers in two places (harmless) and never in none."""
    target = cache / f"{name}.jsonl.gz"
    parts = [p for p in parts if p.exists()]
    stats = merge(target, [*([target] if target.exists() else []), *parts]) if parts else {}
    answered = set(Cache(cache).lines) if cache.exists() else set()
    jobs.discard({r.key for r in jobs.pending() if r.key in answered})
    for p in parts:
        p.unlink()
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("jobs", type=Path)
    ap.add_argument("--backend", required=True, choices=["cpu", "cuda", "kaggle"])
    ap.add_argument("--cache", type=Path, default=Path("cache"))
    ap.add_argument("--model", type=Path, help="weights folder (cpu and cuda)")
    ap.add_argument("--dtype", choices=["bf16", "fp16", "fp32"], help="default: bf16; kaggle always uses fp16")
    ap.add_argument("--threads", type=int, default=4, help="CPU threads; one per physical core is fastest")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--kv-gb", type=float)
    ap.add_argument("--hours", type=float, help="start nothing new after this long")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--engine", choices=["vllm", "local"], help="kaggle: the engine that passed pakka.reader.gate; with --check: try only this one")
    ap.add_argument("--check", type=Path, help="kaggle: CPU answers to the smoke bills; the session validates first")
    a = ap.parse_args(argv)

    jobs, dtype = JobQueue(a.jobs), a.dtype or "bf16"
    if a.backend == "kaggle":
        from . import kaggle
        return kaggle.main_for_batch(jobs, a.cache, a.engine, a.check, a.hours or 8.0, settle)

    name = f"transformers-{a.backend}-{dtype}"
    part = a.cache / f"{name}.partial.jsonl"
    settle(a.cache, name, jobs, [part])
    requests = todo(jobs, a.cache)[: a.limit]
    print(f"{len(requests)} requests to answer", flush=True)
    if not requests:
        return 0
    if a.model is None:
        ap.error("--model is needed for this backend")
    from .local import LocalEngine
    engine = LocalEngine(a.model, a.backend, dtype, a.batch, a.kv_gb, a.threads)
    stats = drive(engine, jobs, requests, part, a.hours)
    print(json.dumps(stats | {"merge": settle(a.cache, name, jobs, [part])}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
