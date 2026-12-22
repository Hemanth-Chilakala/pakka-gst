"""Image quality, measured where the value is."""
from __future__ import annotations

from math import nan

import numpy as np
from PIL import Image


def clarity(image: Image.Image, box=None) -> float:
    """0 to 1: how sharp and dark the strokes are. Blur, faint print and washed-out photocopies all lower it.

    It is the 98th percentile of the brightness step between neighbouring pixels, over the full range."""
    region = image if image.mode == "L" else image.convert("L")
    if box is not None:
        x0, y0, x1, y1 = (int(v) for v in box)
        region = region.crop((max(0, x0 - 2), max(0, y0 - 2), min(region.width, x1 + 3), min(region.height, y1 + 3)))
    a = np.asarray(region, dtype=np.float32)
    if a.shape[0] < 3 or a.shape[1] < 3:
        return nan
    steps = np.maximum(np.abs(np.diff(a, axis=1))[:-1], np.abs(np.diff(a, axis=0))[:, :-1])
    return float(np.percentile(steps, 98) / 255)
