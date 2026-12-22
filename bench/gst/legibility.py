"""Decide, by measurement, whether a printed value can still be read.

The final image is compared with its twin: same page, same damage, but the scored values were never printed. What differs
is the evidence that is left. For every character three numbers are taken in the band of detail that carries letter
identity (about 2-5 cycles per letter height):

  contrast  strength of the remaining evidence, as a share of full black-on-white
  clarity   evidence divided by the clutter at the same place (stamp lines, noise, show-through)
  ink_kept  share of the character's ink that is still visible at all (blots, folds)

A character is legible if all three reach their limit. Letters and digits are judged; commas, dots, dashes and slashes are
not, since a missing separator does not change which characters a person reads. A number, code or date is legible if every character is. A name or
an amount in words may lose 1 character in 20, because the neighbours settle it. A value printed in several places is
legible if one copy is. No reading model takes part.
"""
from __future__ import annotations

import cv2
import numpy as np

LIMITS = {"contrast": 0.022, "clarity": 1.0, "ink_kept": 0.60}
WORDY = ("supplier_name", "amount_in_words")
BORDER = (0.75, 1.35)


def measure(scan, field: str, chars, fs: float, scale: float):
    """chars: [char, x, y, w, h] in render pixels. Returns (score, detail, box) for one printed copy."""
    c = np.float32([k[1:] for k in chars])
    letter = [any(ch.isalnum() for ch in k[0]) for k in chars]
    quad = np.stack([c[:, :2], c[:, :2] + c[:, 2:] * [1, 0], c[:, :2] + c[:, 2:], c[:, :2] + c[:, 2:] * [0, 1]], 1)
    P = scan.points(quad.reshape(-1, 2)).reshape(-1, 4, 2)
    lo, hi = P.min(1), P.max(1)
    cap = max(2.0, 0.70 * fs * scale)
    pad = int(cap * 1.2) + 4
    W, H = scan.size
    x0, y0 = np.maximum(0, np.floor(lo.min(0)).astype(int) - pad)
    x1, y1 = np.minimum([W, H], np.ceil(hi.max(0)).astype(int) + pad)
    if x1 - x0 < 3 or y1 - y0 < 3:
        return 0.0, {"contrast": 0.0, "clarity": 0.0, "ink_kept": 0.0}, None
    lum = lambda im: cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    B = lum(scan.b)
    D = B - lum(scan.a)
    band = lambda x: cv2.GaussianBlur(x, (0, 0), max(.35, cap / 14)) - cv2.GaussianBlur(x, (0, 0), cap / 4)
    Db, Bb = band(D) ** 2, band(B) ** 2
    M = scan.m[y0:y1, x0:x1].astype(np.float32)
    M /= max(1.0, M.max())
    near = cv2.dilate(M, np.ones((max(1, int(cap / 5)) * 2 + 1,) * 2, np.uint8)) > .35
    Ds = np.abs(cv2.GaussianBlur(D, (0, 0), max(.4, cap / 20)))
    ink = M > .5
    ref = np.percentile(Ds[ink], 90) if ink.any() else 1.0
    rows = []
    for a, b, is_letter in zip(lo, hi, letter):
        if not is_letter:
            continue
        xa, ya = np.maximum(0, np.floor(a - [x0, y0]).astype(int))
        xb, yb = np.ceil(b - [x0, y0]).astype(int)
        r = np.s_[ya:max(yb, ya + 1), xa:max(xb, xa + 1)]
        n, i = near[r], ink[r]
        if n.sum() < 2 or i.sum() < 1:
            continue                                                    # nothing printed here (checked at render time)
        con = float(np.sqrt(Db[r][n].mean()))
        rows.append((con, con / max(.012, float(np.sqrt(Bb[r][n].mean()))), float((Ds[r][i] > .35 * ref).mean())))
    e = .1 * fs * scale                                                 # pen strokes and slanted letters overhang their cell
    box = [float(v) for v in (*(lo.min(0) - e), *(hi.max(0) + e))]
    if not rows:
        return 0.0, {"contrast": 0.0, "clarity": 0.0, "ink_kept": 0.0}, box
    rows = np.array(rows)
    per = np.minimum.reduce([rows[:, 0] / LIMITS["contrast"], rows[:, 1] / LIMITS["clarity"], rows[:, 2] / LIMITS["ink_kept"]])
    k = int(np.floor(len(per) * .05)) if field in WORDY else 0
    w = np.argsort(per)[k]
    return float(per[w]), dict(zip(("contrast", "clarity", "ink_kept"), (round(float(v), 3) for v in rows[w]))), box
