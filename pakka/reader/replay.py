"""Readers that answer from the cache."""
from __future__ import annotations

import os
from typing import Sequence

from PIL.Image import Image

from pakka.types import Generation, MissingGeneration, Reader

from .cache import Appender, Cache, dumps, encode
from .jobs import JobQueue
from .keys import Request


class ReplayReader:
    """Answers from the cache only. On a miss it queues the request (if `jobs` is given) and raises MissingGeneration."""

    def __init__(self, cache: str | os.PathLike | Cache = "cache", jobs: str | os.PathLike | None = None):
        self.cache = cache if isinstance(cache, Cache) else Cache(cache)
        self.jobs = JobQueue(jobs) if jobs is not None else None
        self.missed: set[str] = set()

    def generate(self, images: Sequence[Image], prompt: str, *, max_new_tokens: int = 512,
                 topk: int = 5) -> Generation:
        req = Request.of(images, prompt, max_new_tokens, topk)
        hit = self.cache.get(req.key)
        if hit is not None:
            return hit
        self._miss(req)
        where = f"queued in {self.jobs.root}" if self.jobs else "no jobs folder set, so it was not queued"
        raise MissingGeneration(f"{req.key[:12]} not cached ({where}): {prompt[:80]!r}")

    def prefetch(self, images: Sequence[Image], prompts: Sequence[str], *, max_new_tokens: int = 512,
                 topk: int = 5) -> int:
        """Queue every missing prompt for a page without raising. Returns how many were missing.

        A sequential pipeline stops at its first miss, so each step costs one batch run. Calling this with all the
        prompts that do not depend on earlier answers gets them into the same run.
        """
        first = Request.of(images, "", max_new_tokens, topk)
        missing = [r for r in (Request(first.image_shas, p, max_new_tokens, topk, images=first.images)
                               for p in prompts) if r.key not in self.cache]
        for r in missing:
            self._miss(r)
        return len(missing)

    def _miss(self, req: Request) -> None:
        self.missed.add(req.key)
        if self.jobs:
            self.jobs.add(req)


class CachingReader:
    """Answers from the cache, otherwise asks a live reader and stores the answer. For the app and `--live` runs."""

    def __init__(self, live: Reader, cache: str | os.PathLike, shard: str = "live"):
        self.live, self.cache = live, Cache(cache)
        self.out = Appender(self.cache.root / f"{shard}.jsonl")

    def generate(self, images: Sequence[Image], prompt: str, *, max_new_tokens: int = 512,
                 topk: int = 5) -> Generation:
        req = Request.of(images, prompt, max_new_tokens, topk)
        hit = self.cache.get(req.key)
        if hit is None:
            hit = self.live.generate(req.images, prompt, max_new_tokens=max_new_tokens, topk=topk)
            rec = encode(req, hit.tokens, hit.prompt_tokens, hit.seconds, self.live.name,
                         self.live.dtype_name)
            self.out.add(rec)
            self.cache.lines[req.key] = dumps(rec)
        return hit
