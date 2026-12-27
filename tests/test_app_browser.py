"""Playwright Chromium end-to-end tests for Pakka review desk (keyboard flow, XSS, Hindi, export, static, viewports)."""
from __future__ import annotations

import functools
import http.server
import json
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from PIL import Image
from playwright.sync_api import sync_playwright

from app.export_static import export_static
from app.models import doc_result_to_dict
from app.rebuild_demo import rebuild_demo
from app.server import DEFAULT_DEMO_DIR, create_app
from pakka.types import GST_FIELDS, DocResult, FieldResult, Status


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _LiveServer:
    def __init__(self, app):
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        config = uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="error")
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def __enter__(self) -> str:
        self._thread.start()
        deadline = time.time() + 10.0
        while not self._server.started and time.time() < deadline:
            time.sleep(0.05)
        assert self._server.started, "Uvicorn test server failed to start"
        return self.url

    def __exit__(self, *_exc):
        self._server.should_exit = True
        self._thread.join(timeout=5.0)


class _StaticFileServer:
    def __init__(self, directory: Path):
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))

        class QuietHandler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(directory), **kwargs)

            def log_message(self, format, *args):
                pass

        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", self.port), QuietHandler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    def __enter__(self) -> str:
        self._thread.start()
        return self.url

    def __exit__(self, *_exc):
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5.0)


def test_browser_keyboard_flow_boxes_crops_flags_hindi_export_and_responsive():
    app = create_app(mode="demo", demo_dir=DEFAULT_DEMO_DIR)
    with _LiveServer(app) as base_url, sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            console_errors = []
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: console_errors.append(str(e)))

            # 1. Inbox at 1280px
            page.goto(base_url, wait_until="networkidle")
            assert page.locator("#simulated-banner").is_hidden()
            assert page.locator("#real-demo-banner").is_visible()
            real_banner_en = page.locator("#real-demo-banner").inner_text()
            assert "Real Patram 1.5 output on synthetic development bills" in real_banner_en
            strip = page.locator("#policy-strip")
            assert "Main version, weights set on development bills" in strip.inner_text()
            figures = page.locator("#version-measured").inner_text()
            assert "On 84 synthetic test bills with new layouts, 71.9% accepted and 2.7% wrong among accepted (main count)." in figures
            assert "With supporting evidence required, 55.8% accepted and 0.5% wrong among accepted on this test. Errors remain possible." in figures
            assert page.locator("#version-state-pill").is_hidden()
            assert "They are not test bills" in real_banner_en
            assert "SIGNAL" not in page.locator("body").inner_text()
            assert "SIGNAL" in page.locator("#policy-note-text").get_attribute("title")
            assert page.locator("#toggle-only-proven").is_disabled()
            assert not page.locator("#toggle-only-proven").is_checked()
            assert "these decisions are stored" in strip.inner_text()
            handled = page.locator("#kpi-handled-ratio").inner_text()
            assert "Sample data, not model output" not in page.locator("body").inner_text()
            assert "Bills stay on this machine" in page.locator("body").inner_text()
            for claim in ("guaranteed", "certified", "zero errors", "not yet tested"):
                assert claim not in page.locator("body").inner_text().lower()
            assert page.locator("#bill-list-body tr").count() == 12
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")

            page.set_input_files("#file-input", {"name": "mine.jpg", "mimeType": "image/jpeg", "buffer": b"x"})
            assert "Your file was not read" in page.locator("#upload-feedback").inner_text()

            # 2. Open printed-wrong bill (ge941a83be20) -> Review Desk
            page.locator("#bill-list-body tr", has_text="Shree Rudrapushp Textiles").click()
            page.wait_for_selector('[data-field-card="sgst"]')

            # Accepted fields start collapsed
            assert page.locator("#toggle-accept").get_attribute("aria-expanded") == "false"
            assert page.locator("#list-accept").is_hidden()

            # Suggestion and verbatim reasons from the result are visible, NOT auto-applied
            bill_math = page.evaluate("async () => (await fetch('/api/bills/ge941a83be20')).json()")
            sgst_field = next(f for f in bill_math["fields"] if f["name"] == "sgst")
            sgst_card = page.locator('[data-field-card="sgst"]')
            assert sgst_field["value"] in sgst_card.inner_text()
            assert sgst_field["suggestion"] in sgst_card.inner_text()
            for expected_reason in sgst_field["reasons"]:
                assert expected_reason in sgst_card.inner_text()

            # Enlarged crop canvas is drawn with positive size
            crop_w = page.locator('canvas[data-crop-field="sgst"]').evaluate("c => c.width")
            crop_h = page.locator('canvas[data-crop-field="sgst"]').evaluate("c => c.height")
            assert crop_w > 0 and crop_h > 0

            # Clicking a box on the bill selects that field (and expands Accepted if needed)
            page.locator('[data-box-field="supplier_gstin"]').click()
            assert page.locator("#toggle-accept").get_attribute("aria-expanded") == "true"
            assert "is-selected" in (page.locator('[data-field-card="supplier_gstin"]').get_attribute("class") or "")

            # Select sgst, test keyboard flow: S applies suggestion (982.14) and advances to next open field (taxable_value)
            page.locator('[data-field-card="sgst"]').click()
            page.keyboard.press("s")
            page.wait_for_selector('#group-resolved [data-field-card="sgst"]')
            assert "982.14" in page.locator('#group-resolved [data-field-card="sgst"]').inner_text()
            assert "is-selected" in (page.locator('[data-field-card="taxable_value"]').get_attribute("class") or "")

            # Confirm taxable_value ('c'), advance to cgst, mark cgst not_on_bill ('x'), then edit total ('e') -> Ready!
            page.keyboard.press("c")
            page.wait_for_selector('#group-resolved [data-field-card="taxable_value"]')
            assert "is-selected" in (page.locator('[data-field-card="cgst"]').get_attribute("class") or "")
            page.keyboard.press("x")
            page.wait_for_selector('#group-resolved [data-field-card="cgst"]')
            assert "Marked not on bill" in page.locator('#group-resolved [data-field-card="cgst"]').inner_text()
            assert "is-selected" in (page.locator('[data-field-card="total"]').get_attribute("class") or "")

            # Keyboard 'e' opens inline editor, type corrected value + Enter saves it
            page.keyboard.press("e")
            edit_input = page.locator("#active-edit-input")
            assert edit_input.is_visible()
            edit_input.fill("41,250.00")
            edit_input.press("Enter")
            page.wait_for_selector("#all-clear-card:not([hidden])")
            assert "Ready" in page.locator("#review-progress-pill").inner_text()

            # 3. Check injection bill (gb86b82fca13) -> Page Notice banner + Hindi switch (banner translates, reasons do NOT!)
            page.locator("#nav-inbox").click()
            # Work done by a person is not counted as "handled without a look"
            assert page.locator("#kpi-handled-ratio").inner_text() == handled
            page.locator("#bill-list-body tr", has_text="Vedarath Surgicals").click()
            page.wait_for_selector("#page-flags-banner:not([hidden])")
            assert "reads like an instruction" in page.locator("#page-flags-banner").inner_text()
            bill_flag = page.evaluate("async () => (await fetch('/api/bills/gb86b82fca13')).json()")
            tot_field = next(f for f in bill_flag["fields"] if f["name"] == "total")
            reason_before = page.locator('[data-field-card="total"] .reason-list').inner_text()
            for expected_reason in tot_field["reasons"]:
                assert expected_reason in reason_before

            # Switch to Hindi
            page.locator("#lang-hi").click()
            assert "सिंथेटिक विकास बिलों पर असली Patram 1.5 आउटपुट" in page.locator("#real-demo-banner").inner_text()
            assert "मुख्य संस्करण" in page.locator("#policy-strip").inner_text()
            assert "समीक्षा डेस्क" in page.locator("#nav-review").inner_text()
            assert "आपकी जांच आवश्यक" in page.locator("#group-review").inner_text()
            # Reasons MUST NOT be translated by the Hindi switch
            reason_after = page.locator('[data-field-card="total"] .reason-list').inner_text()
            assert reason_after == reason_before
            # Switch back to EN
            page.locator("#lang-en").click()

            # 4. Export screen guardrail: selecting an open bill triggers confirmation modal
            page.locator("#nav-export").click()
            page.wait_for_selector("#export-bill-list tr")
            # Select an unfinished bill (gb86b82fca13 still has 2 open fields)
            page.locator('input[data-export-bill="gb86b82fca13"]').check()
            page.locator("#btn-export-csv").click()
            assert page.locator("#open-confirm-modal").is_visible()
            # Confirm export with open fields
            with page.expect_download() as dl_info:
                page.locator("#modal-confirm").click()
            dl = dl_info.value
            assert dl.suggested_filename == "pakka-export.csv"
            assert page.locator("#open-confirm-modal").is_hidden()

            # 5. Check 390px mobile viewport across all 3 screens (zero horizontal overflow)
            page.set_viewport_size({"width": 390, "height": 844})
            for nav_id in ("#nav-inbox", "#nav-review", "#nav-export"):
                page.locator(nav_id).click()
                page.wait_for_timeout(150)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), f"Overflow on {nav_id} at 390px"

            assert console_errors == [], f"Console errors: {console_errors}"
        finally:
            browser.close()


def test_browser_html_escaping_prevents_xss_from_hostile_bill_text(tmp_path: Path):
    """Hostile payloads in bill values, reasons, suggestions, competing values, and flags must never execute."""
    res_dir = tmp_path / "results"
    img_dir = tmp_path / "images"
    demo_dir = tmp_path / "demo"
    res_dir.mkdir()
    img_dir.mkdir()

    xss_name = '<img src=x onerror="window.__xss=1">Acme & Sons'
    xss_val = '<script>window.__xss=2</script>27AAAXA0000A1Z5'
    xss_reason = '"><svg onload="window.__xss=3">Mismatch in total'
    xss_suggest = '<b onmouseover="window.__xss=4">100.00</b>'
    xss_competing = '<iframe src="javascript:window.__xss=5"></iframe>'
    xss_flag = '<img src=x onerror="window.__xss=6">custom_flag'

    fields = []
    for name in GST_FIELDS:
        if name == "supplier_name":
            fields.append(FieldResult(name=name, value=xss_name, status=Status.ACCEPT, trust=0.95, box=(10, 10, 200, 40)))
        elif name == "total":
            fields.append(
                FieldResult(
                    name=name,
                    value=xss_val,
                    status=Status.REVIEW,
                    trust=0.2,
                    reasons=[xss_reason],
                    suggestion=xss_suggest,
                    competing=[xss_competing],
                    box=(20, 60, 220, 100),
                )
            )
        else:
            fields.append(FieldResult(name=name, value="ok", status=Status.ACCEPT, trust=0.99, box=(10, 110, 120, 140)))

    doc = DocResult(doc_id="xss_bill", fields=fields, flags=[xss_flag], calls=2, tokens=500, seconds=1.0)
    payload = doc_result_to_dict(doc, simulated=False, meta={"display_name": xss_name})
    (res_dir / "xss_bill.json").write_text(json.dumps(payload), encoding="utf-8")
    Image.new("RGB", (400, 500), (255, 255, 255)).save(img_dir / "xss_bill.jpg", format="JPEG")

    rebuild_demo(res_dir, img_dir, demo_dir, simulated=False)
    app = create_app(mode="demo", demo_dir=demo_dir)

    with _LiveServer(app) as base_url, sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.goto(base_url, wait_until="networkidle")
            # Rebuilt non-simulated demo MUST hide the simulated banner!
            assert page.locator("#simulated-banner").is_hidden()

            # Check Inbox escaped text and no XSS execution
            assert xss_name in page.locator("#bill-list-body").inner_text()
            assert page.evaluate("window.__xss === undefined")

            # Check Review Desk escaped text and no XSS execution
            page.locator("#bill-list-body tr").first.click()
            page.wait_for_selector('[data-field-card="total"]')
            desk_text = page.locator("#view-review").inner_text()
            assert xss_val in desk_text
            assert xss_reason in desk_text
            assert xss_suggest in desk_text
            assert xss_competing in desk_text
            assert xss_flag in desk_text
            assert page.evaluate("window.__xss === undefined")

            # Check Export screen escaped text and no XSS execution
            page.locator("#nav-export").click()
            page.wait_for_selector("#export-bill-list tr")
            assert xss_name in page.locator("#export-bill-list").inner_text()
            assert page.evaluate("window.__xss === undefined")
        finally:
            browser.close()


def test_browser_static_export_site_works_standalone(tmp_path: Path):
    static_out = tmp_path / "static_demo"
    export_static(static_out, DEFAULT_DEMO_DIR)

    with _StaticFileServer(static_out) as static_url, sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("requestfailed", lambda r: errors.append(f"REQFAIL {r.url}"))
            page.on("response", lambda r: errors.append(f"HTTP {r.status} {r.url}") if r.status >= 400 else None)

            page.goto(static_url + "/index.html", wait_until="networkidle")
            assert page.locator("#local-pill").inner_text().strip() == "Edits stay in this browser"
            assert page.locator("#simulated-banner").is_hidden()
            assert page.locator("#real-demo-banner").is_visible()
            assert "Real Patram 1.5 output on synthetic development bills" in page.locator("#real-demo-banner").inner_text()
            assert "Main version" in page.locator("#policy-strip").inner_text()
            assert "71.9%" in page.locator("#version-measured").inner_text()
            assert page.locator("#toggle-only-proven").is_disabled()
            assert not page.locator("#toggle-only-proven").is_checked()
            assert "not yet available" not in (static_out / "app.js").read_text(encoding="utf-8")
            assert page.locator("#bill-list-body tr").count() == 12

            # Open bill in Review Desk and verify crop + keyboard action work offline
            page.locator("#bill-list-body tr", has_text="Shree Rudrapushp Textiles").click()
            page.wait_for_selector('[data-field-card="sgst"]')
            assert page.locator('canvas[data-crop-field="sgst"]').evaluate("c => c.width") > 0
            page.locator('[data-field-card="sgst"]').click()
            page.keyboard.press("s")
            page.wait_for_selector('#group-resolved [data-field-card="sgst"]')

            # Export works in static mode
            page.locator("#nav-export").click()
            with page.expect_download() as dl_info:
                page.locator("#btn-export-json").click()
            assert dl_info.value.suggested_filename == "pakka-export.json"

            assert errors == [], f"Static export errors: {errors}"
        finally:
            browser.close()


def test_browser_page_holds_provenance_policy_strip_and_ocr_warning(tmp_path: Path, monkeypatch):
    """Verify not_a_purchase_bill & several_documents notices (no suggestion, manual confirm works),
    page_turned notice, one-line status & provenance, policy strip, 'not calibrated', OCR warning, and proven switch."""
    from pakka.types import RuleOutcome

    res_dir = tmp_path / "results"
    img_dir = tmp_path / "images"
    demo_dir = tmp_path / "demo"
    res_dir.mkdir()
    img_dir.mkdir()

    def _mk_bill(doc_id: str, flags: list[str], *, with_adopted: bool = False, reason_prefix: str = ""):
        fields = []
        for name in GST_FIELDS:
            if name == "total":
                fields.append(
                    FieldResult(
                        name=name,
                        value="1,000.00",
                        status=Status.REVIEW,
                        trust=0.2,
                        reasons=[reason_prefix or "Held for your check."],
                        suggestion="1,180.00",
                        box=(40, 120, 220, 160),
                    )
                )
            elif name == "supplier_gstin" and with_adopted:
                fields.append(
                    FieldResult(
                        name=name,
                        value="27MRKXJ1282W1Z2",
                        status=Status.ACCEPT,
                        trust=0.98,
                        reasons=["The value is printed next to the right label.", "It fits the GST checks."],
                        signals={"agree": 1.0, "evidence": 1.0, "rule_pass": 1.0, "crop_changed": 1.0},
                        read_a="27MRKXJ1282W1Z3",
                        read_b="27MRKXJ1282W1Z2",
                        read_crop="27MRKXJ1282W1Z2",
                        status_before_crop=Status.REVIEW,
                        rules={"supplier_gstin:checksum": RuleOutcome.PASS},
                        box=(40, 40, 240, 80),
                    )
                )
            else:
                fields.append(
                    FieldResult(
                        name=name,
                        value="val_" + name,
                        status=Status.REVIEW if flags and flags[0] in ("not_a_purchase_bill", "several_documents") else Status.ACCEPT,
                        trust=0.3 if flags else 0.99,
                        reasons=[reason_prefix] if reason_prefix else ["Two different readings agree."],
                        box=(40, 80, 220, 110),
                    )
                )
        doc = DocResult(doc_id=doc_id, fields=fields, flags=flags, calls=2, tokens=500, seconds=1.0)
        payload = doc_result_to_dict(doc, simulated=False, meta={"display_name": doc_id})
        (res_dir / f"{doc_id}.json").write_text(json.dumps(payload), encoding="utf-8")
        Image.new("RGB", (400, 500), (255, 255, 255)).save(img_dir / f"{doc_id}.jpg", format="JPEG")

    _mk_bill(
        "credit_note_1",
        ["not_a_purchase_bill"],
        reason_prefix="The page says that it is a credit note. Only purchase bills are exported.",
    )
    _mk_bill("two_bills_1", ["several_documents"])
    _mk_bill("turned_bill_1", ["page_turned_90"], with_adopted=True)
    rebuild_demo(res_dir, img_dir, demo_dir, simulated=False)

    import app.runner as runner_mod
    from tests.test_app_backend import _frozen_policy

    monkeypatch.setattr(runner_mod, "_tesseract_problem", lambda: "")
    monkeypatch.setattr(runner_mod, "_rapid_problem", lambda _dir: "RapidOCR models were not found.")
    _frozen_policy(certified=True).save(tmp_path / "policy.json")
    runner = runner_mod.PipelineRunner(cache_only=True, cache_dir=tmp_path / "cache", policy_path=tmp_path / "policy.json")
    app = create_app(mode="model", demo_dir=demo_dir, load_demo=True, runner=runner)
    with _LiveServer(app) as base_url, sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))

            page.goto(base_url, wait_until="networkidle")

            # One OCR engine is missing: the page says that this is not the tested setup
            assert "Set up differently" in page.locator("#version-state-pill").inner_text()
            assert page.locator("#version-measured").is_hidden()
            assert "one of two OCR engines" in page.locator("#ocr-warning-banner").inner_text()

            # The switch starts off for a SIGNAL policy. Turned on, the page says what that means
            toggle = page.locator("#toggle-only-proven")
            assert not toggle.is_checked() and toggle.is_enabled()
            assert page.locator("#only-proven-note").is_hidden()
            page.locator("label.proven-switch").click()
            page.wait_for_selector("#only-proven-note:not([hidden])")
            assert toggle.is_checked()
            assert "not the main evaluated version" in page.locator("#only-proven-note").inner_text()
            assert "Stricter version" in page.locator("#policy-note-text").inner_text()
            page.locator("#lang-hi").click()
            assert "मुख्य मूल्यांकित संस्करण नहीं" in page.locator("#only-proven-note").inner_text()
            page.locator("#lang-en").click()
            page.locator("label.proven-switch").click()
            page.wait_for_selector("#only-proven-note", state="hidden")
            assert "Main version" in page.locator("#policy-note-text").inner_text()

            # 1. Open credit_note_1 -> plain-language notice, NO suggestion box, S does nothing, manual Confirm works
            page.locator("#bill-list-body tr", has_text="credit_note_1").click()
            page.wait_for_selector("#page-flags-banner")
            banner_text = page.locator("#page-flags-banner").inner_text()
            assert "credit note" in banner_text.lower()
            assert "nothing on this page is accepted automatically" in banner_text.lower()
            assert "what you can do" in banner_text.lower()
            assert page.locator('[data-suggestion-box="total"]').count() == 0

            # Pressing S on held page does NOT apply the suggestion
            page.locator('[data-field-card="total"]').click()
            page.keyboard.press("s")
            page.wait_for_timeout(120)
            assert page.locator('#list-review [data-field-card="total"]').count() == 1

            # Manual confirm STILL works by hand
            page.locator('[data-field-card="total"] button[data-action="confirm"]').click()
            page.wait_for_selector('#group-resolved [data-field-card="total"]')

            # 2. Open two_bills_1 -> several_documents notice & no suggestion box
            page.locator("#nav-inbox").click()
            page.locator("#bill-list-body tr", has_text="two_bills_1").click()
            page.wait_for_selector('[data-page-flag="several_documents"]')
            sev_text = page.locator("#page-flags-banner").inner_text()
            assert "more than one" in sev_text.lower()
            assert "nothing on this page is accepted automatically" in sev_text.lower()
            assert page.locator('[data-suggestion-box="total"]').count() == 0

            # 3. Open turned_bill_1 -> page_turned notice + adopted provenance line + compact one-line status
            page.locator("#nav-inbox").click()
            page.locator("#bill-list-body tr", has_text="turned_bill_1").click()
            page.wait_for_selector('[data-page-flag="page_turned_90"]')
            assert "on its side" in page.locator("#page-flags-banner").inner_text().lower()

            # Expand Accepted group to inspect adopted supplier_gstin provenance & one-line status
            page.locator("#toggle-accept").click()
            page.wait_for_selector('[data-provenance-line="supplier_gstin"]')
            prov_text = page.locator('[data-provenance-line="supplier_gstin"]').inner_text()
            assert "closer look" in prov_text.lower()
            assert "27MRKXJ1282W1Z3" in prov_text
            assert "ocr at this label" in prov_text.lower()
            assert page.locator('[data-status-line="supplier_gstin"]').is_visible()

            # Phone viewport (390px) has zero horizontal overflow
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(150)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")

            assert errors == [], f"Console errors: {errors}"
        finally:
            browser.close()
