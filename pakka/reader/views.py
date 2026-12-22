"""Image sizes that Patram reads without distortion.

The image processor stretches every image to a grid of tiles, `cols * 266 + 112` by `rows * 266 + 112` pixels with at
most 24 tiles, and does not keep the proportions. A thin 440 x 47 strip is made 8 times taller. A page larger than about
1176 x 1708 is shrunk to that. `letterbox` puts a crop on a white canvas of exactly one of those sizes instead.
"""
from __future__ import annotations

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
