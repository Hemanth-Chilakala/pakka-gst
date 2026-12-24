# Sourced by the jobs on a Pod: libraries and weights, both fetched while the VM still copies the data.
set -eo pipefail
cd /workspace; mkdir -p out
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
export HF_TOKEN="$(tr '\0' '\n' < /proc/1/environ | sed -n 's/^HF_TOKEN=//p')" HF_HUB_DISABLE_PROGRESS_BARS=1 HF_XET_HIGH_PERFORMANCE=1
export TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONPATH=/workspace/code PYTHONWARNINGS=ignore
python3 - <<'P'
# A host with a slow line costs more in waiting than a new Pod.
import json, sys, time, urllib.request
t = time.time()
get = lambda u, n=None: urllib.request.urlopen(urllib.request.Request(u, headers={"Range": f"bytes=0-{n}"} if n else {}), timeout=10)
try:
    files = json.load(get("https://pypi.org/pypi/torch/2.10.0/json"))["urls"]
    url = next(f["url"] for f in files if "cp312-manylinux" in f["filename"] and "x86_64" in f["filename"])
    size, began, r = 0, time.time(), get(url, 300_000_000)
    while (d := r.read(1 << 20)) and time.time() - began < 12:
        size += len(d)
    speed = size / 1e6 / (time.time() - began)
except Exception as e:
    print("network:", type(e).__name__, e)
    sys.exit(9)
print(f"network: {speed:.0f} MB/s from PyPI after {time.time() - t:.0f} s", flush=True)
sys.exit(0 if speed > 25 else 9)
P
python3 -m venv /workspace/venv
. /workspace/venv/bin/activate
pip install -q --timeout 60 --retries 8 uv
export UV_HTTP_TIMEOUT=180 UV_LINK_MODE=hardlink UV_NO_PROGRESS=1
again() { for i in 1 2 3 4; do "$@" && return 0; echo "try $i failed"; sleep 2; done; return 1; }
again uv pip install -q "huggingface_hub==0.36.2" hf_xet
cat > weights.py <<'P'
import time
from huggingface_hub import snapshot_download
t = time.time()
for i in range(5):
    try:
        snapshot_download("bharatgenai/Patram1.5-7B", revision="02bef1fe7f87ee19288aacca852a7314567e3d96", local_dir="/workspace/W")
        break
    except Exception as e:
        print("weights:", type(e).__name__, flush=True)
        if i == 4:
            raise SystemExit(1)
print(f"weights in {time.time() - t:.0f} s", flush=True)
P
python weights.py > weights.log 2>&1 &
weights=$!; unset HF_TOKEN
again uv pip install -q torch==2.10.0 torchvision==0.25.0 transformers==4.57.6 peft==0.22.0 accelerate==1.16.0 safetensors==0.8.0 einops==0.8.2 pillow==13.0.0 numpy==2.5.5
echo "libraries after $SECONDS s"
wait $weights || { cat weights.log; exit 1; }
cat weights.log
until [ -e DATA ]; do sleep 1; done
python -c "import torch, transformers, peft; print('torch', torch.__version__, 'transformers', transformers.__version__, 'peft', peft.__version__, torch.cuda.is_bf16_supported())"
