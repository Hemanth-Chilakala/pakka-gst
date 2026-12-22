"""Queue of model calls that are not cached yet.

    <jobs>/requests/<key>.json    prompt, settings and image hashes
    <jobs>/images/<sha>.png       each distinct image once, lossless
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from PIL import Image

from .keys import Request, image_sha


class JobQueue:
    def __init__(self, root: str | os.PathLike):
        self.root = Path(root)
        self.requests, self.images = self.root / "requests", self.root / "images"

    def add(self, req: Request) -> None:
        """Safe to call twice and from several processes: files appear whole or not at all."""
        target = self.requests / f"{req.key}.json"
        if target.exists():
            return
        self.requests.mkdir(parents=True, exist_ok=True)
        self.images.mkdir(parents=True, exist_ok=True)
        for sha, image in zip(req.image_shas, req.images, strict=True):
            png = self.images / f"{sha}.png"
            if not png.exists():
                tmp = self.images / f".{sha}.{uuid.uuid4().hex}.tmp"
                image.save(tmp, format="PNG", compress_level=3)
                os.replace(tmp, png)
        tmp = self.requests / f".{req.key}.{uuid.uuid4().hex}.tmp"
        tmp.write_text(json.dumps(req.to_json(), ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, target)

    def pending(self) -> list[Request]:
        """Same-page requests come out next to each other, which lets a backend reuse the page."""
        reqs = [Request.from_json(json.loads(p.read_text(encoding="utf-8"))) for p in self.requests.glob("*.json")]
        return sorted(reqs, key=lambda r: (r.image_shas, r.key))

    def load_images(self, req: Request) -> list[Image.Image]:
        out = []
        for sha in req.image_shas:
            with Image.open(self.images / f"{sha}.png") as im:
                rgb = im.convert("RGB")
            if image_sha(rgb) != sha:
                raise ValueError(f"image {sha[:12]} in {self.images} is damaged")
            out.append(rgb)
        return out

    def discard(self, keys: set[str]) -> None:
        """Drop answered requests, then images nothing refers to any more."""
        for key in keys:
            (self.requests / f"{key}.json").unlink(missing_ok=True)
        used = {sha for r in self.pending() for sha in r.image_shas}
        for png in self.images.glob("*.png"):
            if png.stem not in used:
                png.unlink(missing_ok=True)
