"""Kaggle as a remote GPU for `pakka.reader.batch`. A thin wrapper: the kernel runs the portable `pakka.reader.run`.

Uses the official `kaggle` client and your own login (KAGGLE_API_TOKEN, or a file named by PAKKA_KAGGLE_TOKEN_FILE).
The user name comes from the client. Everything it creates is private. Three datasets must exist under that account:
`patram15-7b-weights` (the model folder), `pakka-hf-wheels` (transformers 4.57.6 and its small dependencies) and
`pakka-wheels-py313` (vLLM 0.30.0 with everything it needs), so a session needs no internet.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable

from .cache import Cache
from .jobs import JobQueue
from .merge import merge
from .run import todo

ROOT = Path(__file__).resolve().parents[2]
KERNEL = os.environ.get("PAKKA_KAGGLE_KERNEL", "pakka-reader")  # another name runs next to the first
ASSETS = ("patram15-7b-weights", "pakka-hf-wheels", "pakka-wheels-py313")
FINISHED = ("complete", "error", "cancel")


def cli(*args: str, check: bool = True) -> str:
    env = dict(os.environ)
    token = Path(os.environ.get("PAKKA_KAGGLE_TOKEN_FILE", "~/.secrets/kaggle_token")).expanduser()
    if "KAGGLE_API_TOKEN" not in env and token.exists():
        env["KAGGLE_API_TOKEN"] = token.read_text().strip()
    exe = Path(sys.executable).with_name("kaggle")
    r = subprocess.run([str(exe) if exe.exists() else "kaggle", *args], env=env, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"kaggle {' '.join(args[:2])} failed: {(r.stdout + r.stderr).strip()[-400:]}")
    return r.stdout + r.stderr


def username() -> str:
    m = re.search(r"username: *(\S+)", cli("config", "view"))
    if not m or m[1] == "None":
        raise RuntimeError("the Kaggle client is not logged in")
    return m[1]


def quota() -> str:
    line = next((x for x in cli("quota", check=False).splitlines() if x.startswith("GPU")), "")
    return " ".join(line.split())


def wait_for(probe: Callable[[], str], done: Callable[[str], bool], every: float, limit: float) -> str:
    end = time.monotonic() + limit
    while True:
        text = probe()
        if done(text):
            return text
        if time.monotonic() > end:
            raise TimeoutError(f"gave up waiting; last answer: {text.strip()[-200:]}")
        time.sleep(every)


# vLLM first: it decodes more pages together. Its memory for key/values holds about six pages here, so ten rows.
# Settings for two T4 (16 GB each), which have no native bf16.
ENGINES = {"vllm": {"engine": "vllm", "dtype": "fp16", "batch": 10}, "local": {"engine": "local", "dtype": "fp16", "batch": 16}}
NAMES = {"vllm": "vllm-cuda", "local": "transformers-cuda"}


def push(user: str, jobs: JobQueue, requests: list, settings: dict, check: Path | None = None) -> str:
    """Upload the open requests with the code that answers them, then start the kernel. Returns the run id.

    `check`: folder with CPU answers to the smoke bills. The session then validates its engines before the queue."""
    code = b"".join(p.read_bytes() for p in (*sorted((ROOT / "pakka").rglob("*.py")), ROOT / "infra/kaggle/run_kernel.py"))
    run = hashlib.sha256("".join(sorted(r.key for r in requests)).encode() + json.dumps(settings).encode() + code).hexdigest()[:10]
    slug = f"pakka-jobs-{run}"
    with tempfile.TemporaryDirectory() as tmp:
        box = Path(tmp) / "data"
        part = JobQueue(box / "jobs")
        for p in (part.requests, part.images):
            p.mkdir(parents=True)
        for r in requests:
            shutil.copy(jobs.requests / f"{r.key}.json", part.requests)
            for sha in r.image_shas:
                if not (part.images / f"{sha}.png").exists():
                    shutil.copy(jobs.images / f"{sha}.png", part.images)
        lists = {"main": [r.key for r in requests]}
        if check:
            from .gate import READS
            from .probe import smoke_calls
            smoke = [(label, req) for _, label, *_, req in smoke_calls()]
            lists["check"] = [req.key for label, req in smoke if label in READS]
            lists["extra"] = [req.key for label, req in smoke if label == "C0 pipeline, crop as is"]
            for _, req in smoke:
                if req.key in {*lists["check"], *lists["extra"]}:
                    part.add(req)
            merge(box / "ref/reference.jsonl.gz", [check])
            shutil.copytree(ROOT / "bench/gst/smoke", box / "code/bench/gst/smoke")
        for name, keys in lists.items():
            (part.root / f"{name}.txt").write_text("\n".join(dict.fromkeys(keys)))
        shutil.copytree(ROOT / "pakka", box / "code/pakka", ignore=shutil.ignore_patterns("__pycache__"))
        (box / "dataset-metadata.json").write_text(json.dumps(
            {"title": slug, "id": f"{user}/{slug}", "licenses": [{"name": "other"}]}))
        out = cli("datasets", "create", "-p", str(box), "-r", "zip", "-q", check=False)
        ready = lambda: cli("datasets", "status", f"{user}/{slug}", check=False)
        if "error" in out.lower() and "ready" not in ready().lower():
            raise RuntimeError(f"jobs upload failed: {out.strip()[-300:]}")
        wait_for(ready, lambda s: "ready" in s.lower(), 10, 900)

        kernel = Path(tmp) / "kernel"
        kernel.mkdir()
        script = (ROOT / "infra/kaggle/run_kernel.py").read_text(encoding="utf-8")
        (kernel / "run_kernel.py").write_text(script.replace("__SETTINGS__", json.dumps(settings)), encoding="utf-8")
        (kernel / "kernel-metadata.json").write_text(json.dumps({
            "id": f"{user}/{KERNEL}", "title": KERNEL, "code_file": "run_kernel.py", "language": "python",
            "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": False,
            "machine_shape": "NvidiaTeslaT4", "dataset_sources": [f"{user}/{s}" for s in (*ASSETS, slug)],
            "competition_sources": [], "kernel_sources": [], "model_sources": []}))
        out = cli("kernels", "push", "-p", str(kernel), "--accelerator", "NvidiaTeslaT4",
                  "-t", str(int(settings["hours"] * 3600 + 1800)))
        if "error" in out.lower():
            raise RuntimeError(out.strip()[-400:])
    return run


def main_for_batch(jobs: JobQueue, cache: Path, engine: str | None, check: Path | None, hours: float, settle: Callable) -> int:
    """Start a run, or pick up the one that is already going, then bring its answers home.

    Name the engine once one has passed; or give `check` and let the session choose by the pass rule."""
    state = jobs.root / "kaggle.json"
    user = username()
    if state.exists():
        print("picking up the run that was started earlier", flush=True)
    else:
        if not engine and not check:
            raise SystemExit("on kaggle give --engine, --check or both")
        requests = todo(jobs, cache)
        if not requests:
            print("nothing to answer")
            return 0
        print(f"{len(requests)} requests; quota: {quota()}", flush=True)
        run = push(user, jobs, requests, {"hours": hours, "min_gpus": 2, "check": bool(check),
                                          "engines": [ENGINES[engine]] if engine else list(ENGINES.values())}, check)
        state.write_text(json.dumps({"run": run, "hours": hours, "pushed": time.time()}))
        print(f"pushed run {run}", flush=True)
    info = json.loads(state.read_text())
    status = wait_for(lambda: cli("kernels", "status", f"{user}/{KERNEL}", check=False),
                      lambda s: any(w in s.lower() for w in FINISHED), 30, info["hours"] * 3600 + 6 * 3600)
    home = jobs.root.parent / f"kaggle-{info['run']}"  # kept: logs, and the answers as they came
    home.mkdir(parents=True, exist_ok=True)
    cli("kernels", "output", f"{user}/{KERNEL}", "-p", str(home), "-o")
    log = "".join(p.read_text(encoding="utf-8", errors="replace") for p in home.glob("*.log"))
    for m in re.findall(r"PAKKA_(?:GPU|FAIL|STEP|GATE|CHOICE|DONE)[^\n]*?(?=\\n|\n|$)", log):
        print(m)
    merged = {}
    for folder in sorted((home / "out/main").glob("*-*")):
        engine, dtype = folder.name.rsplit("-", 1)
        name = f"{NAMES[engine]}-{dtype}"
        others = {s for s in Cache(cache).sources() if s != f"{NAMES[engine]}/{dtype}"} if cache.exists() else set()
        if others:
            raise SystemExit(f"{cache} already holds answers from {others}; not mixing in {name}. They are in {folder}")
        copies = [Path(shutil.copy(p, home / f"{name}-{p.name}")) for p in folder.rglob("*.jsonl")]  # settle deletes its input
        merged[name] = settle(cache, name, jobs, copies)
    state.unlink()
    print(json.dumps({"status": status.strip()[-80:], "merge": merged, "left": len(jobs.pending()), "quota": quota()}))
    return 0 if merged else 1
