"""Live pipeline runner wrapping pakka.pipeline.Pipeline with dual OCR, frozen plan config, and progress callbacks."""
from __future__ import annotations

import json
import os
import urllib.error
from dataclasses import fields, replace
from datetime import date
from pathlib import Path
from typing import Any, Callable, Protocol, Sequence
from urllib.parse import urlsplit

from PIL.Image import Image

from pakka.types import DocResult, Generation, MissingGeneration, Reader

from .policy_adapter import (
    DEFAULT_POLICY,
    PolicySelection,
    VersionInfo,
    describe,
    load_plan,
    load_proven,
    load_results,
    select_policy,
)

ProgressCallback = Callable[[str, str], None]


class BillRunner(Protocol):
    policy_note: str

    def run_bill(
        self,
        image: Image,
        doc_id: str,
        on_progress: ProgressCallback | None = None,
    ) -> DocResult: ...


RELEASED_CACHE = Path(__file__).resolve().parent.parent / "cache"      # only read, never written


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


def pipeline_config(plan: dict[str, Any] | None, setup: dict[str, Any] | None = None) -> Any:
    """The settings the policy was measured with, checked against today's date: from the plan, else from the policy itself.

    The plan states every setting. They are all read, so a later change of a default in `Config` cannot slip in unnoticed."""
    from pakka.pipeline import Config, config_from

    if plan is None:
        return config_from(setup, today=date.today())
    settings = {**plan.get("settings", {}).get("pipeline", {}), **plan["sets"]["gst"]["version"]["config"]}
    settings.pop("today", None)
    unknown = sorted(settings.keys() - {f.name for f in fields(Config)})
    if unknown:
        raise ValueError(f"The evaluation plan has settings this version of Pakka does not know: {', '.join(unknown)}")
    return Config.live(**settings)


def ocr_as_planned(plan: dict[str, Any] | None) -> bool:
    """Does this copy run the OCR engines for bills, in the order and with the settings that the plan records?"""
    ocr = (plan or {}).get("settings", {}).get("ocr")
    if not ocr:
        return True
    from pakka.signals import witness as tesseract, witness_rapid as rapid

    here = {"tesseract": {"page": tesseract.CONFIG, "part": tesseract.LOOK}, "rapid": {"page": rapid.CONFIG, "part": rapid.LOOK}}
    return ocr["engines"]["gst"] == list(here) and all(ocr["settings"][n] == v for n, v in here.items())


def _tesseract_problem() -> str:
    try:
        import pytesseract

        languages = set(pytesseract.get_languages())
    except Exception:
        return "Tesseract is not installed on this machine (see docs/INSTALL.md)."
    missing = {"eng", "hin"} - languages
    return f"Tesseract has no language data for: {', '.join(sorted(missing))} (see docs/INSTALL.md)." if missing else ""


def _rapid_problem(model_dir: str | Path | None) -> str:
    try:
        import cv2  # noqa: F401
        import onnxruntime  # noqa: F401
        import rapidocr  # noqa: F401
    except ImportError:
        return "RapidOCR is not installed. Install requirements.txt and run `python -m pakka.signals.download_rapid_models`."
    from pakka.signals.download_rapid_models import models_ready, resolve_model_dir

    if not models_ready(model_dir, verify=False):
        return f"RapidOCR models were not found in {resolve_model_dir(model_dir)}. Run `python -m pakka.signals.download_rapid_models`."
    return ""


def load_policy(path: Path) -> Any:
    from pakka.trust import Policy

    if not path.is_file():
        raise FileNotFoundError(f"Policy file not found: {path}")
    try:
        return Policy.load(path, "gst")
    except (KeyError, TypeError, AttributeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"This file is not a Pakka policy: {path}") from exc


def build_witnesses(cache_dir: str | Path, *, rapid_model_dir: str | Path | None = None, stored: bool = False) -> tuple[list[Any], list[str], str]:
    """Both OCR engines, Tesseract first because it decides where crops are cut. Returns `(witnesses, names that can run, warning)`.

    An engine that cannot run stays in the list: the pipeline then still uses its cached words, and otherwise reports it as
    missing on the page. Both use the same folder as the evaluation (`CACHE/witness`); the file names tell them apart.
    `stored`: only the words that are there already; no engine runs and nothing is written.
    """
    from pakka.signals.witness import TesseractWitness
    from pakka.signals.witness_rapid import RapidWitness

    folder = Path(cache_dir) / "witness"
    if stored:
        return [TesseractWitness(folder, live=False), RapidWitness(folder, live=False)], ["Tesseract", "RapidOCR"], ""
    witnesses = [TesseractWitness(folder), RapidWitness(folder, model_dir=rapid_model_dir)]
    problems = {"Tesseract": _tesseract_problem(), "RapidOCR": _rapid_problem(rapid_model_dir)}
    running = [name for name, problem in problems.items() if not problem]
    if len(running) == 2:
        return witnesses, running, ""
    how = f"Only one of two OCR engines can run ({running[0]})" if running else "No OCR engine can run"
    return witnesses, running, f"{how}, so new bills are not read as in the evaluation. " + " ".join(p for p in problems.values() if p)


class _ProgressReader:
    """Proxy around a pakka Reader that reports each model call as user-visible progress."""

    def __init__(self, inner: Reader, on_progress: ProgressCallback | None = None):
        self._inner = inner
        self._on_progress = on_progress
        self._calls = 0
        self._second: str | None = None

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
                self._second = prompt
                self._on_progress("reading_layout", "Cross-checking layout and table (2/2)...")
            elif prompt == self._second:
                self._on_progress("reading_lower", "Reading the lower part of the page again...")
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
        only_proven: bool | None = None,
    ):
        modes = sum(bool(x) for x in (model, server_url, cache_only))
        if modes != 1:
            raise ValueError("Specify exactly one of `model`, `server_url`, or `cache_only=True`.")

        from pakka.pipeline import Pipeline
        from pakka.reader import CachingReader, ReplayReader
        from pakka.trust import Policy, default_policy

        # Settings first: a wrong plan or policy should not wait until the model is loaded.
        self._plan = load_plan(plan_path)
        self._results = load_results()
        source = Path(policy_path) if policy_path else DEFAULT_POLICY
        if policy_path or source.is_file():
            self._base_policy = load_policy(source)
            self._proven_policy = load_proven(self._base_policy, source, self._plan)
        else:
            self._base_policy, self._proven_policy = default_policy(), None
        self._base_config = pipeline_config(self._plan, self._base_policy.setup)

        cache = Path(cache_dir)
        if cache_only and cache.is_file():               # one file of answers; the OCR words lie beside it
            answers, cache = cache, cache.parent
        else:
            answers = cache
            if not cache_only and cache.resolve().is_relative_to(RELEASED_CACHE):
                raise ValueError("cache/ holds the released answers, and new bills must not be mixed in. Leave --cache out, or name another folder.")
            cache.mkdir(parents=True, exist_ok=True)

        if cache_only:
            self._reader: Reader = ReplayReader(answers)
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
            cache, rapid_model_dir=rapid_model_dir, stored=cache_only and cache.resolve() == RELEASED_CACHE
        )
        host = (urlsplit(str(server_url)).hostname or str(server_url)) if server_url else ""
        self.remote_host = "" if host in ("", "localhost", "127.0.0.1", "::1") else host
        self._pipeline_cls = Pipeline
        self.last_version: VersionInfo | None = None
        self.set_only_proven(only_proven)

    def set_only_proven(self, only_proven: bool | None) -> PolicySelection:
        """Move the 'Only accept proven values' switch. None: the position of the loaded policy."""
        from pakka.pipeline import setup_of

        sel = select_policy(self._base_policy, only_proven, self._proven_policy)
        setup = setup_of(self._base_config, self._witnesses)
        strict = sel.code == "strict"
        self.version = describe(
            sel.policy if strict and self._proven_policy else self._base_policy,
            setup=setup,
            plan=self._plan,
            strict=strict,
            setup_ok=len(self.ocr_engines) == 2 and ocr_as_planned(self._plan),
            results=self._results,
        )
        self.selection = sel
        return sel

    def app_state(self) -> dict[str, Any]:
        """What the page shows about the version, the switch and the engines."""
        return {
            **self.version.as_state(),
            "only_proven": self.selection.only_proven,
            "only_proven_available": self.selection.only_proven or not self.selection.locked,
            "only_proven_locked": self.selection.locked,
            "only_proven_code": self.selection.code,
            "only_proven_note": self.selection.note,
            "ocr_engines": list(self.ocr_engines),
            "ocr_warning": self.ocr_warning,
            "remote_host": self.remote_host,
        }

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
        policy, version = self.selection.policy, self.version     # the switch may move while this bill is read
        pipe = self._pipeline_cls(
            _ProgressReader(self._reader, on_progress),
            witness=self._witnesses,
            policy=policy,
            config=replace(self._base_config, today=date.today()),
        )
        doc = pipe.run(image, doc_id)
        if version.state == "certified" and not doc.certified:     # an OCR engine did not run on this page
            version = VersionInfo(version.kind, "changed", version.technical)
        self.last_version = version
        if on_progress:
            on_progress("finalizing", "Applying GST checks and trust policy...")
        return doc
