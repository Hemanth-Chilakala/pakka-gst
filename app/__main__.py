"""CLI entry point for the Pakka review desk.

Modes:
    python -m app --demo
    python -m app --model WEIGHTS [--device cpu|cuda] [--cache local/app_cache] [--policy policy.json]
    python -m app --server URL --tokenizer WEIGHTS/tokenizer.json [--dtype bf16] [--cache local/app_cache]
    python -m app --cache-only [--cache cache]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

DEFAULT_DEMO_DIR = Path(__file__).resolve().parent / "demo"


OWN_CACHE = Path("local") / "app_cache"       # never cache/: a private bill must not end up among the released answers


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python -m app",
        description="Run the Pakka GST purchase bill review desk locally (binds to 127.0.0.1 by default).",
    )
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="Run from stored demo results without a model")
    mode.add_argument("--model", type=Path, help="Path to local Patram 1.5 weights folder")
    mode.add_argument("--server", type=str, help="URL of a running vLLM Patram server (e.g. http://127.0.0.1:8000)")
    mode.add_argument("--cache-only", action="store_true", help="Read only cached answers from --cache (no GPU needed)")

    ap.add_argument("--host", default="127.0.0.1", help="Host interface to bind (default: 127.0.0.1)")
    ap.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    ap.add_argument("--demo-dir", type=Path, default=DEFAULT_DEMO_DIR, help="Folder of stored demo bills")
    ap.add_argument("--load-demo", action="store_true", help="Also preload stored demo bills in live mode")
    ap.add_argument("--device", default="cpu", help="Device for --model (default: cpu)")
    ap.add_argument("--dtype", default="bf16", help="Model dtype for --model / --server (default: bf16)")
    ap.add_argument("--tokenizer", type=Path, default=None, help="Path to tokenizer.json (needed for --server)")
    ap.add_argument("--server-model", default="patram", help="Model name served by --server (default: patram)")
    ap.add_argument("--cache", type=Path, default=None, help="Folder for Patram and OCR answers. Default: local/app_cache for your own bills "
                    "(ignored by git, apart from the released answers); with --cache-only the released answers in cache/")
    ap.add_argument("--policy", type=Path, default=None, help="Policy file, e.g. results/policies/gst_ours.json (default: hand-set weights that were never measured)")
    ap.add_argument("--plan", type=Path, default=None, help="Evaluation plan with the pipeline settings (default: evals/frozen_plan.json)")
    ap.add_argument("--rapid-models", type=Path, default=None, help="Optional folder with RapidOCR ONNX models")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cache is None:
        args.cache = Path("cache") if args.cache_only else OWN_CACHE

    import uvicorn

    from .runner import PipelineRunner, friendly_error_message
    from .server import create_app

    try:
        if args.demo:
            app = create_app(mode="demo", demo_dir=args.demo_dir)
            mode_label = f"demo ({args.demo_dir})"
        elif args.cache_only:
            runner = PipelineRunner(
                cache_only=True,
                cache_dir=args.cache,
                policy_path=args.policy,
                plan_path=args.plan,
                rapid_model_dir=args.rapid_models,
            )
            app = create_app(
                mode="cache",
                demo_dir=args.demo_dir,
                load_demo=args.load_demo,
                runner=runner,
            )
            mode_label = f"cache-only ({args.cache})"
        elif args.model:
            runner = PipelineRunner(
                model=args.model,
                device=args.device,
                dtype=args.dtype,
                cache_dir=args.cache,
                policy_path=args.policy,
                plan_path=args.plan,
                rapid_model_dir=args.rapid_models,
            )
            app = create_app(
                mode="model",
                demo_dir=args.demo_dir,
                load_demo=args.load_demo,
                runner=runner,
            )
            mode_label = f"live model ({args.model}, device={args.device})"
        else:
            runner = PipelineRunner(
                server_url=args.server,
                tokenizer=args.tokenizer,
                dtype=args.dtype,
                server_model=args.server_model,
                cache_dir=args.cache,
                policy_path=args.policy,
                plan_path=args.plan,
                rapid_model_dir=args.rapid_models,
            )
            app = create_app(
                mode="server",
                demo_dir=args.demo_dir,
                load_demo=args.load_demo,
                runner=runner,
            )
            mode_label = f"live server ({args.server})"
    except Exception as exc:
        print(f"Error: {friendly_error_message(exc)}", file=sys.stderr)
        return 2

    remote = "" if args.demo else runner.remote_host
    where = f"page images are sent to {remote}" if remote else "bills stay on this machine"
    if not args.demo:
        print(f"Version: {runner.version.as_state()['policy_note']}. {runner.version.as_state()['calibration_note']}. [{runner.version.technical}]")
        if runner.ocr_warning:
            print(f"Warning: {runner.ocr_warning}")
    print(f"Pakka Review Desk [{mode_label}] -> http://{args.host}:{args.port} ({where})")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
