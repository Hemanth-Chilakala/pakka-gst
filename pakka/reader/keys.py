"""What a model call *is*: the request, its canonical images and its cache key."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Sequence

from PIL import Image

MODEL_ID = "bharatgenai/Patram1.5-7B"
MODEL_REVISION = "02bef1fe7f87ee19288aacca852a7314567e3d96"
KEY_VERSION = 1


def canonical(image: Image.Image) -> Image.Image:
    """RGB pixels and nothing else (no EXIF, palette or alpha), so every backend sees the same page."""
    rgb = image if image.mode == "RGB" else image.convert("RGB")
    return Image.frombytes("RGB", rgb.size, rgb.tobytes())


def image_sha(image: Image.Image) -> str:
    """Hash of size and exact RGB pixels. The file format the image came from does not matter."""
    rgb = image if image.mode == "RGB" else image.convert("RGB")
    h = hashlib.sha256(f"RGB:{rgb.width}x{rgb.height}:".encode())
    h.update(rgb.tobytes())
    return h.hexdigest()


def cache_key(image_shas: Sequence[str], prompt: str, max_new_tokens: int, topk: int,
              revision: str = MODEL_REVISION) -> str:
    payload = {"v": KEY_VERSION, "model": MODEL_ID, "revision": revision, "images": list(image_shas),
               "prompt": prompt, "settings": {"decoding": "greedy", "max_new_tokens": max_new_tokens, "topk": topk}}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@dataclass
class Request:
    image_shas: list[str]
    prompt: str
    max_new_tokens: int = 512
    topk: int = 5
    revision: str = MODEL_REVISION
    images: list[Image.Image] = field(default_factory=list, repr=False, compare=False)

    @classmethod
    def of(cls, images: Sequence[Image.Image], prompt: str, max_new_tokens: int = 512, topk: int = 5) -> "Request":
        clean = [canonical(im) for im in images]
        return cls([image_sha(im) for im in clean], prompt, max_new_tokens, topk, images=clean)

    @property
    def key(self) -> str:
        return cache_key(self.image_shas, self.prompt, self.max_new_tokens, self.topk, self.revision)

    def to_json(self) -> dict:
        return {"key": self.key, "images": self.image_shas, "prompt": self.prompt,
                "max_new_tokens": self.max_new_tokens, "topk": self.topk, "revision": self.revision}

    @classmethod
    def from_json(cls, d: dict) -> "Request":
        r = cls(list(d["images"]), d["prompt"], d["max_new_tokens"], d["topk"], d["revision"])
        if r.key != d["key"]:
            raise ValueError(f"request {d['key'][:12]} does not match its own key; written by another key version?")
        return r
