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


def test_pipeline_runner_passes_real_today_to_config(tmp_path: Path, monkeypatch):
    from datetime import date as real_date

    import app.runner as runner_mod
    from pakka.pipeline import REFERENCE_DATE

    captured: dict[str, object] = {}

    class _FakePipeline:
        def __init__(self, reader, witness=None, policy=None, config=None):
            captured["config"] = config

        def run(self, image, doc_id="document"):
            return _sample_doc_result(doc_id)

    class _FakeDate(real_date):
        @classmethod
        def today(cls):
            return real_date(2027, 4, 15)

    r = runner_mod.PipelineRunner(cache_only=True, cache_dir=tmp_path / "cache")
    r._pipeline_cls = _FakePipeline
    monkeypatch.setattr(runner_mod, "date", _FakeDate)
    assert r.run_bill(Image.new("RGB", (64, 64), (255, 255, 255)), "live_date_check").doc_id == "live_date_check"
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
        assert data["policy_kind"] == "main"
        assert data["policy_note"].startswith("Main version, weights set on development bills")
        assert "SIGNAL (gate 8" in data["policy_technical"]
        assert all(b["policy_label"] == data["policy_note"] for b in data["bills"])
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
        assert forced["bills"][0]["version"].startswith("Main version")
        assert "SIGNAL" in forced["bills"][0]["version_technical"]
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
        rc = app_main(["--version", "1", "--model", str(tmp_path / "missing_weights")])
    assert rc == 2
    err_text = err_buf.getvalue()
    assert "not found" in err_text.lower()
    assert "Traceback" not in err_text


def test_dual_ocr_wiring_and_missing_engine_notice(tmp_path: Path, monkeypatch):
    import app.runner as runner_mod
    from pakka.signals.witness import TesseractWitness
    from pakka.signals.witness_rapid import RapidWitness

    def build(tesseract: str, rapid: str):
        monkeypatch.setattr(runner_mod, "_tesseract_problem", lambda: tesseract)
        monkeypatch.setattr(runner_mod, "_rapid_problem", lambda _dir: rapid)
        witnesses, running, warning = runner_mod.build_witnesses(tmp_path)
        # Tesseract first, both always present, both on the folder that the evaluation fills
        assert [type(w) for w in witnesses] == [TesseractWitness, RapidWitness]
        assert {w.dir for w in witnesses} == {tmp_path / "witness"}
        return running, warning

    assert build("", "") == (["Tesseract", "RapidOCR"], "")
    running, warning = build("", "no RapidOCR here.")
    assert running == ["Tesseract"]
    assert "one of two OCR engines" in warning and "no RapidOCR here." in warning
    running, warning = build("no Tesseract here.", "")
    assert running == ["RapidOCR"] and "no Tesseract here." in warning
    assert "No OCR engine can run" in build("a", "b")[1]


def test_missing_rapid_models_are_reported(tmp_path: Path):
    from app.runner import _rapid_problem

    assert "download_rapid_models" in _rapid_problem(tmp_path)


def test_plan_settings_are_read_in_full_and_a_bad_plan_is_an_error(tmp_path: Path):
    from datetime import date

    from app.policy_adapter import load_plan
    from app.runner import pipeline_config
    from pakka.pipeline import Config

    with pytest.raises(FileNotFoundError, match="plan not found"):
        load_plan(tmp_path / "missing_plan.json")
    bad = tmp_path / "bad_plan.json"
    for text in ("{not valid json", "{}", "[]"):
        bad.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError, match="not a Pakka evaluation plan"):
            load_plan(bad)

    good = tmp_path / "good_plan.json"
    body = {"settings": {"pipeline": {"doubt_belief": 0.91, "today": "2026-12-31"}}, "sets": {"gst": {"version": {"config": {"crop": False}}}}}
    good.write_text(json.dumps(body), encoding="utf-8")
    assert pipeline_config(load_plan(good)) == Config(crop=False, doubt_belief=0.91, today=date.today())
    body["settings"]["pipeline"]["new_setting"] = 1
    good.write_text(json.dumps(body), encoding="utf-8")
    with pytest.raises(ValueError, match="new_setting"):
        pipeline_config(load_plan(good))

    # No plan: the settings that the policy itself was measured with
    assert pipeline_config(None, {"adopt_crop": False, "engines": []}).adopt_crop is False


def test_app_uses_the_same_settings_as_the_evaluation():
    from app.policy_adapter import load_plan
    from app.runner import ocr_as_planned, pipeline_config
    from evals import protocol

    plan, config = load_plan(), pipeline_config(load_plan())
    assert config == protocol.pipeline_config()
    assert config.crop and config.adopt_crop and config.turn and config.defend and config.lower_share == 0.35
    assert ocr_as_planned(plan)
    plan["settings"]["ocr"]["settings"]["rapid"]["page"] = "v0"
    assert not ocr_as_planned(plan)


def _frozen_policy(threshold: int = 0, *, certified: bool = False, system: str = "ours"):
    """A stand-in for results/policies/gst_ours.json: the weights and thresholds of the frozen plan, through the same `freeze` and
    `save` as evals/run.py. The scored run adds only the certificate, the threshold that passed and the display probability."""
    from app.policy_adapter import load_plan
    from evals.systems import setup
    from pakka.trust.model import Certificate, Plan, System, Trial, TrustModel, freeze

    gst = load_plan()["sets"]["gst"]
    e = gst["systems"][system]
    model = TrustModel(System(system, tuple(e["signals"]), tuple(e["vetoes"]), e["stage"]), e["weights"], e["ridge"], frozenset({"fit-0000"}), "gst")
    plan = Plan(**{k: tuple(v) if isinstance(v, list) else v for k, v in e.items() if k in Plan.__dataclass_fields__})
    t = plan.thresholds[threshold]
    trials = [Trial(t, 1.0, 100.0, 0.0, 4.0, 3.0, True, 0.01), Trial(plan.thresholds[-1], 1.0, 200.0, 50.0, float("-inf"), 3.0, False, 1.0)]
    policy = freeze(model, plan, Certificate(plan.target, plan.alpha, 400, trials, t), [], setup=setup("gst", gst["version"]))
    if not certified:
        from dataclasses import replace

        policy = replace(policy, certified=False, note="empirical, not certified", certificate=replace(policy.certificate, threshold=None))
    return policy


@pytest.fixture
def both_engines(monkeypatch):
    import app.runner as runner_mod

    monkeypatch.setattr(runner_mod, "_tesseract_problem", lambda: "")
    monkeypatch.setattr(runner_mod, "_rapid_problem", lambda _dir: "")


def test_switch_starts_where_the_policy_stands_and_names_the_version(tmp_path: Path, both_engines, monkeypatch):
    import app.runner as runner_mod
    from pakka.trust.model import default_policy

    def runner(policy, name):
        policy.save(tmp_path / name)
        return runner_mod.PipelineRunner(cache_only=True, cache_dir=tmp_path / "cache", policy_path=tmp_path / name)

    # SIGNAL: off at the start, can be turned on, and then it is neither certified nor called the main version
    r = runner(_frozen_policy(certified=True), "signal.json")
    app = create_app(mode="cache", runner=r, upload_dir=tmp_path / "up")
    with TestClient(app) as client:
        st = client.get("/api/state").json()
        assert (st["only_proven"], st["only_proven_locked"], st["only_proven_available"]) == (False, False, True)
        assert (st["policy_kind"], st["policy_state"], st["calibrated"]) == ("main", "certified", True)
        assert "proof" not in r.selection.policy.model.system.blocks
        on = client.post("/api/settings/policy", json={"only_proven": True}).json()
        assert (on["only_proven"], on["policy_kind"], on["policy_state"], on["calibrated"]) == (True, "strict", "strict", False)
        assert "not the main evaluated version" in on["only_proven_note"] and "from now on" in on["only_proven_note"]
        assert "proof" in r.selection.policy.model.system.blocks
        off = client.post("/api/settings/policy", json={"only_proven": False}).json()
        assert off == {k: st[k] for k in off}

    # GATE: on, and it stays on
    r = runner(_frozen_policy(certified=True, system="ours_gate"), "gate.json")
    with TestClient(create_app(mode="cache", runner=r, upload_dir=tmp_path / "up2")) as client:
        st = client.get("/api/state").json()
        assert (st["only_proven"], st["only_proven_locked"], st["policy_kind"]) == (True, True, "gate")
        assert client.post("/api/settings/policy", json={"only_proven": False}).status_code == 409
        assert client.get("/api/state").json()["only_proven"] is True

    assert runner(_frozen_policy(), "empirical.json").version.state == "not_confirmed"
    assert runner(default_policy(), "hand.json").version.as_state()["policy_kind"] == "hand"
    changed = _frozen_policy()
    changed.model.weights[0] += 0.1
    assert runner(changed, "custom.json").version.kind == "custom"

    # A certified policy on a machine without the second OCR engine is not the tested version, and the page says so
    monkeypatch.setattr(runner_mod, "_rapid_problem", lambda _dir: "gone.")
    r = runner(_frozen_policy(certified=True), "signal.json")
    assert (r.version.kind, r.version.state) == ("main", "changed")


def _figures(name: str) -> tuple[str, str]:
    s = json.loads((REPO / "results" / "gst.json").read_text(encoding="utf-8"))["stats"][name]
    return tuple(f"{100 * s[k]['num'] / s[k]['den']:.1f}" for k in ("coverage", "wrong_rate"))


def test_default_start_is_the_tested_version_and_the_switch_uses_the_tested_strict_one(tmp_path: Path, both_engines, monkeypatch):
    import app.runner as runner_mod
    from app.policy_adapter import DEFAULT_POLICY, PROVEN_POLICY
    from pakka.trust.model import Policy

    folder = REPO / "results" / "policies"
    assert DEFAULT_POLICY == folder / "gst_ours.json"
    r = runner_mod.PipelineRunner(cache_only=True, cache_dir=tmp_path)
    assert r.selection.policy == Policy.load(folder / "gst_ours.json", "gst")
    with TestClient(create_app(mode="cache", runner=r, upload_dir=tmp_path / "up")) as client:
        off = client.get("/api/state").json()
        m = off["measured"]
        assert (off["policy_kind"], off["policy_state"], m["bills"]) == ("main", "certified", 84)
        assert (m["accepted"], m["wrong"]) == _figures("ours") and (m["proven_accepted"], m["proven_wrong"]) == _figures("ours_gate")
        on = client.post("/api/settings/policy", json={"only_proven": True}).json()
        assert (on["policy_kind"], on["only_proven_code"]) == ("strict", "strict")
        assert (on["measured"]["accepted"], on["measured"]["wrong"]) == _figures("ours_gate") and "proven_accepted" not in on["measured"]
        assert r.selection.policy == Policy.load(folder / PROVEN_POLICY, "gst")

    # No figure for anything else than what was tested: another threshold, another policy, a missing engine, or no report
    def measured(policy, name):
        policy.save(tmp_path / name)
        run = runner_mod.PipelineRunner(cache_only=True, cache_dir=tmp_path, policy_path=tmp_path / name)
        first = run.version.measured
        run.set_only_proven(True)
        return first, run.version.measured

    assert measured(_frozen_policy(certified=True), "other_threshold.json") == (None, None)
    assert measured(_frozen_policy(), "not_certified.json") == (None, None)
    monkeypatch.setattr(runner_mod, "load_results", lambda: None)
    assert runner_mod.PipelineRunner(cache_only=True, cache_dir=tmp_path).version.measured is None
    monkeypatch.undo()
    monkeypatch.setattr(runner_mod, "_tesseract_problem", lambda: "gone.")
    monkeypatch.setattr(runner_mod, "_rapid_problem", lambda _dir: "")
    r = runner_mod.PipelineRunner(cache_only=True, cache_dir=tmp_path)
    assert (r.version.state, r.version.measured) == ("changed", None)
    r.set_only_proven(True)
    assert (r.version.state, r.version.measured) == ("changed", None)


def test_demo_and_static_switch_is_locked_in_the_true_position(tmp_path: Path):
    from app.policy_adapter import stored_state

    with TestClient(create_app(mode="demo", demo_dir=DEFAULT_DEMO_DIR)) as client:
        st = client.get("/api/state").json()
        assert client.post("/api/settings/policy", json={"only_proven": True}).status_code == 409
        assert client.get("/api/state").json()["only_proven"] is False
    static = export_static(tmp_path / "site", DEFAULT_DEMO_DIR)
    for s in (st, static):
        assert (s["only_proven"], s["only_proven_available"], s["only_proven_locked"], s["only_proven_code"]) == (False, True, True, "stored")

    assert stored_state([{"meta": {"policy_kind": "gate", "policy_state": "certified"}}])["only_proven"] is True
    assert stored_state([{"simulated": True}])["only_proven_available"] is False


def test_cache_only_accepts_one_file_of_answers(tmp_path: Path, both_engines):
    from app.runner import PipelineRunner

    answers = tmp_path / "answers.jsonl"
    answers.write_text("", encoding="utf-8")
    assert PipelineRunner(cache_only=True, cache_dir=answers)._witnesses[0].dir == tmp_path / "witness"


def test_a_wrong_policy_file_gives_a_plain_message(tmp_path: Path):
    from app.runner import PipelineRunner

    for name, text in (("a.json", "# Pakka"), ("b.json", "{}"), ("c.json", "[]")):
        (tmp_path / name).write_text(text, encoding="utf-8")
        with pytest.raises(ValueError, match="not a Pakka policy"):
            PipelineRunner(cache_only=True, cache_dir=tmp_path, policy_path=tmp_path / name)
    with pytest.raises(FileNotFoundError, match="Policy file not found"):
        PipelineRunner(cache_only=True, cache_dir=tmp_path, policy_path=tmp_path / "gone.json")


def test_released_answers_are_only_read(tmp_path: Path, monkeypatch):
    import app.runner as runner_mod

    monkeypatch.setattr(runner_mod, "_tesseract_problem", lambda: "Tesseract is not installed.")
    r = runner_mod.PipelineRunner(cache_only=True, cache_dir=RELEASED)      # needs no OCR engine: the words are stored
    assert (r.ocr_warning, r.version.state, [w.live for w in r._witnesses]) == ("", "certified", [False, False])
    for folder in (RELEASED, RELEASED / "mine"):
        with pytest.raises(ValueError, match="released answers"):
            runner_mod.PipelineRunner(server_url="http://127.0.0.1:9", cache_dir=folder)


def test_remote_model_server_is_named(tmp_path: Path, monkeypatch):
    import app.runner as runner_mod
    import pakka.reader.http as http_mod

    monkeypatch.setattr(http_mod, "HttpReader", lambda *a, **k: object())
    tok = tmp_path / "tokenizer.json"
    tok.write_text("{}", encoding="utf-8")
    make = lambda url: runner_mod.PipelineRunner(server_url=url, tokenizer=tok, cache_dir=tmp_path / "cache")
    assert make("http://127.0.0.1:8000").app_state()["remote_host"] == ""
    assert make("http://gpu.example:8000").app_state()["remote_host"] == "gpu.example"


REPO = Path(__file__).resolve().parent.parent
RELEASED = REPO / "cache"
DEMO_IMAGES = sorted((DEFAULT_DEMO_DIR / "images").glob("*.jpg"))


@pytest.mark.skipif(not list(RELEASED.glob("*.jsonl*")), reason="the released answers are not in cache/")
def test_app_decides_exactly_like_the_pipeline_on_the_same_answers(tmp_path: Path, both_engines):
    """Upload the 12 development bills of the demo through the API and compare every field with a direct `Pipeline` run."""
    from dataclasses import asdict

    from app.runner import PipelineRunner
    from evals import config as eval_config, ocr, protocol
    from pakka.pipeline import Pipeline
    from pakka.reader import ReplayReader
    from pakka.trust import Policy

    policy_path = tmp_path / "gst_ours.json"
    Policy.load(REPO / "results" / "policies" / "gst_ours.json", "gst").save(policy_path)
    runner = PipelineRunner(cache_only=True, cache_dir=RELEASED, policy_path=policy_path, plan_path=REPO / "evals" / "frozen_plan.json")
    assert not any(w.live for w in runner._witnesses)   # cached words only, and nothing new is written into cache/
    direct = Pipeline(ReplayReader(RELEASED), ocr.witnesses("gst", RELEASED / "witness", live=False), Policy.load(policy_path, "gst"),
                      protocol.pipeline_config(eval_config.PLAN))
    assert runner._base_config == direct.config and runner.selection.policy == direct.policy

    app = create_app(mode="cache", runner=runner, upload_dir=tmp_path / "up")
    with TestClient(app) as client:
        files = [("files", (p.name, p.read_bytes(), "image/jpeg")) for p in DEMO_IMAGES]
        created = client.post("/api/bills/upload", files=files).json()["created"]
        deadline = time.time() + 120
        while client.get("/api/state").json()["queue_active"] and time.time() < deadline:
            time.sleep(0.2)
        seen = 0
        for made, path in zip(created, DEMO_IMAGES, strict=True):
            view = client.get(f"/api/bills/{made['bill_id']}").json()
            assert view["processing_state"] == "done", view["error_message"]
            with Image.open(path) as im:
                doc = direct.run(im, made["bill_id"])
            expected = doc_result_to_dict(doc)
            shown = [{k: f[k] for k in e} for f, e in zip(view["fields"], expected["fields"], strict=True)]
            assert shown == expected["fields"], path.name
            assert (view["flags"], view["calls"], view["tokens"]) == (expected["flags"], expected["calls"], expected["tokens"])
            assert view["policy_label"].startswith("Main version")
            seen += len(shown)
    assert seen == 144
    assert asdict(runner.last_version)["kind"] == "main"


@pytest.mark.skipif(not list(RELEASED.glob("*.jsonl*")), reason="the released answers are not in cache/")
def test_one_command_rebuilds_the_demo_with_the_plain_label(tmp_path: Path, capsys):
    from app.build_real_demo import main

    assert main(["--policy", str(REPO / "results" / "policies" / "gst_ours.json"), "--out", str(tmp_path / "demo")]) == 0
    out = capsys.readouterr().out
    assert "Main version, weights set on development bills" in out and "WARNING" not in out
    with TestClient(create_app(mode="demo", demo_dir=tmp_path / "demo")) as client:
        st = client.get("/api/state").json()
    assert (len(st["bills"]), st["policy_kind"], st["policy_state"], st["only_proven"]) == (12, "main", "certified", False)
    assert (st["measured"]["accepted"], st["measured"]["wrong"]) == _figures("ours")
    for made in (tmp_path / "demo").rglob("*.json"):          # the demo in the repository is this build
        assert json.loads(made.read_text(encoding="utf-8")) == json.loads((DEFAULT_DEMO_DIR / made.relative_to(tmp_path / "demo")).read_text(encoding="utf-8"))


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


@pytest.mark.parametrize("args, folder", [(["--model", "weights"], "local/app_cache"), (["--cache-only"], "cache"), (["--model", "weights", "--cache", "mine"], "mine")])
def test_own_bills_stay_out_of_the_released_answers(monkeypatch, args, folder):
    import app.__main__ as cli
    import app.runner as runner

    seen = []

    def stop(*a, **k):
        seen.append(Path(k["cache_dir"]).as_posix())
        raise FileNotFoundError("stopped by the test")

    monkeypatch.setattr(runner, "PipelineRunner", stop)
    assert cli.main(["--version", "1", *args]) == 2
    assert seen == [folder]
