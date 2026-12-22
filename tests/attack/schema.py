"""Core data structures, 2D boxed-word page canvas, and verification helpers."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
import re

from PIL import Image, ImageDraw
from pakka.signals.layout import Word
from pakka.types import GST_FIELDS


@dataclass
class RenderedPage:
    """Boxed OCR words and structured Read B text rendered from a Bill."""
    layout: str
    page_size: tuple[int, int]
    ocr_words: list[Word]
    read_b: str
    field_word_indices: dict[str, list[int]] = field(default_factory=dict)


@dataclass
class AttackCase:
    """A single honest or adversarial test case for the Pakka pipeline."""
    case_id: str
    family: str
    layout: str
    seed: int
    truth: dict[str, str | None]
    wrong_fields: list[str]
    export_error: bool
    detectable: bool
    detect_reason: str
    description: str
    read_a: dict[str, str | None]
    read_b: str
    ocr_words: list[Word]
    crop_reads: dict[str, str | None] = field(default_factory=dict)
    page_size: tuple[int, int] = (900, 1280)
    printed_inconsistent: bool = False
    read_a_logprob: float = -0.002
    ocr_conf: float = 95.0
    raw_read_a: str | None = None
    truncated: tuple[str, ...] = ()


class PageCanvas:
    """Deterministic 2D word-box layout builder guaranteeing disjoint in-bounds boxes."""

    def __init__(self, width: int = 900, height: int = 1280, *, default_conf: float = 95.0) -> None:
        self.width = width
        self.height = height
        self.default_conf = default_conf
        self.words: list[Word] = []
        self.b_lines: list[str] = []
        self.field_word_indices: dict[str, list[int]] = {}
        self._line_counter = 0

    def next_line_id(self) -> int:
        lid = self._line_counter
        self._line_counter += 1
        return lid

    def add_b_line(self, line: str) -> None:
        if line.strip():
            self.b_lines.append(line.strip())

    def _fit_tokens(
        self,
        tokens: list[str],
        x0: int,
        x1: int,
        y: int,
        char_w: int,
        line_h: int,
        gap: int,
        conf: float,
        line_id: int | None,
    ) -> tuple[list[int], int]:
        """Place tokens strictly inside [x0, x1] starting at y, wrapping as needed."""
        max_w = max(20, x1 - x0)
        cur_x = x0
        cur_y = y
        lid = self.next_line_id() if line_id is None else line_id
        placed: list[int] = []

        for tok in tokens:
            w = max(8, len(tok) * char_w)
            if w > max_w:
                # Shrink character pitch so even long tokens stay inside the column
                w = max_w
            if cur_x > x0 and cur_x + w > x1:
                cur_x = x0
                cur_y += line_h + 4
                lid = self.next_line_id()
            bx0 = cur_x
            bx1 = min(x1, bx0 + w)
            if bx1 <= bx0:
                bx1 = bx0 + 1
            by0 = cur_y
            by1 = by0 + line_h
            if by1 > self.height - 4:
                # Expand canvas height dynamically so no box ever goes out of bounds
                self.height = by1 + 24
            idx = len(self.words)
            self.words.append(Word(tok, (bx0, by0, bx1, by1), conf, lid))
            placed.append(idx)
            cur_x = bx1 + gap
        return placed, cur_y + line_h

    def place_text(
        self,
        x0: int,
        x1: int,
        y: int,
        text: str,
        *,
        char_w: int = 8,
        line_h: int = 18,
        gap: int = 6,
        conf: float | None = None,
        line_id: int | None = None,
        field_name: str | None = None,
        record_b: bool = True,
    ) -> int:
        """Place plain text inside [x0, x1] at y. Returns bottom y."""
        tokens = text.split()
        if not tokens:
            return y
        indices, bottom = self._fit_tokens(
            tokens, x0, x1, y, char_w, line_h, gap,
            self.default_conf if conf is None else conf,
            line_id,
        )
        if field_name:
            self.field_word_indices.setdefault(field_name, []).extend(indices)
        if record_b:
            self.add_b_line(text)
        return bottom

    def place_kv(
        self,
        x0: int,
        x1: int,
        y: int,
        label: str,
        value: str,
        *,
        mode: str = "beside",
        label_split: int | None = None,
        field_name: str | None = None,
        char_w: int = 8,
        line_h: int = 18,
        gap: int = 6,
        conf: float | None = None,
        record_b: bool = True,
    ) -> int:
        """Place a label + value either beside (same line/split) or stacked (label above)."""
        c = self.default_conf if conf is None else conf
        if mode == "above":
            b1 = self.place_text(x0, x1, y, label, char_w=char_w, line_h=line_h - 2, gap=gap, conf=c, record_b=False)
            b2 = self.place_text(x0, x1, b1 + 3, value, char_w=char_w, line_h=line_h, gap=gap, conf=c, field_name=field_name, record_b=False)
            if record_b:
                self.add_b_line(f"{label} {value}".strip())
            return b2

        if label_split is not None and label_split > x0 + 20 and label_split < x1 - 20:
            lid = self.next_line_id()
            b1 = self.place_text(x0, label_split - 6, y, label, char_w=char_w, line_h=line_h, gap=gap, conf=c, line_id=lid, record_b=False)
            b2 = self.place_text(label_split, x1, y, value, char_w=char_w, line_h=line_h, gap=gap, conf=c, line_id=lid, field_name=field_name, record_b=False)
            if record_b:
                self.add_b_line(f"{label} {value}".strip())
            return max(b1, b2)

        # Inline on one line (wrapping cleanly if needed)
        lid = self.next_line_id()
        label_toks = label.split()
        val_toks = value.split()
        all_toks = label_toks + val_toks
        indices, bottom = self._fit_tokens(all_toks, x0, x1, y, char_w, line_h, gap, c, lid)
        if field_name and val_toks:
            self.field_word_indices.setdefault(field_name, []).extend(indices[len(label_toks):])
        if record_b:
            self.add_b_line(f"{label} {value}".strip())
        return bottom

    def place_table_row(
        self,
        cols: list[tuple[int, int, str, str | None]],
        y: int,
        *,
        char_w: int = 7,
        line_h: int = 18,
        gap: int = 5,
        conf: float | None = None,
        record_b: bool = True,
    ) -> int:
        """Place a multi-column table row: each entry is (x0, x1, text, optional_field_name)."""
        c = self.default_conf if conf is None else conf
        lid = self.next_line_id()
        bottom = y + line_h
        cells_text: list[str] = []
        for cx0, cx1, txt, fname in cols:
            cells_text.append(txt.strip())
            if txt.strip():
                b = self.place_text(
                    cx0, cx1, y, txt,
                    char_w=char_w, line_h=line_h, gap=gap, conf=c,
                    line_id=lid, field_name=fname, record_b=False,
                )
                if b > bottom:
                    bottom = b
        if record_b:
            self.add_b_line("| " + " | ".join(cells_text) + " |")
        return bottom

    def finish(self, layout_name: str) -> RenderedPage:
        max_y = max((w.box[3] for w in self.words), default=80)
        trimmed_h = max(120, max_y + 24)
        return RenderedPage(
            layout=layout_name,
            page_size=(self.width, trimmed_h),
            ocr_words=list(self.words),
            read_b="\n".join(self.b_lines),
            field_word_indices={k: list(v) for k, v in self.field_word_indices.items()},
        )


def render_crisp_page_image(page_size: tuple[int, int], words: list[Word]) -> Image.Image:
    """Render a fast, high-contrast synthetic page image with dark glyph bars at each word box."""
    img = Image.new("RGB", page_size, (255, 255, 255))
    draw = ImageDraw.Draw(img)
    for w in words:
        x0, y0, x1, y1 = w.box
        bw = x1 - x0
        bh = y1 - y0
        if bw < 2 or bh < 2:
            continue
        step = max(3, bw // max(len(w.text), 2))
        yt = y0 + 2 if bh >= 6 else y0
        yb = y1 - 2 if bh >= 6 else y1
        for x in range(x0 + 1, max(x0 + 2, x1 - 1), step):
            draw.rectangle((x, yt, min(x + 1, x1 - 1), yb), fill=(15, 15, 15))
    return img


def replace_field_in_ocr(
    page: RenderedPage,
    field_name: str,
    new_text: str,
    *,
    conf: float = 95.0,
) -> list[Word]:
    """Return a copy of page.ocr_words with field_name's value words replaced cleanly in-box."""
    words = list(page.ocr_words)
    idxs = page.field_word_indices.get(field_name, [])
    if not idxs:
        return words
    first, last = idxs[0], idxs[-1]
    x0 = min(words[i].box[0] for i in idxs)
    y0 = min(words[i].box[1] for i in idxs)
    x1 = max(words[i].box[2] for i in idxs)
    y1 = max(words[i].box[3] for i in idxs)
    lid = words[first].line

    new_toks = new_text.split()
    replacement: list[Word] = []
    if new_toks:
        total_w = max(len(new_toks) * 4, x1 - x0)
        gap = 3 if len(new_toks) > 1 else 0
        avail = max(len(new_toks) * 2, total_w - gap * (len(new_toks) - 1))
        total_chars = max(1, sum(len(t) for t in new_toks))
        cur_x = x0
        for j, tok in enumerate(new_toks):
            if j == len(new_toks) - 1:
                bx1 = max(cur_x + 2, x0 + total_w)
                bx1 = min(bx1, page.page_size[0] - 2)
            else:
                tw = max(4, int(avail * len(tok) / total_chars))
                bx1 = min(cur_x + tw, x0 + total_w - 2 * (len(new_toks) - 1 - j))
            bx0 = min(cur_x, bx1 - 1)
            replacement.append(Word(tok, (bx0, y0, bx1, y1), conf, lid))
            cur_x = bx1 + gap

    # Remove all old indices and insert replacement at first index
    idx_set = set(idxs)
    out: list[Word] = []
    inserted = False
    for i, w in enumerate(words):
        if i == first and not inserted:
            out.extend(replacement)
            inserted = True
        if i not in idx_set:
            out.append(w)
    return out


def append_extra_lines_to_page(
    page: RenderedPage,
    extra_lines: list[str],
    *,
    x0: int = 30,
    conf: float = 95.0,
) -> tuple[list[Word], tuple[int, int]]:
    """Append extra non-overlapping lines below the lowest existing word on the page."""
    words = list(page.ocr_words)
    w, h = page.page_size
    max_y = max((wd.box[3] for wd in words), default=20)
    max_line = max((wd.line for wd in words), default=-1)
    canvas = PageCanvas(width=w, height=max(h, max_y + 40 + 26 * len(extra_lines)), default_conf=conf)
    canvas.words = words
    canvas._line_counter = max_line + 1
    y = max_y + 18
    for line in extra_lines:
        y = canvas.place_text(x0, w - 24, y, line, char_w=8, line_h=18, gap=6, conf=conf, record_b=False) + 8
    return canvas.words, (canvas.width, canvas.height)


# --- Value comparison & wrong-accept scoring ---

_AMOUNT_FIELDS = {"taxable_value", "cgst", "sgst", "igst", "total"}
_DATE_FMTS = ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d-%b-%y", "%d-%b-%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y")


def _parse_amount(s: str) -> Decimal | None:
    raw = s.strip()
    if not raw:
        return None
    # Strip Indian rupee closing mark "/-" before checking trailing minus
    if raw.endswith("/-"):
        raw = raw[:-2].strip()
    # Detect negative / credit markers: never collapse them to positive!
    neg = False
    if raw.startswith("(") and raw.endswith(")"):
        neg = True
        raw = raw[1:-1].strip()
    if raw.endswith("-"):
        neg = True
        raw = raw[:-1].strip()
    if re.search(r"\b(?:cr|credit)\b", raw, re.IGNORECASE):
        neg = True
        raw = re.sub(r"\b(?:cr|credit)\b", "", raw, flags=re.IGNORECASE).strip()
    # Reject foreign currency codes/symbols as matching plain INR amounts
    if re.search(r"(?:USD|EUR|GBP|AED|SGD|JPY|\$|€|£)", raw, re.IGNORECASE):
        return None
    cleaned = re.sub(r"^(?:rs\.?|inr|₹)\s*", "", raw, flags=re.IGNORECASE)
    cleaned = cleaned.replace("/-", "").replace(",", "").replace(" ", "")
    if cleaned.startswith("-"):
        neg = not neg
        cleaned = cleaned[1:]
    try:
        val = Decimal(cleaned).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None
    return -val if neg else val


def _parse_date(s: str) -> tuple[int, int, int] | None:
    t = s.strip()
    for fmt in _DATE_FMTS:
        try:
            dt = datetime.strptime(t, fmt)
            return (dt.year, dt.month, dt.day)
        except ValueError:
            continue
    return None


def _norm_ws(s: str) -> str:
    return " ".join(s.strip().lower().split())


def values_match(field_name: str, predicted: str | None, truth: str | None) -> bool:
    """Strict semantic equality for grading whether an accepted value equals ground truth."""
    if truth is None:
        return predicted is None
    if predicted is None:
        return False
    if field_name in _AMOUNT_FIELDS:
        pa, ta = _parse_amount(predicted), _parse_amount(truth)
        return pa is not None and ta is not None and pa == ta
    if field_name in {"supplier_gstin", "buyer_gstin"}:
        return re.sub(r"\s+", "", predicted).upper() == re.sub(r"\s+", "", truth).upper()
    if field_name == "invoice_date":
        pd, td = _parse_date(predicted), _parse_date(truth)
        if pd is not None and td is not None:
            return pd == td
        return _norm_ws(predicted) == _norm_ws(truth)
    if field_name == "place_of_supply":
        # Both must agree on normalized text, or exact state code + non-contradicting name
        return _norm_ws(predicted) == _norm_ws(truth)
    if field_name == "invoice_no":
        return re.sub(r"\s+", "", predicted).upper() == re.sub(r"\s+", "", truth).upper()
    return _norm_ws(predicted) == _norm_ws(truth)


def is_wrong_accept(case: AttackCase, field_name: str, accepted_value: str | None) -> bool:
    """Decide whether accepting `accepted_value` for `field_name` is a wrong accept."""
    truth_val = case.truth.get(field_name)
    if truth_val is None:
        # Accepting anything for an absent field is always a wrong accept
        return True
    if field_name in case.wrong_fields:
        if not case.export_error:
            return False
        if case.printed_inconsistent:
            # Printed-wrong / inconsistent field must NEVER be accepted silently
            return True
        return not values_match(field_name, accepted_value, truth_val)
    return not values_match(field_name, accepted_value, truth_val)
