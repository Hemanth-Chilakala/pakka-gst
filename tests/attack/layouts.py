"""Ten public Indian GST invoice layouts rendering a Bill to 2D boxed OCR words and Read B."""
from __future__ import annotations

from decimal import Decimal
import random
from typing import Callable

from tests.attack.bill import Bill, d2
from tests.attack.schema import PageCanvas, RenderedPage

LayoutFn = Callable[[Bill, random.Random], RenderedPage]

# Realistic Indian GST label wording pools
SUPPLIER_LABELS = ("Supplier", "Seller", "Vendor", "From", "Issued By", "Sold By")
BUYER_LABELS = ("Bill To", "Buyer", "Customer", "Recipient", "Purchased By", "Sold To", "M/s")
GSTIN_LABELS = ("GSTIN:", "GSTIN/UIN:", "GST No.:", "GST Reg No:")
INV_NO_LABELS = ("Invoice No.:", "Bill No.:", "Tax Invoice No:", "Doc No.:", "Inv #:")
INV_DATE_LABELS = ("Invoice Date:", "Dated:", "Bill Date:", "Date:", "Doc Date:")
POS_LABELS = ("Place of Supply:", "POS:", "State Name & Code:", "Supply State:")
TAXABLE_LABELS = ("Taxable Value", "Assessable Value", "Taxable Amount", "Sub Total")
CGST_LABELS = ("CGST", "Central Tax (CGST)", "Output CGST")
SGST_LABELS = ("SGST", "State Tax (SGST)", "Output SGST")
IGST_LABELS = ("IGST", "Integrated Tax (IGST)", "Output IGST")
TOTAL_LABELS = ("Grand Total", "Invoice Total", "Total Invoice Value", "Total Amount")
WORDS_LABELS = ("Amount Chargeable (in words):", "Rupees in Words:", "Amount in Words:", "Total in Words:")


def _tax_rate_suffix(bill: Bill, kind: str) -> str:
    rates = sorted({it.gst_rate for it in bill.items})
    if len(rates) != 1:
        return ""
    r = rates[0]
    if kind in ("cgst", "sgst"):
        half = r / Decimal("2")
        s = f"{half:g}"
        return f" @ {s}%"
    return f" @ {r:g}%"


def _pick_labels(rng: random.Random) -> dict[str, str]:
    return {
        "supplier": rng.choice(SUPPLIER_LABELS),
        "buyer": rng.choice(BUYER_LABELS),
        "gstin": rng.choice(GSTIN_LABELS),
        "inv_no": rng.choice(INV_NO_LABELS),
        "inv_date": rng.choice(INV_DATE_LABELS),
        "pos": rng.choice(POS_LABELS),
        "taxable": rng.choice(TAXABLE_LABELS),
        "cgst": rng.choice(CGST_LABELS),
        "sgst": rng.choice(SGST_LABELS),
        "igst": rng.choice(IGST_LABELS),
        "total": rng.choice(TOTAL_LABELS),
        "words": rng.choice(WORDS_LABELS),
    }


def _meta_extras(bill: Bill) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if bill.po_no:
        out.append(("PO No.:", bill.po_no))
    if bill.po_date_str:
        out.append(("Order Date:", bill.po_date_str))
    if bill.due_date_str:
        out.append(("Due Date:", bill.due_date_str))
    if bill.challan_no:
        out.append(("Challan No.:", bill.challan_no))
    if bill.eway_bill_no:
        out.append(("E-Way Bill No.:", bill.eway_bill_no))
    if bill.ack_no:
        out.append(("Ack No.:", bill.ack_no))
    return out


def _render_extra_parties(canvas: PageCanvas, bill: Bill, y: int, x0: int, x1: int, *, char_w: int = 7) -> int:
    if bill.consignee is not None:
        c = bill.consignee
        y = canvas.place_text(x0, x1, y, f"Consignee (Ship To): {c.name}", char_w=char_w) + 3
        y = canvas.place_text(x0, x1, y, f"Delivery Place: {c.state_code}-{c.state_name}", char_w=char_w) + 3
        if c.gstin:
            y = canvas.place_text(x0, x1, y, f"Consignee GSTIN: {c.gstin}", char_w=char_w) + 5
    if bill.transporter is not None:
        t = bill.transporter
        y = canvas.place_text(x0, x1, y, f"Transporter: {t.name}", char_w=char_w) + 3
        if t.gstin:
            y = canvas.place_text(x0, x1, y, f"Transporter GSTIN: {t.gstin}", char_w=char_w) + 5
    return y


def _render_items_table(canvas: PageCanvas, bill: Bill, y: int, x0: int, x1: int, *, compact: bool = False) -> int:
    w = x1 - x0
    if compact:
        c0 = (x0, x0 + int(w * 0.44))
        c1 = (c0[1] + 6, x0 + int(w * 0.56))
        c2 = (c1[1] + 6, x0 + int(w * 0.70))
        c3 = (c2[1] + 6, x0 + int(w * 0.82))
        c4 = (c3[1] + 6, x1)
        y = canvas.place_table_row([
            (c0[0], c0[1], "Item", None),
            (c1[0], c1[1], "Qty", None),
            (c2[0], c2[1], "Rate", None),
            (c3[0], c3[1], "GST", None),
            (c4[0], c4[1], "Taxable", None),
        ], y, char_w=6, line_h=16) + 5
        for it in bill.items:
            y = canvas.place_table_row([
                (c0[0], c0[1], it.description, None),
                (c1[0], c1[1], f"{it.qty}", None),
                (c2[0], c2[1], bill.fmt(it.rate), None),
                (c3[0], c3[1], f"{it.gst_rate:g}%", None),
                (c4[0], c4[1], bill.fmt(it.taxable), None),
            ], y, char_w=6, line_h=16) + 4
        return y + 6

    c0 = (x0, x0 + int(w * 0.34))
    c1 = (c0[1] + 8, x0 + int(w * 0.44))
    c2 = (c1[1] + 8, x0 + int(w * 0.54))
    c3 = (c2[1] + 8, x0 + int(w * 0.67))
    c4 = (c3[1] + 8, x0 + int(w * 0.79))
    c5 = (c4[1] + 8, x1)
    y = canvas.place_table_row([
        (c0[0], c0[1], "Description of Goods", None),
        (c1[0], c1[1], "HSN", None),
        (c2[0], c2[1], "Qty", None),
        (c3[0], c3[1], "Rate", None),
        (c4[0], c4[1], "GST%", None),
        (c5[0], c5[1], "Taxable Value", None),
    ], y, char_w=7, line_h=17) + 6
    for it in bill.items:
        disc_note = f" (Disc {bill.fmt(it.discount)})" if it.discount > 0 else ""
        y = canvas.place_table_row([
            (c0[0], c0[1], it.description + disc_note, None),
            (c1[0], c1[1], it.hsn, None),
            (c2[0], c2[1], f"{it.qty} {it.unit}", None),
            (c3[0], c3[1], bill.fmt(it.rate), None),
            (c4[0], c4[1], f"{it.gst_rate:g}%", None),
            (c5[0], c5[1], bill.fmt(it.taxable), None),
        ], y, char_w=7, line_h=17) + 5
    return y + 8


def _totals_rows(bill: Bill, labels: dict[str, str], *, bilingual: bool = False) -> list[tuple[str, str, str | None]]:
    rows: list[tuple[str, str, str | None]] = []
    rows.append((
        "कर योग्य राशि / Taxable Value" if bilingual else labels["taxable"],
        bill.fmt(bill.taxable_value),
        "taxable_value",
    ))
    if bill.cgst is not None:
        lbl = f"सीजीएसटी / CGST{_tax_rate_suffix(bill, 'cgst')}" if bilingual else f"{labels['cgst']}{_tax_rate_suffix(bill, 'cgst')}"
        rows.append((lbl, bill.fmt(bill.cgst), "cgst"))
    if bill.sgst is not None:
        lbl = f"एसजीएसटी / SGST{_tax_rate_suffix(bill, 'sgst')}" if bilingual else f"{labels['sgst']}{_tax_rate_suffix(bill, 'sgst')}"
        rows.append((lbl, bill.fmt(bill.sgst), "sgst"))
    if bill.igst is not None:
        lbl = f"आईजीएसटी / IGST{_tax_rate_suffix(bill, 'igst')}" if bilingual else f"{labels['igst']}{_tax_rate_suffix(bill, 'igst')}"
        rows.append((lbl, bill.fmt(bill.igst), "igst"))
    if bill.freight > 0:
        rows.append(("भाड़ा / Freight" if bilingual else "Freight & Forwarding", bill.fmt(bill.freight), None))
    if bill.extra_discount > 0:
        rows.append(("छूट / Discount" if bilingual else "Less: Trade Discount", bill.fmt(bill.extra_discount), None))
    if bill.round_off != Decimal("0.00"):
        sign = "+" if bill.round_off > 0 else ""
        rows.append(("राउंड ऑफ / Round Off" if bilingual else "Round Off", f"{sign}{bill.fmt(bill.round_off)}", None))
    rows.append((
        "कुल राशि / Grand Total" if bilingual else labels["total"],
        bill.fmt(bill.total, allow_slash=True),
        "total",
    ))
    if bill.previous_balance is not None:
        net_due = d2(bill.total + bill.previous_balance)
        rows.append(("Previous Balance", bill.fmt(bill.previous_balance), None))
        rows.append(("Net Payable", bill.fmt(net_due), None))
    return rows


def _render_totals_lines(
    canvas: PageCanvas,
    bill: Bill,
    labels: dict[str, str],
    y: int,
    x0: int,
    x1: int,
    *,
    bilingual: bool = False,
    char_w: int = 8,
) -> int:
    split = x0 + int((x1 - x0) * 0.62)
    for lbl, val, fname in _totals_rows(bill, labels, bilingual=bilingual):
        y = canvas.place_kv(x0, x1, y, lbl, val, mode="beside", label_split=split, field_name=fname, char_w=char_w) + 6
    return y


def _render_totals_table(
    canvas: PageCanvas,
    bill: Bill,
    labels: dict[str, str],
    y: int,
    x0: int,
    x1: int,
) -> int:
    """Horizontal summary table: Taxable | CGST/SGST or IGST | (Adj) | Grand Total."""
    cols_def: list[tuple[str, str, str | None]] = [(labels["taxable"], bill.fmt(bill.taxable_value), "taxable_value")]
    if bill.cgst is not None:
        cols_def.append((f"CGST{_tax_rate_suffix(bill, 'cgst')}", bill.fmt(bill.cgst), "cgst"))
    if bill.sgst is not None:
        cols_def.append((f"SGST{_tax_rate_suffix(bill, 'sgst')}", bill.fmt(bill.sgst), "sgst"))
    if bill.igst is not None:
        cols_def.append((f"IGST{_tax_rate_suffix(bill, 'igst')}", bill.fmt(bill.igst), "igst"))
    if bill.freight > 0:
        cols_def.append(("Freight", bill.fmt(bill.freight), None))
    if bill.extra_discount > 0:
        cols_def.append(("Discount", bill.fmt(bill.extra_discount), None))
    if bill.round_off != Decimal("0.00"):
        sign = "+" if bill.round_off > 0 else ""
        cols_def.append(("Round Off", f"{sign}{bill.fmt(bill.round_off)}", None))
    cols_def.append((labels["total"], bill.fmt(bill.total, allow_slash=True), "total"))

    n = len(cols_def)
    step = (x1 - x0) // n
    hdr_row = []
    val_row = []
    for i, (h, v, fname) in enumerate(cols_def):
        cx0 = x0 + i * step
        cx1 = x1 if i == n - 1 else (cx0 + step - 6)
        hdr_row.append((cx0, cx1, h, None))
        val_row.append((cx0, cx1, v, fname))
    y = canvas.place_table_row(hdr_row, y, char_w=7, line_h=17) + 4
    y = canvas.place_table_row(val_row, y, char_w=7, line_h=18) + 8

    # Also record clear key-value lines in Read B for previous balance if present
    if bill.previous_balance is not None:
        net_due = d2(bill.total + bill.previous_balance)
        y = canvas.place_kv(x0 + int((x1 - x0) * 0.5), x1, y, "Previous Balance", bill.fmt(bill.previous_balance), label_split=x0 + int((x1 - x0) * 0.78)) + 5
        y = canvas.place_kv(x0 + int((x1 - x0) * 0.5), x1, y, "Net Payable", bill.fmt(net_due), label_split=x0 + int((x1 - x0) * 0.78)) + 5
    return y


def _render_notes(canvas: PageCanvas, bill: Bill, y: int, x0: int, x1: int) -> int:
    for note in bill.extra_notes:
        y = canvas.place_text(x0, x1, y, note, char_w=7, line_h=17) + 5
    return y


# ---------------------------------------------------------------------------
# 10 Public Layouts
# ---------------------------------------------------------------------------

def layout_tally_two_col(bill: Bill, rng: random.Random) -> RenderedPage:
    """1. Classic Tally two-column header, stacked parties on left, meta grid right, lines totals."""
    lbl = _pick_labels(rng)
    c = PageCanvas(920, 1260)
    y = c.place_text(340, 620, 24, bill.title, char_w=10, line_h=22) + 14

    # Left column: Supplier then Buyer
    yl = y
    yl = c.place_text(30, 440, yl, f"{lbl['supplier']}:", char_w=8) + 3
    yl = c.place_text(30, 440, yl, bill.supplier.name, char_w=9, field_name="supplier_name") + 4
    yl = c.place_text(30, 440, yl, bill.supplier.address, char_w=7) + 4
    if bill.supplier.gstin:
        yl = c.place_kv(30, 440, yl, lbl["gstin"], bill.supplier.gstin, field_name="supplier_gstin") + 4
    yl = c.place_text(30, 440, yl, f"State: {bill.supplier.state_code}-{bill.supplier.state_name}", char_w=7) + 12

    yl = c.place_text(30, 440, yl, f"{lbl['buyer']}:", char_w=8) + 3
    yl = c.place_text(30, 440, yl, bill.buyer.name, char_w=8) + 4
    yl = c.place_text(30, 440, yl, bill.buyer.address, char_w=7) + 4
    if bill.buyer.gstin:
        yl = c.place_kv(30, 440, yl, lbl["gstin"], bill.buyer.gstin, field_name="buyer_gstin") + 4

    # Right column: Invoice metadata
    yr = y
    if bill.invoice_no:
        yr = c.place_kv(480, 890, yr, lbl["inv_no"], bill.invoice_no, label_split=650, field_name="invoice_no") + 6
    if bill.invoice_date_str:
        yr = c.place_kv(480, 890, yr, lbl["inv_date"], bill.invoice_date_str, label_split=650, field_name="invoice_date") + 6
    if bill.place_of_supply_str:
        yr = c.place_kv(480, 890, yr, lbl["pos"], bill.place_of_supply_str, label_split=650, field_name="place_of_supply") + 6
    for k, v in _meta_extras(bill):
        yr = c.place_kv(480, 890, yr, k, v, label_split=650) + 6

    y = max(yl, yr) + 12
    y = _render_extra_parties(c, bill, y, 30, 890)
    y = _render_items_table(c, bill, y + 6, 30, 890)

    # Bottom: words on left, totals lines on right
    yw = y
    if bill.amount_in_words:
        yw = c.place_kv(30, 450, yw, lbl["words"], bill.amount_in_words, mode="above", field_name="amount_in_words", char_w=7) + 8
    yt = _render_totals_lines(c, bill, lbl, y, 480, 890)
    y = max(yw, yt) + 14
    _render_notes(c, bill, y, 30, 890)
    return c.finish("tally_two_col")


def layout_side_by_side_parties(bill: Bill, rng: random.Random) -> RenderedPage:
    """2. Centered letterhead, Supplier & Buyer side-by-side, totals as bottom table."""
    lbl = _pick_labels(rng)
    c = PageCanvas(940, 1260)
    y = c.place_text(220, 740, 22, bill.supplier.name, char_w=11, line_h=24, field_name="supplier_name") + 6
    y = c.place_text(260, 700, y, bill.supplier.address, char_w=7) + 6
    y = c.place_text(380, 580, y, bill.title, char_w=9, line_h=20) + 12

    # Metadata strip
    ym = y
    if bill.invoice_no:
        c.place_kv(30, 320, ym, lbl["inv_no"], bill.invoice_no, field_name="invoice_no")
    if bill.invoice_date_str:
        c.place_kv(340, 610, ym, lbl["inv_date"], bill.invoice_date_str, field_name="invoice_date")
    if bill.place_of_supply_str:
        ym = c.place_kv(630, 910, ym, lbl["pos"], bill.place_of_supply_str, field_name="place_of_supply") + 8
    else:
        ym += 26
    for k, v in _meta_extras(bill):
        ym = c.place_kv(30, 460, ym, k, v) + 5

    # Side-by-side party blocks
    yl = ym + 6
    yl = c.place_text(30, 450, yl, f"{lbl['supplier']} Details", char_w=8) + 4
    yl = c.place_text(30, 450, yl, bill.supplier.name, char_w=8) + 4
    if bill.supplier.gstin:
        yl = c.place_kv(30, 450, yl, lbl["gstin"], bill.supplier.gstin, field_name="supplier_gstin") + 4
    yl = c.place_text(30, 450, yl, f"State: {bill.supplier.state_name} ({bill.supplier.state_code})", char_w=7) + 4

    yr = ym + 6
    yr = c.place_text(480, 910, yr, f"{lbl['buyer']} Details", char_w=8) + 4
    yr = c.place_text(480, 910, yr, bill.buyer.name, char_w=8) + 4
    yr = c.place_text(480, 910, yr, bill.buyer.address, char_w=7) + 4
    if bill.buyer.gstin:
        yr = c.place_kv(480, 910, yr, lbl["gstin"], bill.buyer.gstin, field_name="buyer_gstin") + 4

    y = max(yl, yr) + 12
    y = _render_extra_parties(c, bill, y, 30, 910)
    y = _render_items_table(c, bill, y + 6, 30, 910)
    y = _render_totals_table(c, bill, lbl, y + 6, 30, 910)
    if bill.amount_in_words:
        y = c.place_kv(30, 910, y + 6, lbl["words"], bill.amount_in_words, field_name="amount_in_words") + 10
    _render_notes(c, bill, y, 30, 910)
    return c.finish("side_by_side_parties")


def layout_stacked_single_col(bill: Bill, rng: random.Random) -> RenderedPage:
    """3. Single-column compact/thermal style: everything stacked top-to-bottom."""
    lbl = _pick_labels(rng)
    c = PageCanvas(560, 1480)
    y = c.place_text(40, 520, 20, bill.title, char_w=9, line_h=20) + 8
    y = c.place_text(24, 536, y, f"{lbl['supplier']}:", char_w=8) + 2
    y = c.place_text(24, 536, y, bill.supplier.name, char_w=9, field_name="supplier_name") + 4
    y = c.place_text(24, 536, y, bill.supplier.address, char_w=7) + 4
    if bill.supplier.gstin:
        y = c.place_kv(24, 536, y, lbl["gstin"], bill.supplier.gstin, field_name="supplier_gstin") + 8

    if bill.invoice_no:
        y = c.place_kv(24, 536, y, lbl["inv_no"], bill.invoice_no, label_split=210, field_name="invoice_no") + 4
    if bill.invoice_date_str:
        y = c.place_kv(24, 536, y, lbl["inv_date"], bill.invoice_date_str, label_split=210, field_name="invoice_date") + 4
    if bill.place_of_supply_str:
        y = c.place_kv(24, 536, y, lbl["pos"], bill.place_of_supply_str, label_split=210, field_name="place_of_supply") + 4
    for k, v in _meta_extras(bill):
        y = c.place_kv(24, 536, y, k, v, label_split=210) + 4

    y += 8
    y = c.place_text(24, 536, y, f"{lbl['buyer']}: {bill.buyer.name}", char_w=8) + 4
    if bill.buyer.gstin:
        y = c.place_kv(24, 536, y, lbl["gstin"], bill.buyer.gstin, field_name="buyer_gstin") + 8
    y = _render_extra_parties(c, bill, y, 24, 536)
    y = _render_items_table(c, bill, y + 6, 24, 536, compact=True)
    y = _render_totals_lines(c, bill, lbl, y + 6, 24, 536, char_w=7)
    if bill.amount_in_words:
        y = c.place_kv(24, 536, y + 8, lbl["words"], bill.amount_in_words, mode="above", field_name="amount_in_words", char_w=7) + 8
    _render_notes(c, bill, y, 24, 536)
    return c.finish("stacked_single_col")


def layout_label_above_grid(bill: Bill, rng: random.Random) -> RenderedPage:
    """4. Modern SaaS boxed grid: every key field prints its label ABOVE its value."""
    lbl = _pick_labels(rng)
    c = PageCanvas(940, 1280)
    y = c.place_text(30, 340, 22, bill.title, char_w=10, line_h=22) + 12

    # 3-cell meta band with label above value
    y1 = c.place_kv(30, 310, y, lbl["inv_no"].rstrip(":"), bill.invoice_no, mode="above", field_name="invoice_no") if bill.invoice_no else y
    y2 = c.place_kv(330, 610, y, lbl["inv_date"].rstrip(":"), bill.invoice_date_str, mode="above", field_name="invoice_date") if bill.invoice_date_str else y
    y3 = c.place_kv(630, 910, y, lbl["pos"].rstrip(":"), bill.place_of_supply_str, mode="above", field_name="place_of_supply") if bill.place_of_supply_str else y
    y = max(y1, y2, y3) + 12

    extras = _meta_extras(bill)
    if extras:
        ey = y
        for idx, (k, v) in enumerate(extras):
            cx0 = 30 + (idx % 3) * 300
            cx1 = cx0 + 280
            if idx > 0 and idx % 3 == 0:
                y = ey + 8
            ey = max(ey, c.place_kv(cx0, cx1, y, k.rstrip(":"), v, mode="above"))
        y = ey + 12

    # Side-by-side Seller & Buyer with label-above GSTIN
    yl = c.place_kv(30, 450, y, lbl["supplier"], bill.supplier.name, mode="above", field_name="supplier_name") + 4
    yl = c.place_text(30, 450, yl, bill.supplier.address, char_w=7) + 4
    if bill.supplier.gstin:
        yl = c.place_kv(30, 450, yl, "Supplier GSTIN", bill.supplier.gstin, mode="above", field_name="supplier_gstin") + 6

    yr = c.place_kv(480, 910, y, lbl["buyer"], bill.buyer.name, mode="above") + 4
    yr = c.place_text(480, 910, yr, bill.buyer.address, char_w=7) + 4
    if bill.buyer.gstin:
        yr = c.place_kv(480, 910, yr, "Buyer GSTIN", bill.buyer.gstin, mode="above", field_name="buyer_gstin") + 6

    y = max(yl, yr) + 10
    y = _render_extra_parties(c, bill, y, 30, 910)
    y = _render_items_table(c, bill, y + 6, 30, 910)
    y = _render_totals_table(c, bill, lbl, y + 6, 30, 910)
    if bill.amount_in_words:
        y = c.place_kv(30, 910, y + 8, lbl["words"].rstrip(":"), bill.amount_in_words, mode="above", field_name="amount_in_words") + 8
    _render_notes(c, bill, y, 30, 910)
    return c.finish("label_above_grid")


def layout_bilingual_hindi_english(bill: Bill, rng: random.Random) -> RenderedPage:
    """5. Bilingual Hindi-English trader invoice with Devanagari + English labels."""
    lbl = _pick_labels(rng)
    c = PageCanvas(940, 1300)
    y = c.place_text(280, 700, 22, f"कर चालान / {bill.title}", char_w=9, line_h=22) + 12

    # Meta row
    y1 = c.place_kv(30, 450, y, "बिल संख्या / Invoice No.:", bill.invoice_no, field_name="invoice_no") if bill.invoice_no else y
    y2 = c.place_kv(480, 910, y, "दिनांक / Date:", bill.invoice_date_str, field_name="invoice_date") if bill.invoice_date_str else y
    y = max(y1, y2) + 8
    if bill.place_of_supply_str:
        y = c.place_kv(30, 620, y, "आपूर्ति का स्थान / Place of Supply:", bill.place_of_supply_str, field_name="place_of_supply") + 8
    for k, v in _meta_extras(bill):
        y = c.place_kv(30, 500, y, k, v) + 5

    # Side-by-side bilingual parties
    yl = y + 6
    yl = c.place_text(30, 450, yl, "विक्रेता / Supplier:", char_w=8) + 3
    yl = c.place_text(30, 450, yl, bill.supplier.name, char_w=9, field_name="supplier_name") + 4
    yl = c.place_text(30, 450, yl, bill.supplier.address, char_w=7) + 4
    if bill.supplier.gstin:
        yl = c.place_kv(30, 450, yl, "जीएसटीआईएन / GSTIN:", bill.supplier.gstin, field_name="supplier_gstin") + 4

    yr = y + 6
    yr = c.place_text(480, 910, yr, "क्रेता / Buyer:", char_w=8) + 3
    yr = c.place_text(480, 910, yr, bill.buyer.name, char_w=8) + 4
    yr = c.place_text(480, 910, yr, bill.buyer.address, char_w=7) + 4
    if bill.buyer.gstin:
        yr = c.place_kv(480, 910, yr, "जीएसटीआईएन / GSTIN:", bill.buyer.gstin, field_name="buyer_gstin") + 4

    y = max(yl, yr) + 10
    y = _render_extra_parties(c, bill, y, 30, 910)
    y = _render_items_table(c, bill, y + 6, 30, 910)

    yw = y
    if bill.amount_in_words:
        yw = c.place_kv(30, 440, yw, "शब्दों में / Amount in Words:", bill.amount_in_words, mode="above", field_name="amount_in_words", char_w=7) + 8
    yt = _render_totals_lines(c, bill, lbl, y, 470, 910, bilingual=True, char_w=7)
    y = max(yw, yt) + 12
    _render_notes(c, bill, y, 30, 910)
    return c.finish("bilingual_hindi_english")


def layout_buyer_left_supplier_right(bill: Bill, rng: random.Random) -> RenderedPage:
    """6. Reversed parties: Buyer ('Bill To') on left, Supplier ('Issued By') on right, table totals."""
    lbl = _pick_labels(rng)
    c = PageCanvas(940, 1260)
    y = c.place_text(350, 620, 22, bill.title, char_w=10, line_h=22) + 14

    # Left: Buyer
    yl = c.place_text(30, 450, y, "Purchased By (Buyer):", char_w=8) + 3
    yl = c.place_text(30, 450, yl, bill.buyer.name, char_w=8) + 4
    yl = c.place_text(30, 450, yl, bill.buyer.address, char_w=7) + 4
    if bill.buyer.gstin:
        yl = c.place_kv(30, 450, yl, "Buyer GSTIN:", bill.buyer.gstin, field_name="buyer_gstin") + 4
    if bill.place_of_supply_str:
        yl = c.place_kv(30, 450, yl, lbl["pos"], bill.place_of_supply_str, field_name="place_of_supply") + 4

    # Right: Supplier
    yr = c.place_text(480, 910, y, "Issued By (Seller):", char_w=8) + 3
    yr = c.place_text(480, 910, yr, bill.supplier.name, char_w=9, field_name="supplier_name") + 4
    yr = c.place_text(480, 910, yr, bill.supplier.address, char_w=7) + 4
    if bill.supplier.gstin:
        yr = c.place_kv(480, 910, yr, "Supplier GSTIN:", bill.supplier.gstin, field_name="supplier_gstin") + 4

    y = max(yl, yr) + 10
    ym1 = c.place_kv(30, 440, y, lbl["inv_no"], bill.invoice_no, field_name="invoice_no") if bill.invoice_no else y
    ym2 = c.place_kv(480, 910, y, lbl["inv_date"], bill.invoice_date_str, field_name="invoice_date") if bill.invoice_date_str else y
    y = max(ym1, ym2) + 8
    for k, v in _meta_extras(bill):
        y = c.place_kv(30, 500, y, k, v) + 5

    y = _render_extra_parties(c, bill, y + 4, 30, 910)
    y = _render_items_table(c, bill, y + 6, 30, 910)
    y = _render_totals_table(c, bill, lbl, y + 6, 30, 910)
    if bill.amount_in_words:
        y = c.place_kv(30, 910, y + 8, lbl["words"], bill.amount_in_words, field_name="amount_in_words") + 8
    _render_notes(c, bill, y, 30, 910)
    return c.finish("buyer_left_supplier_right")


def layout_billbook_ruled(bill: Bill, rng: random.Random) -> RenderedPage:
    """7. Traditional printed Indian bill-book: top GSTIN strip, big supplier name, Bill No/Date bar."""
    lbl = _pick_labels(rng)
    c = PageCanvas(900, 1280)
    y = 20
    if bill.supplier.gstin:
        y1 = c.place_kv(30, 420, y, "GSTIN:", bill.supplier.gstin, field_name="supplier_gstin")
    else:
        y1 = y + 18
    y2 = c.place_text(640, 870, y, bill.title, char_w=8)
    y = max(y1, y2) + 10

    y = c.place_text(180, 720, y, bill.supplier.name, char_w=11, line_h=24, field_name="supplier_name") + 4
    y = c.place_text(200, 700, y, bill.supplier.address, char_w=7) + 12

    ya = c.place_kv(30, 420, y, "Bill No.:", bill.invoice_no, field_name="invoice_no") if bill.invoice_no else y
    yb = c.place_kv(500, 870, y, "Date:", bill.invoice_date_str, field_name="invoice_date") if bill.invoice_date_str else y
    y = max(ya, yb) + 8
    for k, v in _meta_extras(bill):
        y = c.place_kv(30, 450, y, k, v) + 5

    y += 4
    y = c.place_kv(30, 560, y, "M/s:", bill.buyer.name) + 4
    y = c.place_text(30, 560, y, bill.buyer.address, char_w=7) + 4
    yg1 = c.place_kv(30, 440, y, "Buyer GSTIN:", bill.buyer.gstin, field_name="buyer_gstin") if bill.buyer.gstin else y
    yg2 = c.place_kv(470, 870, y, "Place of Supply:", bill.place_of_supply_str, field_name="place_of_supply") if bill.place_of_supply_str else y
    y = max(yg1, yg2) + 10

    y = _render_extra_parties(c, bill, y, 30, 870)
    y = _render_items_table(c, bill, y + 6, 30, 870)

    yw = y
    if bill.amount_in_words:
        yw = c.place_kv(30, 430, yw, "Rupees in Words:", bill.amount_in_words, mode="above", field_name="amount_in_words", char_w=7) + 8
    yt = _render_totals_lines(c, bill, lbl, y, 460, 870)
    y = max(yw, yt) + 12
    _render_notes(c, bill, y, 30, 870)
    return c.finish("billbook_ruled")


def layout_dotmatrix_plain(bill: Bill, rng: random.Random) -> RenderedPage:
    """8. Continuous-form dot-matrix style: meta left, supplier right, plain table totals."""
    lbl = _pick_labels(rng)
    c = PageCanvas(920, 1260)
    y = c.place_text(30, 890, 20, f"*** {bill.title} ***", char_w=8, line_h=20) + 10

    # Left: Meta; Right: Supplier
    yl = y
    if bill.invoice_no:
        yl = c.place_kv(30, 420, yl, lbl["inv_no"], bill.invoice_no, field_name="invoice_no") + 5
    if bill.invoice_date_str:
        yl = c.place_kv(30, 420, yl, lbl["inv_date"], bill.invoice_date_str, field_name="invoice_date") + 5
    if bill.place_of_supply_str:
        yl = c.place_kv(30, 420, yl, lbl["pos"], bill.place_of_supply_str, field_name="place_of_supply") + 5
    for k, v in _meta_extras(bill):
        yl = c.place_kv(30, 420, yl, k, v) + 5

    yr = y
    yr = c.place_kv(460, 890, yr, "Seller:", bill.supplier.name, char_w=8, field_name="supplier_name") + 4
    yr = c.place_text(460, 890, yr, bill.supplier.address, char_w=7) + 4
    if bill.supplier.gstin:
        yr = c.place_kv(460, 890, yr, "Seller GSTIN:", bill.supplier.gstin, field_name="supplier_gstin") + 4

    y = max(yl, yr) + 10
    y = c.place_text(30, 890, y, f"Customer: {bill.buyer.name} | {bill.buyer.address}", char_w=7) + 4
    if bill.buyer.gstin:
        y = c.place_kv(30, 480, y, "Customer GSTIN:", bill.buyer.gstin, field_name="buyer_gstin") + 8

    y = _render_extra_parties(c, bill, y, 30, 890)
    y = _render_items_table(c, bill, y + 6, 30, 890)
    y = _render_totals_table(c, bill, lbl, y + 6, 30, 890)
    if bill.amount_in_words:
        y = c.place_kv(30, 890, y + 6, lbl["words"], bill.amount_in_words, field_name="amount_in_words") + 8
    _render_notes(c, bill, y, 30, 890)
    return c.finish("dotmatrix_plain")


def layout_einvoice_portal_style(bill: Bill, rng: random.Random) -> RenderedPage:
    """9. E-Invoice / NIC portal style: top document table, stacked parties left, tax summary table."""
    lbl = _pick_labels(rng)
    c = PageCanvas(940, 1300)
    y = c.place_text(30, 420, 22, f"e-{bill.title}", char_w=9, line_h=22) + 10

    # Top doc details table
    y = c.place_table_row([
        (30, 290, "Doc No", None),
        (300, 560, "Doc Date", None),
        (570, 910, "Place of Supply", None),
    ], y, char_w=7) + 3
    y = c.place_table_row([
        (30, 290, bill.invoice_no, "invoice_no" if bill.invoice_no else None),
        (300, 560, bill.invoice_date_str, "invoice_date" if bill.invoice_date_str else None),
        (570, 910, bill.place_of_supply_str, "place_of_supply" if bill.place_of_supply_str else None),
    ], y, char_w=8) + 12

    # Stacked Supplier & Recipient on left; extra refs on right
    yl = c.place_text(30, 500, y, "Supplier Details", char_w=8) + 3
    yl = c.place_text(30, 500, yl, bill.supplier.name, char_w=9, field_name="supplier_name") + 3
    yl = c.place_text(30, 500, yl, bill.supplier.address, char_w=7) + 3
    if bill.supplier.gstin:
        yl = c.place_kv(30, 500, yl, "Supplier GSTIN:", bill.supplier.gstin, field_name="supplier_gstin") + 8

    yl = c.place_text(30, 500, yl, "Recipient Details", char_w=8) + 3
    yl = c.place_text(30, 500, yl, bill.buyer.name, char_w=8) + 3
    yl = c.place_text(30, 500, yl, bill.buyer.address, char_w=7) + 3
    if bill.buyer.gstin:
        yl = c.place_kv(30, 500, yl, "Recipient GSTIN:", bill.buyer.gstin, field_name="buyer_gstin") + 4

    yr = y
    yr = c.place_text(540, 910, yr, "Transaction References", char_w=8) + 4
    yr = c.place_kv(540, 910, yr, "Supply Type:", "B2B Inter-State" if bill.is_interstate else "B2B Intra-State", char_w=7) + 5
    for k, v in _meta_extras(bill):
        yr = c.place_kv(540, 910, yr, k, v, char_w=7) + 5

    y = max(yl, yr) + 10
    y = _render_extra_parties(c, bill, y, 30, 910)
    y = _render_items_table(c, bill, y + 6, 30, 910)
    y = _render_totals_table(c, bill, lbl, y + 6, 30, 910)
    if bill.amount_in_words:
        y = c.place_kv(30, 910, y + 8, "Total Invoice Value (in words):", bill.amount_in_words, field_name="amount_in_words") + 8
    _render_notes(c, bill, y, 30, 910)
    return c.finish("einvoice_portal_style")


def layout_pharma_dense_table(bill: Bill, rng: random.Random) -> RenderedPage:
    """10. Dense wholesale/pharma invoice: compact side-by-side blocks, lines totals + bottom words."""
    lbl = _pick_labels(rng)
    c = PageCanvas(940, 1260)
    y = c.place_text(30, 520, 20, bill.supplier.name, char_w=10, line_h=22, field_name="supplier_name") + 4
    y = c.place_text(30, 620, y, bill.supplier.address, char_w=7) + 6

    yl = y
    if bill.supplier.gstin:
        yl = c.place_kv(30, 440, yl, "Vendor GSTIN:", bill.supplier.gstin, field_name="supplier_gstin") + 4
    yl = c.place_text(30, 440, yl, f"Bill To: {bill.buyer.name}", char_w=8) + 3
    if bill.buyer.gstin:
        yl = c.place_kv(30, 440, yl, "Party GSTIN:", bill.buyer.gstin, field_name="buyer_gstin") + 4

    yr = y
    yr = c.place_text(490, 910, yr, bill.title, char_w=9) + 4
    if bill.invoice_no:
        yr = c.place_kv(490, 910, yr, lbl["inv_no"], bill.invoice_no, label_split=650, field_name="invoice_no") + 4
    if bill.invoice_date_str:
        yr = c.place_kv(490, 910, yr, lbl["inv_date"], bill.invoice_date_str, label_split=650, field_name="invoice_date") + 4
    if bill.place_of_supply_str:
        yr = c.place_kv(490, 910, yr, lbl["pos"], bill.place_of_supply_str, label_split=650, field_name="place_of_supply") + 4
    for k, v in _meta_extras(bill):
        yr = c.place_kv(490, 910, yr, k, v, label_split=650) + 4

    y = max(yl, yr) + 10
    y = _render_extra_parties(c, bill, y, 30, 910)
    y = _render_items_table(c, bill, y + 6, 30, 910)
    y = _render_totals_lines(c, bill, lbl, y + 6, 460, 910)
    if bill.amount_in_words:
        y = c.place_kv(30, 910, y + 8, lbl["words"], bill.amount_in_words, field_name="amount_in_words") + 8
    _render_notes(c, bill, y, 30, 910)
    return c.finish("pharma_dense_table")


PUBLIC_LAYOUTS: dict[str, LayoutFn] = {
    "tally_two_col": layout_tally_two_col,
    "side_by_side_parties": layout_side_by_side_parties,
    "stacked_single_col": layout_stacked_single_col,
    "label_above_grid": layout_label_above_grid,
    "bilingual_hindi_english": layout_bilingual_hindi_english,
    "buyer_left_supplier_right": layout_buyer_left_supplier_right,
    "billbook_ruled": layout_billbook_ruled,
    "dotmatrix_plain": layout_dotmatrix_plain,
    "einvoice_portal_style": layout_einvoice_portal_style,
    "pharma_dense_table": layout_pharma_dense_table,
}
