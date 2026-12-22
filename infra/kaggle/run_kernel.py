"""Runs inside a private Kaggle kernel: checks the GPU, then starts pakka.reader.run on the attached jobs.

It needs no internet. Everything comes from attached datasets, found by content because Kaggle may or may not unpack
an uploaded archive: the weights (config.json + safetensors), the transformers wheels, and code + jobs.
"""
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

START = time.time()
SETTINGS = json.loads(r"""__SETTINGS__""")
INPUT, WORK, OUT = Path("/kaggle/input"), Path("/tmp/pakka"), Path("/kaggle/working/out")


def fail(why: str) -> None:
    print("PAKKA_FAIL", why, flush=True)
    sys.exit(3)


# First of all, and before any slow step: no GPU, no run.
try:
    gpus = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                          capture_output=True, text=True, timeout=60).stdout.strip().splitlines()
except (OSError, subprocess.TimeoutExpired):
    gpus = []
if len(gpus) < SETTINGS["min_gpus"]:
    fail(f"needs {SETTINGS['min_gpus']} GPU(s), this session has {len(gpus)}")
print("PAKKA_GPU", gpus, sys.version.split()[0], flush=True)

WORK.mkdir(parents=True, exist_ok=True)
for archive in INPUT.rglob("*.zip"):
    if archive.stem in ("code", "jobs", "hf"):
        with zipfile.ZipFile(archive) as z:
            z.extractall(WORK / archive.stem)


def find(pattern: str) -> Path:
    hits = [p for root in (WORK, INPUT) for p in sorted(root.rglob(pattern))]
    return hits[0] if hits else fail(f"{pattern} is not in the attached datasets")


weights = find("model.safetensors.index.json").parent
code = find("pakka/reader/run.py").parents[2]
jobs = find("requests").resolve()
jobs = jobs.parent
wheels = [str(p) for p in find("transformers-4.57.6*.whl").parent.glob("*.whl")]
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-index", "--no-deps", "--target", "/tmp/site",
                *wheels], check=True)

env = {**os.environ, "PYTHONPATH": f"{code}:/tmp/site", "HF_HUB_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false",
       "HF_MODULES_CACHE": "/tmp/hf_modules", "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"}
hours = SETTINGS["hours"]
cmd = [sys.executable, "-u", "-m", "pakka.reader.run", "--jobs", str(jobs), "--model", str(weights), "--out", str(OUT),
       "--device", "cuda", "--dtype", SETTINGS["dtype"], "--batch", str(SETTINGS["batch"]), "--hours", str(hours)]
child = subprocess.Popen(cmd, env=env, cwd=WORK)
try:  # the runner stops by itself; this is the net under it
    code = child.wait(timeout=hours * 3600 + 900)
except subprocess.TimeoutExpired:
    child.terminate()
    try:
        code = child.wait(timeout=300)
    except subprocess.TimeoutExpired:
        child.kill()
        code = -9
print("PAKKA_DONE", json.dumps({"exit": code, "session_hours": round((time.time() - START) / 3600, 3)}), flush=True)
# Always end cleanly, so that Kaggle keeps the answers written so far.
