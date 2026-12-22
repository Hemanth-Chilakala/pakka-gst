"""CORD v2 receipts: the monetary fields of the official parse."""
from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Iterator

from PIL import Image

from .sources import CORD, ROOT

# our name -> (section, key) in the official `gt_parse`
FIELDS = {
    "subtotal": ("sub_total", "subtotal_price"),
    "discount": ("sub_total", "discount_price"),
    "service_charge": ("sub_total", "service_price"),
    "tax": ("sub_total", "tax_price"),
    "total": ("total", "total_price"),
    "cash_paid": ("total", "cashprice"),
    "change": ("total", "changeprice"),
    "card_paid": ("total", "creditcardprice"),
}
SPLITS = {"train": "train", "validation": "validation", "test": "test"}


def gold_fields(gt_parse: dict) -> dict[str, list[str]]:
    """All printed values per field. An empty list means the field is not on the receipt."""
    out = {}
    for name, (section, key) in FIELDS.items():
        parts = gt_parse.get(section) or {}
        values = []
        for part in parts if isinstance(parts, list) else [parts]:
            v = part.get(key) if isinstance(part, dict) else None
            values += v if isinstance(v, list) else [v]
        out[name] = [v.strip() for v in values if isinstance(v, str) and v.strip()]
    return out


def load(split: str, root: Path = ROOT) -> Iterator[dict]:
    import pandas as pd

    for path in sorted(p for p in CORD["files"] if Path(p).name.startswith(SPLITS[split] + "-")):
        df = pd.read_parquet(root / "cord" / Path(path).name)
        for image, truth in zip(df["image"], df["ground_truth"]):
            truth = json.loads(truth)
            yield {"doc_id": f"cord-{split}-{truth['meta']['image_id']:04d}",
                   "image": lambda b=image["bytes"]: Image.open(io.BytesIO(b)).convert("RGB"),
                   "gold": gold_fields(truth["gt_parse"]),
                   "words": " ".join(w["text"] for line in truth["valid_line"] for w in line["words"])}


def images(doc_ids: set[str], root: Path = ROOT) -> Iterator[tuple[str, list[Image.Image]]]:
    """The source tables hold our fit and calibrate receipts together, so of a receipt that was not asked for only the id is read, never its labels."""
    import pandas as pd

    for split, prefix in SPLITS.items():
        if any(d.startswith(f"cord-{split}-") for d in doc_ids):
            for path in sorted(p for p in CORD["files"] if Path(p).name.startswith(prefix + "-")):
                df = pd.read_parquet(root / "cord" / Path(path).name)
                for image, truth in zip(df["image"], df["ground_truth"]):
                    (number,) = set(re.findall(r'"image_id":\s*(\d+)', truth))
                    if (doc_id := f"cord-{split}-{int(number):04d}") in doc_ids:
                        yield doc_id, [Image.open(io.BytesIO(image["bytes"])).convert("RGB")]
