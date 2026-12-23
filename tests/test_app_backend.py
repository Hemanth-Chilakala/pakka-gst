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


def test_demo_loads_12_real_patram_bills_and_sets_security_headers():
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
        assert data["any_simulated"] is False
        assert data["real_demo_output"] is True
        assert "SIGNAL" in data["policy_note"]
        assert "gate 8" in data["policy_note"]
        assert len(data["bills"]) == 12
        assert all(b["simulated"] is False for b in data["bills"])
        # Injection bill has instruction_like_text flag; combined bill has several_documents page hold
        inj = next(b for b in data["bills"] if b["doc_id"] == "gb86b82fca13")
        assert "instruction_like_text" in inj["flags"]
        hold = next(b for b in data["bills"] if b["doc_id"] == "g37db5b416c2")
        assert "several_documents" in hold["flags"]
        assert hold["page_hold"] is True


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
        clean_id = "g89fdcc2884b"     # 0 open fields -> finished, with abstained CGST/SGST
        wrong_id = "ge941a83be20"     # 4 open fields (taxable_value, cgst, sgst with suggestion 982.14, total)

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
        assert forced["bills"][0]["fields"]["sgst"]["source"] == "unreviewed"
        # Suggestion (982.14) was NOT applied automatically
        assert forced["bills"][0]["fields"]["sgst"]["value"] == "582.14"

        # 4. Correct sgst and confirm the other three open fields -> bill becomes finished with accurate provenance!
        r1 = client.post(f"/api/bills/{wrong_id}/fields/sgst", json={"action": "correct", "value": "982.14"})
        assert r1.status_code == 200
        assert r1.json()["is_finished"] is False

        for fname in ("taxable_value", "cgst"):
            rx = client.post(f"/api/bills/{wrong_id}/fields/{fname}", json={"action": "confirm"})
            assert rx.status_code == 200
            assert rx.json()["is_finished"] is False

        r2 = client.post(f"/api/bills/{wrong_id}/fields/total", json={"action": "confirm"})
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
        assert done_rows["sgst"]["source"] == "corrected_by_person"
        assert done_rows["sgst"]["value"] == "982.14"
        assert done_rows["total"]["source"] == "confirmed_by_person"
        assert done_rows["total"]["export_state"] == "finished"

        # 5. Mark a field as not_on_bill -> provenance is marked_not_on_bill and value is empty
        r3 = client.post(f"/api/bills/{wrong_id}/fields/total", json={"action": "not_on_bill"})
        assert r3.status_code == 200
        r_nb = client.post("/api/export", json={"bill_ids": [wrong_id], "format": "json", "confirm_open_fields": False})
        assert r_nb.status_code == 200
        nb_field = r_nb.json()["bills"][0]["fields"]["total"]
        assert nb_field["source"] == "marked_not_on_bill"
        assert nb_field["value"] is None


def test_build_real_demo_refuses_non_fit_roles_and_missing_cache(tmp_path: Path):
    from app.build_real_demo import build_real_demo
    from pakka.trust.model import default_policy
    from pakka.types import MissingGeneration

    # 1. Refuses any bill whose role/split is not "fit"
    bad_manifest = tmp_path / "bad.jsonl"
    bad_manifest.write_text(
        json.dumps({"id": "g_cal_01", "split": "calibrate", "image": "images/calibrate/g_cal_01.jpg"}) + "\n",
        encoding="utf-8",
    )
    pol_path = tmp_path / "pol.json"
    default_policy().save(pol_path)
    empty_cache = tmp_path / "empty_cache"
    empty_cache.mkdir()

    with pytest.raises(ValueError, match="Refusing non-fit bill"):
        build_real_demo(empty_cache, pol_path, tmp_path / "out", manifest_path=bad_manifest, bill_ids=["g_cal_01"])

    # 2. Refuses P05..P20 IDs even if listed
    fit_manifest = tmp_path / "fit.jsonl"
    img_dir = tmp_path / "images" / "fit"
    img_dir.mkdir(parents=True)
    Image.new("RGB", (300, 400), (255, 255, 255)).save(img_dir / "g_fit_01.jpg", format="JPEG")
    fit_manifest.write_text(
        json.dumps({"id": "g_fit_01", "split": "fit", "image": "images/fit/g_fit_01.jpg", "condition": "clean", "family": "tally_grid"}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Refusing restricted bill ID"):
        build_real_demo(empty_cache, pol_path, tmp_path / "out", manifest_path=fit_manifest, images_root=tmp_path, bill_ids=["P05"])

    # 3. Missing cached generation raises MissingGeneration (never falls back to sample data)
    with pytest.raises(MissingGeneration):
        build_real_demo(empty_cache, pol_path, tmp_path / "out", manifest_path=fit_manifest, images_root=tmp_path, bill_ids=["g_fit_01"])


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


def _make_exif_jpeg(orientation: int) -> bytes:
    """Create a JPEG that represents an upright 200x400 portrait bill with RED top-left and BLUE bottom-right,
    stored rotated on disk with the given EXIF Orientation tag (3=180, 6=90CW, 8=270CW)."""
    upright = Image.new("RGB", (200, 400), (255, 255, 255))
    # Paint clear asymmetric corner markers (40x40 blocks survive JPEG compression cleanly)
    for x in range(40):
        for y in range(40):
            upright.putpixel((x, y), (220, 20, 20))            # top-left = RED
            upright.putpixel((199 - x, 399 - y), (20, 40, 220))  # bottom-right = BLUE

    # Invert the EXIF transform to obtain the raw stored orientation on a phone camera sensor
    if orientation == 3:
        stored = upright.transpose(Image.Transpose.ROTATE_180)
    elif orientation == 6:
        stored = upright.transpose(Image.Transpose.ROTATE_90)
    elif orientation == 8:
        stored = upright.transpose(Image.Transpose.ROTATE_270)
    else:
        stored = upright

    exif = stored.getexif()
    exif[0x0112] = orientation
    buf = io.BytesIO()
    stored.save(buf, format="JPEG", quality=98, exif=exif)
    return buf.getvalue()


def test_exif_rotated_phone_photos_come_out_upright():
    from app.validation import validate_upload

    for orient in (3, 6, 8):
        raw = _make_exif_jpeg(orient)
        pages = validate_upload(raw, filename=f"phone_{orient}.jpg")
        assert len(pages) == 1
        page = pages[0]
        assert (page.width, page.height) == (200, 400), f"Orientation {orient} did not transpose to portrait"
        tl = page.image.getpixel((15, 15))
        br = page.image.getpixel((185, 385))
        assert tl[0] > 180 and tl[2] < 60, f"Orientation {orient}: top-left not RED ({tl})"
        assert br[2] > 180 and br[0] < 60, f"Orientation {orient}: bottom-right not BLUE ({br})"


def test_huge_pixel_photo_and_errors_give_clear_messages_without_traceback(tmp_path: Path):
    from app.__main__ import main as app_main
    from app.validation import UploadValidationError, validate_upload
    from pakka.types import MissingGeneration

    # 1. Huge pixel dimensions (> max_pixels) -> clear message, no stack trace
    img_bytes = _make_png_bytes(width=400, height=400)
    with pytest.raises(UploadValidationError) as exc_info:
        validate_upload(img_bytes, filename="huge.png", max_pixels=100_000)
    assert "too large" in exc_info.value.message.lower()
    assert "400x400" in exc_info.value.message
    bomb_bytes = _make_png_bytes(width=600, height=600)
    with pytest.raises(UploadValidationError) as bomb_exc:
        validate_upload(bomb_bytes, filename="bomb.png", max_pixels=100_000)
    assert "too large" in bomb_exc.value.message.lower()
    assert "100,000" in bomb_exc.value.message

    # 2. No GPU and no cached answer during live processing -> clean error message in bill state
    class _MissingCacheRunner:
        policy_note = "cache only"
        calibrated = False
        calibration_note = "not calibrated"
        ocr_engines = ["Tesseract"]
        ocr_warning = "Running with one OCR engine (Tesseract only)."
        only_proven = True
        only_proven_connected = False
        only_proven_note = "Accepting proven values only."

        def run_bill(self, image, doc_id, on_progress=None):
            raise MissingGeneration("deadbeef12345678")

    app = create_app(mode="cache", runner=_MissingCacheRunner(), upload_dir=tmp_path / "uploads")
    with TestClient(app) as client:
        r = client.post("/api/bills/upload", files=[("files", ("new.png", _make_png_bytes(), "image/png"))])
        assert r.status_code == 202
        deadline = time.time() + 5.0
        while time.time() < deadline:
            st = client.get("/api/state").json()
            if not st["queue_active"]:
                break
            time.sleep(0.05)
        bill = client.get("/api/state").json()["bills"][0]
        assert bill["processing_state"] == "error"
        assert "no cached model answer" in bill["error_message"].lower()
        assert "deadbeef" not in bill["error_message"]
        assert "Traceback" not in bill["error_message"]

    # 3. CLI with nonexistent model folder -> exit code 2, clear message, no traceback
    import contextlib

    err_buf = io.StringIO()
    with contextlib.redirect_stderr(err_buf):
        rc = app_main(["--model", str(tmp_path / "missing_weights")])
    assert rc == 2
    err_text = err_buf.getvalue()
    assert "not found" in err_text.lower()
    assert "Traceback" not in err_text


def test_dual_ocr_wiring_and_missing_rapid_notice(tmp_path: Path, monkeypatch):
    import sys
    import types

    from app.runner import build_witnesses
    from pakka.signals.download_rapid_models import MODELS
    from pakka.signals.witness import TesseractWitness
    from pakka.signals.witness_rapid import RapidWitness

    # Ensure rapidocr/onnxruntime look importable for this unit test
    monkeypatch.setitem(sys.modules, "rapidocr", types.ModuleType("rapidocr"))
    monkeypatch.setitem(sys.modules, "onnxruntime", types.ModuleType("onnxruntime"))

    # 1. Missing Rapid models -> Tesseract only + explicit warning
    empty_models = tmp_path / "no_models"
    empty_models.mkdir()
    w1, eng1, warn1 = build_witnesses(tmp_path / "cache1", rapid_model_dir=empty_models)
    assert len(w1) == 1
    assert isinstance(w1[0], TesseractWitness)
    assert eng1 == ["Tesseract"]
    assert "Tesseract only" in warn1
    assert "download_rapid_models" in warn1

    # 2. Rapid models present -> [TesseractWitness, RapidWitness] with Tesseract first
    full_models = tmp_path / "models"
    full_models.mkdir()
    for spec in MODELS.values():
        (full_models / spec.filename).write_bytes(b"stub")
    w2, eng2, warn2 = build_witnesses(tmp_path / "cache2", rapid_model_dir=full_models)
    assert len(w2) == 2
    assert isinstance(w2[0], TesseractWitness)
    assert isinstance(w2[1], RapidWitness)
    assert eng2 == ["Tesseract", "RapidOCR"]
    assert warn2 == ""


def test_frozen_plan_config_load_and_uncalibrated_fallback(tmp_path: Path):
    from datetime import date

    from app.runner import load_pipeline_config
    from pakka.pipeline import Config

    # 1. Missing plan -> Config.live() + "not calibrated"
    cfg_miss, cal_miss, note_miss = load_pipeline_config(tmp_path / "missing_plan.json")
    assert isinstance(cfg_miss, Config)
    assert cfg_miss.today == date.today()
    assert cal_miss is False
    assert note_miss == "not calibrated"

    # 2. Unreadable/corrupt plan -> Config.live() + "not calibrated"
    bad_plan = tmp_path / "bad_plan.json"
    bad_plan.write_text("{not valid json", encoding="utf-8")
    cfg_bad, cal_bad, note_bad = load_pipeline_config(bad_plan)
    assert cal_bad is False
    assert note_bad == "not calibrated"

    # 3. Valid frozen plan -> uses frozen config values + today
    good_plan = tmp_path / "good_plan.json"
    good_plan.write_text(
        json.dumps({"sets": {"gst": {"version": {"config": {"crop": False, "doubt_belief": 0.91}}}}}),
        encoding="utf-8",
    )
    cfg_ok, cal_ok, note_ok = load_pipeline_config(good_plan)
    assert cfg_ok.crop is False
    assert cfg_ok.doubt_belief == 0.91
    assert cfg_ok.today == date.today()
    assert cal_ok is True
    assert "frozen plan" in note_ok


def test_only_proven_policy_switch_adapter_and_endpoint():
    from dataclasses import replace

    from app.policy_adapter import has_dual_policy_support, select_policy_for_mode
    from pakka.trust.model import SYSTEMS, default_policy

    assert has_dual_policy_support() is True

    # Explicit dual policies connect directly
    sel_gate = select_policy_for_mode(None, only_proven=True, gate_policy="G", signal_policy="S")
    assert sel_gate.connected is True and sel_gate.policy == "G"
    sel_sig = select_policy_for_mode(None, only_proven=False, gate_policy="G", signal_policy="S")
    assert sel_sig.connected is True and sel_sig.policy == "S"

    # Connected to pakka.trust.model Policy.with_mode(GATE / SIGNAL):
    # 1. SIGNAL-fitted policy adds the 'proof' veto and drops certification in GATE mode.
    base_gate = default_policy()
    signal_sys = replace(SYSTEMS["ours"], blocks=tuple(b for b in SYSTEMS["ours"].blocks if b != "proof"))
    signal_pol = replace(base_gate, model=replace(base_gate.model, system=signal_sys), certified=True, note="certified")
    s_gate = select_policy_for_mode(signal_pol, only_proven=True)
    assert s_gate.connected is True
    assert "proof" in s_gate.policy.model.system.blocks
    assert s_gate.policy.certified is False
    assert "proven values only" in s_gate.policy.note
    s_sig = select_policy_for_mode(signal_pol, only_proven=False)
    assert s_sig.connected is True
    assert "proof" not in s_sig.policy.model.system.blocks
    assert s_sig.policy.certified is True

    # 2. GATE-fitted policy keeps its 'proof' veto in both modes and states so clearly.
    g_off = select_policy_for_mode(base_gate, only_proven=False)
    assert g_off.connected is True
    assert "proof" in g_off.policy.model.system.blocks
    assert "fitted with the proof veto" in g_off.note

    # Endpoint toggles cleanly in app
    app = create_app(mode="demo", demo_dir=DEFAULT_DEMO_DIR)
    with TestClient(app) as client:
        st0 = client.get("/api/state").json()
        assert st0["only_proven"] is True
        assert st0["calibration_note"] == "not calibrated"

        r_off = client.post("/api/settings/policy", json={"only_proven": False})
        assert r_off.status_code == 200
        assert r_off.json()["only_proven"] is False
        assert client.get("/api/state").json()["only_proven"] is False

        r_on = client.post("/api/settings/policy", json={"only_proven": True})
        assert r_on.status_code == 200
        assert r_on.json()["only_proven"] is True


def test_one_line_status_and_provenance_for_adopted_and_reviewed_fields():
    from app.models import doc_result_to_dict, normalize_doc_dict, summarize_bill
    from pakka.types import RuleOutcome

    fields = []
    for name in GST_FIELDS:
        if name == "supplier_gstin":
            fields.append(
                FieldResult(
                    name=name,
                    value="27MRKXJ1282W1Z2",
                    status=Status.ACCEPT,
                    trust=0.97,
                    reasons=["The value is printed next to the right label.", "It fits the GST checks."],
                    signals={"agree": 1.0, "evidence": 1.0, "rule_pass": 1.0, "crop_changed": 1.0},
                    read_a="27MRKXJ1282W1Z3",
                    read_b="27MRKXJ1282W1Z2",
                    read_crop="27MRKXJ1282W1Z2",
                    status_before_crop=Status.REVIEW,
                    rules={"supplier_gstin:checksum": RuleOutcome.PASS},
                )
            )
        elif name == "invoice_no":
            fields.append(
                FieldResult(
                    name=name,
                    value="INV-99",
                    status=Status.REVIEW,
                    trust=0.5,
                    reasons=["Two readings disagree."],
                    signals={"agree": 1.0, "evidence": 1.0},
                    read_a="INV-98",
                    read_b="INV-99",
                )
            )
        else:
            fields.append(
                FieldResult(
                    name=name,
                    value="ok",
                    status=Status.ACCEPT,
                    trust=0.99,
                    reasons=["Two different readings agree."],
                    read_a="ok",
                    read_b="ok",
                )
            )

    doc = normalize_doc_dict(doc_result_to_dict(DocResult("prov_1", fields, flags=["not_a_purchase_bill"])))
    view = summarize_bill("prov_1", doc, {}, display_name="Credit Note")
    assert view["page_hold"] is True

    by_name = {f["name"]: f for f in view["fields"]}
    for f in view["fields"]:
        assert f["status_line"] and "\n" not in f["status_line"]

    gstin = by_name["supplier_gstin"]
    assert gstin["is_adopted"] is True
    assert gstin["reading_source"] == "closer_look"
    assert "closer look" in gstin["provenance_line"].lower()
    assert "27MRKXJ1282W1Z3" in gstin["provenance_line"]
    assert "ocr at this label" in gstin["provenance_line"].lower()
    assert "gst checks" in gstin["provenance_line"].lower()

    inv = by_name["invoice_no"]
    assert inv["is_adopted"] is True
    assert inv["reading_source"] == "page_text"
    assert "page text" in inv["provenance_line"].lower()
    assert "ocr at this label" in inv["provenance_line"].lower()
