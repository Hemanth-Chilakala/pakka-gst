"""Recompute every reported number from the released cache, on a laptop, without the model.

    python evaluate.py                    all benchmarks in the released cache, at the released tier
    python evaluate.py --tier M           another tier (S, M and L are nested: a larger one reuses a smaller one)
    python evaluate.py --only dude cord   some benchmarks
    python evaluate.py --quick            smoke test of the whole code path on made-up data (under a minute, not a result)
    python evaluate.py --other-engine DIR also compare with answers of another engine for the same pages (a table of its own)
    python evaluate.py --photos           the phone photos: a run of their own after the main results, which it checks and does not touch (evals/photos.py)
    python evaluate.py --attacks          the attack generator, a synthetic safety check known to the developers, on the policies of the main results (evals/attacks.py)
    python evaluate.py --live             run Patram for whatever is not cached yet, then evaluate (needs the images and a GPU,
                                          or patience on a CPU); see `python -m evals.collect --help`

Before that, in this order (evals/protocol.py):

    python evaluate.py --freeze gst       record the hash of a finished test set, once
    python evaluate.py --freeze-plan      fix weights, thresholds and bets on the fit split alone, once, in evals/frozen_plan.json
    python evaluate.py --freeze photo     after the plan: record the phone photos, once, before the model reads one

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
import hashlib
import json
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from evals import config, protocol, run, truth

ORDER = ("gst", "challenge", "dude", "cord")          # the main results; the photos have a run of their own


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


def evaluate(names: list[str], tier: str, folder: Path, pool, samples: int, other: Path | None = None) -> tuple[str, dict, str]:
    """Step 2: certify the frozen plan on the calibrate split, then score the test set. Returns the results, the hashes of the answers behind
    them and, apart from both, the comparison with another engine if one was asked for."""
    from pakka.reader.cache import Cache

    frozen = protocol.read(config.PLAN)
    display, cache = protocol.check(frozen, tier), Cache(config.CACHE)
    if late := [n for n in names if n in config.BORROWED and f"{n}/test" not in frozen["splits"]]:
        raise truth.IntegrityError(f"{', '.join(late)}: this set did not exist when the plan was frozen, so no result of it is reported")
    loaded = {n: run.load(n, tier, cache) for n in names}
    costs = {n: next(iter(f.values())).cost for n, f in loaded.items()}
    protocol.check_engine(frozen, costs)
    ready = {n: protocol.check_fit(frozen, n, f["fit"]) for n, f in loaded.items() if n not in config.BORROWED}
    scored, hashes = protocol.released(costs)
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
    text = protocol.describe(frozen, config.PLAN, display) + "\n\n" + scored + "\n\n" + "\n".join(j.result() for j in later)
    if not other:
        return text, hashes, ""
    from evals import engines                        # after everything else is written, and in files of its own

    return text, hashes, engines.compare(names, tier, cache, other, {n: done["gst" if n in config.BORROWED else n] for n in names}, frozen, folder)


def main_files(folder: Path) -> dict[str, str]:
    """Hash of every file of the main results. The photos and the other tables that are made apart are not among them."""
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob("*"))
            if p.is_file() and p.relative_to(folder).parts[0] not in ("photos", "attacks", "quick", "main_run.json") and not p.name.startswith("other_engine")}


def after_main(folder: Path, plan: dict) -> dict:
    """The hashes of the main results, which must be there and as their run left them."""
    if not (folder / "main_run.json").exists():
        raise truth.IntegrityError("the main results come first: python evaluate.py")
    was = json.loads((folder / "main_run.json").read_text(encoding="utf-8"))
    if was["plan"] != plan["sha256"] or was["files"] != main_files(folder):
        raise truth.IntegrityError("the main results in this folder are not as their run left them, or belong to another plan")
    return was["files"]


def attack(tier: str, folder: Path, workers: int) -> str:
    from evals import attacks

    plan = protocol.read(config.PLAN)
    before = after_main(folder, plan)
    protocol.check(plan, tier)
    text = attacks.report(folder, plan, workers)
    if main_files(folder) != before:
        raise truth.IntegrityError("the attack run changed a file of the main results")
    return text


def score_photos(tier: str, folder: Path, pool, samples: int) -> str:
    """The policies of the main results, applied to the photos. The main results must be there first and stay as they are."""
    from evals import photos
    from pakka.reader.cache import Cache

    frozen, record = protocol.read(config.PLAN), photos.check()
    before = after_main(folder, frozen)
    display, cache = protocol.check(frozen, tier), Cache(config.CACHE)
    gst, f = run.load("gst", tier, cache, ("fit", "calibrate")), run.load("photo", tier, cache)["test"]
    ready = protocol.check_fit(frozen, "gst", gst["fit"])
    protocol.check_engine(frozen, {"gst": gst["fit"].cost, "photo": f.cost})
    scored, hashes = protocol.released({"photo": f.cost})
    f = run.as_chosen(f, ready["version"])
    outs = {s: j.result() for s, j in run.submit(pool, gst, [f], ready).items()}
    with tempfile.TemporaryDirectory() as tmp:       # compared as files, certificate included; the baselines have no proof veto, so they do not load as policies to use
        for s, o in outs.items():
            if o and o[0].policy:
                o[0].policy.save(Path(tmp) / "now.json")
                kept, now = (json.loads(p.read_text(encoding="utf-8")) for p in (folder / "policies" / f"gst_{s}.json", Path(tmp) / "now.json"))
                if protocol.differs(kept, now):
                    raise truth.IntegrityError(f"{s}: this is not the policy of the main results")
    text = finish(f, {s: o[0] for s, o in outs.items() if o}, sizes({}, "the GST stress set"), folder / "photos", tier, samples,
                  {k: frozen[k] for k in ("sha256", "commit", "frozen_at", "tier", "engine", "model_revision")})
    text = "# Phone photos\n\n" + photos.describe(record) + "\n\n" + protocol.describe(frozen, config.PLAN, display) + "\n\n" + scored + "\n\n" + text + "\n"
    (folder / "photos" / "photos_run.json").write_text(json.dumps({"plan": frozen["sha256"], "contents": hashes}, indent=1) + "\n", encoding="utf-8", newline="\n")
    (folder / "photos" / "results.md").write_text(text, encoding="utf-8", newline="\n")
    if main_files(folder) != before:
        raise truth.IntegrityError("the photo run changed a file of the main results")
    return text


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
    ap.add_argument("--photos", action="store_true")
    ap.add_argument("--attacks", action="store_true")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--freeze", metavar="SET", choices=(*ORDER, "photo"))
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
        if a.attacks:
            protocol.require(tier, config.ROLES)
            print(attack(tier, a.out, a.workers))
            return 0
        with ProcessPoolExecutor(a.workers) as pool:
            if a.freeze_plan:
                print(freeze_plan(a.only or [n for n in ORDER if n not in config.BORROWED], a.tier or config.DEFAULT_TIER, pool))
                return 0
            if a.quick:
                print("SYNTHETIC smoke test of the evaluation code. These numbers are not results.\n")
                print(quick(a.out / "quick", pool))
            elif a.photos:
                protocol.require(tier, config.ROLES)
                print(score_photos(tier, a.out, pool, a.samples))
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
                        f"{a.samples} bootstrap samples over source documents, 95% intervals. Benchmarks are never pooled. "
                        "The phone photos are secondary and have a run of their own (photos/results.md).\n")
                text, hashes, extra = evaluate([n for n in ORDER if n in names], tier, a.out, pool, a.samples, a.other_engine)
                text = head + "\n" + text
                (a.out / "results.md").write_text(text, encoding="utf-8", newline="\n")
                (a.out / "main_run.json").write_text(json.dumps({"plan": protocol.read(config.PLAN)["sha256"], "contents": hashes, "files": main_files(a.out)}, indent=1) + "\n", encoding="utf-8", newline="\n")
                print(text + ("\n" + extra if extra else ""))
    except truth.IntegrityError as e:
        print(f"\nEVALUATION STOPPED\n{e}", file=sys.stderr)
        return 1
    print(f"\n{time.time() - start:.0f} s; written to {config.show((a.out / 'quick') if a.quick else a.out)}/", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
