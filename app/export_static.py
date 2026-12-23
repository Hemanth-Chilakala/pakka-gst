"""Export a self-contained, read-only static demo site from app/demo/.

Usage:
    python -m app.export_static OUT [--demo-dir app/demo]
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from .models import normalize_doc_dict, sanitize_display_name, summarize_bill

STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_DEMO_DIR = Path(__file__).resolve().parent / "demo"


def export_static(out_dir: Path, demo_dir: Path = DEFAULT_DEMO_DIR) -> dict:
    """Write a standalone static site to `out_dir` from stored results in `demo_dir`."""
    demo_dir = Path(demo_dir)
    out_dir = Path(out_dir)
    index_path = demo_dir / "index.json"
    if not index_path.is_file():
        raise FileNotFoundError(f"Demo index not found: {index_path}")

    index = json.loads(index_path.read_text(encoding="utf-8"))
    entries = index.get("bills") or []

    out_dir.mkdir(parents=True, exist_ok=True)
    images_out = out_dir / "images"
    if images_out.exists():
        shutil.rmtree(images_out)
    images_out.mkdir(parents=True, exist_ok=True)

    bills_data = []
    demo_root = demo_dir.resolve()
    for entry in entries:
        bill_id = str(entry["bill_id"])
        res_path = (demo_dir / entry["result"]).resolve()
        img_path = (demo_dir / entry["image"]).resolve()
        if demo_root not in res_path.parents or demo_root not in img_path.parents:
            raise ValueError(f"Demo entry escapes demo_dir: {bill_id}")

        raw_doc = json.loads(res_path.read_text(encoding="utf-8"))
        doc = normalize_doc_dict(raw_doc, default_doc_id=bill_id)

        img_name = img_path.name
        shutil.copy2(img_path, images_out / img_name)

        view = summarize_bill(
            bill_id,
            doc,
            {},
            display_name=sanitize_display_name(entry.get("display_name"), fallback=bill_id),
            processing_state="done",
            image_width=int(entry.get("width") or 0),
            image_height=int(entry.get("height") or 0),
            image_url=f"images/{img_name}",
        )
        bills_data.append(view)

    from .policy_adapter import select_policy_for_mode

    sel = select_policy_for_mode(None, only_proven=True)
    first_policy = next((b.get("policy", "") for b in bills_data if b.get("policy")), "")
    any_simulated = any(b["simulated"] for b in bills_data)
    real_demo_output = (not any_simulated) and any(
        (b.get("meta") or {}).get("source") == "patram_1_5_synthetic_dev" for b in bills_data
    )
    calibrated = any(bool((b.get("meta") or {}).get("policy_certified")) for b in bills_data)
    state_payload = {
        "mode": "static",
        "can_upload": False,
        "any_simulated": any_simulated,
        "real_demo_output": real_demo_output,
        "queue_active": False,
        "policy_note": first_policy or "stored results",
        "calibrated": calibrated,
        "calibration_note": "" if calibrated else "not calibrated",
        "ocr_engines": [],
        "ocr_warning": "",
        "only_proven": sel.only_proven,
        "only_proven_connected": sel.connected,
        "only_proven_note": sel.note,
        "bills": bills_data,
    }

    # Write static assets (relative paths so it works under any subdirectory / GitHub Pages).
    shutil.copy2(STATIC_DIR / "styles.css", out_dir / "styles.css")
    shutil.copy2(STATIC_DIR / "app.js", out_dir / "app.js")

    # Safely serialize JSON for <script> embedding (escape </script> and line separators).
    safe_json = (
        json.dumps(state_payload, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    (out_dir / "demo-data.js").write_text(
        f"window.PAKKA_STATIC_DATA = {safe_json};\n",
        encoding="utf-8",
    )

    index_html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    static_html = (
        index_html.replace('href="/static/styles.css"', 'href="styles.css"')
        .replace(
            '<script src="/static/app.js" defer></script>',
            '<script src="demo-data.js" defer></script>\n  <script src="app.js" defer></script>',
        )
    )
    (out_dir / "index.html").write_text(static_html, encoding="utf-8")
    return state_payload


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m app.export_static",
        description="Write a read-only static demo site from stored demo results.",
    )
    ap.add_argument("out", type=Path, help="Output directory for the static site")
    ap.add_argument("--demo-dir", type=Path, default=DEFAULT_DEMO_DIR, help="Source demo folder (default: app/demo)")
    args = ap.parse_args(argv)

    payload = export_static(args.out, args.demo_dir)
    sim = "simulated" if payload["any_simulated"] else "real model output"
    print(f"Exported static site with {len(payload['bills'])} bills ({sim}) to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
