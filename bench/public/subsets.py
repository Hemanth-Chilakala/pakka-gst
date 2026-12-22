"""Freeze the evaluation subsets.

    python -m bench.public.subsets cord     # rebuild manifests/cord*.json* (needs the downloads); same for dude

One file per split, manifests/cord_fit.jsonl and so on, so that work on the fit split never opens the labels of another one.
manifests/cord.json says what they were made from.

Three nested tiers share one fixed order, so a larger run extends a smaller one and nothing is run twice. Documents
are ordered by a seeded hash of their id inside each role, and a tier takes the first n; questions inside a DUDE
document are ordered the same way. Development documents that look like a test document are removed first.
Nothing here looks at a model's output.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from . import cord, dude
from .sources import CORD, DUDE, ROOT

SEED = "pakka-2026"
MANIFESTS = Path(__file__).parent / "manifests"
ROLES = ("fit", "calibrate", "test")
TIERS = {  # documents per role, and questions per DUDE document
    "cord": {"S": {"fit": 30, "calibrate": 40, "test": 50},
             "M": {"fit": 60, "calibrate": 80, "test": 100},
             "L": {"fit": 200, "calibrate": 300, "test": 100}},
    "dude": {"S": {"fit": 30, "calibrate": 40, "test": 60, "per_doc": 2},
             "M": {"fit": 60, "calibrate": 80, "test": 120, "per_doc": 2},
             "L": {"fit": 200, "calibrate": 300, "test": 205, "per_doc": 3}},
}
NEAR = 20  # page fingerprints this close (of 256 bits) count as the same form or receipt


def order(*parts: str) -> str:
    return hashlib.sha256(":".join((SEED, *parts)).encode()).hexdigest()


def fingerprint(image: Image.Image) -> np.ndarray:
    """256-bit difference hash: robust to scale, compression and small marks."""
    g = np.asarray(image.convert("L").resize((17, 16), Image.Resampling.BOX), dtype=np.int16)
    return (g[:, 1:] > g[:, :-1]).ravel()


def look(args) -> tuple:
    """Pixel hash (the reader's own), size and fingerprint of one page."""
    from pakka.reader.keys import image_sha

    kind, ref = args
    im = dude.render(ref) if kind == "pdf" else Image.open(io.BytesIO(ref)).convert("RGB")
    return image_sha(im), im.size, fingerprint(im)


def near_test(dev: list[dict], test: list[dict]) -> set[str]:
    t = np.array([d["fp"] for d in test])
    shas = {d["pages"][0]["sha"] for d in test}
    return {d["doc_id"] for d in dev
            if d["pages"][0]["sha"] in shas or (t != d["fp"]).sum(1).min() <= NEAR}


def frozen_hash(docs: list[dict]) -> str:
    """Hash of everything that defines the test set: ids, order, pixels, questions and gold values."""
    test = [d for d in docs if d["role"] == "test"]
    return hashlib.sha256(json.dumps(test, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def write(name: str, source: dict, docs: list[dict], notes: dict) -> None:
    for d in docs:
        d.pop("fp", None)
    man = {"dataset": name, "source": source["home"], "revision": source["revision"], "licence": source["licence"],
           "seed": SEED, "tiers": TIERS[name], "notes": notes, "test_sha256": frozen_hash(docs)}
    MANIFESTS.mkdir(exist_ok=True)
    (MANIFESTS / f"{name}.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for role in ROLES:
        rows = "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in docs if d["role"] == role)
        split_file(name, role).write_text(rows, encoding="utf-8", newline="\n")
    print(name, notes, man["test_sha256"][:16])


def split_file(name: str, role: str) -> Path:
    return MANIFESTS / f"{name}_{role}.jsonl"


def read(name: str, role: str) -> list[dict]:
    """The documents of one split. No other split's file is opened."""
    docs = [json.loads(x) for x in split_file(name, role).read_text(encoding="utf-8").splitlines() if x.strip()]
    if any(d["role"] != role for d in docs):
        raise ValueError(f"{split_file(name, role).name} holds a document of another split")
    return docs


def take(docs: list[dict], role: str, n: int) -> list[dict]:
    if len(docs) < n:
        raise ValueError(f"{role}: {n} documents wanted, {len(docs)} available")
    return [{"doc_id": d["doc_id"], "role": role, "rank": i, **{k: v for k, v in d.items() if k != "doc_id"}}
            for i, d in enumerate(docs[:n])]


def split_roles(dev: list[dict], test: list[dict], sizes: dict, name: str) -> tuple[list[dict], int]:
    key = lambda d: order(name, d["doc_id"])
    dropped = near_test(dev, test)
    dev = sorted((d for d in dev if d["doc_id"] not in dropped), key=key)
    # Fit and calibrate are dealt out of one shuffled pool in a fixed 2:3 pattern, so growing one never moves a
    # document into the other.
    fit = [d for i, d in enumerate(dev) if i % 5 < 2]
    cal = [d for i, d in enumerate(dev) if i % 5 >= 2]
    return (take(fit, "fit", sizes["fit"]) + take(cal, "calibrate", sizes["calibrate"])
            + take(sorted(test, key=key), "test", sizes["test"])), len(dropped)


def page(seen: tuple) -> dict:
    return {"pages": [{"sha": seen[0], "size": list(seen[1])}], "fp": seen[2]}


def build_cord(root: Path = ROOT, workers: int = 2) -> None:
    import pandas as pd

    rows = {}
    with ProcessPoolExecutor(workers) as pool:
        for split in ("train", "test"):
            docs, blobs = list(cord.load(split, root)), []
            for f in sorted(p for p in CORD["files"] if Path(p).name.startswith(split + "-")):
                blobs += [("png", im["bytes"]) for im in pd.read_parquet(root / "cord" / Path(f).name)["image"]]
            rows[split] = [{"doc_id": d["doc_id"], "gold": d["gold"], **page(s)}
                           for d, s in zip(docs, pool.map(look, blobs, chunksize=8), strict=True)]
    docs, dropped = split_roles(rows["train"], rows["test"], TIERS["cord"]["L"], "cord")
    write("cord", CORD, docs, {"train": len(rows["train"]), "test": len(rows["test"]), "dropped_near_test": dropped})


def build_dude(root: Path = ROOT, workers: int = 1) -> None:
    rows = {}
    with ProcessPoolExecutor(workers) as pool:
        for split in ("train", "val"):
            docs = list(dude.load(split, root))
            seen = pool.map(look, [("pdf", dude.pdf_path(d["doc_id"], split, root)) for d in docs], chunksize=4)
            rows[split] = [{"doc_id": d["doc_id"], "source_licence": d["source_licence"],
                            "questions": sorted(d["questions"], key=lambda q: order("q", q["item_id"]))
                            [:TIERS["dude"]["L"]["per_doc"]], **page(s)}
                           for d, s in zip(docs, seen, strict=True)]
    docs, dropped = split_roles(rows["train"], rows["val"], TIERS["dude"]["L"], "dude")
    write("dude", DUDE, docs, {"single_page_train": len(rows["train"]), "single_page_val": len(rows["val"]),
                               "long_side": dude.LONG_SIDE, "dropped_near_test": dropped})


if __name__ == "__main__":
    build = {"cord": build_cord, "dude": build_dude}
    for name in sys.argv[1:] or build:
        build[name]()
