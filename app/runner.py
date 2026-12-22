"""Live pipeline runner wrapping pakka.pipeline.Pipeline with dual OCR, frozen plan config, and progress callbacks."""
from __future__ import annotations

import json
import os
import urllib.error
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any, Callable, Protocol, Sequence

from PIL.Image import Image

from pakka.types import DocResult, Generation, MissingGeneration, Reader

from .policy_adapter import PolicySelection, select_policy_for_mode

ProgressCallback = Callable[[str, str], None]


class BillRunner(Protocol):
    policy_note: str

    def run_bill(
        self,
        image: Image,
        doc_id: str,
        on_progress: ProgressCallback | None = None,
    ) -> DocResult: ...


def friendly_error_message(exc: BaseException) -> str:
    """Turn technical runtime/model/network errors into a clear one-line message with no stack trace."""
    if isinstance(exc, MissingGeneration):
        return (
            "No cached model answer for this bill, and no GPU or live model server is connected. "
            "Start Pakka with --model WEIGHTS or --server URL to read new bills."
        )
    if isinstance(exc, FileNotFoundError):
        return str(exc) or "A required model or configuration file could not be found."
    if isinstance(exc, (ConnectionRefusedError, TimeoutError, urllib.error.URLError)):
        return (
            "Could not reach the Patram model server. "
            "Check that the server is running and the --server URL is correct."
        )

    msg = str(exc).strip()
    low = msg.lower()

    if isinstance(exc, (ImportError, ModuleNotFoundError)):
        if any(pkg in low for pkg in ("torch", "transformers", "accelerate", "vllm")):
            return (
                "Reading new bills locally requires the GPU/model packages (requirements-gpu.txt). "
                "Use --demo for stored bills, or install requirements-gpu.txt."
            )
        return f"A required Python package is not installed: {msg}"

    if "cuda" in low or "no nvidia" in low or "gpu" in low and ("not available" in low or "no device" in low):
        return (
            "No GPU (CUDA) is available on this machine. "
            "Use --demo for stored bills, --server URL to connect to a GPU machine, or --device cpu."
        )
    if "out of memory" in low or "oom" in low:
        return "The machine ran out of GPU or system memory while reading this bill. Try a smaller image or --server."

    first_line = msg.splitlines()[0].strip() if msg else ""
    return first_line or "Could not process this bill."


def load_pipeline_config(plan_path: str | Path | None = None) -> tuple[Any, bool, str]:
    """Load pipeline Config from evals.protocol.pipeline_config(), falling back to Config.live().

    Returns `(config, calibrated, calibration_note)`.
    """
    from pakka.pipeline import Config

    try:
        from evals import protocol as eval_protocol

        target = Path(plan_path) if plan_path is not None else None
        cfg = eval_protocol.pipeline_config(target)
        return cfg, True, "calibrated from frozen plan"
    except Exception:
        return Config.live(), False, "not calibrated"


def build_witnesses(
    cache_dir: str | Path,
    *,
    rapid_model_dir: str | Path | None = None,
) -> tuple[list[Any], list[str], str]:
    """Build OCR witness list: [TesseractWitness, RapidWitness] when RapidOCR is ready, else Tesseract only.

    Tesseract is always first because Pipeline uses the first witness to locate field crops.
    Returns `(witnesses, engine_names, warning_message)`.
    """
    from pakka.signals.witness import TesseractWitness

    cache = Path(cache_dir)
    tess = TesseractWitness(cache / "witness")
    witnesses: list[Any] = [tess]
    engines: list[str] = ["Tesseract"]

    try:
        from pakka.signals.download_rapid_models import models_ready, resolve_model_dir
        from pakka.signals.witness_rapid import RapidWitness
    except Exception:
        return (
            witnesses,
            engines,
            "Running with one OCR engine (Tesseract only): RapidOCR witness module could not be loaded.",
        )

    try:
        import onnxruntime  # noqa: F401
        import rapidocr  # noqa: F401
    except ImportError:
        return (
            witnesses,
            engines,
            "Running with one OCR engine (Tesseract only): RapidOCR is not installed. "
            "Install requirements.txt and run `python -m pakka.signals.download_rapid_models` to enable dual OCR.",
        )

    if not models_ready(rapid_model_dir, verify=False):
        model_root = resolve_model_dir(rapid_model_dir)
        return (
            witnesses,
            engines,
            f"Running with one OCR engine (Tesseract only): RapidOCR models were not found in {model_root}. "
            "Run `python -m pakka.signals.download_rapid_models` to enable the second OCR engine.",
        )

    rapid = RapidWitness(cache / "witness_rapid", model_dir=rapid_model_dir)
    witnesses.append(rapid)
    engines.append("RapidOCR")
    return witnesses, engines, ""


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
    """Runs pakka.pipeline.Pipeline with LocalReader (--model), HttpReader (--server), or ReplayReader (--cache-only)."""

    def __init__(
        self,
        *,
        model: str | Path | None = None,
        server_url: str | None = None,
        cache_only: bool = False,
        tokenizer: str | Path | None = None,
        device: str = "cpu",
        dtype: str = "bf16",
        server_model: str = "patram",
        cache_dir: str | Path = "cache",
        policy_path: str | Path | None = None,
        plan_path: str | Path | None = None,
        rapid_model_dir: str | Path | None = None,
        only_proven: bool = True,
    ):
        modes = sum(bool(x) for x in (model, server_url, cache_only))
        if modes != 1:
            raise ValueError("Specify exactly one of `model`, `server_url`, or `cache_only=True`.")

        from pakka.pipeline import Config, Pipeline
        from pakka.reader import CachingReader, ReplayReader
        from pakka.trust import Policy, default_policy

        cache = Path(cache_dir)
        cache.mkdir(parents=True, exist_ok=True)

        if cache_only:
            self._reader: Reader = ReplayReader(cache)
        elif model:
            model_path = Path(model)
            if not model_path.exists():
                raise FileNotFoundError(
                    f"Patram model weights folder not found: {model_path}. "
                    "See docs/INSTALL.md for downloading the gated Patram 1.5 weights."
                )
            if str(device).startswith("cuda"):
                try:
                    import torch
                except ImportError as exc:
                    raise ImportError(
                        "torch is not installed. Install requirements-gpu.txt to run Patram locally."
                    ) from exc
                if not torch.cuda.is_available():
                    raise RuntimeError(
                        "No GPU (CUDA) is available on this machine. "
                        "Use --demo for stored bills, --server URL to connect to a GPU server, or --device cpu."
                    )
            from pakka.reader.local import LocalReader

            base_reader: Reader = LocalReader(model_path, device=device, dtype=dtype)
            self._reader = CachingReader(base_reader, cache)
        else:
            from pakka.reader.http import HttpReader

            tok_path = self._resolve_tokenizer(tokenizer)
            base_reader = HttpReader(
                str(server_url),
                tokenizer=tok_path,
                dtype=dtype,
                model=server_model,
            )
            self._reader = CachingReader(base_reader, cache)

        self._witnesses, self.ocr_engines, self.ocr_warning = build_witnesses(
            cache, rapid_model_dir=rapid_model_dir
        )
        # Keep singular alias for compatibility with tests inspecting `_witness`.
        self._witness = self._witnesses

        self._base_config, plan_calibrated, plan_note = load_pipeline_config(plan_path)

        shipped_policy = Path(__file__).resolve().parent.parent / "pakka" / "trust" / "policy.json"
        if policy_path:
            self._base_policy = Policy.load(policy_path)
        elif shipped_policy.is_file():
            self._base_policy = Policy.load(shipped_policy)
        else:
            self._base_policy = default_policy()

        self.calibrated = bool(plan_calibrated and getattr(self._base_policy, "certified", False))
        if not plan_calibrated:
            self.calibration_note = "not calibrated"
        elif not getattr(self._base_policy, "certified", False):
            self.calibration_note = "not calibrated"
        else:
            self.calibration_note = plan_note

        self._plan_calibrated = plan_calibrated
        self._plan_note = plan_note
        self._policy_selection: PolicySelection = select_policy_for_mode(
            self._base_policy, only_proven=only_proven
        )
        self._apply_policy_selection(self._policy_selection)

        self._pipeline_cls = Pipeline
        self._config_cls = Config

    def _apply_policy_selection(self, sel: PolicySelection) -> None:
        self._policy_selection = sel
        self._policy = sel.policy
        self.only_proven = sel.only_proven
        self.only_proven_connected = sel.connected
        self.only_proven_note = sel.note
        self.calibrated = bool(self._plan_calibrated and getattr(self._policy, "certified", False))
        self.calibration_note = self._plan_note if self.calibrated else "not calibrated"
        base_note = getattr(self._policy, "note", "") or ""
        if not self.calibrated and "not calibrated" not in base_note.lower():
            self.policy_note = f"{base_note} (not calibrated)" if base_note else "not calibrated"
        else:
            self.policy_note = base_note

    def set_only_proven(self, only_proven: bool) -> PolicySelection:
        """Update the 'Only accept proven values' switch via the policy adapter."""
        sel = select_policy_for_mode(self._base_policy, only_proven=only_proven)
        self._apply_policy_selection(sel)
        return sel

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

    def _effective_config(self) -> Any:
        base_cfg = getattr(self, "_base_config", None)
        if base_cfg is not None:
            return replace(base_cfg, today=date.today())
        return self._config_cls(today=date.today())

    def run_bill(
        self,
        image: Image,
        doc_id: str,
        on_progress: ProgressCallback | None = None,
    ) -> DocResult:
        if on_progress:
            on_progress("preparing", "Preparing bill page...")
        proxy = _ProgressReader(self._reader, on_progress)
        witness = getattr(self, "_witnesses", getattr(self, "_witness", None))
        pipe = self._pipeline_cls(
            proxy,
            witness=witness,
            policy=self._policy,
            config=self._effective_config(),
        )
        doc = pipe.run(image, doc_id)
        if on_progress:
            on_progress("finalizing", "Applying GST checks and trust policy...")
        return doc
