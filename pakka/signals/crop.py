"""Aim, cut and enlarge a crop for a second look at one field."""
from __future__ import annotations

from typing import Sequence

import numpy as np
from PIL import Image, ImageDraw

from .layout import Box, union

TARGET = 1200          # long side after enlarging. Patram shrinks a whole page to about 1100 x 1600 pixels.
MAX_ZOOM = 4
# Where a field usually sits when nothing on the page points at it: (top, bottom) as a share of page height.
_BANDS = {"supplier_name": (0, .3), "supplier_gstin": (0, .35), "buyer_gstin": (.1, .5), "invoice_no": (0, .4),
          "invoice_date": (0, .4), "place_of_supply": (.05, .5)}


def crop_box(size: tuple[int, int], field: str, spot: Box | None, label: Box | None) -> tuple[int, int, int, int]:
    """Generous box around the value (or its label), so the label stays in view and nothing is cut off."""
    w, h = size
    if spot is None and label is None:
        top, bottom = _BANDS.get(field, (.4, 1.0))
        return 0, int(top * h), w, int(bottom * h)
    x0, y0, x1, y1 = spot or label
    line = max(8.0, min(y1 - y0, 0.04 * h))
    left, right = (1.0, 1.0) if spot else (0.5, 6.0)    # aiming by label: the value is to its right or below
    x0, x1 = x0 - left * 4 * line, x1 + right * 4 * line
    y0, y1 = y0 - 2.5 * line, y1 + (2.5 if spot else 5) * line
    grow = 0.45 * w - (x1 - x0)
    if grow > 0:
        x0, x1 = x0 - grow / 2, x1 + grow / 2
    x0, x1 = (x0 - min(0, x0) - max(0, x1 - w), x1 - min(0, x0) - max(0, x1 - w))
    return max(0, int(x0)), max(0, int(y0)), min(w, int(x1 + 1)), min(h, int(y1 + 1))


def cut(image: Image.Image, box: tuple[int, int, int, int], hide: Sequence[Box] = ()) -> Image.Image:
    """The crop, enlarged by a whole number so that the pixels are the same on every machine. `hide` is painted over."""
    page = image.convert("RGB")
    if hide:
        page = page.copy()
        paper = tuple(int(v) for v in np.median(np.asarray(page.resize((64, 64))).reshape(-1, 3), axis=0))
        draw = ImageDraw.Draw(page)
        for b in hide:
            draw.rectangle([b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2], fill=paper)
    part = page.crop(box)
    zoom = max(1, min(MAX_ZOOM, TARGET // max(part.size)))
    return part.resize((part.width * zoom, part.height * zoom), Image.Resampling.BICUBIC) if zoom > 1 else part


def aim(spots: Sequence[Box | None]) -> Box | None:
    known = [s for s in spots if s is not None]
    return union(known) if known else None
