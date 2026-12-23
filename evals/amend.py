"""A crash in deciding code, repaired after the plan was frozen. What is allowed, and what is not, stands in docs/DATA.md.

    python -m evals.amend FILE [FILE ...] --why "one sentence for the report" --cache CACHE        needs the page images

The code is hashed in the plan, so any change to it stops the evaluation. This command records one exception, and only if the repair shows that it
decides nothing: every page of signals stored so far is made again with the repaired code and must come out the same, and the plan recomputed from
the fit split must be the frozen one. It writes evals/amendments.json, which is committed together with the repair; the report names every entry.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import collect, config, evidence, protocol, run, truth
from .truth import IntegrityError

NEVER = {"evals/judge.py"}                       # what counts as an error was fixed before the first answer was scored


def amend(files: list[str], why: str, workers: int = 3) -> str:
    from pakka.reader.cache import Cache

    if (config.RESULTS / "main_run.json").exists():
        raise IntegrityError("the main results exist. After them no deciding code is repaired; what is wrong is described beside them")
    if NEVER & set(files):
        raise IntegrityError(f"{', '.join(NEVER & set(files))} is never changed after the freeze")
    if not why.strip():
        raise IntegrityError("say in one sentence what crashed and what was repaired")
    plan, known = protocol.read(config.PLAN), json.loads(config.AMENDED.read_text(encoding="utf-8")) if config.AMENDED.exists() else []
    tier, now, was = plan["tier"], protocol.code(), protocol.amended(plan["code"], plan["sha256"])
    changed = sorted(k for k in {*now, *was} - protocol.DISPLAY if now.get(k) != was.get(k))
    if changed != sorted(files):
        raise IntegrityError(f"changed since the plan: {', '.join(changed) or 'nothing'}; named here: {', '.join(sorted(files))}")
    others = [k for k, new in (("prompts", protocol.prompts()), ("settings", protocol.settings(tier)), ("splits", protocol.splits(sorted({k.split("/")[0] for k in plan["splits"]}))))
              if new != plan[k]]
    if others:
        raise IntegrityError(f"{', '.join(others)} changed too. That is another experiment, not a repair")

    folder, again, count = config.EVIDENCE, {}, 0
    for path in sorted(folder.glob("*.jsonl.gz")):
        name = path.name.removesuffix(".jsonl.gz")
        docs = evidence.read(path)
        pages = [p for role in evidence.note(folder).get(name, {}) for p in truth.load(name, tier, (role,))]
        if unknown := set(docs) - {p.doc_id for p in pages}:
            raise IntegrityError(f"{name}: {len(unknown)} stored pages are not in replay.json. Undo the change, run evals.collect --check for their split, then repair again")
        with ProcessPoolExecutor(workers) as pool:
            made = list(pool.map(collect.remade, [name] * len(pages), [str(config.CACHE)] * len(pages), [name in config.WITHHELD] * len(pages), pages, chunksize=4))
        plain = lambda d: None if d is None else {k: v for k, v in json.loads(json.dumps(d)).items() if k != "made"}
        if other := [p.doc_id for p, d in zip(pages, made) if plain(d) != plain(docs[p.doc_id])]:
            raise IntegrityError(f"{name}: {len(other)} of {len(pages)} pages come out differently with the changed code, so this is no repair of a crash")
        again[path], count = (name, pages, {p.doc_id: json.loads(json.dumps(d)) for p, d in zip(pages, made)}), count + len(pages)
    for path, (_, _, docs) in again.items():
        evidence.write(path, list(docs.values()))
    note = {n: {r: evidence.noted(n, r, docs, [p.doc_id for p in pages if p.role == r], folder) for r in {p.role for p in pages}} for n, pages, docs in again.values()}
    (folder / "replay.json").write_text(json.dumps(note, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")

    cache = Cache(config.CACHE)
    with ProcessPoolExecutor(workers) as pool:
        fits = {n: run.load(n, tier, cache, ("fit",))["fit"] for n in plan["sets"]}
        for n, got in run.plan(pool, fits).items():
            protocol.check_fit(plan, n, fits[n])
            protocol.compare(f"{n}, the version", plan["sets"][n]["version"], got["version"])
            for s, entry in got["systems"].items():
                protocol.compare(f"{n}, {s}", plan["sets"][n]["systems"].get(s), entry)
    known.append({"plan": plan["sha256"], "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "why": why.strip(), "pages": count,
                  "files": {f: [was.get(f), now.get(f)] for f in sorted(files)}})
    config.AMENDED.write_text(json.dumps(known, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return (f"{count} pages came out the same, and so did the plan. Commit the repair, {config.show(config.AMENDED)} and a line in docs/notes/disclosures.md together.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--why", required=True)
    ap.add_argument("--cache", type=Path, default=config.CACHE)
    ap.add_argument("--workers", type=int, default=min(3, os.cpu_count() or 1))
    a = ap.parse_args(argv)
    config.CACHE, config.EVIDENCE = a.cache.expanduser(), a.cache.expanduser() / "evidence"
    try:
        print(amend([Path(f).as_posix() for f in a.files], a.why, a.workers))
    except IntegrityError as e:
        print(f"\nNOT RECORDED\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
