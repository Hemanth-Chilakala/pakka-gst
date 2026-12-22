"""Live pipeline runner wrapping pakka.pipeline.Pipeline with progress callbacks."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Callable, Protocol, Sequence

from PIL.Image import Image

from pakka.types import DocResult, Generation, Reader

ProgressCallback = Callable[[str, str], None]


class BillRunner(Protocol):
    policy_note: str

    def run_bill(
        self,
        image: Image,
        doc_id: str,
        on_progress: ProgressCallback | None = None,
    ) -> DocResult: ...


class _ProgressReader:
    """Proxy around a pakka Reader that reports each model call as user-visible progress."""

    def __init__(self, inner: Reader, on_progress: ProgressCallback | None = None):
        self._inner = inner
        self._on_progress = on_progress
        self._calls = 0

    def generate(
        self,
        images: Sequence[Image],
        prompt: str,
        *,
        max_new_tokens: int = 512,
        topk: int = 5,
    ) -> Generation:
        self._calls += 1
        if self._on_progress:
            if self._calls == 1:
                self._on_progress("reading_schema", "Reading bill fields with Patram (1/2)...")
            elif self._calls == 2:
                self._on_progress("reading_layout", "Cross-checking layout and table (2/2)...")
            else:
                crop_idx = self._calls - 2
                self._on_progress("rereading_crops", f"Re-reading doubtful field crop ({crop_idx})...")
        return self._inner.generate(images, prompt, max_new_tokens=max_new_tokens, topk=topk)


class PipelineRunner:
    """Runs pakka.pipeline.Pipeline with either LocalReader (--model) or HttpReader (--server)."""

    def __init__(
        self,
        *,
        model: str | Path | None = None,
        server_url: str | None = None,
        tokenizer: str | Path | None = None,
        device: str = "cpu",
        dtype: str = "bf16",
        server_model: str = "patram",
        cache_dir: str | Path = "cache",
        policy_path: str | Path | None = None,
    ):
        if bool(model) == bool(server_url):
            raise ValueError("Specify exactly one of `model` or `server_url`.")

        from pakka.pipeline import Config, Pipeline
        from pakka.reader import CachingReader
        from pakka.signals.witness import TesseractWitness
        from pakka.trust import Policy, default_policy

        cache = Path(cache_dir)
        cache.mkdir(parents=True, exist_ok=True)

        if model:
            from pakka.reader.local import LocalReader

            base_reader: Reader = LocalReader(model, device=device, dtype=dtype)
        else:
            from pakka.reader.http import HttpReader

            tok_path = self._resolve_tokenizer(tokenizer)
            base_reader = HttpReader(
                str(server_url),
                tokenizer=tok_path,
                dtype=dtype,
                model=server_model,
            )

        self._reader: Reader = CachingReader(base_reader, cache)
        self._witness = TesseractWitness(cache / "witness")

        shipped_policy = Path(__file__).resolve().parent.parent / "pakka" / "trust" / "policy.json"
        if policy_path:
            self._policy = Policy.load(policy_path)
        elif shipped_policy.is_file():
            self._policy = Policy.load(shipped_policy)
        else:
            self._policy = default_policy()

        self.policy_note = self._policy.note or ""
        self._pipeline_cls = Pipeline
        self._config_cls = Config

    @staticmethod
    def _resolve_tokenizer(tokenizer: str | Path | None) -> Path:
        candidates: list[Path] = []
        if tokenizer:
            p = Path(tokenizer)
            candidates.append(p / "tokenizer.json" if p.is_dir() else p)
        env_tok = os.environ.get("PAKKA_TOKENIZER")
        if env_tok:
            p = Path(env_tok)
            candidates.append(p / "tokenizer.json" if p.is_dir() else p)
        for c in candidates:
            if c.is_file():
                return c
        raise FileNotFoundError(
            "HttpReader (--server) requires a tokenizer.json file. "
            "Pass --tokenizer PATH/TO/tokenizer.json (or set PAKKA_TOKENIZER)."
        )

    def run_bill(
        self,
        image: Image,
        doc_id: str,
        on_progress: ProgressCallback | None = None,
    ) -> DocResult:
        if on_progress:
            on_progress("preparing", "Preparing bill page...")
        proxy = _ProgressReader(self._reader, on_progress)
        pipe = self._pipeline_cls(
            proxy,
            witness=self._witness,
            policy=self._policy,
            config=self._config_cls(today=date.today()),
        )
        doc = pipe.run(image, doc_id)
        if on_progress:
            on_progress("finalizing", "Applying GST checks and trust policy...")
        return doc
