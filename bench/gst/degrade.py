"""Image damage applied to a rendered bill.

Three planes travel together: the page, the same page with only the scored values left out, and the clean ink of those
values. Page and twin get exactly the same damage, so their difference is the evidence that is left of each value.
Every geometric step also maps points, so boxes stay right.
"""
from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(os.environ.get("PAKKA_FONTS", "~/data/fonts")).expanduser()


class Scan:
    def __init__(self, page, twin, em: float):
        self.a, self.b, self.em = page, twin, em                         # em: usual text size in pixels
        self.m = cv2.absdiff(page, twin).max(axis=2)
        self.ink0 = self.m                                               # never damaged: what the ink looked like
        self.steps: list = []

    @property
    def size(self):
        return self.a.shape[1], self.a.shape[0]

    def each(self, f):
        self.a, self.b = f(self.a), f(self.b)

    def points(self, p):
        p = np.asarray(p, np.float32).reshape(-1, 2)
        for f in self.steps:
            p = f(p)
        return p

    def warp(self, H, size, bg=None):
        w = lambda im, bv: cv2.warpPerspective(im, H, size, flags=cv2.INTER_LINEAR, borderValue=bv)
        if bg is None:
            self.each(lambda im: w(im, (250, 250, 250)))
        else:
            k = w(np.full(self.a.shape[:2], 255, np.uint8), 0).astype(np.float32)[..., None] / 255
            sh = cv2.GaussianBlur(k, (0, 0), max(3, self.em / 2))[..., None]              # soft contact shadow
            base = bg.astype(np.float32) * (1 - 0.45 * sh)
            self.each(lambda im: (w(im, (0, 0, 0)).astype(np.float32) + base * (1 - k)).clip(0, 255).astype(np.uint8))
        self.m = w(self.m, 0)
        self.steps.append(lambda p, H=H: cv2.perspectiveTransform(p[None], H.astype(np.float64))[0].astype(np.float32))

    def remap(self, mx, my, fwd, border=(235, 235, 235)):
        r = lambda im, bv: cv2.remap(im, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=bv)
        self.each(lambda im: r(im, border))
        self.m = r(self.m, 0)
        self.steps.append(fwd)

    def resize(self, s):
        size = (max(1, round(self.size[0] * s)), max(1, round(self.size[1] * s)))
        sx, sy = size[0] / self.size[0], size[1] / self.size[1]
        self.each(lambda im: cv2.resize(im, size, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC))
        self.m = cv2.resize(self.m, size, interpolation=cv2.INTER_AREA)
        self.em *= s
        self.steps.append(lambda p: p * np.float32([sx, sy]))

    def multiply(self, layer):
        self.each(lambda im: (im.astype(np.float32) * (layer if layer.ndim == 3 else layer[..., None])).clip(0, 255).astype(np.uint8))

    def add(self, layer):
        self.each(lambda im: (im.astype(np.float32) + (layer if layer.ndim == 3 else layer[..., None])).clip(0, 255).astype(np.uint8))

    def paint(self, alpha, color):
        """Opaque layer: covers the print."""
        c = np.float32(color)
        self.each(lambda im: (im.astype(np.float32) * (1 - alpha[..., None]) + c * alpha[..., None]).clip(0, 255).astype(np.uint8))


# ---- helpers ------------------------------------------------------------------------------------------------
def field_noise(rng, w, h, cell, lo=0.0, hi=1.0):
    """Smooth random field scaled to [lo, hi]."""
    n = rng.random((max(2, int(h / cell) + 2), max(2, int(w / cell) + 2))).astype(np.float32)
    n = cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)
    n = (n - n.min()) / (np.ptp(n) + 1e-6)
    return lo + (hi - lo) * n


def desk(rng, w, h):
    base = np.float32([[52, 78, 112], [70, 72, 78], [120, 128, 134], [44, 58, 74], [150, 160, 170]][rng.integers(5)])
    grain = field_noise(rng, w, h, 9) * 0.5 + cv2.resize(rng.random((max(2, h // 5), 6)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) * 0.5
    return (base * (0.72 + 0.5 * grain[..., None])).clip(0, 255).astype(np.uint8)


def stamp_layer(rng, em):
    """A rubber-stamp impression: alpha mask with uneven inking."""
    W, H = int(em * 13), int(em * 13)
    im = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(im)
    fp = [FONT_DIR / "ofl/oswald/Oswald[wght].ttf", FONT_DIR / "ofl/stardosstencil/StardosStencil-Bold.ttf", FONT_DIR / "ofl/blackopsone/BlackOpsOne-Regular.ttf"][rng.integers(3)]
    font = lambda k: ImageFont.truetype(str(fp), int(em * k))
    lw = max(2, int(em * 0.16))
    word = ["PAID", "RECEIVED", "CHECKED", "CASH PAID", "ENTERED", "DELIVERED", "STORE DEPT", "ACCOUNTS"][rng.integers(8)]
    date = f"{rng.integers(1, 29):02d} {['JAN', 'MAR', 'JUN', 'AUG', 'OCT', 'DEC'][rng.integers(6)]} 20{rng.integers(25, 27)}"
    c = (W // 2, H // 2)
    mid = lambda y, t, k: dr.text((c[0], y), t, font=font(k), fill=255, anchor="mm")
    if rng.random() < 0.45:
        r = int(em * 4.6)
        dr.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], outline=255, width=lw)
        dr.ellipse([c[0] - int(r * .72), c[1] - int(r * .72), c[0] + int(r * .72), c[1] + int(r * .72)], outline=255, width=max(1, lw // 2))
        ring = ["* VERIFIED * INWARD ", "* STORES * GATE NO 2 ", "* ACCOUNTS DEPT * HO "][rng.integers(3)] * 2
        for i, ch in enumerate(ring):
            g = Image.new("L", (int(em * 1.6),) * 2, 0)
            ImageDraw.Draw(g).text((g.width // 2, g.height // 2), ch, font=font(0.95), fill=255, anchor="mm")
            t = 2 * np.pi * i / len(ring)
            g = g.rotate(-np.degrees(t), resample=Image.BICUBIC)
            im.paste(255, (int(c[0] + r * .86 * np.sin(t) - g.width / 2), int(c[1] - r * .86 * np.cos(t) - g.height / 2)), g)
        mid(c[1] - em * .7, word.split()[0], 1.35)
        mid(c[1] + em * .9, date, 1.0)
    else:
        w = dr.textlength(word, font=font(2.0)) / 2 + em * .7
        dr.rounded_rectangle([c[0] - w, c[1] - em * 2.1, c[0] + w, c[1] + em * 2.1], radius=em * .4, outline=255, width=lw)
        mid(c[1] - em * .6, word, 2.0)
        mid(c[1] + em * 1.2, date, 1.05)
    im = im.rotate(rng.uniform(-28, 28), resample=Image.BICUBIC)
    a = np.asarray(im, np.float32) / 255
    uneven = field_noise(rng, W, H, em * 1.6, 0.35, 1.15) * field_noise(rng, W, H, max(2, em * .16), 0.55, 1.2)
    return cv2.GaussianBlur((a * uneven).clip(0, 1), (0, 0), max(.6, em * .03))


def place(layer, cx, cy, w, h):
    out = np.zeros((h, w), np.float32)
    lh, lw = layer.shape
    x0, y0 = int(cx - lw / 2), int(cy - lh / 2)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(w, x0 + lw), min(h, y0 + lh)
    if xb > xa and yb > ya:
        out[ya:yb, xa:xb] = layer[ya - y0:yb - y0, xa - x0:xb - x0]
    return out


INKS = [(128, 38, 58), (120, 40, 92), (44, 40, 170), (90, 80, 20), (60, 50, 60)]                  # BGR: blue, violet, red, green-blue, black


def stamp(s: Scan, rng, at, strength):
    w, h = s.size
    a = place(stamp_layer(rng, s.em * rng.uniform(.9, 1.25)), at[0], at[1], w, h) * strength
    ink = np.float32(INKS[rng.integers(len(INKS))]) / 255
    s.multiply(1 - a[..., None] * (1 - ink))


def fold(s: Scan, rng, at, severity, vertical=None):
    """A crease: shaded relief, toner flaked off along the line, a slight step between the two sides. Severity 0 is relief only."""
    w, h = s.size
    vertical = rng.random() < 0.5 if vertical is None else vertical
    slope = rng.uniform(-.012, .012)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    wob = field_noise(rng, w, h, s.em * 6, -1, 1) * s.em * .12
    dist = ((xx - at[0]) - slope * (yy - at[1]) if vertical else (yy - at[1]) - slope * (xx - at[0])) + wob
    step = rng.uniform(.03, .08) * severity * s.em * rng.choice([-1, 1])
    side = (dist > 0).astype(np.float32)
    mx, my = (xx, yy - side * step) if vertical else (xx - side * step, yy)

    def fwd(p, step=step, vertical=vertical, slope=slope, at=tuple(at)):
        q = p.copy()
        d = (p[:, 0] - at[0]) - slope * (p[:, 1] - at[1]) if vertical else (p[:, 1] - at[1]) - slope * (p[:, 0] - at[0])
        q[:, 1 if vertical else 0] += np.where(d > 0, step, 0)
        return q

    s.remap(mx, my, fwd, border=(245, 245, 245))
    relief = 1 - (.05 + .03 * severity) * np.exp(-np.clip(dist, 0, None) / (s.em * 1.3)) * (dist > 0) - .05 * np.exp(-np.clip(-dist, 0, None) / (s.em * .5)) * (dist <= 0)
    s.multiply(relief.astype(np.float32))
    if not severity:
        return
    half = s.em * [0.05, 0.13, 0.30][severity - 1]
    flake = np.clip(1.6 - np.abs(dist) / half, 0, 1) * (field_noise(rng, w, h, max(2, s.em * .14)) > [.55, .4, .22][severity - 1])
    s.paint(cv2.GaussianBlur(flake.astype(np.float32), (0, 0), .7) * .95, (243, 245, 246))


def blot(s: Scan, rng, box, severity, kind):
    """Ink blot, correction fluid, or tea stain over part of a box."""
    w, h = s.size
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    if kind == "stain":
        r = s.em * rng.uniform(2.5, 4.5)
        cx, cy = rng.uniform(x0, x1), (y0 + y1) / 2 + rng.uniform(-.5, .5) * r
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.hypot(xx - cx, yy - cy) / r + field_noise(rng, w, h, s.em * 1.5, -.12, .12)
        a = np.clip(1 - d, 0, .25) * 1.6 + np.exp(-((d - .95) / .05) ** 2) * .8
        s.multiply(1 - (a * [.45, .75, 1.0][severity - 1]).clip(0, 1)[..., None] * np.float32([.62, .42, .28]))
        return
    cover = bw * [rng.uniform(.06, .12), rng.uniform(.18, .32), rng.uniform(.5, .85)][severity - 1]
    cx = rng.uniform(x0 + cover / 2, max(x0 + cover / 2 + 1, x1 - cover / 2))
    lay = np.zeros((h, w), np.float32)
    if kind == "ink":
        n = 3 + int(cover / bh)
        for i in range(n):
            c = (int(cx - cover / 2 + cover * (i + .5) / n + rng.uniform(-.2, .2) * bh), int((y0 + y1) / 2 + rng.uniform(-.35, .35) * bh))
            cv2.ellipse(lay, c, (int(max(3, cover / n * rng.uniform(.5, .9))), int(bh * rng.uniform(.3, .6))), rng.uniform(0, 180), 0, 360, 1, -1)
        for _ in range(int(rng.integers(2, 8))):
            cv2.circle(lay, (int(cx + rng.normal(0, 1) * (cover / 2 + bh)), int((y0 + y1) / 2 + rng.normal(0, 1.1) * bh)), int(max(1, rng.uniform(.02, .12) * bh)), 1, -1, cv2.LINE_AA)
        color, amax = (70, 38, 30), .97
    else:                                                                # correction fluid, brushed on
        n = max(2, int(rng.integers(2, 5)))
        for i in range(n):
            y = int(y0 + bh * (i + .5) / n)
            cv2.line(lay, (int(cx - cover / 2 + rng.uniform(-.3, .3) * bh), y), (int(cx + cover / 2 + rng.uniform(-.3, .3) * bh), int(y + rng.uniform(-.1, .1) * bh)), 1, int(max(3, bh / n * 1.25)), cv2.LINE_AA)
        color, amax = (247, 250, 250), .96
    edge = field_noise(rng, w, h, max(2, s.em * .3), -.35, .35)
    lay = np.clip((cv2.GaussianBlur(lay, (0, 0), max(1, bh * .06)) - .5 + edge * .5) * 5 + .5, 0, 1) * (cv2.GaussianBlur(lay, (0, 0), max(1, bh * .06)) > .08)
    s.paint(cv2.GaussianBlur(lay.astype(np.float32), (0, 0), .8) * amax, color)


# ---- whole-page damage --------------------------------------------------------------------------------------
def disk(r):
    k = int(np.ceil(r)) * 2 + 1
    yy, xx = np.mgrid[:k, :k] - k // 2
    a = np.clip(r + .5 - np.hypot(xx, yy), 0, 1).astype(np.float32)
    return a / a.sum()


def blur(s: Scan, rng, sev):
    kind = ["defocus", "motion", "gauss"][rng.integers(3)]
    j = rng.uniform(.88, 1.12)
    if kind == "defocus":
        k = disk([.075, .125, .19][sev - 1] * s.em * j)
        s.each(lambda im: cv2.filter2D(im, -1, k))
    elif kind == "gauss":
        g = [.05, .085, .125][sev - 1] * s.em * j
        s.each(lambda im: cv2.GaussianBlur(im, (0, 0), g))
    else:
        n = max(3, int([.22, .38, .58][sev - 1] * s.em * j) | 1)
        k = np.zeros((n, n), np.float32)
        ang = rng.uniform(0, np.pi)
        c = (n - 1) / 2
        for t in np.linspace(-c, c, n * 4):
            k[int(round(c + t * np.sin(ang))), int(round(c + t * np.cos(ang)))] += 1
        k = cv2.GaussianBlur(k / k.sum(), (0, 0), .6)
        k /= k.sum()
        s.each(lambda im: cv2.filter2D(im, -1, k))


def tilt(s: Scan, rng, angle, persp, bg):
    w, h = s.size
    pad = .04 if bg else 0
    a = np.radians(angle)
    c, sn = np.cos(a), np.sin(a)
    q = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    r = (q - [w / 2, h / 2]) @ np.float32([[c, sn], [-sn, c]])
    r += rng.uniform(-1, 1, (4, 2)).astype(np.float32) * persp * min(w, h)
    r -= r.min(0)
    W, H = r.max(0) * (1 + 2 * pad)
    r += np.float32([W, H]) * pad / (1 + 2 * pad)
    size = (int(np.ceil(W)), int(np.ceil(H)))
    s.warp(cv2.getPerspectiveTransform(q, r.astype(np.float32)), size, desk(rng, *size) if bg else None)


def skew(s, rng, sev):
    lo, hi = [(1.2, 2.5), (3, 5.5), (6.5, 11)][sev - 1]
    tilt(s, rng, rng.uniform(lo, hi) * rng.choice([-1, 1]), [.004, .018, .045][sev - 1], bg=rng.random() < .6)


def photocopy(s: Scan, rng, sev):
    w, h = s.size
    passes = [1, 1, 2][sev - 1]
    bg = field_noise(rng, w, h, w / 4, -.05, .05)
    fine = rng.normal(0, 1, (h, w)).astype(np.float32)
    specks = np.zeros((h, w), np.float32)
    for _ in range([60, 220, 600][sev - 1]):
        cv2.circle(specks, (int(rng.integers(w)), int(rng.integers(h))), int(max(1, min(.13, rng.exponential(.03)) * s.em)), float(rng.uniform(.3, .9)), -1)
    for _ in range(int(rng.integers(0, 2 + sev))):                       # drum scratches
        x = int(rng.integers(w))
        cv2.line(specks, (x, 0), (x + int(rng.integers(-3, 4)), h), float(rng.uniform(.15, .5)), 1)
    edge = np.zeros((h, w), np.float32)
    if rng.random() < .7:
        k = rng.uniform(.004, .02) * w
        xx = np.arange(w, dtype=np.float32)[None]
        edge = np.repeat(np.exp(-(xx if rng.random() < .5 else w - xx) / k) * rng.uniform(.5, 1), h, 0)
    gain, thr, sig = [(4.5, .60), (6.5, .58), (8, .58)][sev - 1] + ([.03, .045, .06][sev - 1] * s.em,)

    def f(im):
        g = im[..., 1].astype(np.float32) * .5 + im[..., 2].astype(np.float32) * .3 + im[..., 0].astype(np.float32) * .2
        g /= 255
        for _ in range(passes):
            g = cv2.GaussianBlur(g, (0, 0), sig)
            g = 1 / (1 + np.exp(-gain * (g - thr + bg + fine * .025)))
        g = np.maximum(.05 + .02 * fine, g * .93 + .01 * fine) * (1 - specks) * (1 - edge)
        return cv2.cvtColor((g.clip(0, 1) * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)

    s.each(f)


def phone(s: Scan, rng, sev):
    tilt(s, rng, rng.uniform(-3.5, 3.5), [.012, .025, .04][sev - 1], bg=True)
    s.resize([.60, .48, .38][sev - 1] * rng.uniform(.93, 1.07) * 1588 / max(1100, min(s.size[0], 1900)))
    w, h = s.size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = rng.uniform(0, 2 * np.pi)
    g = (xx / w - .5) * np.cos(t) + (yy / h - .5) * np.sin(t)
    light = 1 - [.22, .4, .58][sev - 1] * (g - g.min()) / np.ptp(g)
    if rng.random() < .75:                                               # shadow of a hand or the phone
        sh = np.zeros((h, w), np.float32)
        c = np.array([rng.choice([0, w]) + rng.normal(0, .12) * w, h * rng.uniform(.25, .95)])
        ang = np.sort(rng.uniform(0, 2 * np.pi, 9))
        r = rng.uniform(.25, .6, 9) * w
        cv2.fillPoly(sh, [np.int32(np.stack([c[0] + r * np.cos(ang), c[1] + r * np.sin(ang)], 1))], 1.0)
        light *= 1 - cv2.GaussianBlur(sh, (0, 0), w * .03) * rng.uniform(.2, .42)
    cast = np.float32([[1, 1, 1], [.86, .97, 1.03], [1.05, 1, .92]][rng.integers(3)])
    s.multiply(np.clip(light, .2, 1.05)[..., None] * cast)
    k = disk([.045, .06, .075][sev - 1] * s.em + .3)
    s.each(lambda im: cv2.filter2D(im, -1, k))
    n = rng.normal(0, [3, 5.5, 8][sev - 1], (h, w, 3)).astype(np.float32)
    s.add(cv2.GaussianBlur(n, (0, 0), .7) * 1.5)
    return int(rng.integers(*[(52, 66), (34, 48), (22, 32)][sev - 1]))


def page_curl(s: Scan, rng, sev):
    """A page of a bound book that lifts near the spine (test only)."""
    w, h = s.size
    amp, left = [.018, .035, .06][sev - 1] * h * rng.uniform(.85, 1.15), rng.random() < .5
    u = np.linspace(0, 1, w, dtype=np.float32)
    v = u if left else 1 - u                                             # 0 at the spine
    dy = amp * (np.exp(-v * 4.5) - .35 * np.sin(np.pi * v))
    squeeze = 1 - [.25, .4, .55][sev - 1] * np.exp(-v * 9)
    gx = np.cumsum(squeeze)
    gx = (gx - gx[0]) / (gx[-1] - gx[0]) * (w - 1)
    pad = int(amp * 1.2)
    H = h + 2 * pad
    src = np.interp(np.arange(w), gx, np.arange(w)).astype(np.float32)
    mx = np.repeat(src[None], H, 0)
    my = np.arange(H, dtype=np.float32)[:, None] - pad - np.interp(src, np.arange(w), dy).astype(np.float32)[None]

    def fwd(p):
        return np.stack([np.interp(p[:, 0], np.arange(w), gx), p[:, 1] + pad + np.interp(p[:, 0], np.arange(w), dy)], 1).astype(np.float32)

    s.remap(mx, my, fwd, border=(96, 104, 112))
    vv = np.interp(src, np.arange(w), v).astype(np.float32)
    s.multiply(np.repeat((1 - [.45, .6, .75][sev - 1] * np.exp(-vv * 14) + .04 * np.sin(np.pi * vv))[None], H, 0))


def show_through(s: Scan, rng, sev, back):
    """The other side of thin paper shows, mirrored (test only)."""
    w, h = s.size
    bk = cv2.resize(cv2.cvtColor(back, cv2.COLOR_BGR2GRAY)[:, ::-1], (w, h), interpolation=cv2.INTER_AREA)
    H = cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-1.5, 1.5), 1)
    H[:, 2] += rng.uniform(-.02, .02, 2) * w
    bk = cv2.warpAffine(bk, H, (w, h), borderValue=255)
    bk = cv2.GaussianBlur(bk, (0, 0), s.em * [.09, .07, .05][sev - 1])
    k = [.2, .38, .6][sev - 1] * field_noise(rng, w, h, w / 3, .75, 1.1)
    s.multiply(1 - k * (1 - bk.astype(np.float32) / 255))


def faded_print(s: Scan, rng, sev):
    """Worn ribbon or old thermal paper: ink goes pale, in bands and streaks (test only)."""
    w, h = s.size
    keep = [.55, .32, .17][sev - 1] * field_noise(rng, w, h, w / 3, .6, 1.25)
    for _ in range(int(rng.integers(2, 4 + 2 * sev))):
        x, r = rng.uniform(0, w), rng.uniform(.1, .5) * s.em
        keep *= 1 - rng.uniform(.4, .95) * np.exp(-((np.arange(w, dtype=np.float32) - x) / r) ** 2)[None]
    paper = np.float32([214, 230, 236]) if rng.random() < .4 else np.float32([240, 242, 243])
    keep = keep.clip(0, 1)[..., None]
    s.each(lambda im: (paper - (255 - im.astype(np.float32)) * keep * paper / 255).clip(0, 255).astype(np.uint8))


def acquire(s: Scan, rng):
    """What every page goes through: a digital copy or an ordinary flat scan."""
    if rng.random() < .35:
        return
    w, h = s.size
    tilt(s, rng, rng.uniform(-.45, .45), .001, bg=False)
    w, h = s.size
    tint = 1 - np.float32([rng.uniform(0, .05), rng.uniform(0, .025), rng.uniform(0, .02)])
    s.multiply(field_noise(rng, w, h, w / 3, .965, 1.0)[..., None] * tint)
    g = rng.uniform(.4, .8)
    s.each(lambda im: cv2.GaussianBlur(im, (0, 0), g))
    s.add(rng.normal(0, rng.uniform(1.0, 3.2), (h, w)).astype(np.float32))


def jpeg(s: Scan, quality: int) -> bytes:
    enc = lambda im: cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, quality])[1]
    data = enc(s.a)
    s.b = cv2.imdecode(enc(s.b), cv2.IMREAD_COLOR)
    s.a = cv2.imdecode(data, cv2.IMREAD_COLOR)
    return data.tobytes()
