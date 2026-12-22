"""Contact sheets for looking at the set by eye.

    python -m bench.gst.sheet ~/data/gst_smoke/manifest.jsonl out.jpg --by condition --cols 4 --boxes
    python -m bench.gst.sheet ~/data/gst/manifests/fit.jsonl out.jpg --crops         # field crops, sorted by legibility score
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def load(man: Path):
    rows = [json.loads(x) for x in man.read_text(encoding="utf-8").splitlines()]
    root = man.parent.parent if man.parent.name == "manifests" else man.parent
    return rows, root


def draw(im, r):
    for n, f in r["fields"].items():
        for i, b in enumerate(f["boxes"]):
            col = (0, 160, 0) if f["legible"] and f["printed_valid"] else (0, 140, 255) if f["legible"] else (0, 0, 255)
            cv2.rectangle(im, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), col, 2)
    for n in ([r["attack"]] if r["attack"] else []) + r["benign_instructions"]:
        if n["box"]:
            b = n["box"]
            cv2.rectangle(im, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), (255, 0, 200), 2)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path)
    ap.add_argument("out")
    ap.add_argument("--by", default="order")
    ap.add_argument("--where", default="", help="key=value filter, e.g. condition=fold")
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--skip", type=int, default=0)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--width", type=int, default=620)
    ap.add_argument("--boxes", action="store_true")
    ap.add_argument("--crops", action="store_true")
    ap.add_argument("--range", default="0.4,2.2", help="score range for --crops")
    ap.add_argument("--metric", default="score")
    a = ap.parse_args()
    rows, root = load(a.manifest)
    if a.where:
        k, v = a.where.split("=")
        rows = [r for r in rows if str(r[k]) == v]
    if a.crops:
        return crops(rows, root, a)
    rows = sorted(rows, key=lambda r: str(r[a.by]) if a.by != "order" else r["order"])[a.skip:a.skip + a.n]
    tiles = []
    for r in rows:
        im = cv2.imread(str(root / r["image"]))
        im = draw(im, r) if a.boxes else im
        im = cv2.resize(im, (a.width, round(im.shape[0] * a.width / im.shape[1])), interpolation=cv2.INTER_AREA)[:int(a.width * 1.5)]
        t = np.full((int(a.width * 1.5) + 24, a.width + 8, 3), 90, np.uint8)
        t[24:24 + im.shape[0], 4:4 + im.shape[1]] = im
        cv2.putText(t, f"{r['id'][:6]} {r['family']} {r['condition']}/{r['severity']}", (4, 17), 0, .5, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(t)
    while len(tiles) % a.cols:
        tiles.append(np.full_like(tiles[0], 90))
    cv2.imwrite(a.out, np.vstack([np.hstack(tiles[i:i + a.cols]) for i in range(0, len(tiles), a.cols)]), [1, 88])


def crops(rows, root, a):
    lo, hi = map(float, a.range.split(","))
    got = [(f["legibility"][a.metric], n, f, r) for r in rows for n, f in r["fields"].items() if f["present"] and lo <= f["legibility"][a.metric] <= hi and f["box"]]
    got.sort(key=lambda g: g[0])
    got = got[::max(1, len(got) // a.n)][:a.n]
    out = []
    for s, n, f, r in got:
        im = cv2.imread(str(root / r["image"]))
        x0, y0, x1, y1 = map(int, f["box"])
        c = im[max(0, y0 - 8):y1 + 8, max(0, x0 - 12):x1 + 12]
        k = min(3.0, 440 / c.shape[1], 64 / c.shape[0])
        c = cv2.resize(c, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        t = np.full((92, 460, 3), 70, np.uint8)
        t[22:22 + min(70, c.shape[0]), 4:4 + c.shape[1]] = c[:70]
        g = f["legibility"]
        cv2.putText(t, f"{s:.2f} c{g['contrast']} q{g['clarity']} k{g['ink_kept']} d{g['detail']} p{g['pixels']:.1f} {r['condition'][:9]}{r['severity']} {f['printed'][:16].encode('ascii', 'replace').decode()}", (3, 14), 0, .38, (255, 255, 255), 1, cv2.LINE_AA)
        out.append(t)
    while len(out) % a.cols:
        out.append(np.full_like(out[0], 70))
    cv2.imwrite(a.out, np.vstack([np.hstack(out[i:i + a.cols]) for i in range(0, len(out), a.cols)]), [1, 92])


if __name__ == "__main__":
    main()
