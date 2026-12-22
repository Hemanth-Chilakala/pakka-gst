"""Download the pinned RapidOCR ONNX models once and verify every SHA-256.

    python -m pakka.signals.download_rapid_models            # to $PAKKA_RAPID_MODELS, default ~/models/rapidocr
    python -m pakka.signals.download_rapid_models --check    # verify existing files without downloading

Safe to run again: files that are already present and match their SHA-256 are skipped.
`pakka.signals.witness_rapid` never downloads models at run time.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODEL_DIR = Path(os.environ.get("PAKKA_RAPID_MODELS", Path.home() / "models" / "rapidocr"))
_BASE = "https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx"


@dataclass(frozen=True)
class ModelSpec:
    filename: str
    url: str
    sha256: str
    licence: str
    size_bytes: int


MODELS: dict[str, ModelSpec] = {
    "det": ModelSpec(
        filename="PP-OCRv6_det_small.onnx",
        url=f"{_BASE}/PP-OCRv6/det/PP-OCRv6_det_small.onnx",
        sha256="090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f",
        licence="Apache-2.0",
        size_bytes=9_929_594,
    ),
    "rec": ModelSpec(
        filename="PP-OCRv6_rec_small.onnx",
        url=f"{_BASE}/PP-OCRv6/rec/PP-OCRv6_rec_small.onnx",
        sha256="6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884",
        licence="Apache-2.0",
        size_bytes=21_234_383,
    ),
    "deva": ModelSpec(
        filename="devanagari_PP-OCRv5_rec_mobile.onnx",
        url=f"{_BASE}/PP-OCRv5/rec/devanagari_PP-OCRv5_rec_mobile.onnx",
        sha256="d6f0a906580e3fa6b324a318718f1f31f268b6ea8ef985f91c2012a37f52c91e",
        licence="Apache-2.0",
        size_bytes=7_940_361,
    ),
    "cls": ModelSpec(
        filename="ch_PP-LCNet_x0_25_textline_ori_cls_mobile.onnx",
        url=f"{_BASE}/PP-OCRv5/cls/ch_PP-LCNet_x0_25_textline_ori_cls_mobile.onnx",
        sha256="54379ae5174d026780215fc748a7f31910dee36818e63d49e17dc598ecc82df7",
        licence="Apache-2.0",
        size_bytes=1_018_508,
    ),
}


class ChecksumError(RuntimeError):
    pass


def file_sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def resolve_model_dir(model_dir: str | os.PathLike | None = None) -> Path:
    if model_dir is not None:
        return Path(model_dir)
    env = os.environ.get("PAKKA_RAPID_MODELS")
    return Path(env) if env else DEFAULT_MODEL_DIR


def model_paths(model_dir: str | os.PathLike | None = None) -> dict[str, Path]:
    root = resolve_model_dir(model_dir)
    return {key: root / spec.filename for key, spec in MODELS.items()}


def models_ready(model_dir: str | os.PathLike | None = None, verify: bool = False) -> bool:
    paths = model_paths(model_dir)
    for key, path in paths.items():
        if not path.is_file():
            return False
        if verify and file_sha256(path) != MODELS[key].sha256:
            return False
    return True


def fetch_model(spec: ModelSpec, target: Path) -> Path:
    if target.is_file() and file_sha256(target) == spec.sha256:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + f".{os.getpid()}.part")
    try:
        with urllib.request.urlopen(spec.url, timeout=180) as resp, open(tmp, "wb") as f:
            shutil.copyfileobj(resp, f, 1 << 20)
        got = file_sha256(tmp)
        if got != spec.sha256:
            raise ChecksumError(f"{spec.url}\n  expected {spec.sha256}\n  got      {got}")
        os.replace(tmp, target)
    except BaseException:
        if tmp.exists():
            tmp.unlink()
        raise
    return target


def download_models(model_dir: str | os.PathLike | None = None) -> dict[str, Path]:
    paths = model_paths(model_dir)
    for key, spec in MODELS.items():
        fetch_model(spec, paths[key])
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", type=Path, default=None, help="Destination directory (default: $PAKKA_RAPID_MODELS or ~/models/rapidocr)")
    ap.add_argument("--check", action="store_true", help="Verify local model files and SHA-256 hashes without downloading")
    args = ap.parse_args(argv)
    root = resolve_model_dir(args.dir)
    if args.check:
        ok = True
        for key, spec in MODELS.items():
            p = root / spec.filename
            if not p.is_file():
                print(f"MISSING  {spec.filename}")
                ok = False
            else:
                got = file_sha256(p)
                if got == spec.sha256:
                    print(f"OK       {spec.filename} ({got[:12]}...)")
                else:
                    print(f"BAD HASH {spec.filename} (got {got[:12]}..., want {spec.sha256[:12]}...)")
                    ok = False
        return 0 if ok else 1
    paths = download_models(root)
    for key, p in paths.items():
        print(f"OK       {p.name} ({p.stat().st_size:,} bytes) -> {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
