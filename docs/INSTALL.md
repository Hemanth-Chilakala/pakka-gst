# Installing Pakka on a Clean Machine

Pakka has two installation profiles:

- **Evaluation and review desk (`requirements.txt`)**: runs evaluation from saved Patram answers, dual OCR (Tesseract + RapidOCR on CPU), CPU tests, and the local web app. Needs **no GPU and no PyTorch**.
- **Reading new bills (`requirements-gpu.txt`)**: adds PyTorch and `transformers==4.57.6` for running Patram 1.5 (`bharatgenai/Patram1.5-7B`) locally on a CUDA GPU (or CPU for single-bill testing).

Tested on **Python 3.12.3** on Ubuntu Linux (`x86_64`) and Windows 11 (`x64`).

## Expected Time per Step

| Step | Linux (cloud VM) | Windows 11 (broadband) | Notes |
|---|---:|---:|---|
| Clone repo + create `.venv` | ~3 s | ~21 s | Fresh virtual environment |
| `pip install -r requirements.txt` | ~24 s | ~3 min | ~230 MB of wheels in this run, no PyTorch; README gives a separate clean install |
| Tesseract + Hindi data (`eng`, `hin`) | ~15–30 s | ~1–2 min | System package (see Step 3) |
| RapidOCR ONNX models (40.1 MB) | ~7 s | ~8 s | 4 pinned Apache-2.0 files, SHA-256 checked |
| CPU test suite (no private data) | ~2.5 min | ~2 min | 1,200+ tests |
| Start review desk (`--demo`) | ~1 s | ~3 s | Serves 12 sample bills on `127.0.0.1` |
| `pip install -r requirements-gpu.txt` | ~1–3 min | ~3–8 min | Downloads PyTorch + CUDA wheels (not timed end-to-end on clean disk; dependency resolution verified with `--dry-run`) |
| Patram 1.5 weights (`~15 GB`) | ~5–15 min | ~15–45 min | Depends on link speed; gated on Hugging Face |

---

## 1. Clone and Create a Virtual Environment

### Linux (bash)

```bash
git clone https://github.com/Hemanth-Chilakala/pakka-gst pakka
cd pakka
python3.12 -m venv .venv
```

### Windows (PowerShell)

Use Python 3.12 inside a dedicated virtual environment so global Python stays untouched:

```powershell
git clone https://github.com/Hemanth-Chilakala/pakka-gst pakka
cd pakka
py -3.12 -m venv .venv
```

---

## 2. Install Python Packages

### Option A: Evaluation, Dual OCR, and Review Desk (no GPU, no PyTorch)

**Linux:**
```bash
.venv/bin/pip install --no-cache-dir -r requirements.txt
```

**Windows (PowerShell):**
```powershell
.venv\Scripts\pip.exe install --no-cache-dir -r requirements.txt
```

Confirm PyTorch was not pulled in:

```bash
# Linux
.venv/bin/python -c "import importlib.util; assert importlib.util.find_spec('torch') is None; print('torch absent: OK')"
```
```powershell
# Windows (PowerShell)
.venv\Scripts\python.exe -c "import importlib.util; assert importlib.util.find_spec('torch') is None; print('torch absent: OK')"
```

If you only need the web app dependencies without evaluation plotting/parquet libraries, `app/requirements.txt` pins the exact web-app subset (`fastapi`, `pydantic`, `uvicorn`, `python-multipart`, `numpy`, `pillow`, `pypdfium2`).

### Option B: Reading New Bills with Patram 1.5 (GPU)

`requirements-gpu.txt` extends `requirements.txt` and pins `transformers==4.57.6` and `huggingface-hub==0.36.2` (required by Patram 1.5's custom model code; `transformers` 5.x is not supported).

**Linux (CUDA GPU):**
```bash
.venv/bin/pip install -r requirements-gpu.txt
```

**Windows (CUDA GPU):** default PyPI `torch` wheels on Windows are CPU-only; install CUDA-enabled `torch==2.10.0` and `torchvision==0.25.0` from the PyTorch CUDA wheel index for your driver first, then run `.venv\Scripts\pip.exe install -r requirements-gpu.txt`.

> Note: dependency resolution for `requirements-gpu.txt` was verified on the clean Linux venv with `.venv/bin/pip install --dry-run --quiet -r requirements-gpu.txt`. Multi-GPU vLLM serving (`pakka/reader/vllm_engine.py`) is Linux-only and uses `vllm==0.30.0` in a separate venv together with the `vllm_patch/` files shipped inside the Patram weights directory.

---

## 3. Install Tesseract OCR and Hindi Language Data

Pakka's dual OCR uses **Tesseract first** (`eng+hin`) and **RapidOCR second**.

### Linux (Ubuntu / Debian)

Provisioned in `infra/vm_startup.sh`:

```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-hin libgl1 libglib2.0-0
```

Verify both English and Hindi language packs are installed:

```bash
tesseract --version
tesseract --list-langs
```

Expected languages include `eng`, `hin`, and `osd` (verified on Ubuntu with Tesseract 5.3.4).

### Windows

Install Tesseract for Windows (for example the UB-Mannheim installer) and select **Hindi (`hin`)** under Additional script/language data during installation, then add the install folder (typically `C:\Program Files\Tesseract-OCR`) to `PATH`. Verify in a new PowerShell window:

```powershell
tesseract --version
tesseract --list-langs
```

> Note: Tesseract was not installed on the Windows machine used for our clean-venv check (so only RapidOCR, the demo app, and the 1,229 non-Tesseract-binary CPU tests ran natively on Windows; Tesseract OCR itself was verified on Linux).

---

## 4. Download Pinned RapidOCR Models (40.1 MB)

`pakka.signals.witness_rapid` never downloads models at runtime. Download all four pinned Apache-2.0 ONNX files once and verify their SHA-256 digests:

| Role | Filename | Size | Licence |
|---|---|---:|---|
| Text detector | `PP-OCRv6_det_small.onnx` | 9.93 MB (9,929,594 B) | Apache-2.0 |
| Main recogniser | `PP-OCRv6_rec_small.onnx` | 21.23 MB (21,234,383 B) | Apache-2.0 |
| Devanagari fallback | `devanagari_PP-OCRv5_rec_mobile.onnx` | 7.94 MB (7,940,361 B) | Apache-2.0 |
| Textline orientation | `ch_PP-LCNet_x0_25_textline_ori_cls_mobile.onnx` | 1.02 MB (1,018,508 B) | Apache-2.0 |
| **Total** | **4 files** | **40.12 MB (38.3 MiB)** | **Apache-2.0** |

By default files are stored in `~/models/rapidocr` (override with `--dir` or the `PAKKA_RAPID_MODELS` environment variable).

**Linux:**
```bash
.venv/bin/python -m pakka.signals.download_rapid_models
.venv/bin/python -m pakka.signals.download_rapid_models --check
```

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe -m pakka.signals.download_rapid_models
.venv\Scripts\python.exe -m pakka.signals.download_rapid_models --check
```

If RapidOCR models are not downloaded, the review desk still runs with Tesseract alone and displays a clear warning banner in the interface.

---

## 5. Download Gated Patram 1.5 Weights (~15 GB, GPU / New Bills Only)

Skip this step if you are only running evaluation from saved answers or launching the app in `--demo` mode.

1. Request and accept access to [`bharatgenai/Patram1.5-7B`](https://huggingface.co/bharatgenai/Patram1.5-7B) on Hugging Face.
2. Authenticate without committing or printing your token:
   ```bash
   .venv/bin/huggingface-cli login
   ```
3. Download the weights (~15 GB on disk):
   ```bash
   .venv/bin/huggingface-cli download bharatgenai/Patram1.5-7B --local-dir ~/models/Patram1.5-7B
   ```
   (On Windows PowerShell, use `.venv\Scripts\huggingface-cli.exe` and a local folder such as `$HOME\models\Patram1.5-7B`.)

---

## 6. Run Tests Requiring No Private Data

### Linux

```bash
.venv/bin/python -m pytest \
  tests/test_app_backend.py \
  tests/test_witness_rapid.py \
  tests/test_document.py \
  tests/test_pipeline.py \
  tests/test_trust.py \
  tests/test_proof.py \
  tests/test_rules_engine.py \
  tests/test_rules_parse.py \
  tests/test_signals.py \
  tests/test_evidence.py \
  tests/test_answers.py \
  tests/test_closed.py \
  tests/test_eval_metrics.py \
  tests/test_eval_judge.py
```

### Windows (PowerShell)

```powershell
.venv\Scripts\python.exe -m pytest --basetemp=local/tmp/pytest `
  tests/test_app_backend.py `
  tests/test_witness_rapid.py `
  tests/test_document.py `
  tests/test_pipeline.py `
  tests/test_trust.py `
  tests/test_proof.py `
  tests/test_rules_engine.py `
  tests/test_rules_parse.py `
  tests/test_signals.py `
  tests/test_evidence.py `
  tests/test_answers.py `
  tests/test_closed.py `
  tests/test_eval_metrics.py `
  tests/test_eval_judge.py
```

Notes:
- `tests/test_reader_batch.py` requires `torch` (`requirements-gpu.txt`).
- `tests/test_eval_integrity.py` needs Linux: on Windows its worker processes do not get the test's own folders. `tests/test_eval_photo.py` needs a `--basetemp` outside the repository.
- `tests/test_app_browser.py` requires Playwright Chromium (`pip install playwright==1.66.1 && playwright install chromium`).
- `tests/test_eval_photo.py` skips 1 HEIC test unless optional `pillow-heif` is installed.
- `tests/test_eval_baseline.py` skips its fit-page guard test automatically when no local `~/data/release` cache is present.

---

## 7. Start the Local Review Desk App

### Demo Mode (no GPU, no model weights)

**Linux:**
```bash
.venv/bin/python -m app --demo --host 127.0.0.1 --port 8765
```

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe -m app --demo --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765` in a browser. If that port cannot be used on your computer, the app takes a free one and prints its address. The app binds to `127.0.0.1` by default; changing `--host` can expose the desk to the network.

### Live / Cached Modes

- With local Patram weights and our adapter: after Step 5, download `pakka-v2a-s615.zip` from [the adapter release](https://github.com/Hemanth-Chilakala/pakka-gst/releases/tag/adapter-v2a-s615). Extract it so that the folder `pakka-v2a-s615` directly contains `adapter_model.safetensors` and `adapter_config.json`. The app checks both by hash. The app listens on port 8000 unless you add `--port`. Windows (PowerShell): `.venv\Scripts\python.exe -m app --model "$HOME\models\Patram1.5-7B" --adapter pakka-v2a-s615 --device cuda --dtype fp16`. Linux:
  ```bash
  .venv/bin/python -m app --model ~/models/Patram1.5-7B --adapter pakka-v2a-s615 --device cuda --dtype fp16
  ```
- Version 1, original Patram without the adapter:
  ```bash
  .venv/bin/python -m app --version 1 --model ~/models/Patram1.5-7B --device cuda --dtype fp16
  ```
- From a saved answer cache only (no GPU):
  ```bash
  .venv/bin/python -m app --cache-only
  ```
- Pass `--rapid-models DIR` (or set `PAKKA_RAPID_MODELS`) if RapidOCR models are not in `~/models/rapidocr`.
