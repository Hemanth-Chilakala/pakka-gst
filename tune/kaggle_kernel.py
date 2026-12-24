"""Runs inside a private Kaggle session (2 x T4, no internet): answers the attached requests with the original model and the attached adapters."""
import hashlib, json, os, subprocess, sys, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

START, HOURS = time.time(), float("__HOURS__")
INPUT, WORK, OUT = Path("/kaggle/input"), Path("/tmp/pakka"), Path("/kaggle/working/out")
gpus = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True).stdout.splitlines()
print("PAKKA_GPU", gpus, flush=True)
if len(gpus) < 2:
    print("PAKKA_FAIL needs two GPUs", flush=True)
    sys.exit(3)
WORK.mkdir(parents=True, exist_ok=True)
for z in INPUT.rglob("*.zip"):
    if z.stem in ("box", "images"):
        with zipfile.ZipFile(z) as f:
            f.extractall(WORK / z.stem)


def find(pattern):
    hits = [p for root in (WORK, INPUT) for p in sorted(root.rglob(pattern))]
    if not hits:
        print("PAKKA_FAIL", pattern, "is not attached", flush=True)
        sys.exit(3)
    return hits[0]


def fetch(source, target, chunk=32 << 20):
    parts = []
    for f in (p for p in source.rglob("*") if p.is_file()):
        out = target / f.relative_to(source)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "wb") as h:
            h.truncate(f.stat().st_size)
        parts += [(f, out, at) for at in range(0, f.stat().st_size, chunk)]

    def copy(part):
        f, out, at = part
        with open(f, "rb", buffering=0) as s, open(out, "r+b", buffering=0) as d:
            s.seek(at), d.seek(at)
            left = chunk
            while left and (data := s.read(min(left, 4 << 20))):
                d.write(data)
                left -= len(data)

    with ThreadPoolExecutor(48) as pool:
        list(pool.map(copy, parts))
    print(f"PAKKA_COPY {target} {time.time() - START:.0f} s", flush=True)
    return target


code = find("tune/engine.py").parents[1]
jobs = WORK / "jobs"
jobs.mkdir(exist_ok=True)
(jobs / "requests").symlink_to(find("requests"))
(jobs / "images").symlink_to(find("*.png").parent)
adapters = [p.parent for p in sorted((code / "adapters").glob("*/adapter_model.safetensors"))]
print("PAKKA_ADAPTERS", [a.name for a in adapters], flush=True)
# The files that are really loaded must be those that were sent; the revision alone names only the weights.
sent, got = json.loads((code / "adapters.json").read_text()), {}
for a in adapters:
    weights_sha, config_sha = (hashlib.sha256((a / f).read_bytes()).hexdigest() for f in ("adapter_model.safetensors", "adapter_config.json"))
    revision = next((r for r in sent if r.endswith(f"+{a.name}-{weights_sha[:12]}")), a.name)
    got[revision] = {"name": a.name, "sha256": weights_sha, "config_sha256": config_sha}
if got != sent:
    print("PAKKA_FAIL adapters are not the ones that were sent", json.dumps(got), flush=True)
    sys.exit(3)
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "adapters.json").write_text(json.dumps(got, indent=1))
wheels = [str(p) for p in find("transformers-4.57.6*.whl").parent.glob("*.whl")]
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-index", "--no-deps", "--target", "/tmp/site", *wheels], check=True)
weights = fetch(find("model.safetensors.index.json").parent, Path("/tmp/weights"))
env = {**os.environ, "HF_HUB_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false", "HF_MODULES_CACHE": "/tmp/hf_modules", "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
       "PYTHONPATH": f"{code}:/tmp/site"}
cmd = [sys.executable, "-u", "-m", "tune.engine", "--jobs", str(jobs), "--model", str(weights), "--out", str(OUT), "--device", "cuda", "--dtype", "fp16"]
for a in adapters:
    cmd += ["--adapter", str(a)]
for _ in range(2):                                        # a second start goes on where a crash stopped
    left = HOURS - (time.time() - START) / 3600
    r = subprocess.run([*cmd, "--hours", str(max(left, 0.01))], env=env, cwd=WORK, timeout=max(left, 0.01) * 3600 + 900)
    print("PAKKA_STEP", r.returncode, flush=True)
    if r.returncode == 0:
        break
print("PAKKA_DONE", json.dumps({"hours": round((time.time() - START) / 3600, 3)}), flush=True)
