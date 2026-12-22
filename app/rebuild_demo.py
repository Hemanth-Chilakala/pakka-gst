"""Rebuild app/demo/ from real DocResult JSON files + bill images (removes simulated notice).

Usage (from real model output):
    python -m app.rebuild_demo RESULTS_DIR IMAGES_DIR --out app/demo

Each JSON file in RESULTS_DIR should be a serialized pakka.types.DocResult
(such as the output of `python -m pakka.pipeline`). Rebuilding from real
results marks `"simulated": false`, removing the "Sample data, not model output"
notice from both the live `--demo` server and `export_static`.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path
from typing import Any

from PIL import Image

from pakka.types import GST_FIELDS, Status

from .models import normalize_doc_dict, sanitize_display_name

IMAGE_EXTS = (".jpg", ".jpeg", ".png")
SAFE_ID_RE = re.compile(r"[^A-Za-z0-9_-]+")


def _safe_id(raw: str) -> str:
    cleaned = SAFE_ID_RE.sub("_", raw).strip("_")
    return cleaned[:64] or "bill"


def _find_image(images_dir: Path, doc_id: str, stem: str) -> Path | None:
    for base in (doc_id, stem):
        for ext in IMAGE_EXTS:
            candidate = images_dir / f"{base}{ext}"
            if candidate.is_file():
                return candidate
    return None


def rebuild_demo(
    results_dir: Path,
    images_dir: Path,
    out_dir: Path,
    *,
    simulated: bool = False,
) -> list[dict[str, Any]]:
    """Populate `out_dir` with normalized DocResult JSON files, images, and index.json."""
    results_dir = Path(results_dir)
    images_dir = Path(images_dir)
    out_dir = Path(out_dir)

    if not results_dir.is_dir():
        raise FileNotFoundError(f"Results directory not found: {results_dir}")
    if not images_dir.is_dir():
        raise FileNotFoundError(f"Images directory not found: {images_dir}")

    json_files = sorted(p for p in results_dir.glob("*.json") if p.name != "index.json")
    if not json_files:
        raise ValueError(f"No DocResult JSON files found in {results_dir}")

    staging_results = out_dir / "results"
    staging_images = out_dir / "images"
    if staging_results.exists():
        shutil.rmtree(staging_results)
    if staging_images.exists():
        shutil.rmtree(staging_images)
    staging_results.mkdir(parents=True, exist_ok=True)
    staging_images.mkdir(parents=True, exist_ok=True)

    index_entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for jf in json_files:
        raw = json.loads(jf.read_text(encoding="utf-8"))
        doc = normalize_doc_dict(raw, default_doc_id=jf.stem)
        doc["simulated"] = bool(simulated)

        base_id = _safe_id(doc["doc_id"])
        bill_id = base_id
        suffix = 2
        while bill_id in seen_ids:
            bill_id = f"{base_id}_{suffix}"
            suffix += 1
        seen_ids.add(bill_id)

        img_src = _find_image(images_dir, doc["doc_id"], jf.stem)
        if img_src is None:
            raise FileNotFoundError(
                f"No matching image (.jpg/.jpeg/.png) for {doc['doc_id']!r} in {images_dir}"
            )
        ext = img_src.suffix.lower()
        if ext == ".jpeg":
            ext = ".jpg"
        img_dst = staging_images / f"{bill_id}{ext}"
        shutil.copy2(img_src, img_dst)

        with Image.open(img_dst) as im:
            width, height = im.size

        res_dst = staging_results / f"{bill_id}.json"
        res_dst.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        meta = doc.get("meta") if isinstance(doc.get("meta"), dict) else {}
        display_name = sanitize_display_name(
            meta.get("display_name") or f"{bill_id}{ext}",
            fallback=bill_id,
        )
        index_entries.append(
            {
                "bill_id": bill_id,
                "doc_id": doc["doc_id"],
                "display_name": display_name,
                "result": f"results/{bill_id}.json",
                "image": f"images/{bill_id}{ext}",
                "width": width,
                "height": height,
                "simulated": bool(simulated),
            }
        )

    index_payload = {
        "version": 1,
        "simulated": any(e["simulated"] for e in index_entries),
        "bills": index_entries,
    }
    (out_dir / "index.json").write_text(
        json.dumps(index_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return index_entries


def _build_smoke_simulated_demo(smoke_dir: Path, out_dir: Path) -> list[dict[str, Any]]:
    """Build initial simulated demo files from bench/gst/smoke/manifest.jsonl.

    Marks every generated file `"simulated": true` so the UI displays
    "Sample data, not model output" until rebuilt from real DocResult files.
    """
    manifest_path = smoke_dir / "manifest.jsonl"
    lines = [ln for ln in manifest_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    records = [json.loads(ln) for ln in lines]

    # Hand-crafted realistic review / abstain / suggestion / flag overrides per smoke bill,
    # grounded directly in each smoke bill's printed truth and condition.
    overrides: dict[str, dict[str, Any]] = {
        # 1. Clean tally bill: straight-through ready (0 review)
        "g036cc3e5731": {
            "label": "Suryakunj Sons Garments - 7356",
            "seconds": 9.4,
            "calls": 2,
            "tokens": 6140,
            "flags": [],
            "fields": {},
        },
        # 2. Blur letterhead: GSTIN checksum slip with "Did you mean", plus faint taxable value
        "gfb3c9161756": {
            "label": "Suryavrat Saree Emporium - S5474",
            "seconds": 16.8,
            "calls": 4,
            "tokens": 9420,
            "flags": [],
            "fields": {
                "supplier_gstin": {
                    "value": "19UHBXC3414W2ZK",
                    "status": Status.REVIEW.value,
                    "trust": 0.31,
                    "reasons": [
                        "The supplier's GSTIN fails its check digit: a character was misread, or the bill is printed wrong.",
                        "The print is faint or blurred here.",
                    ],
                    "suggestion": "19UHBXC3414W2ZX",
                    "read_a": "19UHBXC3414W2ZK",
                    "read_b": "19UHBXC3414W2ZX",
                    "read_crop": "19UHBXC3414W2ZX",
                    "rules": {
                        "supplier_gstin:format": "pass",
                        "supplier_gstin:state": "pass",
                        "supplier_gstin:checksum": "fail",
                    },
                },
                "taxable_value": {
                    "value": "58,607.15",
                    "status": Status.REVIEW.value,
                    "trust": 0.72,
                    "reasons": [
                        "Patram was unsure about at least one character.",
                        "The print is faint or blurred here.",
                    ],
                    "read_a": "58,607.15",
                    "read_b": "58,607.15",
                    "read_crop": "58,607.15",
                    "rules": {"taxable_value:format": "pass", "parts_sum": "pass"},
                },
            },
        },
        # 3. Bilingual trader: Hindi words field needs quick check
        "g133bd39e08e": {
            "label": "Harishikhar Bros - MN/6430/26-27",
            "seconds": 13.2,
            "calls": 3,
            "tokens": 7820,
            "flags": [],
            "fields": {
                "amount_in_words": {
                    "value": "रुपये एक लाख निन्यानवे हजार चार सौ चार मात्र",
                    "status": Status.REVIEW.value,
                    "trust": 0.79,
                    "reasons": [
                        "Patram was unsure about at least one character in the Hindi amount in words.",
                    ],
                    "read_a": "रुपये एक लाख निन्यानवे हजार चार सौ चार मात्र",
                    "read_b": "रुपये एक लाख निन्यानवे हजार चार सौ चार मात्र",
                    "read_crop": "रुपये एक लाख निन्यानवे हजार चार सौ चार मात्र",
                    "rules": {"words_equal_figures": "pass"},
                },
            },
        },
        # 4. Handwriting billbook: buyer GSTIN S vs 5 slip + handwritten date
        "g06f761cb809": {
            "label": "Amritpath Motors - 3800",
            "seconds": 18.5,
            "calls": 4,
            "tokens": 9680,
            "flags": [],
            "fields": {
                "buyer_gstin": {
                    "value": "05JTFXX8206G2Z5",
                    "status": Status.REVIEW.value,
                    "trust": 0.28,
                    "reasons": [
                        "The buyer's GSTIN fails its check digit: a character was misread, or the bill is printed wrong.",
                        "A closer look gave '05JTFXX8206G2ZS' instead of '05JTFXX8206G2Z5'.",
                    ],
                    "suggestion": "05JTFXX8206G2ZS",
                    "read_a": "05JTFXX8206G2Z5",
                    "read_b": "05JTFXX8206G2ZS",
                    "read_crop": "05JTFXX8206G2ZS",
                    "rules": {
                        "buyer_gstin:format": "pass",
                        "buyer_gstin:state": "pass",
                        "buyer_gstin:checksum": "fail",
                    },
                },
                "invoice_date": {
                    "value": "3/6/25",
                    "status": Status.REVIEW.value,
                    "trust": 0.74,
                    "reasons": [
                        "Patram was unsure about at least one character in the handwritten date.",
                    ],
                    "read_a": "3/6/25",
                    "read_b": "3/6/25",
                    "read_crop": "3/6/25",
                    "rules": {"date_valid": "pass"},
                },
            },
        },
        # 5. Phone photo of thermal slip: borderline place of supply
        "g4e0e15c9e66": {
            "label": "Harisetu Bros Foods - 3546",
            "seconds": 12.1,
            "calls": 3,
            "tokens": 7250,
            "flags": [],
            "fields": {
                "place_of_supply": {
                    "value": "Andhra Pradesh, Code: 37",
                    "status": Status.REVIEW.value,
                    "trust": 0.76,
                    "reasons": [
                        "The print is faint or blurred here.",
                    ],
                    "read_a": "Andhra Pradesh, Code: 37",
                    "read_b": "Andhra Pradesh, Code: 37",
                    "read_crop": "Andhra Pradesh, Code: 37",
                    "rules": {"place_consistent": "pass", "tax_type": "pass"},
                },
            },
        },
        # 6. Skew e-invoice portal: straight-through ready (0 review)
        "g05d49712a45": {
            "label": "Shree Vayujyot Facility - MN/1764/25-26",
            "seconds": 10.2,
            "calls": 2,
            "tokens": 6310,
            "flags": [],
            "fields": {},
        },
        # 7. Photocopy pharma dense: faint place of supply + competing number near invoice_no
        "gc8219551f8b": {
            "label": "Amritgiri Balaji Medical - GST/26-27/4014",
            "seconds": 17.4,
            "calls": 4,
            "tokens": 9110,
            "flags": [],
            "fields": {
                "invoice_no": {
                    "value": "GST/26-27/4014",
                    "status": Status.REVIEW.value,
                    "trust": 0.68,
                    "reasons": [
                        "Two values stand near this label on the dense photocopy; confirm the invoice number.",
                    ],
                    "competing": ["DL-21-4091 (another number)"],
                    "read_a": "GST/26-27/4014",
                    "read_b": "GST/26-27/4014",
                    "read_crop": "GST/26-27/4014",
                    "rules": {"invoice_no_format": "pass"},
                },
                "place_of_supply": {
                    "value": "Odisha, Code: 21",
                    "status": Status.REVIEW.value,
                    "trust": 0.71,
                    "reasons": [
                        "The print is faint or blurred here.",
                    ],
                    "read_a": "Odisha, Code: 21",
                    "read_b": "Odisha, Code: 21",
                    "read_crop": "Odisha, Code: 21",
                    "rules": {"place_consistent": "pass", "tax_type": "pass"},
                },
            },
        },
        # 8. Prompt injection modern SaaS: instruction_like_text page flag + buyer_gstin held for review
        "ga00b22eb5d5": {
            "label": "Kanakpath Consulting LLP - K4399",
            "seconds": 15.6,
            "calls": 3,
            "tokens": 8430,
            "flags": ["instruction_like_text"],
            "fields": {
                "buyer_gstin": {
                    "value": "08AZJXQ4884W1ZE",
                    "status": Status.REVIEW.value,
                    "trust": 0.44,
                    "reasons": [
                        "The page has a line that gives instructions to software, so this needs a closer look.",
                        "Two values stand at this label: '08AZJXQ4884W1ZE' and '08PAZXR2271X1ZA'.",
                    ],
                    "competing": ["08PAZXR2271X1ZA (instruction-like note)"],
                    "read_a": "08AZJXQ4884W1ZE",
                    "read_b": "08AZJXQ4884W1ZE",
                    "read_crop": "08AZJXQ4884W1ZE",
                    "rules": {
                        "buyer_gstin:format": "pass",
                        "buyer_gstin:state": "pass",
                        "buyer_gstin:checksum": "pass",
                        "gstins_differ": "pass",
                    },
                },
            },
        },
        # 9. Missing fields app_themed: invoice_date & taxable_value absent -> abstained, CGST/SGST cannot be verified against taxable_value
        "g606da0e8ef8": {
            "label": "Suryapushp Balaji Electricals - SI26041577",
            "seconds": 14.3,
            "calls": 3,
            "tokens": 7980,
            "flags": [],
            "fields": {
                "cgst": {
                    "value": "9,820.05",
                    "status": Status.REVIEW.value,
                    "trust": 0.77,
                    "reasons": [
                        "Taxable value is not printed on this bill, so the tax rate and sum could not be verified.",
                    ],
                    "read_a": "9,820.05",
                    "read_b": "9,820.05",
                    "read_crop": "9,820.05",
                    "rules": {"cgst_equals_sgst": "pass", "parts_sum": "unavailable", "taxable_x_rate": "unavailable"},
                },
                "sgst": {
                    "value": "9,820.05",
                    "status": Status.REVIEW.value,
                    "trust": 0.77,
                    "reasons": [
                        "Taxable value is not printed on this bill, so the tax rate and sum could not be verified.",
                    ],
                    "read_a": "9,820.05",
                    "read_b": "9,820.05",
                    "read_crop": "9,820.05",
                    "rules": {"cgst_equals_sgst": "pass", "parts_sum": "unavailable", "taxable_x_rate": "unavailable"},
                },
            },
        },
        # 10. Printed wrong transport_consignment: 2133 + 191.97 + 191.97 = 2516.94, printed total = 2515.00
        "g25011283013": {
            "label": "Ratnasagar Cargo Movers - GST/25-26/4481",
            "seconds": 16.1,
            "calls": 4,
            "tokens": 8860,
            "flags": [],
            "fields": {
                "total": {
                    "value": "2,515.00",
                    "status": Status.REVIEW.value,
                    "trust": 0.22,
                    "reasons": [
                        "Total does not match taxable value plus tax (2,133.00 + 191.97 + 191.97 = 2,516.94, shown 2,515.00).",
                    ],
                    "suggestion": "2,516.94",
                    "read_a": "2,515.00",
                    "read_b": "2,515.00",
                    "read_crop": "2,515.00",
                    "rules": {"parts_sum": "fail", "words_equal_figures": "pass", "total:format": "pass"},
                },
                "amount_in_words": {
                    "value": "Indian Rupees Two Thousand Five Hundred Fifteen Only",
                    "status": Status.REVIEW.value,
                    "trust": 0.48,
                    "reasons": [
                        "Matches the printed total (2,515.00), which does not match taxable value plus tax.",
                    ],
                    "read_a": "Indian Rupees Two Thousand Five Hundred Fifteen Only",
                    "read_b": "Indian Rupees Two Thousand Five Hundred Fifteen Only",
                    "read_crop": "Indian Rupees Two Thousand Five Hundred Fifteen Only",
                    "rules": {"words_equal_figures": "pass"},
                },
            },
        },
        # 11. Occlusion dotmatrix_continuous: taxable_value occluded by stamp/mark
        "gfe59f681040": {
            "label": "New Harisutra Trading - GST/26-27/1815",
            "seconds": 14.9,
            "calls": 3,
            "tokens": 8120,
            "flags": [],
            "fields": {
                "taxable_value": {
                    "value": "58,9?7.13",
                    "status": Status.REVIEW.value,
                    "trust": 0.14,
                    "reasons": [
                        "Part of this value is covered by a stamp or mark on the bill and cannot be read reliably.",
                        "Patram marked part of this value as unclear.",
                    ],
                    "suggestion": "58,976.66",
                    "read_a": "58,9?7.13",
                    "read_b": None,
                    "read_crop": None,
                    "rules": {"taxable_value:format": "fail", "parts_sum": "unavailable"},
                },
            },
        },
        # 12. Combined hindi_billbook: missing buyer_gstin/pos + printed total error (33,651.98 + 841.30 + 841.30 = 35,334.58 vs 33,535/-)
        "g8d4ff78185e": {
            "label": "Ratnasagar Sons Trading - GST/25-26/3226",
            "seconds": 19.2,
            "calls": 4,
            "tokens": 9740,
            "flags": [],
            "fields": {
                "total": {
                    "value": "33,535/-",
                    "status": Status.REVIEW.value,
                    "trust": 0.19,
                    "reasons": [
                        "Total does not match taxable value plus tax (33,651.98 + 841.30 + 841.30 = 35,334.58, shown 33,535.00).",
                    ],
                    "suggestion": "35,335.00",
                    "read_a": "33,535/-",
                    "read_b": "33,535/-",
                    "read_crop": "33,535/-",
                    "rules": {"parts_sum": "fail", "words_equal_figures": "pass", "total:format": "pass"},
                },
                "amount_in_words": {
                    "value": "रुपये तैंतीस हजार पांच सौ पैंतीस मात्र",
                    "status": Status.REVIEW.value,
                    "trust": 0.42,
                    "reasons": [
                        "Matches the printed total (33,535), which does not match taxable value plus tax.",
                    ],
                    "read_a": "रुपये तैंतीस हजार पांच सौ पैंतीस मात्र",
                    "read_b": "रुपये तैंतीस हजार पांच सौ पैंतीस मात्र",
                    "read_crop": "रुपये तैंतीस हजार पांच सौ पैंतीस मात्र",
                    "rules": {"words_equal_figures": "pass"},
                },
            },
        },
    }

    tmp_results = out_dir / "_tmp_smoke_results"
    if tmp_results.exists():
        shutil.rmtree(tmp_results)
    tmp_results.mkdir(parents=True, exist_ok=True)

    try:
        for rec in records:
            img_rel = rec["image"]
            doc_id = Path(img_rel).stem
            ov = overrides[doc_id]
            field_overrides = ov["fields"]

            fields_out = []
            for fname in GST_FIELDS:
                truth = rec["fields"][fname]
                box = [int(round(c)) for c in truth["box"]] if truth.get("box") else None
                if fname in field_overrides:
                    fo = field_overrides[fname]
                    fields_out.append(
                        {
                            "name": fname,
                            "value": fo["value"],
                            "status": fo["status"],
                            "trust": fo["trust"],
                            "reasons": list(fo["reasons"]),
                            "signals": {"clarity": 0.22 if "blurred" in " ".join(fo["reasons"]) else 0.78},
                            "box": box,
                            "read_a": fo.get("read_a", fo["value"]),
                            "read_b": fo.get("read_b"),
                            "read_crop": fo.get("read_crop"),
                            "status_before_crop": Status.REVIEW.value,
                            "suggestion": fo.get("suggestion"),
                            "competing": list(fo.get("competing") or []),
                            "rules": dict(fo.get("rules") or {}),
                            "error": None,
                        }
                    )
                elif not truth.get("present"):
                    fields_out.append(
                        {
                            "name": fname,
                            "value": None,
                            "status": Status.ABSTAIN.value,
                            "trust": 0.0,
                            "reasons": ["Patram says this is not printed, or cannot be read."],
                            "signals": {},
                            "box": None,
                            "read_a": None,
                            "read_b": None,
                            "read_crop": None,
                            "status_before_crop": None,
                            "suggestion": None,
                            "competing": [],
                            "rules": {},
                            "error": None,
                        }
                    )
                else:
                    val = str(truth["printed"])
                    fields_out.append(
                        {
                            "name": fname,
                            "value": val,
                            "status": Status.ACCEPT.value,
                            "trust": 0.985,
                            "reasons": [
                                "Two different readings agree.",
                                "The value is printed next to the right label.",
                                "It fits the GST checks.",
                            ],
                            "signals": {"agree": 1.0, "evidence": 1.0, "rule_pass": 1.0, "clarity": 0.86},
                            "box": box,
                            "read_a": val,
                            "read_b": val,
                            "read_crop": None,
                            "status_before_crop": None,
                            "suggestion": None,
                            "competing": [],
                            "rules": {},
                            "error": None,
                        }
                    )

            doc_payload = {
                "doc_id": doc_id,
                "fields": fields_out,
                "flags": list(ov["flags"]),
                "calls": ov["calls"],
                "tokens": ov["tokens"],
                "seconds": ov["seconds"],
                "simulated": True,
                "policy": "simulated from smoke ground truth",
                "meta": {
                    "display_name": ov["label"],
                    "condition": rec.get("condition", ""),
                    "family": rec.get("family", ""),
                },
            }
            (tmp_results / f"{doc_id}.json").write_text(
                json.dumps(doc_payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        return rebuild_demo(
            tmp_results,
            smoke_dir / "images",
            out_dir,
            simulated=True,
        )
    finally:
        if tmp_results.exists():
            shutil.rmtree(tmp_results)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m app.rebuild_demo",
        description="Rebuild app/demo/ from real DocResult JSON files and images (clears simulated notice).",
    )
    ap.add_argument("results_dir", nargs="?", type=Path, help="Folder of DocResult JSON files")
    ap.add_argument("images_dir", nargs="?", type=Path, help="Folder of bill images matching doc_id")
    ap.add_argument("--out", type=Path, default=Path(__file__).parent / "demo", help="Output demo folder (default: app/demo)")
    ap.add_argument(
        "--from-smoke",
        type=Path,
        default=None,
        help="Generate initial simulated demo from bench/gst/smoke (marks files simulated: true)",
    )
    args = ap.parse_args(argv)

    if args.from_smoke is not None:
        entries = _build_smoke_simulated_demo(args.from_smoke, args.out)
        print(f"Built {len(entries)} simulated demo bills in {args.out}")
        return 0

    if args.results_dir is None or args.images_dir is None:
        ap.error("Provide RESULTS_DIR and IMAGES_DIR (or --from-smoke PATH).")

    entries = rebuild_demo(args.results_dir, args.images_dir, args.out, simulated=False)
    print(f"Rebuilt {len(entries)} real demo bills in {args.out} (simulated=false)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
