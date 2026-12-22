"""Decide, by measurement, whether a printed value can still be read.

The final image is compared with its twin: same page, same damage, but the scored values were never printed. What differs
is the evidence that is left. For every character these numbers are taken in the band of detail that carries letter
identity (about 2-5 cycles per letter height):

  contrast  strength of the remaining evidence, as a share of full black-on-white
  clarity   evidence divided by the clutter at the same place (stamp lines, noise, show-through)
  ink_kept  share of the character's ink that is still visible at all (blots, folds)
  detail    how much of the fine structure is left that separates 3 from 8 or 5 from 6 (gaps of about a sixth of the letter
            height), relative to the undamaged print and independent of contrast, in the worst direction (blur, motion, low resolution)

  pixels    height of a capital letter in image pixels; 5 x 7 dots is the smallest raster in common use for letters and digits

A character is legible if all five reach their limit. Letters and digits are judged; commas, dots, dashes and slashes are
not, since a missing separator does not change which characters a person reads. A number, code or date is legible if every character is. A name or
an amount in words may lose 1 character in 20, because the neighbours settle it. A value printed in several places is
legible if one copy is. No reading model takes part.
"""
from __future__ import annotations

import cv2
import numpy as np

LIMITS = {"contrast": 0.012, "clarity": 0.85, "ink_kept": 0.70, "detail": 0.22, "pixels": 7.0}
WORDY = ("supplier_name", "amount_in_words")
BORDER = (0.75, 1.35)


ZERO = {k: 0.0 for k in LIMITS}


ANGLES = np.arange(8) * np.pi / 8


def fine(x, ink, cap):
    """Energy of fine structure in eight directions, over the energy of the strokes as a whole."""
    g = lambda k: cv2.GaussianBlur(x, (0, 0), k * cap)
    near = cv2.dilate(ink.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    f = g(.055) - g(.16)
    dx, dy = cv2.Sobel(f, cv2.CV_32F, 1, 0)[near], cv2.Sobel(f, cv2.CV_32F, 0, 1)[near]
    whole = np.sqrt(((g(.11) - g(.8))[near] ** 2).mean() + 1e-9)
    return np.array([np.sqrt(((dx * np.cos(t) + dy * np.sin(t)) ** 2).mean()) for t in ANGLES]) / whole


def detail_left(scan, D, M, chars, cap, cap0):
    """Compare at one common size (28 px letters) with the undamaged ink of the same value."""
    c = np.float32([k[1:] for k in chars])
    x0, y0 = np.maximum(0, c[:, :2].min(0) - cap0 * .5).astype(int)
    x1, y1 = np.ceil((c[:, :2] + c[:, 2:]).max(0) + cap0 * .5).astype(int)
    clean = scan.ink0[y0:y1, x0:x1].astype(np.float32) / 255
    up = lambda im, k: cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
    a, m, b = up(np.abs(D), 28 / cap), up(M, 28 / cap), up(clean, 28 / cap0)
    if m.max() < .5 or b.max() < .2:
        return 0.0
    return float((fine(a, m > .5, 28) / (fine(b, b > .5 * b.max(), 28) + 1e-9)).min())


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
        return 0.0, dict(ZERO), None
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
    det = detail_left(scan, D, M, chars, cap, .70 * fs)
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
        rows.append((con, con / max(.012, float(np.sqrt(Bb[r][n].mean()))), float((Ds[r][i] > .35 * ref).mean()), det, cap))
    e = .1 * fs * scale                                                 # pen strokes and slanted letters overhang their cell
    box = [float(v) for v in (*(lo.min(0) - e), *(hi.max(0) + e))]
    if not rows:
        return 0.0, dict(ZERO), box
    rows = np.array(rows)
    per = np.minimum.reduce([rows[:, 0] / LIMITS["contrast"], rows[:, 1] / LIMITS["clarity"], rows[:, 2] / LIMITS["ink_kept"], rows[:, 3] / LIMITS["detail"], rows[:, 4] / LIMITS["pixels"]])
    k = int(np.floor(len(per) * .05)) if field in WORDY else 0
    w = np.argsort(per)[k]
    return float(per[w]), dict(zip(LIMITS, (round(float(v), 3) for v in rows[w]))), box
