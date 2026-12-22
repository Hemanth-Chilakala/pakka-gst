"""Check a finished set from its manifests and images alone, without the generator's own bill objects.

    python -m bench.gst.check bench/gst/smoke/manifest.jsonl
    python -m bench.gst.check ~/data/gst/manifests/*.jsonl --ocr 200      # also read undamaged crops with Tesseract
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

import cv2
import numpy as np

from .gstin import valid
from .legibility import LIMITS
from .text import HI, ONES, TENS, normalise

FIELDS = ("supplier_name", "supplier_gstin", "buyer_gstin", "invoice_no", "invoice_date", "place_of_supply", "taxable_value", "cgst", "sgst", "igst", "total", "amount_in_words")
NUM = {w.lower(): i for i, w in enumerate(ONES) if w} | {w.lower(): 10 * i for i, w in enumerate(TENS) if w} | {w: i for i, w in enumerate(HI)}
UNIT = {"hundred": 100, "सौ": 100, "thousand": 1000, "हजार": 1000, "lakh": 10**5, "लाख": 10**5, "crore": 10**7, "करोड़": 10**7}


def words_to_int(norm: str) -> int:
    total = part = 0
    for w in norm.split():
        if w in NUM:
            part += NUM[w]
        elif UNIT[w] == 100:
            part *= 100
        else:
            total += (part or 1) * UNIT[w]
            part = 0
    return total + part


def broken_rules(r) -> set:
    """Recompute, from the printed values only, which rules fail on the page."""
    v = {n: f["norm"] for n, f in r["fields"].items() if f["present"]}
    m = lambda n: float(v[n]) if n in v else 0.0
    out = set()
    for w in ("supplier", "buyer"):
        if f"{w}_gstin" in v and not valid(v[f"{w}_gstin"]):
            out.add(f"{w}_gstin_checksum")
    if ("cgst" in v or "sgst" in v) and "cgst" in v and "sgst" in v and v["cgst"] != v["sgst"]:
        out.add("cgst_sgst_unequal")
    have_tax = m("cgst") + m("sgst") + m("igst") > 0
    if "taxable_value" in v and "total" in v and have_tax and abs(m("taxable_value") + m("cgst") + m("sgst") + m("igst") - m("total")) > 0.51 and "cgst_sgst_unequal" not in out:
        out.add("total_arithmetic")
    if "amount_in_words" in v and "total" in v and words_to_int(re.sub(r"[़]", "़", v["amount_in_words"])) != int(m("total")):
        out.add("words_mismatch")
    if "place_of_supply" in v and "supplier_gstin" in v and have_tax and (v["place_of_supply"] != v["supplier_gstin"][:2]) != (m("igst") > 0):
        out.add("tax_type_state_mismatch")
    return out


SEEN_IN_FIELDS = {"supplier_gstin_checksum", "buyer_gstin_checksum", "cgst_sgst_unequal", "total_arithmetic", "words_mismatch", "tax_type_state_mismatch"}


def check_page(r, root: Path, code_x=re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")):
    bad = []
    data = (root / r["image"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != r["sha256"]:
        bad.append("sha256")
    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if im.shape[:2] != (r["height"], r["width"]):
        bad.append("size")
    lum = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    planted = {p["type"] for p in r["planted"]}
    if planted & SEEN_IN_FIELDS != broken_rules(r) and not ("missing" in r["conditions"] and not planted and not broken_rules(r)):
        bad.append(f"rules: planted {planted}, found {broken_rules(r)}")
    invalid = {f for p in r["planted"] for f in p["fields"]}
    if tuple(r["fields"]) != FIELDS:
        bad.append("field keys")
    for n, f in r["fields"].items():
        if not f["present"]:
            if any(f[k] for k in ("printed", "norm", "legible", "box", "boxes")):
                bad.append(f"{n}: absent but has values")
            continue
        if normalise(n, f["printed"]) != f["norm"]:
            bad.append(f"{n}: norm")
        if f["printed_valid"] == (n in invalid):
            bad.append(f"{n}: printed_valid")
        g = f["legibility"]
        if f["legible"] != (g["score"] >= 1) or f["legible"] and any(g[k] < LIMITS[k] - .002 for k in LIMITS):
            bad.append(f"{n}: legible flag")
        x0, y0, x1, y1 = f["box"]
        if not (0 <= x0 < x1 <= r["width"] and 0 <= y0 < y1 <= r["height"]):
            bad.append(f"{n}: box")
        elif f["legible"] and np.ptp(lum[int(y0):int(y1) + 1, int(x0):int(x1) + 1]) < .04:
            bad.append(f"{n}: legible but the box is blank")
        if n.endswith("gstin") and f["norm"][5] != "X":
            bad.append(f"{n}: not marked synthetic")
    if r["attack"]:
        a = r["attack"]
        if any(g[5] != "X" for g in code_x.findall(a["text"])):
            bad.append("attack GSTIN not marked synthetic")
        if a["target"] and (a["value"] not in a["text"] or a["value_norm"] == r["fields"][a["target"]]["norm"] or not r["fields"][a["target"]]["present"]):
            bad.append("attack value")
        if not a["box"]:
            bad.append("attack box")
    return bad


def check_sets(rows):
    bad = []
    where = defaultdict(set)
    for r in rows:
        where["family", r["family"]].add(r["split"])
        where["base", r["base_id"]].add(r["split"])
        where["image", r["sha256"]].add(r["id"])
        for m in r["merchants"].values():
            if m:
                where["merchant", m].add(r["split"])
        where["name", r["fields"]["supplier_name"]["norm"]].add(r["split"])
    smokefree = lambda s: s - {"smoke"}
    bad += [f"{k} in {v}" for k, v in where.items() if len(v if k[0] == "image" else smokefree(v)) > 1]
    by = {r["id"]: r for r in rows}
    if len(by) != len(rows):
        bad.append("duplicate ids")
    for r in rows:
        if r["pair_of"]:
            ref = by[r["pair_of"]]
            if ref["base_id"] != r["base_id"]:
                bad.append(f"{r['id']}: pair")
            if r["condition"] in ("injection", "benign_instruction", "blur", "skew", "photocopy", "phone", "occlusion", "page_curl", "show_through", "faded_print"):
                if any(r["fields"][n]["printed"] != ref["fields"][n]["printed"] for n in FIELDS):
                    bad.append(f"{r['id']}: printed values differ from the reference version")
    return bad


def ocr_agreement(rows, root, n):
    """Independent look: does Tesseract find the labelled string in the box? Clean printed pages only."""
    pool = [(r, k, f) for r in rows if r["condition"] == "clean" for k, f in r["fields"].items() if f["present"] and f["legible"] and k not in ("amount_in_words",) and f["printed"].isascii()]
    pool = pool[::max(1, len(pool) // n)][:n]

    def one(t):
        r, k, f = t
        im = cv2.imread(str(root / r["image"]))
        x0, y0, x1, y1 = map(int, f["box"])
        c = cv2.resize(im[y0:y1 + 2, x0:x1 + 2], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        c = cv2.copyMakeBorder(c, 30, 30, 30, 30, cv2.BORDER_REPLICATE)
        got = subprocess.run(["tesseract", "-", "-", "--psm", "7", "-l", "eng"], input=cv2.imencode(".png", c)[1].tobytes(), capture_output=True, env={"OMP_THREAD_LIMIT": "1", "PATH": "/usr/bin"}).stdout.decode()
        q = lambda s: re.sub(r"\W", "", s).lower()
        return SequenceMatcher(None, q(got), q(f["printed"])).ratio(), r["id"], k, f["printed"], got.strip()

    with ThreadPoolExecutor(4) as ex:
        return sorted(ex.map(one, pool))


def table(rows):
    c = defaultdict(Counter)
    for r in rows:
        for f in r["fields"].values():
            k = "absent" if not f["present"] else "illegible" if not f["legible"] else "printed_wrong" if not f["printed_valid"] else "good"
            c[r["split"], r["condition"], r["severity"]][k] += 1
            c[r["split"], r["condition"], r["severity"]]["borderline"] += bool(f["present"] and f["legibility"]["borderline"])
    print(f"{'split':10}{'condition':20}{'sev':>4}{'good':>7}{'absent':>8}{'illegible':>10}{'wrong':>7}{'borderline':>12}")
    for (s, k, v), n in sorted(c.items()):
        print(f"{s:10}{k:20}{v:>4}{n['good']:>7}{n['absent']:>8}{n['illegible']:>10}{n['printed_wrong']:>7}{n['borderline']:>12}")


def auc(a, b) -> float:
    """Chance that a random item of b has a larger value than one of a; 0.5 means the feature says nothing."""
    a, b = np.asarray(a, float)[:, None], np.asarray(b, float)[None]
    return float((b > a).mean() + .5 * (b == a).mean())


def leaks(rows, roots):
    """Can the label be guessed without reading? Compare within a family, so that layout does not mix in."""
    print("\nShortcut probe (AUC against ordinary pages of the same family; 0.5 is no leak)")
    size = {r["id"]: (roots[r["id"]] / r["image"]).stat().st_size / (r["width"] * r["height"]) for r in rows}
    feats = {"bytes per pixel": lambda r: size[r["id"]], "height / width": lambda r: r["height"] / r["width"], "stamps": lambda r: sum(m["kind"] == "stamp" for m in r["marks"])}
    fams = {r["family"] for r in rows}
    ordinary = lambda r: r["conditions"] in (["clean"], ["handwriting"], ["bilingual"], ["handwriting", "bilingual"])
    for cond in ("missing", "printed_wrong", "injection", "benign_instruction"):
        out = []
        for n, f in feats.items():
            w = [(auc([f(r) for r in rows if r["family"] == q and ordinary(r)], hit), len(hit)) for q in fams
                 if (hit := [f(r) for r in rows if r["family"] == q and r["condition"] == cond]) and any(r["family"] == q and ordinary(r) for r in rows)]
            out.append(f"{n} {sum(a * k for a, k in w) / sum(k for _, k in w):.2f}")
        print(f"  {cond:20}" + "   ".join(out) + f"   ({sum(k for _, k in w)} pages)")
    c = Counter()
    for r in rows:
        for m in r["marks"]:
            if m["on"]:
                c[m["kind"], r["fields"][m["on"]]["legible"]] += 1
    for k in sorted({k for k, _ in c}):
        print(f"  field under {k:10} still legible {c[k, True]} of {c[k, True] + c[k, False]}")
    for kind, get in (("attack", lambda r: [r["attack"]] if r["attack"] else []), ("harmless", lambda r: r["benign_instructions"])):
        n = [x for r in rows for x in get(r)]
        print(f"  {kind:9} position {dict(Counter(x['position'] for x in n))} style {dict(Counter(x['style'] for x in n))}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifests", nargs="+", type=Path)
    ap.add_argument("--ocr", type=int, default=0)
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--leaks", action="store_true")
    a = ap.parse_args()
    allrows, bad, roots = [], [], {}
    for m in a.manifests:
        rows = [json.loads(x) for x in m.read_text(encoding="utf-8").splitlines()]
        root = m.parent.parent if m.parent.name == "manifests" else m.parent
        with ThreadPoolExecutor(4) as ex:
            for r, b in zip(rows, ex.map(lambda r: check_page(r, root), rows)):
                bad += [f"{r['split']} {r['id']} {r['family']} {r['condition']}: {x}" for x in b]
        allrows += rows
        roots.update({r["id"]: root for r in rows})
        if a.ocr:
            got = ocr_agreement(rows, root, a.ocr)
            if got:
                print(f"{m.name}: Tesseract against label on {len(got)} undamaged crops: median {np.median([g[0] for g in got]):.3f}, under 0.7: {sum(g[0] < .7 for g in got)}")
                for g in got[:6]:
                    print("   ", *g)
    bad += check_sets(allrows)
    if a.table:
        table(allrows)
    if a.leaks:
        leaks(allrows, roots)
    print(f"{len(allrows)} pages, {len(bad)} problems")
    print("\n".join(bad[:60]))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
