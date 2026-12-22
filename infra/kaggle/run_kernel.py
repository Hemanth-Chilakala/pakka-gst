"""Runs inside a private Kaggle kernel: checks the GPU, then starts pakka.reader.run on the attached jobs.

With a check set (jobs/check.txt) each engine in SETTINGS first answers that set and is judged by pakka.reader.gate
against the attached CPU answers. The first engine that passes without a crash answers jobs/main.txt. If none passes, the
session ends there. An engine that dies is started again and goes on where it stopped, as long as it makes progress.

It needs no internet. Everything comes from attached datasets, found by content because Kaggle may or may not unpack
an uploaded archive: the weights (config.json + safetensors), the transformers wheels, and code + jobs.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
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
    if archive.stem in ("code", "jobs", "ref"):
        with zipfile.ZipFile(archive) as z:
            z.extractall(WORK / archive.stem)


def find(pattern: str) -> Path:
    hits = [p for root in (WORK, INPUT) for p in sorted(root.rglob(pattern))]
    return hits[0] if hits else fail(f"{pattern} is not in the attached datasets")


def fetch(source: Path, target: Path, chunk: int = 32 << 20) -> Path:
    """Copy a folder with many parallel reads. A dataset disk gives one reader only about 10-20 MB/s at first use."""
    began, parts = time.time(), []
    for f in (p for p in source.rglob("*") if p.is_file()):
        out = target / f.relative_to(source)
        out.parent.mkdir(parents=True, exist_ok=True)
        size = f.stat().st_size
        with open(out, "wb") as h:
            h.truncate(size)
        parts += [(f, out, at) for at in range(0, size, chunk)]

    def copy(part) -> int:
        f, out, at = part
        with open(f, "rb", buffering=0) as src, open(out, "r+b", buffering=0) as dst:
            src.seek(at)
            dst.seek(at)
            left = chunk
            while left and (data := src.read(min(left, 4 << 20))):
                dst.write(data)
                left -= len(data)
        return chunk - left

    with ThreadPoolExecutor(48) as pool:
        total = sum(pool.map(copy, parts))
    print(f"PAKKA_COPY {target.name}: {total / 1e9:.1f} GB in {time.time() - began:.0f} s", flush=True)
    return target


weights = find("model.safetensors.index.json").parent
code = find("pakka/reader/run.py").parents[2]
jobs = find("requests").resolve().parent
LOGS = Path("/kaggle/working/logs")
LOGS.mkdir(parents=True, exist_ok=True)
env = {**os.environ, "HF_HUB_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false", "HF_MODULES_CACHE": "/tmp/hf_modules",
       "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True", "VLLM_WORKER_MULTIPROC_METHOD": "spawn",
       "VLLM_NO_USAGE_STATS": "1"}
steps, vllm_setup = SETTINGS["engines"], None
if any(s["engine"] == "vllm" for s in steps):  # its own environment, built while an earlier step may already run
    wheels = fetch(find("vllm-0.30.0*.whl").parent, Path("/tmp/wheels"))
    pip = f"{sys.executable} -m pip --python /tmp/vllm/bin/python install -q --no-index --find-links '{wheels}'"
    vllm_setup = subprocess.Popen(f"{sys.executable} -m venv --without-pip /tmp/vllm && {pip} vllm==0.30.0", shell=True,
                                  stdout=open(LOGS / "vllm-setup.log", "w"), stderr=subprocess.STDOUT)
if any(s["engine"] == "local" for s in steps):
    wheels = [str(p) for p in find("transformers-4.57.6*.whl").parent.glob("*.whl")]
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-index", "--no-deps", "--target", "/tmp/site",
                    *wheels], check=True)
weights = fetch(weights, Path("/tmp/weights"))
if SETTINGS["check"]:  # everything a later step needs is looked up before the first slow one
    find("reference.jsonl*"), find("bench/gst/smoke/manifest.jsonl"), jobs.joinpath("check.txt").read_text()


def hours_used() -> float:
    return (time.time() - START) / 3600


def label(step: dict) -> str:
    return f"{step['engine']}-{step['dtype']}"


def answers(folder: Path) -> int:
    return sum(len(p.read_bytes().splitlines()) for p in folder.rglob("*.jsonl"))


def run_step(step: dict, what: str) -> dict:
    """Let one engine answer the keys in jobs/<what>.txt into out/<what>/<engine>."""
    name, out = f"{label(step)}-{what}", OUT / what / label(step)
    out.mkdir(parents=True, exist_ok=True)
    python, path = sys.executable, f"{code}:/tmp/site"
    if step["engine"] == "vllm":
        if vllm_setup.wait() != 0:
            return {"step": name, "exit": "setup failed, see logs/vllm-setup.log"}
        python, path = "/tmp/vllm/bin/python", str(code)
    left = min(step.get("hours", 99), SETTINGS["hours"] - hours_used())
    if left <= 0:
        return {"step": name, "exit": "no time left"}
    cmd = [python, "-u", "-m", "pakka.reader.run", "--jobs", str(jobs), "--model", str(weights), "--out",
           str(out), "--only", str(jobs / f"{what}.txt"), "--engine", step["engine"], "--device", "cuda", "--dtype", step["dtype"], "--batch",
           str(step.get("batch", 16)), "--hours", str(left)]
    if step.get("kv_gb"):
        cmd += ["--kv-gb", str(step["kv_gb"])]
    if step.get("limit"):
        cmd += ["--limit", str(step["limit"])]
    began = time.time()
    print("PAKKA_STEP", name, f"starts at {hours_used() * 60:.1f} min", flush=True)
    with open(LOGS / f"{name}.log", "a") as log:
        child = subprocess.Popen(cmd, env={**env, "PYTHONPATH": path}, cwd=WORK, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, errors="replace",
                                 start_new_session=True)

        def stop(sig) -> None:
            try:
                os.killpg(child.pid, sig)
            except ProcessLookupError:
                pass

        def relay() -> None:  # the full log goes to a file, the lines worth watching also to the kernel's own log
            for line in child.stdout:
                log.write(line)
                log.flush()
                if any(w in line for w in ("answers", "requests to answer", "KV cache", "Error", "rows of", "took",
                                         "attention backend")):
                    print(line.rstrip()[:300], flush=True)
                if "Worker" in line and "Traceback" in line:  # vLLM waits for ever when a worker has died
                    threading.Timer(20, stop, [signal.SIGKILL]).start()

        threading.Thread(target=relay, daemon=True).start()
        # the runner stops by itself; these are the nets under it: too late, or no new answer for a long time
        limit, seen, since = began + left * 3600 + step.get("grace", 900), answers(out), time.time()
        exit_code = None
        while exit_code is None:
            try:
                exit_code = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                n = answers(out)
                if n != seen:
                    seen, since = n, time.time()
                if time.time() > limit or time.time() - since > SETTINGS.get("stalled", 1200):
                    exit_code = "too late" if time.time() > limit else "stalled"
        stop(signal.SIGKILL)
    subprocess.run(["pkill", "-9", "-f", "VLLM::"])
    for _ in range(30):  # the next step needs the memory back
        used = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True).stdout.split()
        if all(int(u) < 600 for u in used):
            break
        time.sleep(2)
    tail = (LOGS / f"{name}.log").read_text(errors="replace").strip().splitlines()[-25:]
    print("\n".join(tail), flush=True)
    return {"step": name, "exit": exit_code, "minutes": round((time.time() - began) / 60, 1)}


def judge(step: dict) -> bool:
    # the pattern has a star because Kaggle unpacks the .gz files of a dataset
    python = "/tmp/vllm/bin/python" if step["engine"] == "vllm" else sys.executable
    r = subprocess.run([python, "-m", "pakka.reader.gate", str(find("reference.jsonl*")), str(OUT / "check" / label(step))],
                       env={**env, "PYTHONPATH": str(code)}, cwd=WORK, capture_output=True, text=True)
    (LOGS / f"gate-{label(step)}.json").write_text(r.stdout + r.stderr)
    print(f"PAKKA_GATE {label(step)}", "passed" if r.returncode == 0 else "NOT passed",
          " ".join((r.stdout or r.stderr[-600:]).split())[:900], flush=True)
    return r.returncode == 0


results = []


def step_and_note(step: dict, what: str) -> dict:
    try:
        r = run_step(step, what)
    except Exception as e:  # nothing may stop the session from ending cleanly
        r = {"step": f"{label(step)}-{what}", "exit": f"{type(e).__name__}: {e}"}
    r["answers"] = answers(OUT / what / label(step))
    results.append(r)
    print("PAKKA_STEP", json.dumps(r), flush=True)
    return r


def to_the_end(step: dict, what: str) -> bool:
    """True when every answer is there. A crash is followed by a new start as long as the last one brought answers."""
    wanted, before = len((jobs / f"{what}.txt").read_text().split()), -1
    while (n := answers(OUT / what / label(step))) < wanted and n > before and hours_used() < SETTINGS["hours"]:
        before = n
        if step_and_note(step, what)["exit"] == 0:
            break
    return answers(OUT / what / label(step)) >= wanted


chosen = steps[0] if not SETTINGS["check"] else None
tried = []
for step in steps if SETTINGS["check"] else []:
    tried.append(step)
    # vLLM counts only if it gets through without a crash; the portable runner may start again
    clean = step_and_note(step, "check")["exit"] == 0 if step["engine"] == "vllm" else to_the_end(step, "check")
    if judge(step) and clean:
        chosen = step
        break
print("PAKKA_CHOICE", label(chosen) if chosen else "none", flush=True)
if chosen:
    to_the_end(chosen, "main")
    for step, what in [(chosen, "extra")] * (jobs / "extra.txt").exists() + [(s, "check") for s in steps if SETTINGS["check"] and s not in tried]:
        if hours_used() < SETTINGS["hours"] - 0.3:  # for information only
            step_and_note(step, what)
            judge(step) if what == "check" else None
print("PAKKA_DONE", json.dumps({"chosen": label(chosen) if chosen else None, "steps": results,
                                "session_hours": round(hours_used(), 3)}), flush=True)
# Always end cleanly, so that Kaggle keeps the answers written so far.
