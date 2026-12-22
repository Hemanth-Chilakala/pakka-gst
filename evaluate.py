"""Recompute every reported number from the released cache, on a laptop, without the model.

    python evaluate.py                    all benchmarks in the released cache, at the released tier
    python evaluate.py --tier M           another tier (S, M and L are nested: a larger one reuses a smaller one)
    python evaluate.py --only dude cord   some benchmarks
    python evaluate.py --quick            smoke test of the whole code path on made-up data (under a minute, not a result)
    python evaluate.py --other-engine DIR also compare with answers of another engine for the same pages (a table of its own)
    python evaluate.py --live             run Patram for whatever is not cached yet, then evaluate (needs the images and a GPU,
                                          or patience on a CPU); see `python -m evals.collect --help`

Before that, in this order (evals/protocol.py):

    python evaluate.py --freeze gst       record the hash of a finished test set, once
    python evaluate.py --freeze-plan      fix weights, thresholds and bets on the fit split alone, once, in evals/frozen_plan.json

It stops with an error if a model call is missing from the cache, a cached call does not match its key, the test set
changed since it was frozen, anything is shared between fit, calibrate and test, the code, prompts, settings or fit data
are not those of the frozen plan, the stored signals were not made by this code from exactly these calls and made again with the same result
(`python -m evals.collect --check`, which needs the page images), the proof gate did not run on every value, or the answers come from more than one engine.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")   # one process per system is faster than many threads on these small problems

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from evals import config, protocol, run, truth

ORDER = ("gst", "challenge", "photo", "dude", "cord")


def released_tier() -> str:
    path = config.EVIDENCE / "tier.json"
    return json.loads(path.read_text(encoding="utf-8"))["tier"] if path.exists() else config.DEFAULT_TIER


def sizes(frames: dict, policy_from: str | None = None) -> dict:
    out = {f"{r}_pages": len(frames[r].pages) if r in frames else 0 for r in ("fit", "calibrate")}
    return out | ({"policy_from": policy_from} if policy_from else {})


def freeze_plan(names: list[str], tier: str, pool) -> str:
    """Step 1: reads the fit split only."""
    from pakka.reader.cache import Cache

    made_from, cache = protocol.commit(), Cache(config.CACHE)
    fits = {n: run.load_fit(n, tier, cache, replayed=True) for n in names}
    plan = protocol.write(config.PLAN, tier, made_from, fits, run.plan(pool, fits))
    return (f"{config.show(config.PLAN)}: tier {tier}, commit {made_from[:10]}, "
            + ", ".join(f"{n} from {x['fit_pages']} fit pages" for n, x in plan["sets"].items()) + "\nCommit this file before the calibrate split is opened.")


def evaluate(names: list[str], tier: str, folder: Path, pool, samples: int, other: Path | None = None) -> tuple[str, str]:
    """Step 2: certify the frozen plan on the calibrate split, then score the test set. Returns the results and, apart from them, the
    comparison with another engine if one was asked for."""
    from pakka.reader.cache import Cache

    frozen = protocol.read(config.PLAN)
    display, cache = protocol.check(frozen, tier), Cache(config.CACHE)
    if late := [n for n in names if n in config.BORROWED and f"{n}/test" not in frozen["splits"]]:
        raise truth.IntegrityError(f"{', '.join(late)}: this set did not exist when the plan was frozen, so no result of it is reported")
    loaded = {n: run.load(n, tier, cache) for n in names}
    ready = {n: protocol.check_fit(frozen, n, f["fit"]) for n, f in loaded.items() if n not in config.BORROWED}
    protocol.check_engine(frozen, {n: next(iter(f.values())).cost for n, f in loaded.items()})
    record = {k: frozen[k] for k in ("sha256", "commit", "frozen_at", "tier", "engine", "model_revision")}
    jobs, plan = {}, []
    for n, frames in loaded.items():
        if n in config.BORROWED:
            continue
        pick, tests = ready[n]["version"], [frames["test"]]
        plan.append((n, run.as_chosen(tests[0], pick), n, 0, sizes(frames)))
        for other_set in (b for b in config.BORROWED if n == "gst" and b in loaded):
            plan.append((other_set, run.as_chosen(loaded[other_set]["test"], pick), "gst", len(tests), sizes({}, "the GST stress set")))
            tests.append(loaded[other_set]["test"])
        jobs[n] = run.submit(pool, frames, tests, ready[n])
    done = {k: {s: j.result() for s, j in v.items()} for k, v in jobs.items()}
    later = [pool.submit(finish, f, {s: o[i] for s, o in done[src].items() if o}, z, folder, tier, samples, record,
                         None if n in config.BORROWED else ready[n]["version"])
             for n, f, src, i, z in plan]
    text = protocol.describe(frozen, config.PLAN, display) + "\n\n" + "\n".join(j.result() for j in later)
    if not other:
        return text, ""
    from evals import engines                        # after everything else is written, and in files of its own

    return text, engines.compare(names, tier, cache, other, {n: done["gst" if n in config.BORROWED else n] for n in names}, frozen, folder)


def finish(f, outs, size, folder, tier, samples, record=None, version=None) -> str:
    return run.save(run.score(f, outs, size, samples, version), f, folder, tier, record)


def quick(folder: Path, pool) -> str:
    from evals import synthetic
    from evals.frame import build, split

    f = build("synthetic", synthetic.K, *synthetic.make(docs=(60, 120, 120)))
    frames = {r: split(f, r) for r in config.ROLES}
    ready = run.plan(pool, {"synthetic": frames["fit"]})["synthetic"]          # the same two steps, without the file
    done = {s: j.result() for s, j in run.submit(pool, frames, [frames["test"]], ready).items()}
    return finish(frames["test"], {s: o[0] for s, o in done.items() if o}, sizes(frames), folder, "quick", 200, None, ready["version"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", choices=["S", "M", "L"])
    ap.add_argument("--only", nargs="+", choices=ORDER)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--freeze", metavar="SET", choices=ORDER)
    ap.add_argument("--freeze-plan", action="store_true")
    ap.add_argument("--other-engine", type=Path, metavar="DIR", help="a second cache folder: answers of another engine and the evidence made from them")
    ap.add_argument("--samples", type=int, default=config.SAMPLES, help="bootstrap samples")
    ap.add_argument("--out", type=Path, default=config.RESULTS)
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    start = time.time()
    try:
        if a.freeze:
            print(a.freeze, truth.freeze(a.freeze))
            return 0
        tier = a.tier or released_tier()
        with ProcessPoolExecutor(a.workers) as pool:
            if a.freeze_plan:
                print(freeze_plan(a.only or [n for n in ORDER if n not in config.BORROWED], a.tier or config.DEFAULT_TIER, pool))
                return 0
            if a.quick:
                print("SYNTHETIC smoke test of the evaluation code. These numbers are not results.\n")
                print(quick(a.out / "quick", pool))
            else:
                protocol.require(tier, config.ROLES)          # before anything is loaded, queued or answered
                names = a.only or [n for n in ORDER if (config.EVIDENCE / f"{n}.jsonl.gz").exists()]
                if a.live:
                    from evals import collect

                    names = a.only or [n for n in ORDER if truth.available(n)]
                    collect.live(names, tier)
                if not names:
                    raise truth.IntegrityError(f"no evidence in {config.show(config.EVIDENCE)}/. Fetch the released cache first.")
                if set(names) & set(config.BORROWED) and "gst" not in names:
                    names = ["gst", *names]          # its policy is the one frozen on the GST set
                head = (f"# Results\n\nTier {tier} (chosen before any test result was seen), target {config.TARGET:.0%} wrong accepts, "
                        f"{a.samples} bootstrap samples over source documents, 95% intervals. Benchmarks are never pooled.\n")
                text, extra = evaluate([n for n in ORDER if n in names], tier, a.out, pool, a.samples, a.other_engine)
                text = head + "\n" + text
                (a.out / "results.md").write_text(text, encoding="utf-8", newline="\n")
                print(text + ("\n" + extra if extra else ""))
    except truth.IntegrityError as e:
        print(f"\nEVALUATION STOPPED\n{e}", file=sys.stderr)
        return 1
    print(f"\n{time.time() - start:.0f} s; written to {config.show((a.out / 'quick') if a.quick else a.out)}/", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
