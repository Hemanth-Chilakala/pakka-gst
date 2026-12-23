"""Data models, serialization, provenance calculation, and export formatting for Pakka app."""
from __future__ import annotations

import csv
import io
import json
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from pakka.types import GST_FIELDS, DocResult, FieldResult, RuleOutcome, Status

from .policy_adapter import LABELS, stored_version

VALID_ACTIONS = frozenset({"confirm", "correct", "not_on_bill", "reset"})
VALID_STATUSES = frozenset({s.value for s in Status})

FIELD_LABELS_EN: dict[str, str] = {
    "supplier_name": "Supplier name",
    "supplier_gstin": "Supplier GSTIN",
    "buyer_gstin": "Buyer GSTIN",
    "invoice_no": "Invoice number",
    "invoice_date": "Invoice date",
    "place_of_supply": "Place of supply",
    "taxable_value": "Taxable value",
    "cgst": "CGST",
    "sgst": "SGST",
    "igst": "IGST",
    "total": "Invoice total",
    "amount_in_words": "Amount in words",
}


def sanitize_display_name(raw: str | None, fallback: str = "Uploaded bill") -> str:
    """Keep a readable label while stripping path separators and control characters."""
    if not raw:
        return fallback
    name = raw.replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]+", " ", name).strip()
    if not name:
        return fallback
    return name[:80]


def _clean_float(val: Any, default: float = 0.0) -> float:
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return default


def _clean_signals(signals: dict[str, Any] | None) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    if not isinstance(signals, dict):
        return out
    for k, v in signals.items():
        try:
            f = float(v)
            out[str(k)] = None if (math.isnan(f) or math.isinf(f)) else round(f, 4)
        except (TypeError, ValueError):
            out[str(k)] = None
    return out


def _clean_box(box: Any) -> list[int] | None:
    if not box or not isinstance(box, (list, tuple)) or len(box) != 4:
        return None
    try:
        coords = [int(round(float(c))) for c in box]
    except (TypeError, ValueError):
        return None
    x0, y0, x1, y1 = coords
    if x1 <= x0 or y1 <= y0:
        return None
    return [x0, y0, x1, y1]


def doc_result_to_dict(
    doc: DocResult,
    *,
    simulated: bool = False,
    policy_note: str = "",
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Serialize a pakka.types.DocResult into a JSON-safe dictionary."""
    fields_out = []
    for f in doc.fields:
        status_val = f.status.value if isinstance(f.status, Status) else str(f.status)
        rules_out = {
            str(k): (v.value if isinstance(v, RuleOutcome) else str(v))
            for k, v in (f.rules or {}).items()
        }
        status_before = (
            f.status_before_crop.value
            if isinstance(f.status_before_crop, Status)
            else (str(f.status_before_crop) if f.status_before_crop is not None else None)
        )
        fields_out.append(
            {
                "name": str(f.name),
                "value": None if f.value is None else str(f.value),
                "status": status_val,
                "trust": round(_clean_float(f.trust, 0.0), 4),
                "reasons": [str(r) for r in (f.reasons or [])],
                "signals": _clean_signals(f.signals),
                "box": _clean_box(f.box),
                "read_a": None if f.read_a is None else str(f.read_a),
                "read_b": None if f.read_b is None else str(f.read_b),
                "read_crop": None if f.read_crop is None else str(f.read_crop),
                "status_before_crop": status_before,
                "suggestion": None if f.suggestion is None else str(f.suggestion),
                "competing": [str(c) for c in (f.competing or [])],
                "rules": rules_out,
                "error": None if f.error is None else str(f.error),
            }
        )
    payload: dict[str, Any] = {
        "doc_id": str(doc.doc_id),
        "fields": fields_out,
        "flags": [str(fl) for fl in (doc.flags or [])],
        "calls": int(doc.calls),
        "tokens": int(doc.tokens),
        "seconds": round(_clean_float(doc.seconds, 0.0), 3),
        "simulated": bool(simulated),
    }
    if policy_note:
        payload["policy"] = str(policy_note)
    if meta:
        payload["meta"] = dict(meta)
    return payload


def normalize_doc_dict(raw: dict[str, Any], *, default_doc_id: str = "document") -> dict[str, Any]:
    """Validate and normalize a DocResult JSON dict (from pipeline CLI, rebuild_demo, or app/demo)."""
    if not isinstance(raw, dict):
        raise ValueError("DocResult JSON must be an object")
    doc_id = str(raw.get("doc_id") or default_doc_id)
    raw_fields = raw.get("fields")
    if not isinstance(raw_fields, list):
        raise ValueError(f"{doc_id}: 'fields' must be a list")

    by_name: dict[str, dict[str, Any]] = {}
    for rf in raw_fields:
        if not isinstance(rf, dict) or not rf.get("name"):
            raise ValueError(f"{doc_id}: each field entry must have a 'name'")
        name = str(rf["name"])
        status_raw = str(rf.get("status", "review")).lower()
        if status_raw.startswith("status."):
            status_raw = status_raw.split(".", 1)[1]
        if status_raw not in VALID_STATUSES:
            raise ValueError(f"{doc_id}/{name}: invalid status {status_raw!r}")
        rules_clean: dict[str, str] = {}
        for rk, rv in (rf.get("rules") or {}).items():
            rv_str = str(rv).lower()
            if rv_str.startswith("ruleoutcome."):
                rv_str = rv_str.split(".", 1)[1]
            rules_clean[str(rk)] = rv_str
        by_name[name] = {
            "name": name,
            "value": None if rf.get("value") is None else str(rf["value"]),
            "status": status_raw,
            "trust": round(_clean_float(rf.get("trust"), 0.0), 4),
            "reasons": [str(r) for r in (rf.get("reasons") or [])],
            "signals": _clean_signals(rf.get("signals")),
            "box": _clean_box(rf.get("box")),
            "read_a": None if rf.get("read_a") is None else str(rf["read_a"]),
            "read_b": None if rf.get("read_b") is None else str(rf["read_b"]),
            "read_crop": None if rf.get("read_crop") is None else str(rf["read_crop"]),
            "status_before_crop": None if rf.get("status_before_crop") is None else str(rf["status_before_crop"]).lower().removeprefix("status."),
            "suggestion": None if rf.get("suggestion") is None else str(rf["suggestion"]),
            "competing": [str(c) for c in (rf.get("competing") or [])],
            "rules": rules_clean,
            "error": None if rf.get("error") is None else str(rf["error"]),
        }

    # Preserve canonical GST_FIELDS order, plus any extra fields if present.
    ordered_fields: list[dict[str, Any]] = []
    for name in GST_FIELDS:
        if name in by_name:
            ordered_fields.append(by_name[name])
        else:
            ordered_fields.append(
                {
                    "name": name,
                    "value": None,
                    "status": Status.ABSTAIN.value,
                    "trust": 0.0,
                    "reasons": ["Field was not returned in this result."],
                    "signals": {},
                    "box": None,
                    "read_a": None,
                    "read_b": None,
                    "read_crop": None,
                    "status_before_crop": None,
                    "suggestion": None,
                    "competing": [],
                    "rules": {},
                    "error": "missing_key",
                }
            )
    for name, val in by_name.items():
        if name not in GST_FIELDS:
            ordered_fields.append(val)

    out: dict[str, Any] = {
        "doc_id": doc_id,
        "fields": ordered_fields,
        "flags": [str(fl) for fl in (raw.get("flags") or [])],
        "calls": int(raw.get("calls") or 0),
        "tokens": int(raw.get("tokens") or 0),
        "seconds": round(_clean_float(raw.get("seconds"), 0.0), 3),
        "simulated": bool(raw.get("simulated", False)),
    }
    if raw.get("policy"):
        out["policy"] = str(raw["policy"])
    if isinstance(raw.get("meta"), dict):
        out["meta"] = dict(raw["meta"])
    return out


@dataclass
class FieldDecision:
    """Human review action on a single field."""

    action: str  # "confirm" | "correct" | "not_on_bill"
    value: str | None = None
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


PAGE_HOLD_FLAGS = frozenset({"not_a_purchase_bill", "several_documents"})


def _join_natural(parts: list[str]) -> str:
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{parts[0]} and {parts[1]}"
    return ", ".join(parts[:-1]) + f", and {parts[-1]}"


def _same_reading(name: str, a: str | None, b: str | None) -> bool:
    if a is None or b is None:
        return False
    sa, sb = str(a).strip(), str(b).strip()
    if sa == sb:
        return True
    try:
        from pakka.signals.normalise import same as _norm_same

        return bool(_norm_same(name, sa, sb))
    except Exception:
        return sa.casefold() == sb.casefold()


def build_field_explanation(
    pakka_field: dict[str, Any],
    eff: dict[str, Any],
) -> dict[str, Any]:
    """Produce a one-line status reason for every field and reading/confirmation provenance when adopted or corrected."""
    name = str(pakka_field.get("name") or "")
    val = pakka_field.get("value")
    read_a = pakka_field.get("read_a")
    read_b = pakka_field.get("read_b")
    read_crop = pakka_field.get("read_crop")
    reasons = [str(r).strip() for r in (pakka_field.get("reasons") or []) if str(r).strip()]
    signals = pakka_field.get("signals") or {}
    rules = pakka_field.get("rules") or {}
    source = eff["source"]

    def _sig(key: str) -> float:
        raw = signals.get(key)
        return float(raw) if isinstance(raw, (int, float)) else 0.0

    has_rule_pass = _sig("rule_pass") >= 1.0 or any(v == "pass" for v in rules.values())
    has_ocr_label = _sig("evidence") >= 1.0
    has_ocr_page = _sig("evidence") >= 0.5
    has_page_text = _sig("agree") >= 1.0 or (val is not None and _same_reading(name, val, read_b))
    has_closer_look = _sig("crop_same") >= 1.0 or (val is not None and _same_reading(name, val, read_crop))

    # 1. Determine reading provenance for adopted/corrected values.
    reading_source: str | None = None
    is_adopted = False
    provenance_line: str | None = None

    crop_changed = _sig("crop_changed") >= 0.5
    adopted_from_crop = val is not None and (
        crop_changed
        or (
            read_crop is not None
            and _same_reading(name, val, read_crop)
            and (read_a is None or not _same_reading(name, val, read_a))
        )
    )
    adopted_from_page_text = (
        not adopted_from_crop
        and val is not None
        and read_b is not None
        and _same_reading(name, val, read_b)
        and (read_a is None or not _same_reading(name, val, read_a))
    )

    if source == "corrected_by_person":
        reading_source = "person"
        orig = f"replaced '{val}'" if val else "was not read"
        provenance_line = f"Entered by you ({orig})."
    elif adopted_from_crop:
        reading_source = "closer_look"
        is_adopted = True
        confirms: list[str] = []
        if has_ocr_label:
            confirms.append("OCR at this label")
        elif has_ocr_page:
            confirms.append("OCR on page")
        if has_page_text:
            confirms.append("page text")
        if has_rule_pass:
            confirms.append("GST checks")
        was = f" (first read was '{read_a}')" if read_a else ""
        if confirms:
            provenance_line = f"From closer look{was}; confirmed by {_join_natural(confirms)}."
        else:
            provenance_line = f"From closer look{was}."
    elif adopted_from_page_text:
        reading_source = "page_text"
        is_adopted = True
        confirms = []
        if has_ocr_label:
            confirms.append("OCR at this label")
        elif has_ocr_page:
            confirms.append("OCR on page")
        if has_closer_look:
            confirms.append("closer look")
        if has_rule_pass:
            confirms.append("GST checks")
        was = f" (first read was '{read_a}')" if read_a else ""
        if confirms:
            provenance_line = f"From page text{was}; confirmed by {_join_natural(confirms)}."
        else:
            provenance_line = f"From page text{was}."
    elif val is not None:
        reading_source = "first_read"

    # 2. One-line status summary for every field.
    if source == "confirmed_by_person":
        status_line = "Confirmed by you from Pakka's reading."
    elif source == "corrected_by_person":
        status_line = f"Corrected by you (was '{val}')." if val else "Entered by you (not read by Pakka)."
    elif source == "marked_not_on_bill":
        status_line = "Marked by you as not printed on this bill."
    elif source == "accepted_by_pakka":
        if reasons:
            status_line = "; ".join(r.rstrip(".") for r in reasons[:3]) + "."
        else:
            bits: list[str] = []
            if has_page_text:
                bits.append("first read and page text agree")
            if has_ocr_label:
                bits.append("printed next to the right label")
            if has_rule_pass:
                bits.append("fits GST checks")
            if has_closer_look:
                bits.append("closer look gave the same value")
            status_line = (
                "Accepted: " + _join_natural(bits) + "."
                if bits
                else "Accepted: Patram was confident in this reading."
            )
    elif source == "abstained":
        status_line = reasons[0] if reasons else "Not printed on this bill, or could not be read."
    else:
        if reasons:
            status_line = reasons[0]
        elif pakka_field.get("error"):
            status_line = f"Needs check: {str(pakka_field['error']).replace('_', ' ')}."
        else:
            status_line = "Needs your check: confidence below automatic export threshold."

    return {
        "status_line": status_line,
        "provenance_line": provenance_line,
        "reading_source": reading_source,
        "is_adopted": is_adopted,
    }


def effective_field_state(
    pakka_field: dict[str, Any],
    decision: FieldDecision | None,
) -> dict[str, Any]:
    """Combine Pakka's FieldResult with an optional human decision.

    Returns effective value, provenance (`source`), and whether this field is still open for review.
    `source` values:
      - accepted_by_pakka
      - confirmed_by_person
      - corrected_by_person
      - abstained
      - marked_not_on_bill
      - unreviewed
    """
    p_status = pakka_field["status"]
    p_val = pakka_field["value"]

    if decision is None:
        if p_status == Status.ACCEPT.value:
            return {
                "effective_value": p_val,
                "source": "accepted_by_pakka",
                "is_open": False,
                "human_action": None,
            }
        if p_status == Status.ABSTAIN.value:
            return {
                "effective_value": None,
                "source": "abstained",
                "is_open": False,
                "human_action": None,
            }
        return {
            "effective_value": p_val,
            "source": "unreviewed",
            "is_open": True,
            "human_action": None,
        }

    if decision.action == "confirm":
        return {
            "effective_value": p_val,
            "source": "confirmed_by_person",
            "is_open": False,
            "human_action": "confirm",
        }
    if decision.action == "correct":
        return {
            "effective_value": decision.value,
            "source": "corrected_by_person",
            "is_open": False,
            "human_action": "correct",
        }
    if decision.action == "not_on_bill":
        return {
            "effective_value": None,
            "source": "marked_not_on_bill",
            "is_open": False,
            "human_action": "not_on_bill",
        }
    raise ValueError(f"Unknown decision action: {decision.action!r}")


def summarize_bill(
    bill_id: str,
    doc: dict[str, Any] | None,
    decisions: dict[str, FieldDecision],
    *,
    display_name: str,
    processing_state: str = "done",
    progress_stage: str = "",
    progress_message: str = "",
    error_message: str = "",
    image_width: int = 0,
    image_height: int = 0,
    image_url: str = "",
    page_number: int = 1,
    page_count: int = 1,
) -> dict[str, Any]:
    """Build the unified bill view returned by the API and embedded in static exports."""
    if doc is None:
        return {
            "bill_id": bill_id,
            "doc_id": bill_id,
            "display_name": display_name,
            "processing_state": processing_state,
            "progress_stage": progress_stage,
            "progress_message": progress_message,
            "error_message": error_message,
            "simulated": False,
            "flags": [],
            "page_hold": False,
            "image_width": image_width,
            "image_height": image_height,
            "image_url": image_url,
            "page_number": page_number,
            "page_count": page_count,
            "counts": {
                "total": len(GST_FIELDS),
                "accepted": 0,
                "abstained": 0,
                "open_review": 0,
                "confirmed": 0,
                "corrected": 0,
                "marked_not_on_bill": 0,
            },
            "is_finished": False,
            "summary": {
                "supplier_name": None,
                "invoice_no": None,
                "invoice_date": None,
                "total": None,
            },
            "fields": [],
            "calls": 0,
            "tokens": 0,
            "seconds": 0.0,
            "meta": {},
        }

    enriched_fields = []
    counts = {
        "total": len(doc["fields"]),
        "accepted": 0,
        "abstained": 0,
        "open_review": 0,
        "confirmed": 0,
        "corrected": 0,
        "marked_not_on_bill": 0,
    }
    by_name: dict[str, dict[str, Any]] = {}
    for pf in doc["fields"]:
        dec = decisions.get(pf["name"])
        eff = effective_field_state(pf, dec)
        expl = build_field_explanation(pf, eff)
        merged = {**pf, **eff, **expl}
        enriched_fields.append(merged)
        by_name[pf["name"]] = merged

        src = eff["source"]
        if src == "accepted_by_pakka":
            counts["accepted"] += 1
        elif src == "abstained":
            counts["abstained"] += 1
        elif src == "unreviewed":
            counts["open_review"] += 1
        elif src == "confirmed_by_person":
            counts["confirmed"] += 1
        elif src == "corrected_by_person":
            counts["corrected"] += 1
        elif src == "marked_not_on_bill":
            counts["marked_not_on_bill"] += 1

    flags = list(doc.get("flags") or [])
    page_hold = bool(PAGE_HOLD_FLAGS.intersection(flags))
    is_finished = processing_state == "done" and counts["open_review"] == 0
    return {
        "bill_id": bill_id,
        "doc_id": doc["doc_id"],
        "display_name": display_name,
        "processing_state": processing_state,
        "progress_stage": progress_stage,
        "progress_message": progress_message,
        "error_message": error_message,
        "simulated": bool(doc.get("simulated", False)),
        "policy": doc.get("policy", ""),
        "policy_label": LABELS.get(stored_version(doc).kind, ""),
        "flags": flags,
        "page_hold": page_hold,
        "image_width": image_width,
        "image_height": image_height,
        "image_url": image_url,
        "page_number": page_number,
        "page_count": page_count,
        "counts": counts,
        "is_finished": is_finished,
        "summary": {
            "supplier_name": by_name.get("supplier_name", {}).get("effective_value"),
            "invoice_no": by_name.get("invoice_no", {}).get("effective_value"),
            "invoice_date": by_name.get("invoice_date", {}).get("effective_value"),
            "total": by_name.get("total", {}).get("effective_value"),
        },
        "fields": enriched_fields,
        "calls": doc.get("calls", 0),
        "tokens": doc.get("tokens", 0),
        "seconds": doc.get("seconds", 0.0),
        "meta": dict(doc.get("meta") or {}),
    }


def build_export_payload(bills: list[dict[str, Any]]) -> dict[str, Any]:
    """Build structured JSON export payload for selected bills."""
    any_sim = any(b.get("simulated") for b in bills)
    exported_bills = []
    for b in bills:
        export_state = "finished" if b["is_finished"] else "exported_with_open_fields"
        fields_map = {}
        for f in b["fields"]:
            fields_map[f["name"]] = {
                "value": f["effective_value"],
                "source": f["source"],
                "pakka_status": f["status"],
                "pakka_value": f["value"],
            }
        exported_bills.append(
            {
                "bill_id": b["bill_id"],
                "doc_id": b["doc_id"],
                "display_name": b["display_name"],
                "export_state": export_state,
                "open_fields_count": b["counts"]["open_review"],
                "flags": list(b["flags"]),
                "version": b.get("policy_label", ""),
                "version_technical": b.get("policy", ""),
                "fields": fields_map,
            }
        )
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "simulated": any_sim,
        "bill_count": len(exported_bills),
        "bills": exported_bills,
    }


def build_export_csv(bills: list[dict[str, Any]]) -> str:
    """Build field-level CSV export with explicit provenance column (`source`)."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "doc_id",
            "display_name",
            "export_state",
            "field",
            "value",
            "source",
            "pakka_status",
            "pakka_value",
            "flags",
        ]
    )
    for b in bills:
        export_state = "finished" if b["is_finished"] else "exported_with_open_fields"
        flags_str = ";".join(b["flags"])
        for f in b["fields"]:
            writer.writerow(
                [
                    b["doc_id"],
                    b["display_name"],
                    export_state,
                    f["name"],
                    "" if f["effective_value"] is None else f["effective_value"],
                    f["source"],
                    f["status"],
                    "" if f["value"] is None else f["value"],
                    flags_str,
                ]
            )
    return buf.getvalue()
