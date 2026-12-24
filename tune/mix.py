"""Data folder of the second run: all new pages, some of the old ones (all with exchanged parties among them), and two sets to watch the loss on.

    python -m tune.mix --old ~/data/gst2 manifests/train.jsonl --new ~/data/gst2b manifests/train.jsonl --old-pages 750 --out DIR

Pages held back in the first run stay held back (`old.jsonl`), and as many new ones are (`new.jsonl`). Images are hard links.
"""
from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path

from . import data, train


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for x in ("old", "new"):
        ap.add_argument(f"--{x}", nargs=2, required=True, metavar=("ROOT", "MANIFEST"))
    ap.add_argument("--old-pages", type=int, default=750)
    ap.add_argument("--held-out", type=int, default=40)
    ap.add_argument("--seed", type=int, default=20261224)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    (a.out / "images").mkdir(parents=True)
    (a.out / "manifests").mkdir()
    sets, pages = {}, []
    for name, (root, manifest) in (("old", a.old), ("new", a.new)):
        back, rest = train.hold_back(data.rows(Path(root) / manifest), a.held_out, a.seed)
        if name == "old":
            must = [r for r in rest if "swapped_parties" in r.get("tags", ())]          # buyer and supplier change places: the weak spot of run 1
            others = [r for r in rest if "swapped_parties" not in r.get("tags", ())]
            rest = must + random.Random(a.seed + 2).sample(others, a.old_pages - len(must))
        for r in back + rest:
            target = f"images/{r['id']}{Path(r['image']).suffix}"
            os.link(Path(root).resolve() / r["image"], a.out / target)          # fails if two pages have one id
            r["image"] = target
        sets[name], pages = back, pages + rest
    for name, rows in {**sets, "train": pages}.items():
        (a.out / "manifests" / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(name, len(rows))


if __name__ == "__main__":
    main()
