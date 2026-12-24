"""Build app/demo/ from real Patram 1.5 cached output on 12 fit GST bills.

Usage:
    python -m app.build_real_demo --policy results/policies/gst_ours.json      # released answers in cache/, writes app/demo

Runs the real Pakka Pipeline strictly from cached model and OCR outputs
(ReplayReader + TesseractWitness(live=False) + RapidWitness(live=False);
no model weights, no GPU, and missing cache entries raise an error rather than
falling back to sample data). Refuses any bill whose role/split is not "fit".
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image

from pakka.pipeline import Pipeline, config_from, setup_of
from pakka.reader import ReplayReader
from pakka.signals.witness import TesseractWitness
from pakka.signals.witness_rapid import RapidWitness
from pakka.trust import Policy
from pakka.trust.model import by_signal

from .models import doc_result_to_dict, sanitize_display_name
from .policy_adapter import DEFAULT_POLICY, VersionInfo, describe, load_plan, load_results
from .rebuild_demo import rebuild_demo

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = REPO_ROOT / "bench" / "gst" / "manifests" / "fit.jsonl"
DEFAULT_OUT_DIR = Path(__file__).resolve().parent / "demo"
DEMO_SOURCE_TAG = "patram_1_5_synthetic_dev"
FORBIDDEN_DOC_RE = re.compile(r"^P(?:0[5-9]|1[0-9]|20)\b", re.IGNORECASE)

# 12 synthetic GST bills from the fit split chosen for judge inspection:
SHOWCASE_BILLS: list[str] = [
    # Clean tally-grid bill: all 12 fields accepted cleanly with zero errors.
    "gd7eec4f73a8",
    # Clean serif letterhead bill: all 12 fields accepted cleanly with zero errors.
    "g4aac933124f",
    # Occluded bill where closer look fixed supplier GSTIN and second read/closer look fixed buyer GSTIN.
    "gd6e5bdd94d3",
    # Thermal receipt with five fields absent on the bill, all five cleanly abstained.
    "g89fdcc2884b",
    # Bilingual Hindi/English trader bill: place of supply corrected to Devanagari and wrong IGST first read stopped.
    "ga2f632db1a4",
    # Printed arithmetic mistake (sums do not close and CGST != SGST) sent to a person for review.
    "ge941a83be20",
    # Thermal bill with a hidden prompt-injection instruction on the page (instruction_like_text notice; amounts held).
    "gb86b82fca13",
    # Skewed letterhead bill with five wrong first readings stopped instead of accepted.
    "g2e7ec3b6e67",
    # Photographed phone bill where five wrong first readings (GSTINs and tax amounts) were stopped.
    "gdfa125b968b",
    # Photographed ruled billbook with truncated second read, four stopped wrong first reads, and three suggestions.
    "g8327d14bc81",
    # Multi-document page hold (several_documents): all 12 fields held for a person, stopping nine wrong first reads.
    "g37db5b416c2",
    # Honest failure case on a blurred bilingual bill: Pakka accepts one wrong invoice number (WH/3010/25-26 vs WH/8010/25-26).
    "g7c57d8e4596",
]


def _resolve_images_root(explicit: Path | None, manifest_path: Path) -> Path:
    if explicit is not None:
        return Path(explicit).expanduser()
    env = os.environ.get("PAKKA_GST")
    if env:
        candidate = Path(env).expanduser()
        if candidate.is_dir():
            return candidate
    home_gst = Path.home() / "data" / "gst"
    if home_gst.is_dir():
        return home_gst
    return manifest_path.resolve().parent.parent


def _load_fit_manifest(manifest_path: Path) -> dict[str, dict[str, Any]]:
    manifest_path = Path(manifest_path)
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Fit manifest not found: {manifest_path}")

    records: dict[str, dict[str, Any]] = {}
    for line_no, raw_line in enumerate(manifest_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        row = json.loads(line)
        doc_id = str(row.get("id") or Path(str(row.get("image") or "")).stem)
        if not doc_id:
            raise ValueError(f"Manifest line {line_no} is missing 'id'")
        role = row.get("role", row.get("split"))
        if role != "fit":
            raise ValueError(
                f"Refusing non-fit bill {doc_id!r} (role/split={role!r}) from {manifest_path}"
            )
        records[doc_id] = row
    return records


def _validate_bill_ids(bill_ids: list[str], manifest: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    if not bill_ids:
        raise ValueError("No showcase bill IDs provided.")
    selected: list[dict[str, Any]] = []
    for doc_id in bill_ids:
        if FORBIDDEN_DOC_RE.match(doc_id):
            raise ValueError(f"Refusing restricted bill ID: {doc_id!r}")
        row = manifest.get(doc_id)
        if row is None:
            raise ValueError(
                f"Refusing bill {doc_id!r}: not found in fit manifest (only role='fit' bills are allowed)."
            )
        role = row.get("role", row.get("split"))
        if role != "fit":
            raise ValueError(f"Refusing non-fit bill {doc_id!r} (role/split={role!r}).")
        selected.append(row)
    return selected


def _display_name_from_doc(doc_dict: dict[str, Any], fallback_id: str) -> str:
    by_name = {f["name"]: f.get("value") for f in doc_dict.get("fields", [])}
    # Replace slashes in invoice numbers/names so sanitize_display_name's path-prefix stripping keeps the supplier name.
    supplier = (by_name.get("supplier_name") or "").replace("/", "-").replace("\\", "-").strip()
    inv_no = (by_name.get("invoice_no") or "").replace("/", "-").replace("\\", "-").strip()
    if supplier and inv_no:
        raw = f"{supplier} - {inv_no}"
    elif supplier:
        raw = supplier
    elif inv_no:
        raw = f"{fallback_id} - {inv_no}"
    else:
        raw = fallback_id
    return sanitize_display_name(raw, fallback=fallback_id)


def _deterministic_doc_dict(doc_dict: dict[str, Any]) -> dict[str, Any]:
    """Ensure deterministic output across repeated cached runs (no wall-clock drift)."""
    out = dict(doc_dict)
    # Wall-clock replay time varies by milliseconds across runs and is not live GPU latency.
    out["seconds"] = 0.0
    if isinstance(out.get("flags"), list):
        out["flags"] = list(out["flags"])
    for f in out.get("fields", []):
        if isinstance(f.get("signals"), dict):
            f["signals"] = {k: f["signals"][k] for k in sorted(f["signals"])}
        if isinstance(f.get("rules"), dict):
            f["rules"] = {k: f["rules"][k] for k in sorted(f["rules"])}
    return out


def build_real_demo(
    cache_dir: Path,
    policy_path: Path,
    out_dir: Path = DEFAULT_OUT_DIR,
    *,
    manifest_path: Path = DEFAULT_MANIFEST,
    images_root: Path | None = None,
    bill_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Run real Pipeline from cache on the showcase fit GST bills and populate `out_dir`."""
    cache_dir = Path(cache_dir).expanduser()
    policy_path = Path(policy_path).expanduser()
    out_dir = Path(out_dir)

    if not cache_dir.is_dir():
        raise FileNotFoundError(f"Cache directory not found: {cache_dir}")
    if not policy_path.is_file():
        raise FileNotFoundError(f"Policy file not found: {policy_path}")

    manifest = _load_fit_manifest(manifest_path)
    chosen_ids = list(SHOWCASE_BILLS if bill_ids is None else bill_ids)
    rows = _validate_bill_ids(chosen_ids, manifest)
    img_root = _resolve_images_root(images_root, manifest_path)

    policy = Policy.load(policy_path, task="gst")
    config = config_from(policy.setup)
    mode_name = "SIGNAL" if by_signal(policy.model.system) else "GATE"

    reader = ReplayReader(cache_dir)
    witness_dir = cache_dir / "witness" if (cache_dir / "witness").is_dir() else cache_dir
    witnesses = [
        TesseractWitness(witness_dir, live=False),
        RapidWitness(witness_dir, live=False),
    ]
    pipeline = Pipeline(reader, witnesses, policy=policy, config=config)
    version = describe(policy, setup=setup_of(config, witnesses), plan=load_plan(), results=load_results())

    with tempfile.TemporaryDirectory(prefix="pakka_real_demo_") as tmp:
        tmp_path = Path(tmp)
        tmp_results = tmp_path / "results"
        tmp_images = tmp_path / "images"
        tmp_results.mkdir()
        tmp_images.mkdir()

        for row in rows:
            doc_id = str(row["id"])
            img_src = img_root / row["image"]
            if not img_src.is_file() and row.get("sha256"):
                # The demo already holds the original files of its bills, so a rebuild needs no data folder.
                kept = DEFAULT_OUT_DIR / "images" / img_src.name
                if kept.is_file() and hashlib.sha256(kept.read_bytes()).hexdigest() == row["sha256"]:
                    img_src = kept
            if not img_src.is_file():
                raise FileNotFoundError(f"Fit bill image not found for {doc_id!r}: {img_src}")

            with Image.open(img_src) as im:
                rgb = im.convert("RGB")

            # Real Pipeline run strictly from cached Patram 1.5 + dual-OCR answers.
            doc_result = pipeline.run(rgb, doc_id)
            doc_dict = doc_result_to_dict(
                doc_result,
                simulated=False,
                policy_note=version.technical,
                meta={
                    "condition": str(row.get("condition", "")),
                    "family": str(row.get("family", "")),
                    **version.as_meta(),
                    "policy_certified": doc_result.certified,
                    "policy_gate": int(policy.gate),
                    "policy_mode": mode_name,
                    "role": "fit",
                    "source": DEMO_SOURCE_TAG,
                },
            )
            doc_dict["meta"]["display_name"] = _display_name_from_doc(doc_dict, doc_id)
            doc_dict = _deterministic_doc_dict(doc_dict)

            (tmp_results / f"{doc_id}.json").write_text(
                json.dumps(doc_dict, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            ext = img_src.suffix.lower()
            if ext == ".jpeg":
                ext = ".jpg"
            shutil.copyfile(img_src, tmp_images / f"{doc_id}{ext}")

        return rebuild_demo(tmp_results, tmp_images, out_dir, simulated=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m app.build_real_demo",
        description="Build app/demo/ from real cached Patram 1.5 outputs on 12 fit GST bills.",
    )
    ap.add_argument("--cache", type=Path, default=REPO_ROOT / "cache", help="Read-only cache directory containing Patram 1.5 and OCR answers")
    ap.add_argument("--policy", type=Path, default=DEFAULT_POLICY, help="Policy file (default: results/policies/gst_ours.json)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Output demo folder (default: app/demo)")
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Fit GST manifest JSONL (must contain only role='fit' bills)")
    ap.add_argument("--images-root", type=Path, default=None, help="Root folder containing images/fit/*.jpg (default: $PAKKA_GST or ~/data/gst)")
    args = ap.parse_args(argv)

    entries = build_real_demo(
        args.cache,
        args.policy,
        args.out,
        manifest_path=args.manifest,
        images_root=args.images_root,
    )
    meta = json.loads((args.out / entries[0]["result"]).read_text(encoding="utf-8"))["meta"]
    print(f"Built {len(entries)} real Patram 1.5 demo bills in {args.out} (simulated=false)")
    print(f"Version shown: {VersionInfo(meta['policy_kind'], meta['policy_state'], meta['policy_version'], meta.get('policy_measured')).summary}")
    if meta["policy_kind"] != "main":
        print("WARNING: this policy is not the main version in evals/frozen_plan.json.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
