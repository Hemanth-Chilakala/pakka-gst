"""Answer a jobs folder on this machine. Needs a weights folder and nothing else, so it runs on any CPU or CUDA box.

    python -m pakka.reader.run --jobs JOBS --model WEIGHTS --out DIR [--device cuda] [--dtype bf16] [--hours 8]

Answers are appended to DIR/<worker>.jsonl one by one. Stop it at any time and start it again with the same command: it
skips what DIR already holds. With --hours it starts no new page near the limit and exits cleanly.
"""
from __future__ import annotations

import argparse
import json
import signal
import sys
import time
from pathlib import Path

from .cache import Appender, Cache
from .jobs import JobQueue


def shard(requests: list, index: int, count: int) -> list:
    """Split work by page, so that prompts on one page stay in one process and share its key/value cache."""
    return [r for r in requests if int((r.image_shas or [r.key])[0][:8], 16) % count == index]


def todo(jobs: JobQueue, *done: Path) -> list:
    have = [Cache(d) for d in done]
    return [r for r in jobs.pending() if not any(r.key in c for c in have)]


def drive(engine, jobs: JobQueue, requests: list, out: Path, hours: float | None = None, every: float = 30) -> dict:
    """Run `requests` through any engine with a `run(requests, load=, stop=)` generator, saving each answer at once."""
    start, asked, last = time.monotonic(), {"stop": False}, 0.0
    try:
        previous = signal.signal(signal.SIGTERM, lambda *_: asked.update(stop=True))
    except ValueError:  # not the main thread
        previous = None
    stop = lambda: asked["stop"] or (hours is not None and time.monotonic() - start > hours * 3600)
    writer, done, tokens = Appender(out), 0, 0
    try:
        for rec in engine.run(requests, load=jobs.load_images, stop=stop):
            writer.add(rec)
            done += 1
            tokens += len(rec["t"])
            now = time.monotonic() - start
            if now - last > every:
                last = now
                print(f"{done}/{len(requests)} answers, {tokens} tokens, {now / 60:.1f} min, "
                      f"{done / now * 3600:.0f} answers/h", flush=True)
    finally:
        writer.close()
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)
    seconds = time.monotonic() - start
    return {"answers": done, "left": len(requests) - done, "tokens": tokens, "seconds": round(seconds, 1),
            **{k: round(v, 2) for k, v in engine.stats.items()}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", required=True, type=Path)
    ap.add_argument("--model", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--device", default="auto", help="cpu, cuda (splits over GPUs if needed), cuda:0, ... or auto")
    ap.add_argument("--engine", default="local", choices=["local", "vllm"], help="vllm needs vLLM 0.30.0 and a GPU")
    ap.add_argument("--dtype", default="bf16", choices=["bf16", "fp16", "fp32"])
    ap.add_argument("--batch", type=int, default=16, help="rows decoded together")
    ap.add_argument("--kv-gb", type=float, help="memory for key/values (default: from free memory)")
    ap.add_argument("--threads", type=int, help="CPU threads")
    ap.add_argument("--hours", type=float, help="start nothing new after this long")
    ap.add_argument("--limit", type=int, help="answer at most this many requests")
    ap.add_argument("--only", type=Path, help="file with one request key per line; the rest of the queue is left alone")
    ap.add_argument("--worker", default="0/1", help="i/n: take the i-th of n parts of the queue")
    a = ap.parse_args(argv)

    index, count = map(int, a.worker.split("/"))
    jobs = JobQueue(a.jobs)
    requests = shard(todo(jobs, a.out), index, count)
    if a.only:
        only = set(a.only.read_text().split())
        requests = [r for r in requests if r.key in only]
    requests = requests[: a.limit]
    print(f"worker {a.worker}: {len(requests)} requests to answer", flush=True)
    if not requests:
        return 0
    import torch

    if a.engine == "vllm":
        from .vllm_engine import LARGEST_IMAGE, VllmEngine
        # vLLM forks or spawns its own processes, so CUDA is only counted here, not started
        engine = VllmEngine(a.model, a.dtype, torch.cuda.device_count() if a.device in ("auto", "cuda") else 1,
                            context=max(LARGEST_IMAGE * len(r.image_shas) + 700 + r.max_new_tokens for r in requests),
                            images=max(1, max(len(r.image_shas) for r in requests)), rows=a.batch)
        stats = drive(engine, jobs, requests, a.out / f"worker{index}of{count}.jsonl", a.hours)
        print(json.dumps(stats), flush=True)
        return 0
    from .local import LocalEngine
    device = a.device if a.device != "auto" else ("cuda" if torch.cuda.is_available() else "cpu")
    engine = LocalEngine(a.model, device, a.dtype, a.batch, a.kv_gb, a.threads)
    stats = drive(engine, jobs, requests, a.out / f"worker{index}of{count}.jsonl", a.hours)
    print(json.dumps(stats), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
