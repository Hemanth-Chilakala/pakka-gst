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
            assert page.locator("#simulated-banner").is_visible()
            assert "Sample data, not model output" in page.locator("#simulated-banner").inner_text()
            assert "Bills stay on this machine" in page.locator("body").inner_text()
            assert "guaranteed" not in page.locator("body").inner_text().lower()
            assert page.locator("#bill-list-body tr").count() == 12
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")

            # 2. Open printed-wrong bill (g25011283013) -> Review Desk
            page.locator("#bill-list-body tr", has_text="Ratnasagar Cargo Movers").click()
            page.wait_for_selector('[data-field-card="total"]')

            # Accepted fields start collapsed
            assert page.locator("#toggle-accept").get_attribute("aria-expanded") == "false"
            assert page.locator("#list-accept").is_hidden()

            # Suggestion and verbatim reasons from the result are visible, NOT auto-applied
            bill_math = page.evaluate("async () => (await fetch('/api/bills/g25011283013')).json()")
            total_field = next(f for f in bill_math["fields"] if f["name"] == "total")
            total_card = page.locator('[data-field-card="total"]')
            assert total_field["value"] in total_card.inner_text()
            assert total_field["suggestion"] in total_card.inner_text()
            for expected_reason in total_field["reasons"]:
                assert expected_reason in total_card.inner_text()

            # Enlarged crop canvas is drawn with positive size
            crop_w = page.locator('canvas[data-crop-field="total"]').evaluate("c => c.width")
            crop_h = page.locator('canvas[data-crop-field="total"]').evaluate("c => c.height")
            assert crop_w > 0 and crop_h > 0

            # Clicking a box on the bill selects that field (and expands Accepted if needed)
            page.locator('[data-box-field="supplier_gstin"]').click()
            assert page.locator("#toggle-accept").get_attribute("aria-expanded") == "true"
            assert "is-selected" in (page.locator('[data-field-card="supplier_gstin"]').get_attribute("class") or "")

            # Select total again, test keyboard flow: S applies suggestion and advances to amount_in_words!
            page.locator('[data-field-card="total"]').click()
            page.keyboard.press("s")
            page.wait_for_selector('#group-resolved [data-field-card="total"]')
            assert "2,516.94" in page.locator('#group-resolved [data-field-card="total"]').inner_text()
            # Focus advanced to remaining open field: amount_in_words
            assert "is-selected" in (page.locator('[data-field-card="amount_in_words"]').get_attribute("class") or "")

            # Keyboard 'e' opens inline editor, type corrected value + Enter saves it
            page.keyboard.press("e")
            edit_input = page.locator("#active-edit-input")
            assert edit_input.is_visible()
            edit_input.fill("Indian Rupees Two Thousand Five Hundred Sixteen and Ninety Four Paise Only")
            edit_input.press("Enter")
            page.wait_for_selector("#all-clear-card:not([hidden])")
            assert "Ready" in page.locator("#review-progress-pill").inner_text()

            # Navigate to next bill via ']' or inbox -> check blur bill (gfb3c9161756) for Confirm ('c') and Not on bill ('x')
            page.locator("#nav-inbox").click()
            page.locator("#bill-list-body tr", has_text="Suryavrat Saree Emporium").click()
            page.wait_for_selector('[data-field-card="supplier_gstin"]')
            # Press 'j' to move to taxable_value, press 'c' to confirm it
            page.keyboard.press("j")
            assert "is-selected" in (page.locator('[data-field-card="taxable_value"]').get_attribute("class") or "")
            page.keyboard.press("c")
            page.wait_for_selector('#group-resolved [data-field-card="taxable_value"]')
            # Remaining open field is supplier_gstin; press 'x' to mark as not on bill
            page.keyboard.press("x")
            page.wait_for_selector("#all-clear-card:not([hidden])")
            assert "Marked not on bill" in page.locator('#group-resolved [data-field-card="supplier_gstin"]').inner_text()

            # 3. Check injection bill (ga00b22eb5d5) -> Page Notice banner + Hindi switch (chrome only, not reasons!)
            page.locator("#nav-inbox").click()
            page.locator("#bill-list-body tr", has_text="Kanakpath Consulting").click()
            page.wait_for_selector("#page-flags-banner:not([hidden])")
            assert "Instruction-like text" in page.locator("#page-flags-banner").inner_text()
            bill_flag = page.evaluate("async () => (await fetch('/api/bills/ga00b22eb5d5')).json()")
            buyer_field = next(f for f in bill_flag["fields"] if f["name"] == "buyer_gstin")
            reason_before = page.locator('[data-field-card="buyer_gstin"] .reason-list').inner_text()
            for expected_reason in buyer_field["reasons"]:
                assert expected_reason in reason_before

            # Switch to Hindi
            page.locator("#lang-hi").click()
            assert "समीक्षा डेस्क" in page.locator("#nav-review").inner_text()
            assert "आपकी जांच आवश्यक" in page.locator("#group-review").inner_text()
            # Reasons MUST NOT be translated by the Hindi switch
            reason_after = page.locator('[data-field-card="buyer_gstin"] .reason-list').inner_text()
            assert reason_after == reason_before
            # Switch back to EN
            page.locator("#lang-en").click()

            # 4. Export screen guardrail: selecting an open bill triggers confirmation modal
            page.locator("#nav-export").click()
            page.wait_for_selector("#export-bill-list tr")
            # Select an unfinished bill (ga00b22eb5d5 still has 1 open field)
            page.locator('input[data-export-bill="ga00b22eb5d5"]').check()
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
            assert page.locator("#simulated-banner").is_visible()
            assert page.locator("#bill-list-body tr").count() == 12

            # Open bill in Review Desk and verify crop + keyboard action work offline
            page.locator("#bill-list-body tr", has_text="Ratnasagar Cargo Movers").click()
            page.wait_for_selector('[data-field-card="total"]')
            assert page.locator('canvas[data-crop-field="total"]').evaluate("c => c.width") > 0
            page.keyboard.press("s")
            page.wait_for_selector('#group-resolved [data-field-card="total"]')

            # Export works in static mode
            page.locator("#nav-export").click()
            with page.expect_download() as dl_info:
                page.locator("#btn-export-json").click()
            assert dl_info.value.suggested_filename == "pakka-export.json"

            assert errors == [], f"Static export errors: {errors}"
        finally:
            browser.close()
