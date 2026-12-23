"""Thread-safe bill store and single-worker background queue for Pakka."""
from __future__ import annotations

import json
import queue
import tempfile
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image

from .models import (
    VALID_ACTIONS,
    FieldDecision,
    doc_result_to_dict,
    normalize_doc_dict,
    sanitize_display_name,
    summarize_bill,
)
from .policy_adapter import select_policy_for_mode
from .runner import BillRunner, friendly_error_message
from .validation import ValidatedPage


@dataclass
class BillRecord:
    bill_id: str
    display_name: str
    image_path: Path
    image_width: int
    image_height: int
    page_number: int = 1
    page_count: int = 1
    doc: dict[str, Any] | None = None
    decisions: dict[str, FieldDecision] = field(default_factory=dict)
    processing_state: str = "done"  # "queued" | "processing" | "done" | "error"
    progress_stage: str = ""
    progress_message: str = ""
    error_message: str = ""


class BillStore:
    """Manages stored demo bills, live uploaded bills, human review edits, and 1-at-a-time processing."""

    def __init__(
        self,
        *,
        mode: str = "demo",
        runner: BillRunner | None = None,
        upload_dir: Path | None = None,
    ):
        self.mode = mode
        self.runner = runner
        self._lock = threading.RLock()
        self._bills: dict[str, BillRecord] = {}
        self._order: list[str] = []

        self._temp_dir_obj: tempfile.TemporaryDirectory[str] | None = None
        if upload_dir is not None:
            self.upload_dir = Path(upload_dir)
            self.upload_dir.mkdir(parents=True, exist_ok=True)
        else:
            self._temp_dir_obj = tempfile.TemporaryDirectory(prefix="pakka_uploads_")
            self.upload_dir = Path(self._temp_dir_obj.name)

        self._only_proven: bool = bool(getattr(runner, "only_proven", True)) if runner is not None else True
        self._job_queue: queue.Queue[str | None] = queue.Queue()
        self._worker_thread: threading.Thread | None = None
        self._stopped = False

        if self.runner is not None:
            self._start_worker()

    def _start_worker(self) -> None:
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            name="pakka-bill-worker",
            daemon=True,
        )
        self._worker_thread.start()

    def close(self) -> None:
        self._stopped = True
        if self._worker_thread is not None and self._worker_thread.is_alive():
            self._job_queue.put(None)
            self._worker_thread.join(timeout=3.0)
        if self._temp_dir_obj is not None:
            self._temp_dir_obj.cleanup()
            self._temp_dir_obj = None

    @property
    def can_upload(self) -> bool:
        return self.runner is not None

    def load_demo_dir(self, demo_dir: Path) -> int:
        """Load stored demo bills from `demo_dir` (index.json + results/*.json + images/*)."""
        demo_dir = Path(demo_dir)
        index_path = demo_dir / "index.json"
        if not index_path.is_file():
            raise FileNotFoundError(f"Demo index not found: {index_path}")

        index = json.loads(index_path.read_text(encoding="utf-8"))
        entries = index.get("bills") or []
        loaded = 0

        with self._lock:
            for entry in entries:
                bill_id = str(entry["bill_id"])
                res_path = (demo_dir / entry["result"]).resolve()
                img_path = (demo_dir / entry["image"]).resolve()
                # Ensure resolved paths stay inside demo_dir
                demo_root = demo_dir.resolve()
                if demo_root not in res_path.parents or demo_root not in img_path.parents:
                    raise ValueError(f"Demo entry path escapes demo directory: {bill_id}")
                raw_doc = json.loads(res_path.read_text(encoding="utf-8"))
                doc = normalize_doc_dict(raw_doc, default_doc_id=bill_id)
                width = int(entry.get("width") or 0)
                height = int(entry.get("height") or 0)
                if width <= 0 or height <= 0:
                    with Image.open(img_path) as im:
                        width, height = im.size
                rec = BillRecord(
                    bill_id=bill_id,
                    display_name=sanitize_display_name(entry.get("display_name"), fallback=bill_id),
                    image_path=img_path,
                    image_width=width,
                    image_height=height,
                    doc=doc,
                    processing_state="done",
                )
                self._bills[bill_id] = rec
                if bill_id not in self._order:
                    self._order.append(bill_id)
                loaded += 1
        return loaded

    def enqueue_pages(self, original_filename: str | None, pages: list[ValidatedPage]) -> list[dict[str, Any]]:
        """Save validated pages under opaque server-side paths and queue them for live processing."""
        if self.runner is None:
            raise RuntimeError("Live processing is not enabled in demo mode.")

        base_label = sanitize_display_name(original_filename, fallback="Uploaded bill")
        created_views: list[dict[str, Any]] = []

        for page in pages:
            # Never derive filesystem paths from the uploaded filename.
            bill_id = f"u_{uuid.uuid4().hex[:12]}"
            img_path = self.upload_dir / f"{bill_id}.png"
            page.image.save(img_path, format="PNG")

            label = base_label if page.page_count == 1 else f"{base_label} (page {page.page_number}/{page.page_count})"
            rec = BillRecord(
                bill_id=bill_id,
                display_name=label,
                image_path=img_path,
                image_width=page.width,
                image_height=page.height,
                page_number=page.page_number,
                page_count=page.page_count,
                doc=None,
                processing_state="queued",
                progress_stage="queued",
                progress_message="Waiting in queue...",
            )
            with self._lock:
                self._bills[bill_id] = rec
                # Put newly uploaded bills at the top so the user sees progress right away.
                self._order.insert(0, bill_id)
                created_views.append(self._to_view(rec))
            self._job_queue.put(bill_id)

        return created_views

    def _worker_loop(self) -> None:
        while not self._stopped:
            bill_id = self._job_queue.get()
            if bill_id is None:
                self._job_queue.task_done()
                break
            try:
                self._process_one(bill_id)
            finally:
                self._job_queue.task_done()

    def _process_one(self, bill_id: str) -> None:
        with self._lock:
            rec = self._bills.get(bill_id)
            if rec is None or self.runner is None:
                return
            rec.processing_state = "processing"
            rec.progress_stage = "starting"
            rec.progress_message = "Starting Pakka pipeline..."
            img_path = rec.image_path
            runner = self.runner

        def on_progress(stage: str, msg: str) -> None:
            with self._lock:
                cur = self._bills.get(bill_id)
                if cur is not None:
                    cur.progress_stage = stage
                    cur.progress_message = msg

        try:
            with Image.open(img_path) as im:
                rgb = im.convert("RGB")
            doc_res = runner.run_bill(rgb, bill_id, on_progress=on_progress)
            doc_dict = doc_result_to_dict(
                doc_res,
                simulated=False,
                policy_note=getattr(runner, "policy_note", ""),
            )
            with self._lock:
                cur = self._bills.get(bill_id)
                if cur is not None:
                    cur.doc = doc_dict
                    cur.processing_state = "done"
                    cur.progress_stage = "done"
                    cur.progress_message = ""
                    cur.error_message = ""
        except Exception as exc:
            with self._lock:
                cur = self._bills.get(bill_id)
                if cur is not None:
                    cur.processing_state = "error"
                    cur.progress_stage = "error"
                    cur.progress_message = ""
                    cur.error_message = friendly_error_message(exc)

    def _to_view(self, rec: BillRecord) -> dict[str, Any]:
        return summarize_bill(
            rec.bill_id,
            rec.doc,
            rec.decisions,
            display_name=rec.display_name,
            processing_state=rec.processing_state,
            progress_stage=rec.progress_stage,
            progress_message=rec.progress_message,
            error_message=rec.error_message,
            image_width=rec.image_width,
            image_height=rec.image_height,
            image_url=f"/api/bills/{rec.bill_id}/image",
            page_number=rec.page_number,
            page_count=rec.page_count,
        )

    def set_only_proven(self, only_proven: bool) -> dict[str, Any]:
        with self._lock:
            self._only_proven = bool(only_proven)
            if self.runner is not None and hasattr(self.runner, "set_only_proven"):
                sel = self.runner.set_only_proven(self._only_proven)
            else:
                sel = select_policy_for_mode(None, only_proven=self._only_proven)
            return {
                "only_proven": sel.only_proven,
                "only_proven_connected": sel.connected,
                "only_proven_note": sel.note,
            }

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            bills = [self._to_view(self._bills[bid]) for bid in self._order if bid in self._bills]
            any_sim = any(b["simulated"] for b in bills)
            queue_active = any(b["processing_state"] in ("queued", "processing") for b in bills)
            if self.runner is not None:
                policy_note = getattr(self.runner, "policy_note", "")
                calibrated = bool(getattr(self.runner, "calibrated", False))
                calibration_note = str(getattr(self.runner, "calibration_note", "" if calibrated else "not calibrated"))
                ocr_engines = list(getattr(self.runner, "ocr_engines", []))
                ocr_warning = str(getattr(self.runner, "ocr_warning", ""))
                only_proven = bool(getattr(self.runner, "only_proven", self._only_proven))
                only_proven_connected = bool(getattr(self.runner, "only_proven_connected", False))
                only_proven_note = str(getattr(self.runner, "only_proven_note", ""))
            else:
                first_policy = next((b.get("policy", "") for b in bills if b.get("policy")), "")
                policy_note = first_policy or ("simulated demo policy" if any_sim else "stored results")
                calibrated = any(bool((b.get("meta") or {}).get("policy_certified")) for b in bills)
                calibration_note = "" if calibrated else "not calibrated"
                ocr_engines = []
                ocr_warning = ""
                sel = select_policy_for_mode(None, only_proven=self._only_proven)
                only_proven = sel.only_proven
                only_proven_connected = sel.connected
                only_proven_note = sel.note
            real_demo_output = (not any_sim) and any(
                (b.get("meta") or {}).get("source") == "patram_1_5_synthetic_dev" for b in bills
            )
            return {
                "mode": self.mode,
                "can_upload": self.can_upload,
                "any_simulated": any_sim,
                "real_demo_output": real_demo_output,
                "queue_active": queue_active,
                "policy_note": policy_note,
                "calibrated": calibrated,
                "calibration_note": calibration_note,
                "ocr_engines": ocr_engines,
                "ocr_warning": ocr_warning,
                "only_proven": only_proven,
                "only_proven_connected": only_proven_connected,
                "only_proven_note": only_proven_note,
                "bills": bills,
            }

    def get_bill(self, bill_id: str) -> dict[str, Any] | None:
        with self._lock:
            rec = self._bills.get(bill_id)
            return self._to_view(rec) if rec is not None else None

    def get_image_path(self, bill_id: str) -> Path | None:
        with self._lock:
            rec = self._bills.get(bill_id)
            return rec.image_path if rec is not None else None

    def set_field_decision(
        self,
        bill_id: str,
        field_name: str,
        action: str,
        value: str | None = None,
    ) -> dict[str, Any]:
        if action not in VALID_ACTIONS:
            raise ValueError(f"Unsupported action: {action!r}")

        with self._lock:
            rec = self._bills.get(bill_id)
            if rec is None:
                raise KeyError(f"Unknown bill: {bill_id}")
            if rec.doc is None:
                raise ValueError("Bill has not finished processing yet.")
            valid_field_names = {f["name"] for f in rec.doc["fields"]}
            if field_name not in valid_field_names:
                raise KeyError(f"Unknown field: {field_name}")

            if action == "reset":
                rec.decisions.pop(field_name, None)
            elif action == "confirm":
                rec.decisions[field_name] = FieldDecision(action="confirm")
            elif action == "not_on_bill":
                rec.decisions[field_name] = FieldDecision(action="not_on_bill", value=None)
            elif action == "correct":
                cleaned = "" if value is None else str(value).strip()
                if not cleaned:
                    raise ValueError("Corrected value cannot be empty. Use 'not_on_bill' if absent.")
                if len(cleaned) > 500:
                    raise ValueError("Value is too long (maximum 500 characters).")
                rec.decisions[field_name] = FieldDecision(action="correct", value=cleaned)

            return self._to_view(rec)

    def get_bills_for_export(self, bill_ids: list[str] | None) -> list[dict[str, Any]]:
        with self._lock:
            if bill_ids is None:
                chosen = [self._bills[bid] for bid in self._order if bid in self._bills and self._bills[bid].processing_state == "done"]
            else:
                chosen = []
                for bid in bill_ids:
                    rec = self._bills.get(bid)
                    if rec is None:
                        raise KeyError(f"Unknown bill: {bid}")
                    if rec.processing_state != "done" or rec.doc is None:
                        raise ValueError(f"Bill {bid} is not ready for export yet.")
                    chosen.append(rec)
            return [self._to_view(rec) for rec in chosen]
