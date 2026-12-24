"""Training examples from a GST manifest: Read A on the page, and closer looks at enlarged crops.

Prompts, crop geometry and enlargement are the pipeline's own functions, imported and not copied. The answers are written the way
Patram 1.5 mostly writes them: one line of JSON with the keys in the order of the prompt, every value as printed, null when nothing is printed.

Values that the manifest calls not legible (docs/notes/adapter.md, "Labels"):
* most of the ink is covered: nobody can read it, so the answer is null;
* otherwise (blur, low contrast): the value takes no part in the loss. On the fit pages the original model reads about half of them right, so
  null would teach it to give up on readable values, and the printed text would teach it to guess.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from pakka.prompts import FIELD_WORDS, NULL_WORDING, READ_A, UNKNOWN, crop_question
from pakka.reader.keys import canonical
from pakka.reader.local import LocalEngine
from pakka.signals.crop import crop_box, cut

FIELDS = tuple(FIELD_WORDS)
END = 100265                        # <|im_end|>
COVERED = 0.5                       # less ink than this is left: the value cannot be read
# How often the pipeline looks closer at each field on the fit pages (886 looks); absent values are added on top.
LOOKS = {"supplier_gstin": 129, "buyer_gstin": 115, "total": 113, "supplier_name": 90, "invoice_no": 71, "taxable_value": 64, "place_of_supply": 63,
         "amount_in_words": 62, "igst": 48, "cgst": 47, "sgst": 42, "invoice_date": 42}


@dataclass
class Example:
    image: Image.Image = field(repr=False)
    prompt: str
    parts: list[tuple[str, bool]]   # answer text, and whether it counts in the loss
    kind: str
    name: str = ""

    @property
    def answer(self) -> str:
        return "".join(t for t, _ in self.parts)


def unreadable(f: dict) -> str | None:
    """None: a normal value. "null": covered. "skip": not legible, but part of it can be seen."""
    if f.get("unsure"):                 # the label itself is in doubt (tune/mix.py)
        return "skip"
    if not f["present"] or f["legible"] is not False:
        return None
    return "null" if (f.get("legibility") or {}).get("ink_kept", 1.0) < COVERED else "skip"


def read_a(page: Image.Image, fields: dict) -> Example:
    parts = [("{", True)]
    for i, name in enumerate(FIELDS):
        f = fields[name]
        hard = unreadable(f)
        value = json.dumps(f["printed"] if f["present"] and hard != "null" else None, ensure_ascii=False)
        parts += [(f'{", " if i else ""}"{name}": ', True), (value, hard != "skip")]
    return Example(page, READ_A, parts + [("}", True)], "read_a")


# ------------------------------------------------------------------------------------------------ closer looks
def cover(box, aim) -> float:
    w = max(0.0, min(box[2], aim[2]) - max(box[0], aim[0])) * max(0.0, min(box[3], aim[3]) - max(box[1], aim[1]))
    return w / max(1e-6, (box[2] - box[0]) * (box[3] - box[1]))


def aim(size, name: str, fields: dict, rng: random.Random):
    """Where the pipeline would cut, with the errors measured on 886 crops of the fit pages: 56% aimed at the value as OCR boxes it (often with its
    label or the whole line, 11% at something else or cut off), 14% at the label, 30% at the usual part of the page."""
    way, f = rng.random(), fields[name]
    others = [g["box"] for n, g in fields.items() if n != name and g["present"]]
    if way < 0.30 or not f["present"] and (way < 0.6 or not others):
        return crop_box(size, name, None, None)
    if not f["present"] or rng.random() < 0.08 and others:            # aimed at something else
        return crop_box(size, name, tuple(rng.choice(others)), None)
    x0, y0, x1, y1 = rng.choice(f["boxes"] or [f["box"]])
    h = y1 - y0
    if way < 0.44:                                                    # the label stands to the left or above
        if rng.random() < 0.7:
            left = x0 - h * rng.uniform(3, 14)
            label = (max(0, left), y0 + h * rng.gauss(0, .1), max(h, left + h * rng.uniform(2, 6)), y1 + h * rng.gauss(0, .1))
        else:
            label = (x0, max(0, y0 - h * 1.4), x0 + h * rng.uniform(3, 8), max(h, y0 - h * .4))
        return crop_box(size, name, None, label)
    long = rng.random() < 0.5                                         # the OCR box begins at the label
    spot = (max(0, x0 - h * (rng.uniform(1, 11) if long else rng.uniform(-.2, .4))), y0 + h * rng.uniform(-.2, .05),
            min(size[0], x1 + h * (rng.uniform(-.4, .4) if rng.random() < .9 else rng.uniform(1, 6))), y1 + h * rng.uniform(-.3, .05))
    return crop_box(size, name, spot, None)


def answer_in(name: str, fields: dict, box) -> str | None:
    """What a closer look at this part of the page should say. None when that is not clear: cut through, or not legible but not covered."""
    f = fields[name]
    if f.get("unsure"):
        return None
    seen = max((cover(b, box) for b in f["boxes"] or [f["box"]]), default=0.0) if f["present"] else 0.0
    hard = unreadable(f)
    if 0.0 < seen < 0.98 or seen and hard == "skip":
        return None
    return f["printed"] if seen and hard is None else "null" if name in NULL_WORDING else UNKNOWN


def looks(page: Image.Image, fields: dict, n: int, asks: int, rng: random.Random) -> list[list[Example]]:
    """`n` crops. Each is aimed at one field as the pipeline would, and asked about up to `asks` fields: the pipeline too asks about several fields in
    one crop, and a further question costs 70 tokens instead of 1,100. Few of the further ones are about something that is not there."""
    names, weights, out = list(FIELDS), [LOOKS[k] for k in FIELDS], []
    for _ in range(6 * n):
        if len(out) == n:
            break
        name = rng.choices(names, weights)[0]
        if any(e.name == name for g in out for e in g) or not fields[name]["present"] and rng.random() < 0.3:
            continue
        box = aim(page.size, name, fields, rng)
        if (given := answer_in(name, fields, box)) is None:
            continue
        picture, group = cut(page, box), [(name, given)]
        for k in sorted((k for k in names if k != name), key=lambda k: rng.random() ** (1 / LOOKS[k]), reverse=True):
            if len(group) == asks:
                break
            said = answer_in(k, fields, box)
            if said is None or said in ("null", UNKNOWN) and rng.random() < 0.96:
                continue
            group.append((k, said))
        out.append([Example(picture, crop_question(k), [(v, True)], "crop", k) for k, v in group])
    return out


# ------------------------------------------------------------------------------------------------ tokens
def encode(processor, e: Example) -> dict:
    """The prompt exactly as the reader makes it, then the answer and the end token. `weight` is 1 only on answer tokens that count."""
    got = LocalEngine._inputs(SimpleNamespace(processor=processor), [canonical(e.image)], e.prompt)
    prompt = got["input_ids"][0].tolist()
    tok = processor.tokenizer(e.answer, add_special_tokens=False, return_offsets_mapping=True)
    silent, at = [], 0
    for text, counts in e.parts:
        if not counts:
            silent.append((at, at + len(text)))
        at += len(text)
    weight = [0.0 if any(a < q and p < b for p, q in silent) else 1.0 for a, b in tok["offset_mapping"]]
    seen = set(processor.visual_token_ids)
    end = max(i for i, t in enumerate(prompt) if t in seen) + 1
    return {"image_end": end, "spans": [(end, len(prompt) + len(tok["input_ids"]) + 1)], "ids": prompt + tok["input_ids"] + [END], "weight": [0.0] * len(prompt) + weight + [1.0], "prompt": len(prompt), "kind": e.kind,
            **{k: got[k] for k in ("pixel_values", "image_token_pooling", "image_grids", "image_num_crops")}}


def join(group: list[dict]) -> dict:
    """Several questions about one image in one row: the image once, then every question with its answer, which see the image but not each other.
    `spans` has where each question's part begins and ends; positions go on from the image, so each reads exactly as if it were alone."""
    first = group[0]
    cut = first["image_end"]
    assert all(g["image_end"] == cut and g["ids"][:cut] == first["ids"][:cut] for g in group)
    ids, weight, spans = first["ids"][:cut], [0.0] * cut, []
    for g in group:
        spans.append((len(ids), len(ids) + len(g["ids"]) - cut))
        ids, weight = ids + g["ids"][cut:], weight + g["weight"][cut:]
    return {**first, "ids": ids, "weight": weight, "spans": spans}


def rows(manifest: str | Path) -> list[dict]:
    return [json.loads(x) for x in Path(manifest).read_text(encoding="utf-8").splitlines() if x.strip()]


def load(root: str | Path, row: dict) -> Image.Image:
    with Image.open(Path(root) / row["image"]) as im:
        return im.convert("RGB")
