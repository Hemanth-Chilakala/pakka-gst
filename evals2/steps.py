"""Collect the answers of version 2. Every step refuses pages that the plan does not allow yet, and prints counts only.

    python -m evals2.steps stock ocr --only cord gst --roles fit                 OCR words of the pages
    python -m evals2.steps stock collect --only cord gst --roles fit --jobs Q    queue what is missing in Q. Exit code 3: answer the queue, then again
    python -m evals2.steps stock check --only cord gst --roles fit               make the evidence again and note that it came out the same
    python -m evals2.steps adapted fold ANSWERS ... --jobs Q                     put answers from tune.kaggle_run into the caches, each model's into its own,
                                                                                 and take what is answered out of Q
    python -m evals2.steps stock tune --only cord                                what the fit pages say (fit only)

`adapted` asks both models; run `stock` first, so that Read B is there. Original Patram alone can answer the queue of `stock`:
python -m pakka.reader.batch Q --backend kaggle --engine local --cache cache2/stock
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OMP_THREAD_LIMIT", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from evals import collect, config, ocr, protocol, run, truth, tune
from pakka.reader.cache import Cache, dumps, read_lines, record_key, shard_files, source, write_shard
from pakka.reader.jobs import JobQueue
from pakka.reader.keys import MODEL_REVISION

from . import plan, world


def fill(names, roles, workers: int) -> None:
    protocol.require(world.TIER, roles)
    for name in names:
        if "test" in roles:
            truth.check_frozen(name)
        pages = truth.load(name, world.TIER, roles)
        if name == "cord":
            collect.unpack_cord({p.doc_id for p in pages})
        with ProcessPoolExecutor(workers) as pool:
            n = sum(pool.map(partial(ocr.fill, name, str(world.cache_folder("stock"))), pages, chunksize=2), Counter())
        print(f"{name}: {len(pages)} pages, " + ", ".join(f"{e} {k} {v}" for (e, k), v in sorted(n.items())), flush=True)


def prune(jobs: Path) -> int:
    """Take out of the queue whatever either cache has an answer to, so that no GPU is asked twice. Returns how many requests are left."""
    queue = JobQueue(jobs)
    waiting = {r.key for r in queue.pending()}
    if done := waiting & {k for w in ("stock", "adapted") if world.cache_folder(w).exists() for k in Cache(world.cache_folder(w)).lines}:
        queue.discard(done)
    print(f"{config.show(jobs)}: {len(done)} answered requests removed, {len(waiting) - len(done)} left")
    return len(waiting) - len(done)


def allowed(names, roles) -> None:
    """Outside fit, part 1 with its rules must be as it was committed. Test bills, and the photos of them, are not touched before the plan is complete: part 2, or
    the decision against the adapter. Every test set is frozen and committed."""
    now = world.WORLD
    if set(roles) - {"fit"}:
        if "test" in roles and {"gst", "photo"} & set(names):
            if now not in plan.decided():
                raise truth.IntegrityError("version 2 goes on without the adapter: there is nothing to do for `adapted`")
        else:
            plan.check(world.plan_path("stock"), "stock")
        world.enter(now)
    for name in names if "test" in roles else ():
        truth.check_frozen(name)


def fold(inputs: list[Path], jobs: Path) -> None:
    """Answers of two models may come home in one file. Each goes into the cache of its own model, and nothing else is let in. Then the queue `jobs` is pruned.

    The key of an adapted answer names the weights only. So `adapters.json`, which the session wrote beside its answers from the files it had loaded, must show
    both hashes of our adapter, and every adapted answer is stored together with them ("ad")."""
    mine = world.adapter()
    places = {(MODEL_REVISION, world.ENGINE): world.cache_folder("stock") / "transformers-cuda-fp16.jsonl.gz",
              (mine["revision"], mine["engine"]): world.cache_folder("adapted") / f"{mine['name']}-fp16.jsonl.gz"}
    new: dict[Path, dict[str, str]] = {p: {} for p in places.values()}
    if not inputs or (lost := [str(i) for i in inputs if not i.exists() or not any(True for f in shard_files(i) for _ in read_lines(f))]):
        raise truth.IntegrityError(f"no answers in {', '.join(lost) if inputs else 'nothing'}: was the session fetched?")
    for path in (f for i in inputs for f in shard_files(i)):
        beside = path.parent / "adapters.json"
        loaded = json.loads(beside.read_text(encoding="utf-8")).get(mine["revision"], {}) if beside.exists() else {}
        for key, line in read_lines(path):
            rec = json.loads(line)
            if record_key(rec) != key or (where := places.get((rec["rev"], source(rec)))) is None:
                raise truth.IntegrityError(f"{path.name}: answer {key[:12]} from {source(rec)}, revision {rec['rev']}, belongs to neither model or not to its key")
            if rec["rev"] == mine["revision"]:
                if [loaded.get("sha256"), loaded.get("config_sha256")] != world.files_of(mine):
                    raise truth.IntegrityError(f"{beside.name} beside {path.name} does not show that the session loaded both files of {mine['name']} (weights and configuration)")
                line = dumps(rec | {"ad": world.files_of(mine)})
            new[where].setdefault(key, line)
    for path, lines in new.items():
        old = dict(read_lines(path)) if path.exists() else {}
        if changed := sum(json.loads(old[k])["t"] != json.loads(x)["t"] for k, x in lines.items() if k in old):
            print(f"{changed} answers were there already with another text; the first ones stay")
        both = lines | old
        write_shard(path, (both[k] for k in sorted(both)))
        print(f"{path.relative_to(world.CACHE2).as_posix()}: {len(both) - len(old)} new, {len(both)} in all")
    prune(jobs)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("world", choices=["stock", "adapted"])
    ap.add_argument("step", choices=["ocr", "collect", "check", "fold", "tune"])
    ap.add_argument("answers", nargs="*", type=Path)
    ap.add_argument("--only", nargs="+", choices=["gst", "cord", "photo"], default=["gst"])
    ap.add_argument("--roles", nargs="+", choices=config.ROLES, default=["fit"])
    ap.add_argument("--jobs", type=Path, default=Path("jobs"))
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    world.enter(a.world)
    try:
        if a.world == "adapted" and "cord" in a.only:
            raise truth.IntegrityError("receipts are read by original Patram only (rules.json)")
        if a.step in ("ocr", "collect", "check"):
            allowed(a.only, a.roles)
        if a.step == "ocr":
            fill(a.only, a.roles, a.workers)
        elif a.step == "fold":
            fold(a.answers, a.jobs)
        elif a.step == "check":
            return collect.check(a.only, world.TIER, a.roles, workers=a.workers)
        elif a.step == "collect":
            prune(a.jobs)
            state = collect.collect(a.only, world.TIER, a.roles, config.CACHE, a.jobs, a.workers)
            print("; ".join(f"{n}: {d} pages done, {w} waiting for the model" for n, (d, w) in state.items()))
            return 3 if any(w for _, w in state.values()) else 0
        else:
            with ProcessPoolExecutor(a.workers) as pool:
                for n in a.only:
                    print(tune.dataset(pool, run.load_fit(n, world.TIER, world.cache())), flush=True)
    except truth.IntegrityError as e:
        print(f"\nSTOPPED\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
