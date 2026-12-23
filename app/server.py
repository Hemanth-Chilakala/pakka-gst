"""FastAPI server for the Pakka GST purchase bill review desk."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel

from .models import build_export_csv, build_export_payload
from .runner import BillRunner, friendly_error_message
from .store import BillStore
from .validation import MAX_PDF_PAGES, MAX_UPLOAD_BYTES, UploadValidationError, validate_upload

STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_DEMO_DIR = Path(__file__).resolve().parent / "demo"


class FieldActionRequest(BaseModel):
    action: Literal["confirm", "correct", "not_on_bill", "reset"]
    value: str | None = None


class ExportRequest(BaseModel):
    bill_ids: list[str] | None = None
    format: Literal["csv", "json"] = "csv"
    confirm_open_fields: bool = False


class PolicyModeRequest(BaseModel):
    only_proven: bool


def create_app(
    *,
    mode: str = "demo",
    demo_dir: Path | None = None,
    load_demo: bool = False,
    runner: BillRunner | None = None,
    upload_dir: Path | None = None,
    max_upload_bytes: int = MAX_UPLOAD_BYTES,
    max_pdf_pages: int = MAX_PDF_PAGES,
) -> FastAPI:
    store = BillStore(mode=mode, runner=runner, upload_dir=upload_dir)
    if mode == "demo" or load_demo:
        store.load_demo_dir(demo_dir or DEFAULT_DEMO_DIR)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            store.close()

    app = FastAPI(title="Pakka Review Desk", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.store = store

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data: blob:; "
            "font-src 'self'; "
            "connect-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'"
        )
        return response

    @app.get("/")
    async def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")

    @app.get("/static/{filename}")
    async def serve_static(filename: str) -> FileResponse:
        if "/" in filename or "\\" in filename or ".." in filename:
            raise HTTPException(status_code=404, detail="Not found")
        target = (STATIC_DIR / filename).resolve()
        if target.parent != STATIC_DIR.resolve() or not target.is_file():
            raise HTTPException(status_code=404, detail="Not found")
        return FileResponse(target)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={"detail": friendly_error_message(exc)},
        )

    @app.get("/api/state")
    async def get_state():
        return store.get_state()

    @app.post("/api/settings/policy")
    async def update_policy_mode(body: PolicyModeRequest):
        try:
            return store.set_only_proven(body.only_proven)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/bills/{bill_id}")
    async def get_bill(bill_id: str):
        bill = store.get_bill(bill_id)
        if bill is None:
            raise HTTPException(status_code=404, detail="Bill not found")
        return bill

    @app.get("/api/bills/{bill_id}/image")
    async def get_bill_image(bill_id: str):
        img_path = store.get_image_path(bill_id)
        if img_path is None or not img_path.is_file():
            raise HTTPException(status_code=404, detail="Image not found")
        media = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
        return FileResponse(img_path, media_type=media)

    @app.post("/api/bills/upload")
    async def upload_bills(files: list[UploadFile] = File(...)):
        if not files:
            raise HTTPException(status_code=400, detail="No files provided.")

        validated_batches = []
        errors: list[dict[str, str]] = []
        first_error_status = 400

        for uf in files:
            # Read slightly over max_upload_bytes to detect oversized files without exhausting RAM.
            raw = await uf.read(max_upload_bytes + 1)
            await uf.close()
            try:
                pages = validate_upload(
                    raw,
                    filename=uf.filename,
                    max_bytes=max_upload_bytes,
                    max_pages=max_pdf_pages,
                )
                validated_batches.append((uf.filename, pages))
            except UploadValidationError as exc:
                if not errors:
                    first_error_status = exc.status_code
                errors.append(
                    {
                        "filename": (uf.filename or "file")[:80],
                        "error": exc.message,
                    }
                )

        if errors and not validated_batches:
            return JSONResponse(
                status_code=first_error_status,
                content={"detail": errors[0]["error"], "errors": errors},
            )

        if not store.can_upload:
            return JSONResponse(
                status_code=503,
                content={
                    "detail": (
                        "Demo mode shows stored bills only (no GPU or live model server is connected, and no cached answer exists for new uploads). "
                        "Start Pakka with `python -m app --model WEIGHTS` or `--server URL` to read new bills."
                    ),
                    "errors": errors,
                },
            )

        created = []
        for fname, pages in validated_batches:
            created.extend(store.enqueue_pages(fname, pages))

        return JSONResponse(
            status_code=202,
            content={"created": created, "errors": errors},
        )

    @app.post("/api/bills/{bill_id}/fields/{field_name}")
    async def update_field(bill_id: str, field_name: str, body: FieldActionRequest):
        try:
            updated = store.set_field_decision(bill_id, field_name, body.action, body.value)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return updated

    @app.post("/api/export")
    async def export_bills(body: ExportRequest):
        try:
            bills = store.get_bills_for_export(body.bill_ids)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if not bills:
            raise HTTPException(status_code=400, detail="Select at least one bill to export.")

        open_bills = [
            {
                "bill_id": b["bill_id"],
                "display_name": b["display_name"],
                "open_fields": b["counts"]["open_review"],
            }
            for b in bills
            if not b["is_finished"]
        ]
        if open_bills and not body.confirm_open_fields:
            return JSONResponse(
                status_code=409,
                content={
                    "detail": "One or more selected bills still have open fields that need review.",
                    "code": "open_fields_unconfirmed",
                    "open_bills": open_bills,
                },
            )

        if body.format == "csv":
            csv_text = build_export_csv(bills)
            return Response(
                content=csv_text.encode("utf-8"),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="pakka-export.csv"'},
            )

        payload = build_export_payload(bills)
        return Response(
            content=(json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="pakka-export.json"'},
        )

    return app
