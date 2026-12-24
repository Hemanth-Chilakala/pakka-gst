"""Render version 2 splits with the unchanged version 1 code (bench.gst) and layouts from a module file.

    python -m bench.gst2.generate --families bench/gst2/families_train.py --split train --out ~/data/gst2 --workers 8
    python -m bench.gst2.generate --families calibrate --split calibrate2 --out ~/data/gst2 --workers 8
    python -m bench.gst2.generate --families <held-back module>.py --split test2 --out ~/data/gst2 --workers 8

--families is a .py file, the name of a version 1 split (all its layouts), or version 1 layout names with commas.
A layout file has FAMILIES, a dict made with bench.gst.templates.F; its functions take a bench.gst.layout.Page. Optional:
  HAND_OK, SWAPS   tuples of layout names, as in bench/gst/generate.py
  HAND_FONTS       handwriting fonts to use instead of those of version 1
  EXTRA_FONTS      True to let the browser also see the fonts of bench/gst2/get_fonts.py (PAKKA_FONTS2, default ~/data/fonts_gst2)

Each split plays the role of a version 1 split: calibrate2 has the mix of calibrate, test2 the design of test (three versions of
each bill, the damages kept for tests, the handwriting fonts kept for tests). Finished pages are kept, so a stopped run can go on.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import multiprocessing as mp
import os
import tempfile
import time
from collections import Counter
from pathlib import Path

from bench.gst import content, generate as G1, templates

from .names import POOLS

HERE = Path(__file__).parent
CODE = ["generate.py", "names.py", "config.json", "fonts.json"]
TEST_ONLY = {"page_curl", "show_through", "faded_print"}
_V1 = dict(families=dict(templates.FAMILIES), hand_ok=G1.HAND_OK, swaps=G1.SWAPS, make_version=G1.make_version, hand_a=templates.HAND_A, pools=dict(content.POOLS), combos=G1.COMBOS,
           fontconfig=G1.fontconfig)
_NOW = None


def split_config(split: str) -> dict:
    """The settings of a split; mix and size come from version 1 where the split repeats a version 1 design."""
    c = json.loads((HERE / "config.json").read_text(encoding="utf-8"))[split]
    return {**G1.config().get(c["role"], {}), **c}


def load(families: str) -> dict:
    if families.endswith(".py"):
        path = Path(families).expanduser().resolve()
        spec = importlib.util.spec_from_file_location("gst2_layouts_" + hashlib.sha256(str(path).encode()).hexdigest()[:8], path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        fams = dict(m.FAMILIES)
        if clash := set(fams) & set(_V1["families"]):
            raise SystemExit(f"layout names already used in version 1: {sorted(clash)}")
        return dict(families=fams, hand_ok=tuple(getattr(m, "HAND_OK", ())), swaps=tuple(getattr(m, "SWAPS", ())), hand=getattr(m, "HAND_FONTS", None), extra=getattr(m, "EXTRA_FONTS", False),
                    source=path.read_bytes().replace(b"\r\n", b"\n"))
    old = _V1["families"]
    names = [k for k, f in old.items() if f["split"] == families] or families.split(",")
    if miss := [n for n in names if n not in old]:
        raise SystemExit(f"unknown version 1 layouts: {miss}")
    return dict(families={n: old[n] for n in names}, hand_ok=_V1["hand_ok"], swaps=_V1["swaps"], hand=None, extra=False, source=",".join(names).encode())


def fontconfig_with_extra() -> str:
    dirs = [Path(os.environ.get(k, d)).expanduser() for k, d in (("PAKKA_FONTS", "~/data/fonts"), ("PAKKA_FONTS2", "~/data/fonts_gst2"))]
    if not (dirs[1] / "ofl").exists():
        raise SystemExit(f"extra fonts not found in {dirs[1]}: run python -m bench.gst2.get_fonts {dirs[1]}")
    tmp = Path(tempfile.gettempdir())
    f = tmp / f"pakka-fonts2-{os.getuid()}-{os.getpid()}.conf"
    f.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>' + "".join(f"<dir>{d}/{s}</dir>" for d in dirs for s in ("ofl", "apache")) + f"<cachedir>{tmp}/pakka-fc2-{os.getuid()}</cachedir></fontconfig>")
    return str(f)


def install(families: str, split: str) -> dict:
    """Point the version 1 code, in this process only, at the layouts, names and combinations of a version 2 split."""
    global _NOW
    if _NOW and _NOW[0] == (families, split):
        return _NOW[1]
    lay, c = load(families), split_config(split)
    role = c["role"]
    templates.FAMILIES.clear()
    templates.FAMILIES.update({k: dict(f, split=role) for k, f in lay["families"].items()})
    templates.HAND_A = list(lay["hand"]) if lay["hand"] else _V1["hand_a"]
    content.POOLS.clear()
    content.POOLS.update({**_V1["pools"], role: POOLS[split]})
    G1.HAND_OK, G1.SWAPS = lay["hand_ok"], lay["swaps"]
    G1.COMBOS = [tuple(x) for x in c["combos"]] if "combos" in c else _V1["combos"]
    G1.fontconfig = fontconfig_with_extra if lay["extra"] else _V1["fontconfig"]
    # A page carries the new split name; the content is drawn under the role it plays.
    G1.make_version = lambda job, k, cfg: _V1["make_version"](dict(job, split=role), k, cfg)
    _NOW = ((families, split), lay)
    return lay


def uninstall():
    """Give the version 1 modules back their own state (for tests)."""
    global _NOW
    for d, old in ((templates.FAMILIES, _V1["families"]), (content.POOLS, _V1["pools"])):
        d.clear()
        d.update(old)
    templates.HAND_A, G1.HAND_OK, G1.SWAPS, G1.COMBOS = _V1["hand_a"], _V1["hand_ok"], _V1["swaps"], _V1["combos"]
    G1.fontconfig, G1.make_version = _V1["fontconfig"], _V1["make_version"]
    _NOW = None


def plan(families: str, split: str, bills: int | None = None) -> list[dict]:
    install(families, split)
    c = split_config(split)
    jobs = [dict(j, split=split) for j in G1.plan(c["role"], {c["role"]: c}, bills)]
    if c["role"] != "test":
        assert not TEST_ONLY & {x for j in jobs for x, _ in j["versions"]} and not TEST_ONLY & {x for q in c.get("combos", []) for x in q}
    return jobs


def code_hash(lay) -> str:
    h = hashlib.sha256(G1.code_hash().encode())
    for n in CODE:
        h.update((HERE / n).read_bytes().replace(b"\r\n", b"\n"))
    h.update(lay["source"])
    return h.hexdigest()[:16]


def work(args):
    families, split, job, cfg, out, code = args
    install(families, split)
    return G1.render_bill((job, cfg, out, code))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--families", required=True)
    ap.add_argument("--split", required=True, choices=list(POOLS))
    ap.add_argument("--bills", type=int, help="number of bills; default from config.json")
    ap.add_argument("--seed", type=int, help="default from config.json")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    out = a.out.expanduser().resolve()
    lay = install(a.families, a.split)
    cfg, code = dict(seed=a.seed if a.seed is not None else split_config(a.split)["seed"]), code_hash(lay)
    if cfg["seed"] == G1.config()["seed"]:
        raise SystemExit("this is the seed of version 1")
    (out / "parts").mkdir(parents=True, exist_ok=True)
    (out / "manifests").mkdir(exist_ok=True)
    from playwright._repo_version import version as pw_version
    t, jobs, res = time.time(), plan(a.families, a.split, a.bills), []
    with mp.get_context("spawn").Pool(min(a.workers, len(jobs))) as pool:
        for n, r in enumerate(pool.imap(work, [(a.families, a.split, j, cfg, out, code) for j in jobs]), 1):
            res.append(r)
            if n % 100 == 0:
                print(f"{n}/{len(jobs)} bills, {time.time() - t:.0f}s", flush=True)
    rows = [r for x in res for r in x["rows"]]
    for n, r in enumerate(rows):
        r["order"] = n
    man = out / "manifests" / f"{a.split}.jsonl"
    man.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    problems = [p for x in res for p in x["problems"]]
    count = lambda k: dict(sorted(Counter(r[k] for r in rows).items()))
    meta = dict(split=a.split, bills=len(jobs), pages=len(rows), hash=G1.set_hash(rows), code=code, code_v1=G1.code_hash(), playwright=pw_version, seed=cfg["seed"], conditions=count("condition"), families=count("family"),
                problems=len(problems))
    man.with_name(f"{a.split}.meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8", newline="\n")
    (out / f"problems_{a.split}.txt").write_text("\n".join(problems), encoding="utf-8")
    # The pages of a held-back split must not show up in a log, so only their number is printed.
    print(json.dumps(meta), f"{time.time() - t:.0f}s", flush=True)
    if a.split != "test2":
        print("\n".join(problems[:40]))


if __name__ == "__main__":
    main()
