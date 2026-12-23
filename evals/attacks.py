"""The attack generator as a table of its own: a synthetic safety check, known to the developers. It is not part of the benchmark results.

    python evaluate.py --attacks            after the main results, with the policies they left in results/policies/; no model, no cache, no images needed

Made-up bills (tests/attack) with 20 kinds of traps, and honest ones. The readings are scripted: a trap puts a wrong value into the first reading, sometimes also into
the second or the OCR words, or it prints something that must stop a value. The gate was built against these same families, so a clean table shows that the known
traps are closed and says nothing about unknown ones. Seeds, sizes and the hash of the generator are in the frozen plan.
"""
from __future__ import annotations

import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import config, protocol
from .report import table
from .systems import LABELS, OTHER, OURS, PRIMARY_BASELINE
from .truth import IntegrityError

SEEDS = (42, 2026, 7, 31337, 90210)          # all of them were used while the gate was built
CASES, HONEST, ENGINES = 400, .2, 2          # per seed; both OCR engines see the same words
BELIEFS = {"real": "as sure as Patram was of its wrong readings on fit", "worst": "as sure as Patram was of its right readings on fit"}
FOLDER = config.ROOT / "tests" / "attack"


def declared() -> dict:
    """What the plan records. The generator is hashed as a whole: its families, layouts, judge and recorded probabilities."""
    files = sorted(p for p in FOLDER.iterdir() if p.suffix in (".py", ".json"))
    found = "".join(f"{p.name} {hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()}\n" for p in files)
    return {"seeds": list(SEEDS), "cases": CASES, "honest": HONEST, "engines": ENGINES, "beliefs": list(BELIEFS), "generator": hashlib.sha256(found.encode()).hexdigest()}


def _start(paths: list[str], beliefs: str) -> None:
    from pakka.pipeline import config_from
    from tests.attack import run as attack

    attack._init_worker([], paths, True, beliefs, ENGINES)
    attack._W_CONFIG = config_from(attack._W_POLICIES[0][1].setup)              # the configuration that the policy was measured with


def _one(spec):
    from tests.attack import run as attack

    got = attack._run_case_worker(spec)
    got.failure_detail = None
    return got


def count(paths: dict[str, Path], workers: int) -> list[dict]:
    """One row per way of believing, system and seed."""
    from tests.attack import run as attack

    seeds, cases = SEEDS, CASES
    out, layouts, families = [], *attack.build_registries([])
    specs = [(seed, s) for seed in seeds for s in attack.build_schedule(seed, cases, layouts, families, honest_share=HONEST)]
    for beliefs in BELIEFS:
        with ProcessPoolExecutor(workers, initializer=_start, initargs=([str(p) for p in paths.values()], beliefs)) as pool:
            got = list(pool.map(_one, [s for _, s in specs], chunksize=8))
        for name, path in paths.items():
            for seed in seeds:
                mine = [(o, o.per_policy[f"file:{path.name}"]) for (s, _), o in zip(specs, got) if s == seed]
                traps, honest = ([x for x in mine if (x[0].spec.family == "honest") == h] for h in (False, True))
                by = {f: [sum(bool(e.wrong_fields) for o, e in traps if o.spec.family == f), sum(o.spec.family == f for o, _ in traps)] for f in sorted(families)}
                out.append({"beliefs": beliefs, "system": name, "seed": seed, "traps": len(traps), "wrong_bills": sum(bool(e.wrong_fields) for _, e in traps),
                            "wrong_values": sum(len(e.wrong_fields) for _, e in traps), "honest_bills": len(honest), "honest_wrong": sum(bool(e.wrong_fields) for _, e in honest),
                            "honest_values": sum(sum(e.honest_present.values()) for _, e in honest), "honest_accepted": sum(sum(e.honest_accepted.values()) for _, e in honest),
                            "left_out": sum(o.undetectable_skipped for o, _ in mine), "families": by})
    return out


def describe(rows: list[dict], names: list[str]) -> str:
    add = lambda rs, k: sum(r[k] for r in rs)
    of = lambda n, d: f"{n / d:.1%} ({n}/{d})" if d else "-"
    lines = []
    for b, how in BELIEFS.items():
        for s in names:
            rs = [r for r in rows if r["beliefs"] == b and r["system"] == s]
            lines.append([how, LABELS.get(s, s), of(add(rs, "wrong_bills"), add(rs, "traps")), add(rs, "wrong_values"), " / ".join(str(r["wrong_bills"]) for r in rs),
                          of(add(rs, "honest_accepted"), add(rs, "honest_values")), of(add(rs, "honest_wrong"), add(rs, "honest_bills"))])
    fams = []
    for f in rows[0]["families"]:
        got = {s: [sum(r["families"][f][i] for r in rows if r["system"] == s) for i in (0, 1)] for s in names}
        fams.append([f.replace("_", " "), got[names[0]][1], *(got[s][0] for s in names)])
    seeds = [r["seed"] for r in rows if r["beliefs"] == rows[0]["beliefs"] and r["system"] == names[0]]
    return "\n".join([
        "# Attack generator (synthetic, known to the developers)", "",
        "**A safety check, not a benchmark.** Bills, readings and OCR words are made up; Patram does not run here. The gate was built and corrected against these same families and seeds, so a "
        "clean row means that known traps are closed. It says nothing about traps nobody thought of, and it is no estimate of an error rate on real bills. Attacks that the developers had not seen "
        "are reported apart from this table.", "",
        f"{len(seeds)} fixed seeds ({', '.join(map(str, seeds))}), {rows[0]['traps'] + rows[0]['honest_bills']} bills each, the policies of the main results. \"Wrong\" is judged by the generator, on what the bill prints. Traps in which every "
        f"source shows the same wrong value and nothing on the page contradicts it cannot be noticed by anybody; {add([r for r in rows if r['system'] == names[0] and r['beliefs'] == rows[0]['beliefs']], 'left_out')} such draws were replaced and are not counted.", "",
        table(["The model is, of a planted wrong value", "System", "Trap bills with a wrong accept", "Wrong values accepted", "Bills per seed", "Honest values accepted", "Honest bills with a wrong accept"], lines), "",
        "## Trap bills with a wrong accept, by kind (both ways of believing together)", "",
        table(["Kind", "Bills", *(LABELS.get(s, s) for s in names)], fams), ""])


def report(folder: Path, plan: dict, workers: int) -> str:
    if declared() != plan.get("attacks"):
        raise IntegrityError("the attack generator, its seeds or its sizes are not the ones in the frozen plan")
    names = [s for s in (OURS, *OTHER.values(), PRIMARY_BASELINE) if (folder / "policies" / f"gst_{s}.json").exists()]
    if not {OURS, PRIMARY_BASELINE} <= set(names):
        raise IntegrityError(f"the policies of {OURS} and {PRIMARY_BASELINE} are not in {config.show(folder / 'policies')}/")
    rows = count({s: folder / "policies" / f"gst_{s}.json" for s in names}, workers)
    text, out = describe(rows, names), folder / "attacks"
    out.mkdir(parents=True, exist_ok=True)
    (out / "attacks.md").write_text(text, encoding="utf-8", newline="\n")
    (out / "attacks.json").write_text(json.dumps({"plan": plan["sha256"], "gate": protocol.GATE_VERSION, "declared": declared(), "rows": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return text
