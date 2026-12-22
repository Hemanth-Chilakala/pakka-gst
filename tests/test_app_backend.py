"""Backend, upload validation, export state, demo rebuild, and queue tests for Pakka app."""
from __future__ import annotations

import csv
import io
import json
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.__main__ import build_parser
from app.export_static import export_static
from app.models import doc_result_to_dict
from app.rebuild_demo import rebuild_demo
from app.server import DEFAULT_DEMO_DIR, create_app
from pakka.types import GST_FIELDS, DocResult, FieldResult, Status


def _make_png_bytes(width: int = 320, height: int = 240, color: tuple[int, int, int] = (250, 248, 242)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


def _make_jpeg_bytes(width: int = 320, height: int = 240) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (255, 255, 255)).save(buf, format="JPEG")
    return buf.getvalue()


def _make_pdf_bytes(num_pages: int = 2) -> bytes:
    """Create a minimal valid N-page PDF with Pillow."""
    pages = [Image.new("RGB", (400, 560), (255, 255, 255)) for _ in range(num_pages)]
    buf = io.BytesIO()
    pages[0].save(buf, format="PDF", save_all=True, append_images=pages[1:])
    return buf.getvalue()


def _sample_doc_result(doc_id: str = "live_1") -> DocResult:
    fields = []
    for name in GST_FIELDS:
        if name == "total":
            fields.append(
                FieldResult(
                    name=name,
                    value="1,180.00",
                    status=Status.REVIEW,
                    trust=0.45,
                    reasons=["Total does not match taxable value plus tax."],
                    box=(100, 120, 220, 150),
                    suggestion="1,180.50",
                )
            )
        elif name == "igst":
            fields.append(
                FieldResult(
                    name=name,
                    value=None,
                    status=Status.ABSTAIN,
                    trust=0.0,
                    reasons=["Patram says this is not printed, or cannot be read."],
                )
            )
        else:
            fields.append(
                FieldResult(
                    name=name,
                    value=f"val_{name}",
                    status=Status.ACCEPT,
                    trust=0.99,
                    reasons=["Two different readings agree."],
                    box=(20, 20, 120, 50),
                )
            )
    return DocResult(doc_id=doc_id, fields=fields, flags=[], calls=2, tokens=1200, seconds=1.2)


class _SequentialFakeRunner:
    """Fake live runner that verifies strict 1-at-a-time concurrency and reports progress."""

    policy_note = "test policy"

    def __init__(self, delay: float = 0.05):
        self.delay = delay
        self._active = 0
        self.max_concurrent = 0
        self.stages_seen: list[str] = []
        self._lock = threading.Lock()

    def run_bill(self, image: Image.Image, doc_id: str, on_progress=None) -> DocResult:
        with self._lock:
            self._active += 1
            self.max_concurrent = max(self.max_concurrent, self._active)
        try:
            if on_progress:
                on_progress("reading_schema", "Reading bill fields (1/2)...")
                self.stages_seen.append("reading_schema")
            time.sleep(self.delay)
            if on_progress:
                on_progress("reading_layout", "Cross-checking layout (2/2)...")
                self.stages_seen.append("reading_layout")
            time.sleep(self.delay)
            return _sample_doc_result(doc_id)
        finally:
            with self._lock:
                self._active -= 1


def test_cli_defaults_to_localhost():
    args = build_parser().parse_args(["--demo"])
    assert args.host == "127.0.0.1"
    assert args.demo is True


def test_pipeline_runner_passes_real_today_to_config(monkeypatch):
    from datetime import date as real_date

    import app.runner as runner_mod
    from pakka.pipeline import Config, REFERENCE_DATE

    captured: dict[str, object] = {}

    class _FakePipeline:
        def __init__(self, reader, witness=None, policy=None, config=None):
            captured["config"] = config

        def run(self, image, doc_id="document"):
            return _sample_doc_result(doc_id)

    class _FakeDate:
        @staticmethod
        def today():
            return real_date(2027, 4, 15)

    monkeypatch.setattr(runner_mod, "date", _FakeDate)

    r = object.__new__(runner_mod.PipelineRunner)
    r._reader = object()
    r._witness = None
    r._policy = None
    r._pipeline_cls = _FakePipeline
    r._config_cls = Config
    r.policy_note = ""

    doc = r.run_bill(Image.new("RGB", (64, 64), (255, 255, 255)), "live_date_check")
    assert doc.doc_id == "live_date_check"
    assert isinstance(captured["config"], Config)
    assert captured["config"].today == real_date(2027, 4, 15)
    assert captured["config"].today != REFERENCE_DATE


def test_demo_loads_12_simulated_bills_and_sets_security_headers():
    app = create_app(mode="demo", demo_dir=DEFAULT_DEMO_DIR)
    with TestClient(app) as client:
        r_idx = client.get("/")
        assert r_idx.status_code == 200
        assert r_idx.headers["x-content-type-options"] == "nosniff"
        assert r_idx.headers["x-frame-options"] == "DENY"
        assert "default-src 'self'" in r_idx.headers["content-security-policy"]

        r = client.get("/api/state")
        assert r.status_code == 200
        data = r.json()
        assert data["mode"] == "demo"
        assert data["any_simulated"] is True
        assert len(data["bills"]) == 12
        assert all(b["simulated"] is True for b in data["bills"])
        # Injection smoke bill has page flag
        inj = next(b for b in data["bills"] if b["doc_id"] == "ga00b22eb5d5")
        assert "instruction_like_text" in inj["flags"]


def test_upload_validation_rejects_bad_types_sizes_broken_files_and_too_many_pages(tmp_path: Path):
    runner = _SequentialFakeRunner(delay=0.01)
    app = create_app(
        mode="model",
        runner=runner,
        upload_dir=tmp_path / "uploads",
        max_upload_bytes=100_000,
        max_pdf_pages=2,
    )
    with TestClient(app) as client:
        # 1. Empty file
        r = client.post("/api/bills/upload", files=[("files", ("empty.jpg", b"", "image/jpeg"))])
        assert r.status_code == 400

        # 2. Oversized file (> 100 KB)
        r = client.post("/api/bills/upload", files=[("files", ("big.jpg", b"\xff\xd8\xff" + b"0" * 120_000, "image/jpeg"))])
        assert r.status_code == 413

        # 3. Disguised HTML pretending to be a JPG
        r = client.post(
            "/api/bills/upload",
            files=[("files", ("evil.jpg", b"<html><script>alert(1)</script></html>", "image/jpeg"))],
        )
        assert r.status_code == 415

        # 4. Broken JPEG (valid magic header, corrupt body)
        r = client.post(
            "/api/bills/upload",
            files=[("files", ("corrupt.jpg", b"\xff\xd8\xff\xe0" + b"broken-bytes-here", "image/jpeg"))],
        )
        assert r.status_code == 400

        # 5. Broken PDF
        r = client.post(
            "/api/bills/upload",
            files=[("files", ("corrupt.pdf", b"%PDF-1.7\nnot a real pdf", "application/pdf"))],
        )
        assert r.status_code == 400

        # 6. PDF exceeding page limit (3 pages > max 2)
        three_page_pdf = _make_pdf_bytes(3)
        r = client.post(
            "/api/bills/upload",
            files=[("files", ("many.pdf", three_page_pdf, "application/pdf"))],
        )
        assert r.status_code == 400
        assert "3 pages" in r.json()["detail"]


def test_upload_keeps_filename_out_of_paths_and_runs_one_bill_at_a_time(tmp_path: Path):
    upload_dir = tmp_path / "uploads"
    runner = _SequentialFakeRunner(delay=0.06)
    app = create_app(mode="model", runner=runner, upload_dir=upload_dir)

    with TestClient(app) as client:
        hostile_name = "../../etc/passwd_<script>alert(1)</script>.png"
        r = client.post(
            "/api/bills/upload",
            files=[
                ("files", (hostile_name, _make_png_bytes(), "image/png")),
                ("files", ("two_pages.pdf", _make_pdf_bytes(2), "application/pdf")),
            ],
        )
        assert r.status_code == 202
        created = r.json()["created"]
        assert len(created) == 3  # 1 PNG + 2 PDF pages

        # Verify uploaded filenames are NEVER used in disk paths
        saved_files = list(upload_dir.iterdir())
        assert len(saved_files) == 3
        for sf in saved_files:
            assert sf.parent == upload_dir
            assert sf.name.startswith("u_")
            assert sf.suffix == ".png"
            assert "passwd" not in sf.name
            assert "script" not in sf.name

        # Poll until worker finishes all 3 pages while app remains responsive
        deadline = time.time() + 10.0
        while time.time() < deadline:
            st = client.get("/api/state").json()
            if not st["queue_active"]:
                break
            time.sleep(0.05)

        final_state = client.get("/api/state").json()
        assert final_state["queue_active"] is False
        assert final_state["any_simulated"] is False
        assert all(b["processing_state"] == "done" for b in final_state["bills"])
        assert runner.max_concurrent == 1
        assert "reading_schema" in runner.stages_seen


def test_export_states_provenance_and_open_fields_guardrail():
    app = create_app(mode="demo", demo_dir=DEFAULT_DEMO_DIR)
    with TestClient(app) as client:
        state = client.get("/api/state").json()
        clean_id = "g036cc3e5731"     # 0 open fields -> finished
        wrong_id = "g25011283013"     # 2 open fields (total, amount_in_words)

        # 1. Finished bill exports CSV & JSON without extra confirmation
        r_csv = client.post("/api/export", json={"bill_ids": [clean_id], "format": "csv", "confirm_open_fields": False})
        assert r_csv.status_code == 200
        rows = list(csv.DictReader(io.StringIO(r_csv.text)))
        assert len(rows) == 12
        by_field = {row["field"]: row for row in rows}
        assert by_field["supplier_name"]["source"] == "accepted_by_pakka"
        assert by_field["cgst"]["source"] == "abstained"
        assert by_field["total"]["export_state"] == "finished"

        # 2. Bill with open fields MUST be blocked (HTTP 409) without explicit confirmation
        r_blocked = client.post(
            "/api/export",
            json={"bill_ids": [wrong_id], "format": "json", "confirm_open_fields": False},
        )
        assert r_blocked.status_code == 409
        assert r_blocked.json()["code"] == "open_fields_unconfirmed"

        # 3. With explicit confirmation, unfinished bill exports as exported_with_open_fields & unreviewed
        r_force = client.post(
            "/api/export",
            json={"bill_ids": [wrong_id], "format": "json", "confirm_open_fields": True},
        )
        assert r_force.status_code == 200
        forced = r_force.json()
        assert forced["bills"][0]["export_state"] == "exported_with_open_fields"
        assert forced["bills"][0]["fields"]["total"]["source"] == "unreviewed"
        # Suggestion was NOT applied automatically
        assert forced["bills"][0]["fields"]["total"]["value"] == "2,515.00"

        # 4. Correct one field, confirm the other -> bill becomes finished with accurate provenance!
        r1 = client.post(f"/api/bills/{wrong_id}/fields/total", json={"action": "correct", "value": "2,516.94"})
        assert r1.status_code == 200
        assert r1.json()["is_finished"] is False

        r2 = client.post(f"/api/bills/{wrong_id}/fields/amount_in_words", json={"action": "confirm"})
        assert r2.status_code == 200
        assert r2.json()["is_finished"] is True

        # Now exports cleanly with confirm_open_fields=False
        r_done = client.post(
            "/api/export",
            json={"bill_ids": [wrong_id], "format": "csv", "confirm_open_fields": False},
        )
        assert r_done.status_code == 200
        done_rows = {row["field"]: row for row in csv.DictReader(io.StringIO(r_done.text))}
        assert done_rows["supplier_name"]["source"] == "accepted_by_pakka"
        assert done_rows["total"]["source"] == "corrected_by_person"
        assert done_rows["total"]["value"] == "2,516.94"
        assert done_rows["amount_in_words"]["source"] == "confirmed_by_person"
        assert done_rows["total"]["export_state"] == "finished"

        # 5. Mark a field as not_on_bill -> provenance is marked_not_on_bill and value is empty
        r3 = client.post(f"/api/bills/{wrong_id}/fields/amount_in_words", json={"action": "not_on_bill"})
        assert r3.status_code == 200
        r_nb = client.post("/api/export", json={"bill_ids": [wrong_id], "format": "json", "confirm_open_fields": False})
        assert r_nb.status_code == 200
        nb_field = r_nb.json()["bills"][0]["fields"]["amount_in_words"]
        assert nb_field["source"] == "marked_not_on_bill"
        assert nb_field["value"] is None


def test_rebuild_demo_removes_simulated_flag_and_export_static_works(tmp_path: Path):
    res_dir = tmp_path / "real_results"
    img_dir = tmp_path / "real_images"
    demo_out = tmp_path / "rebuilt_demo"
    static_out = tmp_path / "static_site"
    res_dir.mkdir()
    img_dir.mkdir()

    doc = _sample_doc_result("real_bill_01")
    (res_dir / "real_bill_01.json").write_text(
        json.dumps(doc_result_to_dict(doc, simulated=True), indent=2),
        encoding="utf-8",
    )
    Image.new("RGB", (500, 700), (255, 255, 255)).save(img_dir / "real_bill_01.jpg", format="JPEG")

    # rebuild_demo strips simulated -> False
    entries = rebuild_demo(res_dir, img_dir, demo_out, simulated=False)
    assert len(entries) == 1
    assert entries[0]["simulated"] is False

    app = create_app(mode="demo", demo_dir=demo_out)
    with TestClient(app) as client:
        st = client.get("/api/state").json()
        assert st["any_simulated"] is False
        assert st["bills"][0]["simulated"] is False

    # export_static produces standalone static site without /static/ links
    exported = export_static(static_out, demo_out)
    assert exported["any_simulated"] is False
    assert (static_out / "index.html").is_file()
    assert (static_out / "styles.css").is_file()
    assert (static_out / "app.js").is_file()
    assert (static_out / "demo-data.js").is_file()
    assert (static_out / "images" / "real_bill_01.jpg").is_file()
    html = (static_out / "index.html").read_text(encoding="utf-8")
    assert "/static/" not in html
    assert "demo-data.js" in html
