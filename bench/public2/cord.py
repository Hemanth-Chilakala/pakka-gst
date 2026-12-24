"""The receipts of version 2, all from the official CORD train split. Needs the download (docs/DATA.md).

    python -m bench.public2.cord            writes cord.json and cord_{fit,calibrate,test}.jsonl next to this file

    fit        the 200 fit receipts of version 1
    calibrate  the calibrate receipts of version 1 that no version has read: tier M opened the first 80 of 300, so 220 are left;
               without those that look like a fit receipt, which leaves 212 (an amendment after part 1 of the plan, evals2/amendments_stock.json)
    test       every train receipt that is in no manifest of version 1, without those that look like a receipt of version 1 or like each other's twin

The order and the near-duplicate rule are those of `bench.public.subsets`. No model output is looked at. CORD train is public, so Patram may have been
trained on it; that is the same for every system in a table.
"""
from __future__ import annotations

import io
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from bench.public import cord, subsets
from bench.public.sources import CORD, ROOT

HERE = Path(__file__).parent
OPENED = subsets.TIERS["cord"]["M"]["calibrate"]


def look(data: bytes) -> dict:
    return subsets.page(subsets.look(("png", data)))


def twins(docs: list[dict], known: list[dict]) -> set[str]:
    """Receipts within the near-duplicate distance of a known one or of an earlier one in the list."""
    kept, out = [d["fp"] for d in known], set()
    for d in docs:
        if (np.array(kept) != d["fp"]).sum(1).min() <= subsets.NEAR:
            out.add(d["doc_id"])
        else:
            kept.append(d["fp"])
    return out


def main(root: Path = ROOT, workers: int = 3) -> None:
    import pandas as pd

    old = {r: subsets.read("cord", r) for r in subsets.ROLES}
    docs = {}
    with ProcessPoolExecutor(workers) as pool:
        for split in ("train", "test"):
            files = sorted(p for p in CORD["files"] if Path(p).name.startswith(split + "-"))
            blobs = [im["bytes"] for f in files for im in pd.read_parquet(root / "cord" / Path(f).name, columns=["image"])["image"]]
            docs |= {d["doc_id"]: d | s for d, s in zip(cord.load(split, root), pool.map(look, blobs, chunksize=8), strict=True)}
    used = {d["doc_id"] for ds in old.values() for d in ds}
    for ds in old.values():                              # the same pages and labels as in version 1, or stop
        for d in ds:
            if d["pages"] != docs[d["doc_id"]]["pages"] or d["gold"] != docs[d["doc_id"]]["gold"]:
                raise SystemExit(f"{d['doc_id']} is not the receipt of version 1")
    known = [docs[i] for i in sorted(used)]
    left = sorted((d for i, d in docs.items() if i.startswith("cord-train-") and i not in used), key=lambda d: subsets.order("cord", d["doc_id"]))
    close = twins(left, known)
    new = [d for d in left if d["doc_id"] not in close]
    fit, unopened = ([docs[d["doc_id"]] for d in sorted(old[r], key=lambda d: d["rank"])] for r in ("fit", "calibrate"))
    unopened = unopened[OPENED:]
    known_fit = np.array([d["fp"] for d in fit])
    apart = [d for d in unopened if (known_fit != d["fp"]).sum(1).min() > subsets.NEAR]
    roles = {"fit": fit, "calibrate": apart, "test": new}
    out = [d for r, ds in roles.items() for d in subsets.take([{k: d[k] for k in ("doc_id", "gold", "pages")} for d in ds], r, len(ds))]
    for r in subsets.ROLES:
        (HERE / f"cord_{r}.jsonl").write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in out if d["role"] == r), encoding="utf-8", newline="\n")
    man = {"dataset": "cord", "source": CORD["home"], "revision": CORD["revision"], "licence": CORD["licence"], "seed": subsets.SEED, "sizes": {r: len(ds) for r, ds in roles.items()},
           "notes": {"official_split": "train", "not_in_version_1": len(left), "dropped_near_duplicates": len(close), "opened_calibrate_left_out": OPENED, "calibrate_dropped_near_fit": len(unopened) - len(apart)},
           "test_sha256": subsets.frozen_hash(out)}
    (HERE / "cord.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(man["sizes"], man["notes"], man["test_sha256"][:16])


if __name__ == "__main__":
    main()
