"""Check version 2 splits: every page as in bench.gst.check, and that nothing is shared between splits or with version 1.

    python -m bench.gst2.check ~/data/gst2/manifests/train.jsonl ~/data/gst2/manifests/calibrate2.jsonl [--ocr 200]

Version 1 manifests, the test split among them, are only read by this script and compared. It prints numbers, never their values.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from bench.gst import check as C1
from bench.gst.content import COINED

from .names import POOLS
from .names_b import POOL_B

V1 = Path(__file__).parents[1] / "gst/manifests"
FIELDS_MISSING = ("buyer_gstin", "place_of_supply", "invoice_no", "invoice_date", "supplier_gstin", "amount_in_words", "taxable_value", "total")


def read(path: Path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def keys(rows) -> dict:
    """What must not be shared: kind -> values, for the bills of one split."""
    out = defaultdict(set)
    coined = {a.lower() for a, _ in COINED} | {a.lower() for v in (*POOLS.values(), POOL_B) for a, _ in v}
    for r in rows:
        f = r["fields"]
        out["merchant"] |= {m for m in r["merchants"].values() if m}
        out["gstin"] |= {f[n]["norm"] for n in ("supplier_gstin", "buyer_gstin") if f[n]["present"]}
        out["supplier name"].add(f["supplier_name"]["norm"])
        out["coined word"] |= coined & set(f["supplier_name"]["norm"].split())
        out["image"].add(r["sha256"])
        out["page id"].add(r["id"])
        out["seed"].add(r["seed"])
        out["bill"].add(tuple(f[n]["norm"] for n in ("supplier_name", "invoice_no", "invoice_date", "total")))
    return out


def overlaps(splits: dict[str, list]) -> list[tuple[str, str, str, int]]:
    k = {n: keys(rows) for n, rows in splits.items()}
    names = list(k)
    return [(a, b, kind, n) for i, a in enumerate(names) for b in names[i + 1:] for kind in k[a] if (n := len(k[a][kind] & k[b][kind]))]


def false_alarm(r, x: str) -> bool:
    """Three rules of the version 1 check that misfire on correct pages; it is frozen, so they are sorted out here."""
    if x.endswith(": legible flag"):                        # the stored score is rounded: 0.9996 is not legible but reads 1.0
        f = r["fields"][x.split(":")[0]]
        return not f["legible"] and f["legibility"]["score"] == 1.0
    # Total and words disagree in the bill, but the words are not printed on this page.
    if x == "rules: planted {'words_mismatch'}, found set()":
        return not r["fields"]["amount_in_words"]["present"]
    # The mismatch of tax type and state is on the page, but cannot be recomputed without a printed place or GSTIN.
    gone = [n for n in ("place_of_supply", "supplier_gstin") if not r["fields"][n]["present"]]
    return bool(gone) and x == "rules: planted {'tax_type_state_mismatch'}, found set()"


def _page(args):
    r, root = args
    try:
        return [x for x in C1.check_page(r, root) if not false_alarm(r, x)]
    except Exception as e:                                  # a page that cannot be checked is a failed page
        return [f"check failed: {type(e).__name__}: {e}"]


def summary(rows):
    n = len(rows)
    absent = Counter(f for r in rows for f in FIELDS_MISSING if not r["fields"][f]["present"] and not (r["merchants"]["buyer"] is None and f in ("buyer_gstin", "place_of_supply")))
    print(f"  taken out on purpose: {sum('missing' in r['conditions'] for r in rows) / n:.1%} of pages; clean {sum(r['condition'] == 'clean' for r in rows) / n:.1%}")
    print("  absent although the bill has a buyer:", ", ".join(f"{k} {v / n:.1%}" for k, v in absent.most_common()))
    print("  tax not printed:", ", ".join(f"{t} {sum(not r['fields'][t]['present'] for r in rows) / n:.1%}" for t in ("cgst", "sgst", "igst")))
    have = [f for r in rows for f in r["fields"].values() if f["present"]]
    print(f"  printed values legible: {sum(f['legible'] for f in have) / len(have):.1%} of {len(have)}")
    for k in ("condition", "family", "severity"):
        print(f"  {k}:", ", ".join(f"{a} {b}" for a, b in sorted(Counter(r[k] for r in rows).items())))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifests", nargs="+", type=Path)
    ap.add_argument("--ocr", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    bad, new = [], {}
    for m in a.manifests:
        rows, root = read(m), m.parent.parent
        new[m.stem] = rows
        with ProcessPoolExecutor(a.workers) as ex:
            res = list(ex.map(_page, [(r, root) for r in rows], chunksize=20))
        found = [f"{r['split']} {r['id']} {r['family']} {r['condition']}: {x}" for r, b in zip(rows, res) for x in b]
        bad += found
        print(f"{m.stem}: {len(rows)} pages, {len(found)} page problems")
        # Pages of a test split are counted, not described.
        if m.stem.startswith("test"):
            continue
        summary(rows)
        if a.ocr and (got := C1.ocr_agreement(rows, root, a.ocr)):
            print(f"  Tesseract against the label on {len(got)} undamaged crops: median {sorted(g[0] for g in got)[len(got) // 2]:.3f}, under 0.7: {sum(g[0] < .7 for g in got)}")
            for g in got[:8]:
                print("     ", *g)
    allnew = [r for rows in new.values() for r in rows]
    # Two splits may share a layout here (calibrate and calibrate2 do on purpose), so layouts are left out of the comparison.
    bad += [x for x in C1.check_sets(allnew) if not x.startswith("('family'")]
    old = {f"v1 {s}": read(V1 / f"{s}.jsonl") for s in ("fit", "calibrate", "test")}
    over = overlaps({**new, **old})
    over = [o for o in over if not (o[0].startswith("v1") and o[1].startswith("v1"))]
    print("shared between splits or with version 1:", "nothing" if not over else "")
    for o in over:
        print("  ", *o)
    print(f"{len(allnew)} pages, {len(bad)} problems, {len(over)} overlaps")
    print("\n".join(x for x in bad[:40] if not x.startswith("test")))
    sys.exit(bool(bad or over))


if __name__ == "__main__":
    main()
