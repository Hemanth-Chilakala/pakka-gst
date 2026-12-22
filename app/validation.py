"""Strict upload validation for images (JPG, PNG) and PDFs."""
from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 15 * 1024 * 1024       # 15 MB per file
MAX_PDF_PAGES = 10                         # maximum pages accepted in one PDF
MAX_IMAGE_PIXELS = 25_000_000              # guards against decompression bombs
MAX_RENDER_LONG_SIDE = 2200                # bounds rendered PDF page size
ALLOWED_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".pdf"})


class UploadValidationError(ValueError):
    """Raised when an uploaded file fails type, size, page-count, or integrity checks."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class ValidatedPage:
    image: Image.Image
    width: int
    height: int
    page_number: int
    page_count: int


def _detect_kind(data: bytes) -> str | None:
    """Identify file kind from magic bytes, never trusting client extension or MIME alone."""
    if len(data) < 8:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:5] == b"%PDF-":
        return "pdf"
    return None


def _validate_image_bytes(data: bytes, *, max_pixels: int = MAX_IMAGE_PIXELS) -> list[ValidatedPage]:
    prev_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = (im.format or "").upper()
            if fmt not in ("JPEG", "PNG"):
                raise UploadValidationError("Only JPG, PNG, and PDF files are supported.", status_code=415)
            width, height = im.size
            if width <= 0 or height <= 0:
                raise UploadValidationError("The image file has invalid dimensions.", status_code=400)
            if width * height > max_pixels:
                raise UploadValidationError(
                    f"The photo is too large ({width}x{height} pixels; limit is {max_pixels:,} pixels). "
                    "Resize the image and upload again.",
                    status_code=400,
                )
            # Fully decode pixels so truncated or corrupt images are caught here.
            im.load()
            rgb = ImageOps.exif_transpose(im).convert("RGB")
            w, h = rgb.size
            return [ValidatedPage(image=rgb, width=w, height=h, page_number=1, page_count=1)]
    except UploadValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise UploadValidationError(
            f"The photo is too large (exceeds the {max_pixels:,}-pixel limit). Resize the image and upload again.",
            status_code=400,
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise UploadValidationError("The image file is broken or unreadable.", status_code=400) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = prev_max


def _validate_pdf_bytes(
    data: bytes,
    *,
    max_pages: int = MAX_PDF_PAGES,
    max_pixels: int = MAX_IMAGE_PIXELS,
) -> list[ValidatedPage]:
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise UploadValidationError("PDF support requires pypdfium2 to be installed.", status_code=500) from exc

    doc = None
    try:
        doc = pdfium.PdfDocument(data)
        num_pages = len(doc)
    except Exception as exc:
        raise UploadValidationError("The PDF file is broken, encrypted, or unreadable.", status_code=400) from exc

    if num_pages < 1:
        if doc is not None:
            doc.close()
        raise UploadValidationError("The PDF file contains no pages.", status_code=400)
    if num_pages > max_pages:
        doc.close()
        raise UploadValidationError(
            f"This PDF has {num_pages} pages. Split it into files of at most {max_pages} pages and upload again.",
            status_code=400,
        )

    pages: list[ValidatedPage] = []
    try:
        for idx in range(num_pages):
            page = doc[idx]
            try:
                pw, ph = page.get_size()
                if pw <= 0 or ph <= 0:
                    raise UploadValidationError(f"PDF page {idx + 1} has invalid dimensions.", status_code=400)
                # Render around 200 DPI (200/72 ~= 2.78), capped so long side stays <= MAX_RENDER_LONG_SIDE.
                scale = min(200.0 / 72.0, MAX_RENDER_LONG_SIDE / max(pw, ph))
                scale = max(scale, 0.5)
                bitmap = page.render(scale=scale)
                pil_img = bitmap.to_pil().convert("RGB")
                w, h = pil_img.size
                if w * h > max_pixels:
                    raise UploadValidationError(
                        f"PDF page {idx + 1} exceeds the maximum safe pixel size.",
                        status_code=400,
                    )
                pages.append(
                    ValidatedPage(
                        image=pil_img,
                        width=w,
                        height=h,
                        page_number=idx + 1,
                        page_count=num_pages,
                    )
                )
            finally:
                page.close()
    except UploadValidationError:
        raise
    except Exception as exc:
        raise UploadValidationError("Could not render pages from the PDF file.", status_code=400) from exc
    finally:
        doc.close()

    return pages


def validate_upload(
    data: bytes,
    filename: str | None = None,
    *,
    max_bytes: int = MAX_UPLOAD_BYTES,
    max_pages: int = MAX_PDF_PAGES,
    max_pixels: int = MAX_IMAGE_PIXELS,
) -> list[ValidatedPage]:
    """Validate an uploaded file's size, magic bytes, integrity, and page count.

    Never uses `filename` for any filesystem operation.
    """
    if not data:
        raise UploadValidationError("The uploaded file is empty.", status_code=400)
    if len(data) > max_bytes:
        mb = max_bytes / (1024 * 1024)
        raise UploadValidationError(
            f"The file is too large (limit is {mb:.0f} MB). Compress or resize the photo and upload again.",
            status_code=413,
        )

    kind = _detect_kind(data)
    if kind is None:
        raise UploadValidationError(
            "Unsupported file type. Please upload a JPG, PNG, or PDF purchase bill.",
            status_code=415,
        )

    if kind in ("jpeg", "png"):
        return _validate_image_bytes(data, max_pixels=max_pixels)
    if kind == "pdf":
        return _validate_pdf_bytes(data, max_pages=max_pages, max_pixels=max_pixels)
    raise UploadValidationError("Unsupported file type.", status_code=415)
