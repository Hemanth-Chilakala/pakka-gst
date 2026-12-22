"""Image sizes that Patram reads without distortion.

The image processor stretches every image to a grid of tiles, `cols * 266 + 112` by `rows * 266 + 112` pixels with at
most 24 tiles, and does not keep the proportions. A thin 440 x 47 strip is made 8 times taller. A page larger than about
1176 x 1708 is shrunk to that. `letterbox` puts a crop on a white canvas of exactly one of those sizes instead.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

TILE, MARGIN, MAX_TILES = 266, 112, 24


def canvas(rows: int, cols: int) -> tuple[int, int]:
    return cols * TILE + MARGIN, rows * TILE + MARGIN


def image_tokens(rows: int, cols: int) -> int:
    """Prompt tokens one image takes: the overview plus the tile grid."""
    side = lambda n: (n * 19 + 9) // 2
    return 14 * 15 + side(rows) * (side(cols) + 1) + 4


def letterbox(image: Image.Image, scale: float = 2.0, max_tiles: int = 4) -> Image.Image:
    """Enlarge a crop by `scale` (less if it would not fit) and centre it on the smallest canvas that holds it."""
    image = image if image.mode == "RGB" else image.convert("RGB")
    grids = sorted(((r, c) for r in range(1, max_tiles + 1) for c in range(1, max_tiles + 1) if r * c <= max_tiles),
                   key=lambda g: (g[0] * g[1], g))
    room = lambda g: min(canvas(*g)[0] / image.width, canvas(*g)[1] / image.height)
    grid = next((g for g in grids if room(g) >= scale), max(grids, key=room))
    s = min(scale, room(grid))
    size = max(1, round(image.width * s)), max(1, round(image.height * s))
    page = Image.new("RGB", canvas(*grid), "white")
    page.paste(image.resize(size, Image.LANCZOS), ((page.width - size[0]) // 2, (page.height - size[1]) // 2))
    return page


def lower_cut(image: Image.Image, share: float, reach: float = 0.04) -> int:
    """The row where the lower `share` of the page begins, moved by at most `reach` of the height to the nearest gap between text lines.

    A row's ink is how often the grey value changes along it: text changes a lot, paper and horizontal rules hardly, and vertical rules
    add the same to every row. On a skewed page there may be no free row; then it is the one with the least ink."""
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    h = len(gray)
    ink = np.abs(np.diff(gray, axis=1)).mean(axis=1)
    width = max(3, round(h * 0.004)) | 1
    ink = np.convolve(np.pad(ink, width // 2, mode="edge"), np.ones(width) / width, "valid")
    want = round(h * (1 - share))
    rows = np.arange(max(0, want - round(h * reach)), min(h, want + round(h * reach) + 1))
    near = ink[rows]
    free = rows[near <= near.min() + 0.1 * (near.max() - near.min())]
    return int(free[np.argmin(np.abs(free - want))])


def lower_part(image: Image.Image, share: float) -> Image.Image:
    """The lower part of a page in full width, at the page's own resolution or up to twice that."""
    return letterbox(image.crop((0, lower_cut(image, share), image.width, image.height)), scale=2.0, max_tiles=12)
