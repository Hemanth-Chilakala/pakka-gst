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

from . import version2
from .policy_adapter import (
    DEFAULT_POLICY,
    PROVEN_POLICY,
    PolicySelection,
    VersionInfo,
    describe,
    load_plan,
    load_proven,
    load_results,
    plan_name,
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


RELEASED_CACHE = Path(__file__).resolve().parent.parent / "cache"      # only read, never written; version 2 has version2.CACHE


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


def load_version2(source: Path, plan_path: Path, plan: dict[str, Any] | None) -> tuple[Any, Any, dict[str, Any] | None]:
    """(policy, the one for the switch, the report of its test). Only a policy of version 2's plan. "Certified" only for the files of the scored run, as in evals2/policy.py."""
    if source == version2.POLICY and not source.is_file():
        raise FileNotFoundError("Version 2 has no policy yet: results_v2/adapted/policies/gst_ours.json comes from its one scored run (python evaluate_v2.py).")

    policy = load_policy(source)
    if not plan_name(policy, plan):
        raise ValueError(f"{source} is not a policy of version 2, so it was made with other readers. For version 1 leave --version 2 out.")
    proven = load_proven(policy, source, plan)
    if not version2.scored(source, plan_path):
        return policy.uncertified("this file is not the one of the scored run"), None, None
    if proven is not None and not version2.scored(source.parent / PROVEN_POLICY, plan_path):
        proven = None
    return policy, proven, version2.results(source, plan_path)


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
        release: int = 1,
        adapter: str | Path | None = None,
    ):
        modes = sum(bool(x) for x in (model, server_url, cache_only))
        if modes != 1:
            raise ValueError("Specify exactly one of `model`, `server_url`, or `cache_only=True`.")

        from pakka.pipeline import Pipeline
        from pakka.reader import Cache, CachingReader, ReplayReader
        from pakka.trust import Policy, default_policy

        # Settings first: a wrong plan or policy should not wait until the model is loaded.
        self.release, self._two = release, None
        if release == 2:
            plan_path = Path(plan_path or version2.PLAN)
            readers = version2.Readers.of(plan_path)
            if server_url:
                raise ValueError("Version 2 switches the adapter on and off inside the model, which a model server cannot do. Use --model WEIGHTS --adapter FOLDER.")
            if model:
                adapter = version2.check_adapter(adapter, readers)
        elif adapter is not None:
            raise ValueError("The adapter belongs to version 2. Add --version 2, or leave --adapter out.")
        self._plan = load_plan(plan_path)
        self._results = load_results()
        source = Path(policy_path) if policy_path else version2.POLICY if release == 2 else DEFAULT_POLICY
        if release == 2:
            self._base_policy, self._proven_policy, self._results = load_version2(source, plan_path, self._plan)
        elif policy_path or source.is_file():
            self._base_policy = load_policy(source)
            self._proven_policy = load_proven(self._base_policy, source, self._plan)
        else:
            self._base_policy, self._proven_policy = default_policy(), None
        if release == 1 and version2.PLAN.is_file() and not plan_name(self._base_policy, self._plan) and plan_name(self._base_policy, load_plan(version2.PLAN)):
            raise ValueError(f"{source} is a policy of version 2, which reads with our adapter. Start Pakka with --version 2.")
        self._base_config = pipeline_config(self._plan, self._base_policy.setup)

        cache = Path(cache_dir)
        if cache_only and cache.is_file():               # one file of answers; the OCR words lie beside it
            answers, cache = cache, cache.parent
        else:
            answers = cache
            if not cache_only and (held := next((d for d in (RELEASED_CACHE, version2.CACHE) if cache.resolve().is_relative_to(d)), None)):
                raise ValueError(f"{held.name}/ holds the released answers, and new bills must not be mixed in. Leave --cache out, or name another folder.")
            if release == 2 and cache_only and not cache.is_dir():
                raise FileNotFoundError(f"The answers of version 2 are not here yet: there is no folder {cache}.")
            cache.mkdir(parents=True, exist_ok=True)

        if release == 2:
            stored = Cache(answers)
            version2.check_answers(stored, readers, need=cache_only, own=not cache_only)
        if cache_only:
            if release == 2:
                self._two = version2.TwoReaders([stored], readers)
            self._reader: Reader = self._two or ReplayReader(answers)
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
            if release == 2:
                engine = version2.live_engine(model_path, adapter, device, dtype)
                self._reader = self._two = version2.TwoReaders([stored], readers, engine, out=cache / "live.jsonl")
                self._two.as_measured = f"{engine.name}/{engine.dtype_name}" == readers.base_engine
            else:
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

        if release == 1:
            version2.check_answers(self._reader.cache, None)
        words = cache / "stock" if cache_only and release == 2 and (cache / "stock" / "witness").is_dir() else cache
        self._witnesses, self.ocr_engines, self.ocr_warning = build_witnesses(
            words, rapid_model_dir=rapid_model_dir, stored=cache_only and cache.resolve() in (RELEASED_CACHE, version2.CACHE)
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
            setup_ok=len(self.ocr_engines) == 2 and ocr_as_planned(self._plan) and (self._two is None or self._two.as_measured),
            results=self._results,
            release=self.release,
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
            version = VersionInfo(version.kind, "changed", version.technical, release=version.release)
        if self._two is not None and (not self._two.as_measured or "ocr_missing" in doc.flags):
            version = VersionInfo(version.kind, "changed", version.technical, release=version.release)
        self.last_version = version
        if on_progress:
            on_progress("finalizing", "Applying GST checks and trust policy...")
        return doc
