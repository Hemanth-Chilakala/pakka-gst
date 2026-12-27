"""CLI entry point for the Pakka review desk.

Modes:
    python -m app --demo
    python -m app --model WEIGHTS --adapter FOLDER --device cuda --dtype fp16 [--cache local/app_cache_v2] [--policy policy.json]
    python -m app --cache-only [--cache cache2]

Version 1 (original Patram), with the same modes and --server:
    python -m app --version 1 --demo
    python -m app --version 1 --model WEIGHTS --device cuda --dtype fp16
    python -m app --version 1 --server URL --tokenizer WEIGHTS/tokenizer.json [--dtype bf16] [--cache local/app_cache]
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
from pathlib import Path

DEFAULT_DEMO_DIR = Path(__file__).resolve().parent / "demo"


DEFAULT_VERSION = 2                            # of Pakka; the one place to change when version 2 becomes the default
OWN_CACHE = Path("local") / "app_cache"       # never cache/: a private bill must not end up among the released answers


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python -m app",
        description="Run the Pakka GST purchase bill review desk locally (binds to 127.0.0.1 by default).",
    )
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="Run from stored demo results without a model")
    mode.add_argument("--model", type=Path, help="Path to local Patram 1.5 weights folder")
    mode.add_argument("--server", type=str, help="Version 1 only: --version 1 --server URL --tokenizer WEIGHTS/tokenizer.json. Page images go to that server.")
    mode.add_argument("--cache-only", action="store_true", help="Read only cached answers from --cache (no GPU needed)")

    ap.add_argument("--version", type=int, choices=(1, 2), default=DEFAULT_VERSION, help=f"Version of Pakka: 1 original Patram; 2 first reads by Patram with our adapter (default: {DEFAULT_VERSION})")
    ap.add_argument("--adapter", type=Path, default=None, help="Folder of the adapter (needed for --version 2 with --model)")
    ap.add_argument("--host", default="127.0.0.1", help="Host interface to bind (default: 127.0.0.1)")
    ap.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    ap.add_argument("--demo-dir", type=Path, default=None, help="Folder of stored demo bills (default: app/demo; for version 2 app/demo_v2)")
    ap.add_argument("--load-demo", action="store_true", help="Also preload stored demo bills in live mode")
    ap.add_argument("--device", default="cpu", help="Device for --model (default: cpu)")
    ap.add_argument("--dtype", default="bf16", help="Model dtype for --model / --server (default: bf16)")
    ap.add_argument("--tokenizer", type=Path, default=None, help="Path to tokenizer.json (needed for --server)")
    ap.add_argument("--server-model", default="patram", help="Model name served by --server (default: patram)")
    ap.add_argument("--cache", type=Path, default=None, help="Folder for Patram and OCR answers. Default: local/app_cache for your own bills "
                    "(ignored by git, apart from the released answers); with --cache-only the released answers in cache/. For version 2: local/app_cache_v2 and cache2/")
    ap.add_argument("--policy", type=Path, default=None, help="Policy file (default: results/policies/gst_ours.json, the tested version; for version 2 results_v2/adapted/policies/gst_ours.json)")
    ap.add_argument("--plan", type=Path, default=None, help="Evaluation plan with the pipeline settings (default: evals/frozen_plan.json; for version 2 evals2/frozen_plan_adapted.json)")
    ap.add_argument("--rapid-models", type=Path, default=None, help="Optional folder with RapidOCR ONNX models")
    return ap


def usable_port(host: str, port: int) -> int:
    """The wanted port, or a free one if it is taken. Windows also reserves ranges of ports that change from computer to computer."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    for wanted in (port, 0):
        with socket.socket(family, socket.SOCK_STREAM) as s:
            if os.name != "nt":
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host, wanted))
                return s.getsockname()[1]
            except OSError:
                continue
    return port                                              # the address itself is the problem: the server says so


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    two = args.version == 2
    if args.cache is None:
        args.cache = Path("cache2" if two else "cache") if args.cache_only else OWN_CACHE.with_name("app_cache_v2") if two else OWN_CACHE
    if args.demo_dir is None:
        args.demo_dir = DEFAULT_DEMO_DIR.with_name("demo_v2") if two else DEFAULT_DEMO_DIR
    readers = {"release": args.version, "adapter": args.adapter}

    import uvicorn

    from .runner import PipelineRunner, friendly_error_message
    from .server import create_app

    try:
        if two and (args.demo or args.load_demo) and not (args.demo_dir / "index.json").is_file():
            raise FileNotFoundError(f"The demo bills of version 2 are not in {args.demo_dir} yet. Build them with: python -m app.build_real_demo --version 2")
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
                **readers,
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
                **readers,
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
                **readers,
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
        print(f"Version: {runner.version.summary}")
        if runner.ocr_warning:
            print(f"Warning: {runner.ocr_warning}")
    port = usable_port(args.host, args.port)
    if port != args.port:
        print(f"Port {args.port} cannot be used on this computer, so another one was taken.")
    print(f"Pakka Review Desk [{mode_label}] -> http://{args.host}:{port} ({where})", flush=True)
    uvicorn.run(app, host=args.host, port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
