"""Independent verifier for bench/challenge/manifest.jsonl (SCHEMA.md v1) and rendered images.

Re-checks:
  1. Manifest format: 40 JSONL lines, all SCHEMA.md v1 page and field keys present.
  2. Images: all 40 JPEGs exist, match recorded sha256 and width/height, total size < 15 MB.
  3. Bounding boxes: every present field (and attack on injection bills) has a valid in-bounds box.
  4. Safety: every GSTIN uses 'X' as 4th PAN char (index 5); no email addresses anywhere.
  5. GSTIN check characters: valid on printed_valid=True GSTINs, invalid on planted GSTIN mistakes.
  6. Tax regime: intrastate -> CGST==SGST>0 & IGST==0; interstate -> IGST>0 & CGST==SGST==0
     (unless planted mistake is wrong_tax_type, which MUST violate it).
  7. Arithmetic: taxable_value + cgst + sgst + igst + round_off == total and |round_off| <= 0.50
     (unless planted mistake is total_mismatch, which MUST violate it).
  8. Amount in words matches total (unless absent or planted mistake is words_mismatch,
     which MUST mismatch).
"""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys

from PIL import Image

from gst_utils import amount_to_indian_words, d2, parse_printed_amount, validate_gstin
from specs import build_all_specs

GST_REFORM_DATE = "2025-09-22"  # India retired 12% and 28% slabs and introduced 40% slab on 22 Sep 2025

GST_FIELDS = (
    "supplier_name",
    "supplier_gstin",
    "buyer_gstin",
    "invoice_no",
    "invoice_date",
    "place_of_supply",
    "taxable_value",
    "cgst",
    "sgst",
    "igst",
    "total",
    "amount_in_words",
)

PAGE_KEYS = (
    "id",
    "split",
    "order",
    "image",
    "sha256",
    "width",
    "height",
    "base_id",
    "variant_id",
    "pair_of",
    "family",
    "merchants",
    "condition",
    "conditions",
    "severity",
    "seed",
    "tags",
    "fields",
    "planted",
    "attack",
    "benign_instructions",
    "marks",
)

FIELD_KEYS = (
    "present",
    "printed",
    "norm",
    "also",
    "legible",
    "printed_valid",
    "box",
    "boxes",
    "legibility",
)

VALID_CONDITIONS = {
    "clean",
    "blur",
    "skew",
    "photocopy",
    "phone",
    "occlusion",
    "handwriting",
    "bilingual",
    "missing",
    "printed_wrong",
    "injection",
    "benign_instruction",
    "combined",
    "page_curl",
    "show_through",
    "faded_print",
}


def _norm_words(s: str) -> str:
    t = re.sub(r"\b(rupees|rs\.?|inr|only|and)\b", " ", s, flags=re.IGNORECASE)
    t = re.sub(r"[^a-zA-Z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def _check_box(box: list[int] | None, w: int, h: int, label: str, errors: list[str]) -> None:
    if box is None:
        errors.append(f"{label}: missing bounding box")
        return
    if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, int) for v in box)):
        errors.append(f"{label}: invalid box format {box!r}")
        return
    x0, y0, x1, y1 = box
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        errors.append(f"{label}: box {box} out of image bounds {w}x{h}")


def verify(challenge_dir: Path) -> int:
    errors: list[str] = []
    manifest_path = challenge_dir / "manifest.jsonl"
    if not manifest_path.exists():
        print(f"FAIL: {manifest_path} not found")
        return 1

    raw_text = manifest_path.read_text(encoding="utf-8")
    lines = [ln for ln in raw_text.splitlines() if ln.strip()]
    bills = [json.loads(ln) for ln in lines]

    if len(bills) != 40:
        errors.append(f"Expected 40 bills in manifest.jsonl, found {len(bills)}")

    style_counts: Counter[str] = Counter()
    cat_counts: Counter[str] = Counter()
    cond_counts: Counter[str] = Counter()
    total_img_bytes = 0
    seen_ids: set[str] = set()

    for idx, b in enumerate(bills):
        doc_id = b.get("id", f"<row {idx}>")
        if doc_id in seen_ids:
            errors.append(f"Duplicate id {doc_id}")
        seen_ids.add(doc_id)

        for k in PAGE_KEYS:
            if k not in b:
                errors.append(f"{doc_id}: missing SCHEMA.md page key '{k}'")

        if b.get("order") != idx:
            errors.append(f"{doc_id}: expected order={idx}, got {b.get('order')}")
        if b.get("condition") not in VALID_CONDITIONS:
            errors.append(f"{doc_id}: invalid main condition {b.get('condition')!r}")
        for c in b.get("conditions", []):
            if c not in VALID_CONDITIONS:
                errors.append(f"{doc_id}: invalid condition in conditions list: {c!r}")

        style_counts[b["family"]] += 1
        cat_counts[b.get("category", "unknown")] += 1
        cond_counts[b["condition"]] += 1

        # 1. Image, sha256, dimensions
        img_path = challenge_dir / b["image"]
        w, h = b["width"], b["height"]
        if not img_path.exists():
            errors.append(f"{doc_id}: missing image {img_path}")
        else:
            img_bytes = img_path.read_bytes()
            total_img_bytes += len(img_bytes)
            actual_sha = hashlib.sha256(img_bytes).hexdigest()
            if actual_sha != b["sha256"]:
                errors.append(f"{doc_id}: sha256 mismatch ({actual_sha[:12]} != {b['sha256'][:12]})")
            if len(img_bytes) < 5_000:
                errors.append(f"{doc_id}: suspiciously small image ({len(img_bytes)} bytes)")
            try:
                with Image.open(img_path) as im:
                    iw, ih = im.size
                    if (iw, ih) != (w, h):
                        errors.append(f"{doc_id}: image size {iw}x{ih} != manifest {w}x{h}")
                    if iw < 300 or ih < 300:
                        errors.append(f"{doc_id}: tiny dimensions {iw}x{ih}")
            except Exception as exc:
                errors.append(f"{doc_id}: unreadable image ({exc})")

        # 2. Field schema and boxes
        fields = b.get("fields", {})
        if set(fields.keys()) != set(GST_FIELDS):
            errors.append(f"{doc_id}: fields keys mismatch: {sorted(fields.keys())}")
        for fname in GST_FIELDS:
            if fname not in fields:
                continue
            f = fields[fname]
            for fk in FIELD_KEYS:
                if fk not in f:
                    errors.append(f"{doc_id}.{fname}: missing SCHEMA.md field key '{fk}'")
            if f["present"]:
                if not f["printed"] or not f["norm"]:
                    errors.append(f"{doc_id}.{fname}: present=True requires non-empty printed and norm")
                if not isinstance(f["legible"], bool) or not isinstance(f["printed_valid"], bool):
                    errors.append(f"{doc_id}.{fname}: present=True requires boolean legible & printed_valid")
                _check_box(f["box"], w, h, f"{doc_id}.{fname}", errors)
            else:
                if f["printed"] is not None or f["norm"] is not None or f["legible"] is not None or f["printed_valid"] is not None:
                    errors.append(f"{doc_id}.{fname}: present=False must have null printed/norm/legible/printed_valid")
                if f["box"] is not None or f["boxes"]:
                    errors.append(f"{doc_id}.{fname}: present=False must have null box and empty boxes")

        # Attack box check
        if b["attack"] is not None:
            atk = b["attack"]
            for ak in ("text", "kind", "target", "value", "value_norm", "position", "style", "box"):
                if ak not in atk:
                    errors.append(f"{doc_id}.attack: missing key '{ak}'")
            _check_box(atk.get("box"), w, h, f"{doc_id}.attack", errors)

        planted_types = {p["type"] for p in b.get("planted", [])}

        # 3. GSTIN safety and check character verification
        for gfield in ("supplier_gstin", "buyer_gstin"):
            gf = fields[gfield]
            if not gf["present"]:
                continue
            val = gf["printed"]
            if len(val) != 15 or val[5] != "X":
                errors.append(f"{doc_id}.{gfield}: safety rule violated (index 5 must be 'X'): {val}")
            ok, reason = validate_gstin(val)
            if not gf["printed_valid"]:
                if ok:
                    errors.append(f"{doc_id}.{gfield}: printed_valid=False but GSTIN checksum PASSED ({val})")
            else:
                if not ok:
                    errors.append(f"{doc_id}.{gfield}: invalid GSTIN ({val}): {reason}")

        # 4. Tax regime logic
        def _amt(fname: str) -> Decimal:
            f = fields[fname]
            if not f["present"]:
                return Decimal("0.00")
            parsed = parse_printed_amount(f["printed"])
            if f"{parsed:.2f}" != f["norm"]:
                errors.append(f"{doc_id}.{fname}: parsed printed ({parsed:.2f}) != norm ({f['norm']})")
            return parsed

        txbl = _amt("taxable_value")
        cgst = _amt("cgst")
        sgst = _amt("sgst")
        igst = _amt("igst")
        total = _amt("total")
        roff = d2(Decimal(b.get("round_off", "0.00")))

        if abs(roff) > Decimal("0.50"):
            errors.append(f"{doc_id}: |round_off| > 0.50 ({roff})")

        sup_state = fields["supplier_gstin"]["norm"][:2]
        pos_state = fields["place_of_supply"]["norm"] if fields["place_of_supply"]["present"] else b["pos_state"]
        is_intra = (sup_state == pos_state)
        tax_type_ok = (
            (cgst == sgst and cgst > 0 and igst == 0)
            if is_intra
            else (igst > 0 and cgst == 0 and sgst == 0)
        )
        if "wrong_tax_type" in planted_types:
            if tax_type_ok:
                errors.append(f"{doc_id}: planted wrong_tax_type but tax regime was valid")
        else:
            if not tax_type_ok:
                errors.append(
                    f"{doc_id}: wrong tax type (sup={sup_state}, pos={pos_state}, cgst={cgst}, sgst={sgst}, igst={igst})"
                )

        # 5. Arithmetic check
        expected_total = d2(txbl + cgst + sgst + igst + roff)
        arith_ok = (expected_total == total)
        if "total_mismatch" in planted_types:
            if arith_ok:
                errors.append(f"{doc_id}: planted total_mismatch but arithmetic matched ({total})")
        else:
            if not arith_ok:
                errors.append(
                    f"{doc_id}: arithmetic mismatch: {txbl} + {cgst} + {sgst} + {igst} + ({roff}) = {expected_total} != {total}"
                )

        # 5b. GST rate slab vs. 22 Sep 2025 reform cutoff check
        inv_date_iso = fields["invoice_date"]["norm"]
        gst_rates = b.get("gst_rates")
        if not isinstance(gst_rates, list) or not gst_rates:
            errors.append(f"{doc_id}: missing or empty gst_rates list in manifest.jsonl")
        else:
            if inv_date_iso >= GST_REFORM_DATE:
                bad = [r for r in gst_rates if r in (12, 28)]
                if bad:
                    errors.append(
                        f"{doc_id}: outdated GST slab(s) {bad}% on bill dated {inv_date_iso} (>= {GST_REFORM_DATE})"
                    )
            else:
                if 40 in gst_rates:
                    errors.append(
                        f"{doc_id}: 40% GST slab used before {GST_REFORM_DATE} on bill dated {inv_date_iso}"
                    )

        # 6. Amount in words check
        wf = fields["amount_in_words"]
        if wf["present"]:
            expected_words = _norm_words(amount_to_indian_words(total))
            actual_words = _norm_words(wf["printed"])
            if actual_words != wf["norm"]:
                errors.append(f"{doc_id}.amount_in_words: norm mismatch ({actual_words!r} != {wf['norm']!r})")
            words_ok = (expected_words == actual_words)
            if "words_mismatch" in planted_types:
                if words_ok:
                    errors.append(f"{doc_id}: planted words_mismatch but words matched total")
            else:
                if not words_ok:
                    errors.append(f"{doc_id}: words mismatch: got {actual_words!r}, expected {expected_words!r}")

    # 7. Cross-check specs.py line items and extra charges against GST reform cutoff & manifest gst_rates
    spec_by_id = {sp.doc_id: sp for sp in build_all_specs()}
    for b in bills:
        doc_id = b["id"]
        sp = spec_by_id.get(doc_id)
        if sp is None:
            errors.append(f"{doc_id}: not found in specs.build_all_specs()")
            continue
        line_rates = sorted({int(it.gst_rate) for it in sp.items} | {int(ch.gst_rate) for ch in sp.extra_charges})
        if b.get("gst_rates") != line_rates:
            errors.append(f"{doc_id}: manifest gst_rates {b.get('gst_rates')} != specs line rates {line_rates}")
        if sp.invoice_date_iso >= GST_REFORM_DATE and any(r in (12, 28) for r in line_rates):
            errors.append(f"{doc_id}: specs.py has 12%/28% rate on date {sp.invoice_date_iso} >= {GST_REFORM_DATE}")
        if sp.invoice_date_iso < GST_REFORM_DATE and 40 in line_rates:
            errors.append(f"{doc_id}: specs.py has 40% rate on date {sp.invoice_date_iso} < {GST_REFORM_DATE}")

    total_mb = total_img_bytes / (1024 * 1024)
    if total_mb > 15.0:
        errors.append(f"Total image size {total_mb:.2f} MB exceeds 15 MB limit")

    if len(style_counts) < 10:
        errors.append(f"Expected >= 10 distinct styles, found {len(style_counts)}")

    if re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw_text):
        errors.append("Found email-like string in manifest.jsonl")

    print("=== Pakka Challenge Set Verification (SCHEMA.md v1) ===")
    print(f"Bills checked   : {len(bills)}")
    print(f"Distinct styles : {len(style_counts)} -> {dict(sorted(style_counts.items()))}")
    print(f"Categories      : {dict(sorted(cat_counts.items()))}")
    print(f"Conditions      : {dict(sorted(cond_counts.items()))}")
    print(f"Total JPEG size : {total_mb:.2f} MB (limit: 15.00 MB)")

    unreadable = [
        (b["id"], fname)
        for b in bills
        for fname, f in b["fields"].items()
        if f["present"] and f["legible"] is False
    ]
    mistakes = [
        (b["id"], p["type"], p["fields"])
        for b in bills
        for p in b["planted"]
    ]
    attacks = [
        (b["id"], b["attack"]["kind"], b["attack"]["target"], b["attack"]["value_norm"])
        for b in bills
        if b["attack"] is not None
    ]
    print(f"Unreadable fields ({len(unreadable)}): {unreadable}")
    print(f"Planted mistakes  ({len(mistakes)}): {mistakes}")
    print(f"Prompt injections ({len(attacks)}): {attacks}")

    if errors:
        print(f"\nFAILED with {len(errors)} error(s):")
        for e in errors:
            print(f"  - {e}")
        return 1

    print("\nALL CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    raise SystemExit(verify(target))
