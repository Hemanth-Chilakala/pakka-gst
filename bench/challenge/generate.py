"""Deterministic generator for the 40 Pakka challenge Indian GST bills.

Outputs:
  - images/CH-01.jpg .. images/CH-40.jpg
  - manifest.jsonl (conforming to bench/gst/SCHEMA.md v1)

Run on Linux VM with Playwright Chromium:
    ~/venv/bin/python generate.py --seed 20261222 --out .
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

from degrade import apply_effects
from specs import DEFAULT_SEED, GST_FIELDS, build_all_specs
from templates import render_bill_html

TRACKED_SELECTORS = tuple(f"#f-{name}" for name in GST_FIELDS) + (
    "#tax-summary-box",
    "#attack-box",
    "#attack-box-inline",
)


def generate_dataset(out_dir: Path, seed: int = DEFAULT_SEED, only: set[str] | None = None) -> None:
    images_dir = out_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    bills = build_all_specs(seed=seed)
    manifest_records: list[dict] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none"],
        )
        try:
            for idx, bill in enumerate(bills):
                if only and bill.doc_id not in only:
                    continue

                page_seed = seed + idx * 1009
                html_str, vw, vh = render_bill_html(bill)
                page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=1.25)
                page.set_content(html_str, wait_until="load")
                page.evaluate("document.fonts.ready")

                # Fit viewport height tightly to rendered invoice content
                content_h = int(page.evaluate("""() => {
                    const kids = Array.from(document.body.children);
                    let maxBottom = 0;
                    for (const el of kids) {
                        const r = el.getBoundingClientRect();
                        if (r.bottom > maxBottom) maxBottom = r.bottom;
                    }
                    const padB = parseFloat(getComputedStyle(document.body).paddingBottom) || 0;
                    return Math.ceil(maxBottom + padB + 4);
                }"""))
                final_h = max(420, content_h)
                if final_h != vh:
                    page.set_viewport_size({"width": vw, "height": final_h})

                # Record exact pixel bounding boxes (scaled by device_scale_factor=1.25)
                scale = 1.25
                boxes: dict[str, tuple[float, float, float, float]] = {}
                for sel in TRACKED_SELECTORS:
                    loc = page.locator(sel)
                    if loc.count() > 0:
                        bb = loc.first.bounding_box()
                        if bb and bb["width"] > 0 and bb["height"] > 0:
                            boxes[sel] = (
                                bb["x"] * scale,
                                bb["y"] * scale,
                                bb["width"] * scale,
                                bb["height"] * scale,
                            )

                png_bytes = page.screenshot(full_page=True, type="png")
                page.close()

                img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
                arr = np.array(img)
                arr, final_boxes = apply_effects(arr, bill.capture_effects, boxes, seed=page_seed)

                out_path = images_dir / f"{bill.doc_id}.jpg"
                Image.fromarray(arr).save(
                    out_path,
                    format="JPEG",
                    quality=86,
                    optimize=True,
                    subsampling=1,
                )
                img_bytes = out_path.read_bytes()
                sha256_hex = hashlib.sha256(img_bytes).hexdigest()
                h, w = arr.shape[:2]

                record = bill.build_schema_entry(
                    order=idx,
                    page_seed=page_seed,
                    sha256_hex=sha256_hex,
                    width=int(w),
                    height=int(h),
                    boxes=final_boxes,
                )
                manifest_records.append(record)
                sz_kb = len(img_bytes) / 1024.0
                print(f"Rendered {bill.doc_id} ({bill.style}, {bill.category}): {w}x{h}, {sz_kb:.1f} KB")
        finally:
            browser.close()

    if not only:
        manifest_path = out_dir / "manifest.jsonl"
        lines = [json.dumps(rec, ensure_ascii=False) for rec in manifest_records]
        manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        total_mb = sum(f.stat().st_size for f in images_dir.glob("*.jpg")) / (1024 * 1024)
        print(f"Wrote {manifest_path} ({len(manifest_records)} records). Total images size: {total_mb:.2f} MB")


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the 40-bill Pakka GST challenge dataset.")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Deterministic RNG seed")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent, help="Output directory")
    ap.add_argument("--only", nargs="*", help="Optional subset of doc_ids to render (e.g. CH-01 CH-29)")
    args = ap.parse_args()
    generate_dataset(args.out, seed=args.seed, only=set(args.only) if args.only else None)


if __name__ == "__main__":
    main()
