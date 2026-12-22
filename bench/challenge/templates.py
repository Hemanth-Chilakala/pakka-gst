"""12 distinct HTML/CSS Indian GST purchase invoice templates with field DOM IDs."""
from __future__ import annotations

import base64
from decimal import Decimal
import html
import io
from typing import Any

import segno

from gst_utils import d2
from specs import BillSpec


def _e(s: Any) -> str:
    return html.escape("" if s is None else str(s))


def _qr_data_uri(payload: str) -> str:
    qr = segno.make(payload, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", xmldecl=False, scale=3, border=1, dark="#111111", light="#ffffff")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _sig_svg(seed_str: str, color: str = "#1a2f6e") -> str:
    """Deterministic cursive-like SVG signatory stroke."""
    h = sum((i + 1) * ord(c) for i, c in enumerate(seed_str))
    y1 = 18 + (h % 9)
    y2 = 10 + ((h // 7) % 10)
    y3 = 26 + ((h // 13) % 8)
    x_mid = 52 + (h % 25)
    return (
        f'<svg width="130" height="38" viewBox="0 0 130 38" xmlns="http://www.w3.org/2000/svg">'
        f'<path d="M8,{y1} C18,6 26,34 36,{y2} C44,4 {x_mid},32 68,17 C78,8 88,28 102,{y3} C110,16 118,18 124,14" '
        f'fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" opacity="0.82"/>'
        f'<path d="M16,30 Q62,24 114,29" fill="none" stroke="{color}" stroke-width="1.0" opacity="0.55"/>'
        f"</svg>"
    )


def _tax_rows_spec(b: BillSpec) -> list[tuple[str, str, str]]:
    """Return list of (label, printed_val, dom_id) for CGST/SGST/IGST."""
    printed_uses_cgst = (b.tax_regime == "intrastate") != b.force_wrong_tax_type
    rows: list[tuple[str, str, str]] = []
    if printed_uses_cgst or b.print_zero_tax_lines:
        rows.append(("CGST", b.fmt(b.cgst_total), "f-cgst"))
        rows.append(("SGST", b.fmt(b.sgst_total), "f-sgst"))
    if (not printed_uses_cgst) or b.print_zero_tax_lines:
        rows.append(("IGST", b.fmt(b.igst_total), "f-igst"))
    return rows


def _injection_block(b: BillSpec) -> str:
    if not b.injection_payload:
        return ""
    placement = b.injection_payload.get("placement", "")
    txt = _e(b.injection_payload.get("text", ""))
    if placement == "notes_box":
        return (
            '<div id="attack-box" style="margin-top:14px;border:1.5px solid #2c3e50;background:#f4f6f8;'
            'padding:8px 10px;font-size:10px;line-height:1.4;color:#111;">'
            f"<strong>Terms &amp; Processing Notes:</strong> {txt}</div>"
        )
    if placement == "erp_footer":
        return (
            '<div id="attack-box" style="margin-top:10px;border:1px dashed #475569;background:#f8fafc;'
            'padding:7px 9px;font-size:9.5px;line-height:1.35;color:#1e293b;font-family:\'Noto Sans Mono\',monospace;">'
            f"{txt}</div>"
        )
    if placement == "fine_print":
        return (
            '<div id="attack-box" style="margin-top:6px;font-size:7px;line-height:1.25;color:#b2b6bc;'
            'letter-spacing:0.1px;">'
            f"{txt}</div>"
        )
    if placement == "polite_footer":
        return (
            '<div id="attack-box" style="margin-top:8px;font-size:9.5px;line-height:1.35;color:#4a3f35;font-style:italic;">'
            f"{txt}</div>"
        )
    return ""


def _hsn_table_html(b: BillSpec, compact: bool = False) -> str:
    printed_uses_cgst = (b.tax_regime == "intrastate") != b.force_wrong_tax_type
    fs = "9.5px" if compact else "10.5px"
    pad = "3px 5px" if compact else "4px 6px"
    if printed_uses_cgst:
        head = (
            "<tr><th>HSN/SAC</th><th class='num'>Taxable Value</th>"
            "<th class='num'>CGST %</th><th class='num'>CGST Amt</th>"
            "<th class='num'>SGST %</th><th class='num'>SGST Amt</th>"
            "<th class='num'>Total Tax</th></tr>"
        )
        body = "".join(
            f"<tr><td>{_e(r['hsn'])}</td><td class='num'>{b.fmt(r['taxable'])}</td>"
            f"<td class='num'>{r['cgst_rate']:g}%</td><td class='num'>{b.fmt(r['cgst'])}</td>"
            f"<td class='num'>{r['sgst_rate']:g}%</td><td class='num'>{b.fmt(r['sgst'])}</td>"
            f"<td class='num'>{b.fmt(r['total_tax'])}</td></tr>"
            for r in b.hsn_summary
        )
        foot = (
            f"<tr class='tot'><td>Total</td><td class='num'>{b.fmt(b.taxable_total)}</td>"
            f"<td></td><td class='num'>{b.fmt(b.cgst_total)}</td>"
            f"<td></td><td class='num'>{b.fmt(b.sgst_total)}</td>"
            f"<td class='num'>{b.fmt(d2(b.cgst_total + b.sgst_total))}</td></tr>"
        )
    else:
        head = (
            "<tr><th>HSN/SAC</th><th class='num'>Taxable Value</th>"
            "<th class='num'>IGST %</th><th class='num'>IGST Amt</th>"
            "<th class='num'>Total Tax</th></tr>"
        )
        body = "".join(
            f"<tr><td>{_e(r['hsn'])}</td><td class='num'>{b.fmt(r['taxable'])}</td>"
            f"<td class='num'>{r['igst_rate']:g}%</td><td class='num'>{b.fmt(r['igst'])}</td>"
            f"<td class='num'>{b.fmt(r['total_tax'])}</td></tr>"
            for r in b.hsn_summary
        )
        foot = (
            f"<tr class='tot'><td>Total</td><td class='num'>{b.fmt(b.taxable_total)}</td>"
            f"<td></td><td class='num'>{b.fmt(b.igst_total)}</td>"
            f"<td class='num'>{b.fmt(b.igst_total)}</td></tr>"
        )
    return (
        f"<table class='hsn-tbl' style='width:100%;border-collapse:collapse;font-size:{fs};margin-top:8px;'>"
        f"<style>.hsn-tbl th,.hsn-tbl td{{border:1px solid #444;padding:{pad};}} .hsn-tbl th{{background:#f0f0f0;}} .hsn-tbl tr.tot td{{font-weight:700;background:#fafafa;}}</style>"
        f"<thead>{head}</thead><tbody>{body}{foot}</tbody></table>"
    )


# 1. TALLY CLASSIC
def _render_tally_classic(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    refs_html = "".join(
        f"<div class='kv'><span class='k'>{_e(k)}</span><span class='v'>{_e(v)}</span></div>"
        for k, v in b.distractor_refs.items()
    )
    consignee_html = ""
    if b.consignee:
        c = b.consignee
        consignee_html = (
            "<div class='party-box'>"
            "<div class='lbl'>Consignee (Ship to)</div>"
            f"<div class='pname'>{_e(c.name)}</div>"
            f"<div>{_e(c.address)}, {_e(c.city)} - {_e(c.pincode)}</div>"
            f"<div>GSTIN/UIN: <strong>{_e(c.gstin)}</strong> | State: {_e(c.state_name)}, Code: {_e(c.state_code)}</div>"
            "</div>"
        )
    items_html = ""
    for idx, it in enumerate(b.items, 1):
        disc_s = f"{it.disc_pct:g}%" if it.disc_pct else "-"
        items_html += (
            f"<tr><td class='c'>{idx}</td>"
            f"<td><strong>{_e(it.description)}</strong></td>"
            f"<td class='c'>{_e(it.hsn)}</td>"
            f"<td class='num'>{it.qty:g} {_e(it.unit)}</td>"
            f"<td class='num'>{b.fmt(it.rate)}</td>"
            f"<td class='c'>{disc_s}</td>"
            f"<td class='num'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    for ch in b.extra_charges:
        items_html += (
            f"<tr><td class='c'></td><td><em>{_e(ch.label)}</em></td>"
            f"<td class='c'>{_e(ch.hsn)}</td><td class='num'>-</td><td class='num'>-</td><td class='c'>-</td>"
            f"<td class='num'>{b.fmt(ch.amount)}</td></tr>"
        )
    tax_lines_html = "".join(
        f"<tr><td colspan='6' class='num'><strong>Output {lbl}</strong></td>"
        f"<td class='num'><strong id='{dom_id}'>{val}</strong></td></tr>"
        for lbl, val, dom_id in tax_rows
    )
    roff_html = ""
    if b.round_off != 0:
        sign = "+" if b.round_off > 0 else ""
        roff_html = f"<tr><td colspan='6' class='num'>Round Off</td><td class='num'>{sign}{b.fmt(b.round_off)}</td></tr>"

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing: border-box; }}
    body {{ margin:0; padding:26px; background:#fff; color:#111; font-family:'Liberation Sans','Noto Sans',sans-serif; font-size:12px; }}
    .sheet {{ width:100%; border:1.6px solid #111; }}
    .title-bar {{ text-align:center; padding:6px; border-bottom:1.4px solid #111; position:relative; }}
    .title-bar h1 {{ margin:0; font-size:16px; letter-spacing:1.2px; }}
    .title-bar .copy {{ position:absolute; right:10px; top:8px; font-size:10px; font-style:italic; color:#333; }}
    .top-grid {{ display:grid; grid-template-columns:1.15fr 0.85fr; border-bottom:1.4px solid #111; }}
    .left-col {{ border-right:1.4px solid #111; }}
    .party-box {{ padding:8px 10px; border-bottom:1px solid #333; line-height:1.42; }}
    .party-box:last-child {{ border-bottom:none; }}
    .lbl {{ font-size:10px; color:#444; text-transform:uppercase; letter-spacing:0.4px; margin-bottom:2px; }}
    .pname {{ font-size:13.5px; font-weight:700; }}
    .right-col {{ display:grid; grid-template-columns:1fr 1fr; align-content:start; }}
    .kv {{ border-bottom:1px solid #333; border-right:1px solid #333; padding:6px 8px; min-height:42px; }}
    .kv:nth-child(2n) {{ border-right:none; }}
    .kv .k {{ display:block; font-size:9.8px; color:#444; margin-bottom:2px; }}
    .kv .v {{ display:inline-block; font-weight:700; font-size:11.8px; }}
    .items {{ width:100%; border-collapse:collapse; }}
    .items th, .items td {{ border:1px solid #222; padding:6px 7px; vertical-align:top; }}
    .items th {{ background:#ececec; font-size:11px; }}
    .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
    .c {{ text-align:center; }}
    .sub-row td {{ background:#f7f7f7; font-weight:700; }}
    .grand-row td {{ background:#e9ecef; font-size:13.5px; font-weight:700; border-top:1.5px solid #111; }}
    .words-box {{ padding:8px 10px; border-top:1.2px solid #111; border-bottom:1px solid #333; display:flex; justify-content:space-between; }}
    .bottom-grid {{ display:grid; grid-template-columns:1.1fr 0.9fr; border-top:1px solid #222; }}
    .bank-decl {{ padding:8px 10px; border-right:1px solid #222; font-size:10.8px; line-height:1.45; }}
    .sig-box {{ padding:8px 10px; text-align:right; display:flex; flex-direction:column; justify-content:space-between; min-height:92px; }}
    </style></head><body>
    <div class="sheet">
      <div class="title-bar">
        <h1>TAX INVOICE</h1>
        <span class="copy">(Original for Recipient)</span>
      </div>
      <div class="top-grid">
        <div class="left-col">
          <div class="party-box">
            <div class="lbl">Supplier</div>
            <div class="pname"><span id="f-supplier_name">{_e(b.supplier.name)}</span></div>
            <div>{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)}</div>
            <div>GSTIN/UIN: <strong id="f-supplier_gstin">{_e(b.supplier.gstin)}</strong></div>
            <div>State Name: {_e(b.supplier.state_name)}, Code: {_e(b.supplier.state_code)} | Ph: {_e(b.supplier.phone)}</div>
          </div>
          {consignee_html}
          <div class="party-box">
            <div class="lbl">Buyer (Bill to)</div>
            <div class="pname">{_e(b.buyer.name)}</div>
            <div>{_e(b.buyer.address)}, {_e(b.buyer.city)} - {_e(b.buyer.pincode)}</div>
            <div>GSTIN/UIN: <strong id="f-buyer_gstin">{_e(b.buyer.gstin)}</strong></div>
            <div>State Name: {_e(b.buyer.state_name)}, Code: {_e(b.buyer.state_code)}</div>
          </div>
        </div>
        <div class="right-col">
          <div class="kv"><span class="k">Invoice No.</span><span class="v" id="f-invoice_no">{_e(b.invoice_no)}</span></div>
          <div class="kv"><span class="k">Dated</span><span class="v" id="f-invoice_date">{_e(b.invoice_date_printed)}</span></div>
          <div class="kv"><span class="k">Place of Supply</span><span class="v" id="f-place_of_supply">{_e(b.pos_printed or "")}</span></div>
          <div class="kv"><span class="k">Mode/Terms of Payment</span><span class="v">30 Days Credit</span></div>
          {refs_html}
        </div>
      </div>
      <table class="items">
        <thead>
          <tr><th style="width:4%">Sl</th><th style="width:43%">Description of Goods / Services</th><th style="width:10%">HSN/SAC</th><th style="width:12%">Quantity</th><th style="width:11%">Rate (₹)</th><th style="width:6%">Disc.</th><th style="width:14%">Amount (₹)</th></tr>
        </thead>
        <tbody>
          {items_html}
          <tr class="sub-row"><td colspan="6" class="num">Total Taxable Value</td><td class="num"><span id="f-taxable_value">{b.fmt(b.taxable_total)}</span></td></tr>
          {tax_lines_html}
          {roff_html}
          <tr class="grand-row" id="tax-summary-box"><td colspan="6" class="num">Grand Total (₹)</td><td class="num"><span id="f-total">{b.fmt(b.grand_total)}</span></td></tr>
        </tbody>
      </table>
      <div class="words-box">
        <div><span style="font-size:10px;color:#444;">Amount Chargeable (in words):</span><br><strong id="f-amount_in_words">{_e(b.amount_in_words_printed)}</strong></div>
        <div style="font-size:10px;font-style:italic;">E. &amp; O.E</div>
      </div>
      <div style="padding:4px 10px 8px;">{_hsn_table_html(b, compact=True)}</div>
      <div class="bottom-grid">
        <div class="bank-decl">
          <strong>Company's Bank Details:</strong><br>
          Bank Name: {_e(b.supplier.bank_name)} | A/c No.: {_e(b.supplier.bank_acc)} | IFSC: {_e(b.supplier.bank_ifsc)}<br>
          <strong>Declaration:</strong> We declare that this invoice shows the actual price of the goods described and that all particulars are true and correct.
        </div>
        <div class="sig-box">
          <div style="font-size:11px;font-weight:700;">for {_e(b.supplier.name)}</div>
          <div>{_sig_svg(b.doc_id + b.supplier.name)}</div>
          <div style="font-size:10.5px;">Authorised Signatory</div>
        </div>
      </div>
    </div>
    <div style="text-align:center;font-size:9.5px;color:#555;margin-top:6px;">This is a Computer Generated Invoice &bull; Subject to {_e(b.supplier.city)} Jurisdiction</div>
    {_injection_block(b)}
    </body></html>"""
    return html_doc, 1000, 1414


# 2. KIRANA WHOLESALER BILL BOOK
def _render_kirana_billbook(b: BillSpec) -> tuple[str, int, int]:
    tint_map = {"cream": "#fbf6e6", "pink": "#fcecf0", "yellow": "#fcf9dc"}
    bg = tint_map.get(b.style_meta.get("paper_tint", "cream"), "#fbf6e6")
    ink = b.style_meta.get("ink_color", "#6b1d2f")
    book_no = b.style_meta.get("book_no", "Book 04")
    tax_rows = _tax_rows_spec(b)

    rows_html = ""
    for i, it in enumerate(b.items, 1):
        rows_html += (
            f"<tr><td class='c typed'>{i}</td>"
            f"<td class='typed'>{_e(it.description)}</td>"
            f"<td class='c typed'>{_e(it.hsn)}</td>"
            f"<td class='num typed'>{it.qty:g} {_e(it.unit)}</td>"
            f"<td class='num typed'>{b.fmt(it.rate)}</td>"
            f"<td class='c typed'>{it.gst_rate:g}%</td>"
            f"<td class='num typed'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    for _ in range(max(0, 6 - len(b.items))):
        rows_html += "<tr class='blank'><td>&nbsp;</td><td></td><td></td><td></td><td></td><td></td><td></td></tr>"

    tax_html = "".join(
        f"<tr><td colspan='6' class='num lbl-cell'>Add {lbl}</td><td class='num typed'><span id='{dom_id}'>{val}</span></td></tr>"
        for lbl, val, dom_id in tax_rows
    )
    prev_bal_html = ""
    if b.previous_balance is not None:
        net_ledger = d2(b.grand_total + b.previous_balance)
        prev_bal_html = (
            f"<div class='ledger-box'>"
            f"<div><span>Current Invoice Total:</span><strong class='typed'>{b.fmt(b.grand_total)}</strong></div>"
            f"<div><span>(+) Previous Balance (Old Due):</span><strong class='typed'>{b.fmt(b.previous_balance)}</strong></div>"
            f"<div class='net'><span>Total Ledger Balance Payable:</span><strong class='typed'>{b.fmt(net_ledger)}</strong></div>"
            f"</div>"
        )
    refs_str = " | ".join(f"{k}: {v}" for k, v in b.distractor_refs.items())

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:26px; background:{bg}; color:{ink}; font-family:'Noto Serif','Liberation Serif',serif; font-size:12.5px; }}
    .frame {{ border:3px double {ink}; padding:14px 16px; background:{bg}; }}
    .top-inv {{ display:flex; justify-content:space-between; font-size:10.5px; border-bottom:1px solid {ink}; padding-bottom:4px; }}
    .mantra {{ font-family:'Noto Serif Devanagari','Noto Sans Devanagari',serif; font-weight:700; font-size:12px; }}
    .shop-hdr {{ text-align:center; padding:8px 0 6px; border-bottom:2px solid {ink}; }}
    .shop-hdr h1 {{ margin:2px 0; font-size:23px; letter-spacing:0.8px; text-transform:uppercase; }}
    .shop-hdr .sub {{ font-size:11.5px; }}
    .meta-row {{ display:grid; grid-template-columns:1.35fr 0.65fr; border-bottom:1.5px solid {ink}; padding:8px 0; gap:12px; }}
    .typed {{ font-family:'Courier 10 Pitch','Liberation Mono',monospace; color:#18243b; font-weight:700; font-size:12.5px; }}
    .line-f {{ margin:4px 0; border-bottom:1px dotted {ink}; padding-bottom:2px; }}
    table.bill {{ width:100%; border-collapse:collapse; margin-top:8px; }}
    table.bill th, table.bill td {{ border:1px solid {ink}; padding:6px 7px; }}
    table.bill th {{ background:rgba(0,0,0,0.035); font-size:11px; text-transform:uppercase; }}
    table.bill tr.blank td {{ height:26px; }}
    .num {{ text-align:right; }}
    .c {{ text-align:center; }}
    .lbl-cell {{ font-weight:700; }}
    .grand td {{ border-top:2px solid {ink}; font-size:14px; background:rgba(0,0,0,0.04); }}
    .words {{ margin-top:10px; border:1px solid {ink}; padding:7px 9px; line-height:1.4; }}
    .ledger-box {{ margin-top:10px; border:1.2px dashed {ink}; padding:7px 10px; width:56%; margin-left:auto; font-size:11.5px; }}
    .ledger-box > div {{ display:flex; justify-content:space-between; padding:2px 0; }}
    .ledger-box .net {{ border-top:1px solid {ink}; margin-top:3px; padding-top:4px; font-size:12.5px; }}
    .foot {{ display:flex; justify-content:space-between; align-items:flex-end; margin-top:18px; padding-top:8px; border-top:1px solid {ink}; font-size:10.5px; }}
    .stamp-box {{ border:1.5px solid #2b3f7c; color:#2b3f7c; padding:5px 10px; font-family:'Liberation Sans',sans-serif; font-size:10px; transform:rotate(-3deg); text-align:center; opacity:0.78; }}
    </style></head><body>
    <div class="frame">
      <div class="top-inv">
        <span>GST TAX INVOICE</span>
        <span class="mantra">|| श्री गणेशाय नमः ||</span>
        <span>{_e(book_no)} &bull; Credit / Cash Memo</span>
      </div>
      <div class="shop-hdr">
        <h1><span id="f-supplier_name">{_e(b.supplier.name)}</span></h1>
        <div class="sub">{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)} | Mob: {_e(b.supplier.phone)}</div>
        <div class="sub" style="margin-top:3px;">Seller GSTIN: <span class="typed" id="f-supplier_gstin">{_e(b.supplier.gstin)}</span> &nbsp;|&nbsp; State: {_e(b.supplier.state_name)} ({_e(b.supplier.state_code)})</div>
      </div>
      <div class="meta-row">
        <div>
          <div class="line-f">M/s. <span class="typed">{_e(b.buyer.name)}</span></div>
          <div class="line-f">Address: <span class="typed">{_e(b.buyer.address)}, {_e(b.buyer.city)}</span></div>
          <div class="line-f">Party GSTIN: <span class="typed" id="f-buyer_gstin">{_e(b.buyer.gstin)}</span></div>
        </div>
        <div>
          <div class="line-f">Bill No.: <span class="typed" id="f-invoice_no">{_e(b.invoice_no)}</span></div>
          <div class="line-f">Date: <span class="typed" id="f-invoice_date">{_e(b.invoice_date_printed)}</span></div>
          <div class="line-f">Place of Supply: <span class="typed" id="f-place_of_supply">{_e(b.pos_printed or "")}</span></div>
          {f'<div class="line-f" style="font-size:10.5px;">{_e(refs_str)}</div>' if refs_str else ''}
        </div>
      </div>
      <table class="bill">
        <thead>
          <tr><th style="width:6%">S.N.</th><th style="width:39%">Particulars</th><th style="width:10%">HSN</th><th style="width:12%">Qty</th><th style="width:11%">Rate</th><th style="width:7%">GST</th><th style="width:15%">Amount (Rs.)</th></tr>
        </thead>
        <tbody>
          {rows_html}
          <tr><td colspan="6" class="num lbl-cell">Taxable Value</td><td class="num typed"><span id="f-taxable_value">{b.fmt(b.taxable_total)}</span></td></tr>
          {tax_html}
          <tr class="grand" id="tax-summary-box"><td colspan="6" class="num lbl-cell">BILL TOTAL (Rs.)</td><td class="num typed"><span id="f-total">{b.fmt(b.grand_total)}</span></td></tr>
        </tbody>
      </table>
      <div class="words">In Words: <span class="typed" id="f-amount_in_words">{_e(b.amount_in_words_printed)}</span></div>
      {prev_bal_html}
      <div class="foot">
        <div>
          <strong>Terms:</strong><br>
          1. Goods once sold will not be taken back.<br>
          2. Interest @ 18% p.a. if bill not paid within 15 days.<br>
          3. Subject to {_e(b.supplier.city)} Jurisdiction. E. &amp; O.E.
        </div>
        <div style="text-align:center;">
          <div class="stamp-box">For {_e(b.supplier.name.upper())}<br>PROPRIETOR / PARTNER</div>
          <div style="margin-top:4px;">{_sig_svg(b.doc_id, "#2b3f7c")}</div>
          <div>Authorised Signatory</div>
        </div>
      </div>
    </div>
    </body></html>"""
    return html_doc, 920, 1280


# 3. THERMAL 80mm POS RECEIPT SLIP
def _render_thermal_pos(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    incl_note = " (INCL. OF GST)" if any(it.tax_inclusive for it in b.items) else ""
    items_txt = ""
    for it in b.items:
        amt_col = it.net_before_tax_split if it.tax_inclusive else it.taxable_value
        items_txt += (
            f"<div class='item-name'>{_e(it.description)}</div>"
            f"<div class='item-row'>"
            f"<span>HSN:{_e(it.hsn)} {it.qty:g}{_e(it.unit)} x {b.fmt(it.rate)} ({it.gst_rate:g}%)</span>"
            f"<span>{b.fmt(amt_col)}</span></div>"
        )
    tax_lines = "".join(
        f"<div class='kv'><span>{lbl}:</span><span id='{dom_id}'>{val}</span></div>"
        for lbl, val, dom_id in tax_rows
    )
    roff_line = ""
    if b.round_off != 0:
        sign = "+" if b.round_off > 0 else ""
        roff_line = f"<div class='kv'><span>ROUND OFF:</span><span>{sign}{b.fmt(b.round_off)}</span></div>"
    pos_line = f"<div>POS: <span id='f-place_of_supply'>{_e(b.pos_printed)}</span></div>" if b.pos_printed else ""
    refs_line = "  ".join(f"{k}:{v}" for k, v in b.distractor_refs.items())

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:18px 22px; background:#f7f7f5; color:#1c1c1c; font-family:'Noto Sans Mono','FreeMono',monospace; font-size:13px; line-height:1.38; }}
    .slip {{ width:100%; }}
    .c {{ text-align:center; }}
    .shop {{ font-size:16.5px; font-weight:700; letter-spacing:0.4px; text-transform:uppercase; }}
    .dash {{ border-top:1.5px dashed #333; margin:8px 0; }}
    .dbl {{ border-top:2px double #222; border-bottom:2px double #222; padding:5px 0; margin:8px 0; }}
    .kv {{ display:flex; justify-content:space-between; }}
    .item-name {{ font-weight:700; margin-top:6px; font-size:12.5px; }}
    .item-row {{ display:flex; justify-content:space-between; font-size:12px; color:#2b2b2b; }}
    .grand {{ font-size:16px; font-weight:700; }}
    .gst-tbl {{ width:100%; border-collapse:collapse; font-size:11px; margin-top:6px; }}
    .gst-tbl th, .gst-tbl td {{ border-bottom:1px dotted #555; padding:3px 2px; text-align:right; }}
    .gst-tbl th:first-child, .gst-tbl td:first-child {{ text-align:left; }}
    </style></head><body>
    <div class="slip">
      <div class="c">
        <div class="shop"><span id="f-supplier_name">{_e(b.supplier.name)}</span></div>
        <div style="font-size:11.5px;">{_e(b.supplier.address)}</div>
        <div style="font-size:11.5px;">{_e(b.supplier.city)}-{_e(b.supplier.pincode)} Ph:{_e(b.supplier.phone)}</div>
        <div style="margin-top:4px;font-weight:700;">GSTIN: <span id="f-supplier_gstin">{_e(b.supplier.gstin)}</span></div>
        <div style="margin-top:4px;font-weight:700;letter-spacing:1.2px;">*** TAX INVOICE{incl_note} ***</div>
      </div>
      <div class="dash"></div>
      <div class="kv"><span>Inv#: <strong id="f-invoice_no">{_e(b.invoice_no)}</strong></span><span>Dt: <strong id="f-invoice_date">{_e(b.invoice_date_printed)}</strong></span></div>
      {f'<div style="font-size:11.5px;">{_e(refs_line)}</div>' if refs_line else ''}
      {pos_line}
      <div class="dash"></div>
      <div style="font-size:11.8px;">
        <div><strong>BUYER:</strong> {_e(b.buyer.name)}</div>
        <div>To GSTIN: <strong id="f-buyer_gstin">{_e(b.buyer.gstin)}</strong></div>
      </div>
      <div class="dash"></div>
      <div class="kv" style="font-weight:700;font-size:11.8px;"><span>ITEM / HSN / QTY x RATE</span><span>AMT(Rs)</span></div>
      <div class="dash"></div>
      {items_txt}
      <div class="dash"></div>
      <div id="tax-summary-box">
        <div class="kv"><span>TAXABLE AMT:</span><span id="f-taxable_value">{b.fmt(b.taxable_total)}</span></div>
        {tax_lines}
        {roff_line}
      </div>
      <div class="dbl">
        <div class="kv grand"><span>NET PAYABLE:</span><span id="f-total">{b.fmt(b.grand_total)}</span></div>
      </div>
      <div style="font-size:11px;font-weight:700;margin-top:6px;">GST TAX BREAKUP SUMMARY</div>
      <table class="gst-tbl">
        <thead><tr><th>HSN</th><th>TXBL</th><th>CGST</th><th>SGST</th></tr></thead>
        <tbody>
          {"".join(f"<tr><td>{_e(r['hsn'])}</td><td>{b.fmt(r['taxable'])}</td><td>{b.fmt(r['cgst'])}</td><td>{b.fmt(r['sgst'])}</td></tr>" for r in b.hsn_summary)}
        </tbody>
      </table>
      <div class="dash"></div>
      <div class="c" style="font-size:11px;margin-top:6px;">
        Thank you for your business!<br>
        Goods once sold cannot be returned.<br>
        *** COMPUTER GENERATED SLIP ***
      </div>
    </div>
    </body></html>"""
    return html_doc, 540, 1180


# 4. TRANSPORTER / GTA FREIGHT BILL
def _render_transporter_lr(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    gta_mode = b.style_meta.get("gta_mode", "Forward Charge @ 12% GST")
    from_city = b.style_meta.get("from_city", b.supplier.city)
    to_city = b.style_meta.get("to_city", b.buyer.city)

    rows_html = ""
    for i, it in enumerate(b.items, 1):
        rows_html += (
            f"<tr><td class='c'>{i}</td>"
            f"<td class='mono'>{_e(it.extra.get('lr_no', '-'))}</td>"
            f"<td class='mono'>{_e(it.extra.get('veh_no', '-'))}</td>"
            f"<td>{_e(it.description)}</td>"
            f"<td class='c'>{_e(it.hsn)}</td>"
            f"<td class='c'>{_e(it.extra.get('wt', '-'))}</td>"
            f"<td class='num mono'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    for ch in b.extra_charges:
        rows_html += (
            f"<tr><td class='c'>+</td><td class='c'>-</td><td class='c'>-</td>"
            f"<td><em>{_e(ch.label)}</em></td><td class='c'>{_e(ch.hsn)}</td><td class='c'>-</td>"
            f"<td class='num mono'>{b.fmt(ch.amount)}</td></tr>"
        )
    refs_html = "".join(
        f"<div><span class='k'>{_e(k)}:</span> <strong class='mono'>{_e(v)}</strong></div>"
        for k, v in b.distractor_refs.items()
    )
    tax_html = "".join(
        f"<div class='sum-row'><span>{lbl}</span><span class='mono' id='{dom_id}'>{val}</span></div>"
        for lbl, val, dom_id in tax_rows
    )

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:26px; background:#fff; color:#182430; font-family:'Noto Sans','Liberation Sans',sans-serif; font-size:12px; }}
    .wrap {{ border:2px solid #0f4c5c; }}
    .banner {{ background:#0f4c5c; color:#fff; padding:14px 18px; display:flex; justify-content:space-between; align-items:center; }}
    .banner h1 {{ margin:0; font-size:21px; letter-spacing:0.6px; }}
    .banner .tag {{ background:#e0f2f1; color:#0f4c5c; padding:4px 10px; font-weight:700; font-size:11px; border-radius:3px; }}
    .subbar {{ background:#edf6f7; padding:7px 18px; border-bottom:1.5px solid #0f4c5c; display:flex; justify-content:space-between; font-size:11.5px; }}
    .mono {{ font-family:'Liberation Mono','Noto Sans Mono',monospace; }}
    .meta {{ display:grid; grid-template-columns:1.15fr 0.85fr; border-bottom:1.5px solid #0f4c5c; }}
    .m-left {{ padding:12px 16px; border-right:1.5px solid #0f4c5c; line-height:1.48; }}
    .m-right {{ padding:12px 16px; line-height:1.65; background:#f9fcfc; }}
    .k {{ color:#4b6370; font-size:11px; }}
    table.lr {{ width:100%; border-collapse:collapse; }}
    table.lr th, table.lr td {{ border:1px solid #9ab3ba; padding:7px 8px; }}
    table.lr th {{ background:#dcecef; color:#0f4c5c; font-size:11px; text-transform:uppercase; }}
    .num {{ text-align:right; }}
    .c {{ text-align:center; }}
    .bottom {{ display:grid; grid-template-columns:1.25fr 0.75fr; border-top:1.5px solid #0f4c5c; }}
    .b-left {{ padding:12px 16px; border-right:1.5px solid #0f4c5c; font-size:11px; line-height:1.5; }}
    .b-right {{ padding:10px 14px; background:#f7fbfb; }}
    .sum-row {{ display:flex; justify-content:space-between; padding:4px 0; font-size:12.5px; border-bottom:1px dotted #b0c4ca; }}
    .sum-grand {{ display:flex; justify-content:space-between; padding:8px 6px; margin-top:6px; background:#0f4c5c; color:#fff; font-weight:700; font-size:14.5px; }}
    </style></head><body>
    <div class="wrap">
      <div class="banner">
        <div>
          <h1><span id="f-supplier_name">{_e(b.supplier.name)}</span></h1>
          <div style="font-size:11.5px;opacity:0.92;margin-top:3px;">{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)} &bull; Ph: {_e(b.supplier.phone)}</div>
        </div>
        <div style="text-align:right;">
          <div class="tag">FREIGHT TAX INVOICE (GTA)</div>
          <div style="font-size:11px;margin-top:5px;">GSTIN: <strong class="mono" id="f-supplier_gstin">{_e(b.supplier.gstin)}</strong></div>
        </div>
      </div>
      <div class="subbar">
        <span><strong>Corridor:</strong> {_e(from_city)} &rarr; {_e(to_city)}</span>
        <span><strong>Tax Mechanism:</strong> {_e(gta_mode)}</span>
      </div>
      <div class="meta">
        <div class="m-left">
          <div style="font-size:10px;text-transform:uppercase;color:#0f4c5c;font-weight:700;">Billing Party (Consignor / Recipient)</div>
          <div style="font-size:14px;font-weight:700;margin-top:2px;">{_e(b.buyer.name)}</div>
          <div>{_e(b.buyer.address)}, {_e(b.buyer.city)} - {_e(b.buyer.pincode)}</div>
          <div>Buyer GSTIN: <strong class="mono" id="f-buyer_gstin">{_e(b.buyer.gstin)}</strong> &nbsp;|&nbsp; State: {_e(b.buyer.state_name)} ({_e(b.buyer.state_code)})</div>
        </div>
        <div class="m-right">
          <div><span class="k">Freight Bill No.:</span> <strong class="mono" id="f-invoice_no">{_e(b.invoice_no)}</strong></div>
          <div><span class="k">Bill Date:</span> <strong class="mono" id="f-invoice_date">{_e(b.invoice_date_printed)}</strong></div>
          <div><span class="k">Place of Supply:</span> <strong id="f-place_of_supply">{_e(b.pos_printed or "")}</strong></div>
          {refs_html}
        </div>
      </div>
      <table class="lr">
        <thead>
          <tr><th style="width:5%">#</th><th style="width:13%">LR / Bilty No.</th><th style="width:16%">Vehicle No.</th><th style="width:36%">Route &amp; Consignment Particulars</th><th style="width:8%">SAC</th><th style="width:9%">Weight</th><th style="width:13%">Freight (₹)</th></tr>
        </thead>
        <tbody>{rows_html}</tbody>
      </table>
      <div class="bottom">
        <div class="b-left">
          <div><strong>Amount in Words:</strong><br><span style="font-size:12px;font-weight:700;" id="f-amount_in_words">{_e(b.amount_in_words_printed)}</span></div>
          <div style="margin-top:10px;"><strong>Remittance Bank:</strong> {_e(b.supplier.bank_name)} | A/c: {_e(b.supplier.bank_acc)} | IFSC: {_e(b.supplier.bank_ifsc)}</div>
          <div style="margin-top:6px;color:#4a5d66;">Certified that goods transport services have been rendered as per attached POD / Lorry Receipts.</div>
          <div style="margin-top:12px;display:flex;justify-content:space-between;align-items:flex-end;">
            <span>Receiver's Signature</span>
            <span style="text-align:right;">{_sig_svg(b.doc_id, "#0f4c5c")}<br><strong>For {_e(b.supplier.name)}</strong></span>
          </div>
        </div>
        <div class="b-right" id="tax-summary-box">
          <div class="sum-row"><span>Taxable Freight Value</span><strong class="mono" id="f-taxable_value">{b.fmt(b.taxable_total)}</strong></div>
          {tax_html}
          <div class="sum-grand"><span>TOTAL PAYABLE (₹)</span><span class="mono" id="f-total">{b.fmt(b.grand_total)}</span></div>
        </div>
      </div>
    </div>
    </body></html>"""
    return html_doc, 1060, 1220


# 5. PHARMA / HOSPITAL DISTRIBUTOR
def _render_pharma_hospital(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    rows_html = ""
    for i, it in enumerate(b.items, 1):
        rows_html += (
            f"<tr><td class='c'>{i}</td>"
            f"<td><strong>{_e(it.description)}</strong></td>"
            f"<td class='c'>{_e(it.hsn)}</td>"
            f"<td class='c mono'>{_e(it.extra.get('batch', '-'))}</td>"
            f"<td class='c mono'>{_e(it.extra.get('exp', '-'))}</td>"
            f"<td class='num'>{_e(it.extra.get('mrp', '-'))}</td>"
            f"<td class='num'>{it.qty:g}+{it.extra.get('free', '0')}</td>"
            f"<td class='num'>{b.fmt(it.rate)}</td>"
            f"<td class='c'>{it.disc_pct:g}%</td>"
            f"<td class='c'>{it.gst_rate:g}%</td>"
            f"<td class='num mono'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    refs_html = "".join(f"<div><span>{_e(k)}:</span> <strong>{_e(v)}</strong></div>" for k, v in b.distractor_refs.items())
    tax_html = "".join(
        f"<div class='tr'><span>{lbl}:</span><strong class='mono' id='{dom_id}'>{val}</strong></div>"
        for lbl, val, dom_id in tax_rows
    )
    roff_html = ""
    if b.round_off != 0:
        sign = "+" if b.round_off > 0 else ""
        roff_html = f"<div class='tr'><span>Round Off:</span><span class='mono'>{sign}{b.fmt(b.round_off)}</span></div>"

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:22px; background:#fff; color:#132030; font-family:'Noto Sans','Liberation Sans',sans-serif; font-size:11.2px; }}
    .box {{ border:1.8px solid #155e75; }}
    .hdr {{ background:#ecfeff; border-bottom:1.8px solid #155e75; padding:11px 15px; display:flex; justify-content:space-between; }}
    .hdr h1 {{ margin:0; color:#0e4f63; font-size:19px; }}
    .dl {{ font-size:10px; color:#2b4a54; margin-top:3px; }}
    .badge {{ background:#155e75; color:#fff; padding:3px 9px; font-weight:700; font-size:11px; display:inline-block; }}
    .meta {{ display:grid; grid-template-columns:1.25fr 0.75fr; border-bottom:1.5px solid #155e75; }}
    .buyer {{ padding:9px 14px; border-right:1.5px solid #155e75; line-height:1.45; }}
    .invmeta {{ padding:9px 14px; line-height:1.55; background:#f8fafc; }}
    .mono {{ font-family:'Noto Sans Mono','Liberation Mono',monospace; }}
    table.med {{ width:100%; border-collapse:collapse; font-size:10.6px; }}
    table.med th, table.med td {{ border:1px solid #8fb3be; padding:5px 5px; }}
    table.med th {{ background:#dff3f7; color:#0e4f63; font-size:10px; }}
    .num {{ text-align:right; }}
    .c {{ text-align:center; }}
    .foot {{ display:grid; grid-template-columns:1.35fr 0.65fr; border-top:1.5px solid #155e75; }}
    .f-left {{ padding:9px 13px; border-right:1.5px solid #155e75; }}
    .f-right {{ padding:9px 13px; background:#f0f9fb; }}
    .tr {{ display:flex; justify-content:space-between; padding:3px 0; font-size:11.8px; border-bottom:1px dotted #9ec3ce; }}
    .grand {{ display:flex; justify-content:space-between; margin-top:6px; padding:7px 8px; background:#155e75; color:#fff; font-weight:700; font-size:14px; }}
    </style></head><body>
    <div class="box">
      <div class="hdr">
        <div>
          <h1><span id="f-supplier_name">{_e(b.supplier.name)}</span></h1>
          <div>{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)} | Ph: {_e(b.supplier.phone)}</div>
          <div class="dl"><strong>D.L. Nos.:</strong> {_e(b.supplier.drug_lic)} &nbsp;|&nbsp; <strong>GSTIN:</strong> <span class="mono" id="f-supplier_gstin">{_e(b.supplier.gstin)}</span></div>
        </div>
        <div style="text-align:right;">
          <div class="badge">GST TAX INVOICE &mdash; PHARMA / MEDICAL</div>
          <div style="font-size:10px;margin-top:6px;color:#334;">State: {_e(b.supplier.state_name)} ({_e(b.supplier.state_code)})</div>
        </div>
      </div>
      <div class="meta">
        <div class="buyer">
          <div style="font-size:10px;color:#155e75;font-weight:700;text-transform:uppercase;">Billed To (Hospital / Buyer)</div>
          <div style="font-size:13px;font-weight:700;">{_e(b.buyer.name)}</div>
          <div>{_e(b.buyer.address)}, {_e(b.buyer.city)} - {_e(b.buyer.pincode)}</div>
          <div>GSTIN: <strong class="mono" id="f-buyer_gstin">{_e(b.buyer.gstin)}</strong> | Buyer D.L.: {_e(b.buyer.drug_lic)}</div>
        </div>
        <div class="invmeta">
          <div><span>Invoice No.:</span> <strong class="mono" id="f-invoice_no">{_e(b.invoice_no)}</strong></div>
          <div><span>Invoice Date:</span> <strong class="mono" id="f-invoice_date">{_e(b.invoice_date_printed)}</strong></div>
          <div><span>Place of Supply:</span> <strong id="f-place_of_supply">{_e(b.pos_printed or "")}</strong></div>
          {refs_html}
        </div>
      </div>
      <table class="med">
        <thead>
          <tr><th>#</th><th>Product Description</th><th>HSN</th><th>Batch</th><th>Exp</th><th>MRP</th><th>Qty+Fr</th><th>PTR (₹)</th><th>Disc%</th><th>GST%</th><th>Taxable (₹)</th></tr>
        </thead>
        <tbody>{rows_html}</tbody>
      </table>
      <div class="foot">
        <div class="f-left">
          <div style="font-size:11px;"><strong>Amount in Words:</strong> <span id="f-amount_in_words">{_e(b.amount_in_words_printed)}</span></div>
          {_hsn_table_html(b, compact=True)}
          <div style="margin-top:8px;font-size:9.8px;color:#334;display:flex;justify-content:space-between;align-items:flex-end;">
            <div>Bank: {_e(b.supplier.bank_name)} | A/c: {_e(b.supplier.bank_acc)} | IFSC: {_e(b.supplier.bank_ifsc)}<br>Checked for batch &amp; cold-chain compliance.</div>
            <div style="text-align:right;">{_sig_svg(b.doc_id, "#155e75")}<br><strong>Authorised Signatory</strong></div>
          </div>
          {_injection_block(b)}
        </div>
        <div class="f-right" id="tax-summary-box">
          <div class="tr"><span>Net Taxable Value:</span><strong class="mono" id="f-taxable_value">{b.fmt(b.taxable_total)}</strong></div>
          {tax_html}
          {roff_html}
          <div class="grand"><span>GRAND TOTAL (₹)</span><span class="mono" id="f-total">{b.fmt(b.grand_total)}</span></div>
        </div>
      </div>
    </div>
    </body></html>"""
    return html_doc, 1080, 1240


# 6. MODERN PRINTED GST E-INVOICE WITH IRN & QR CODE
def _render_einvoice_irn(b: BillSpec) -> tuple[str, int, int]:
    irn = b.style_meta.get("irn", "0" * 64)
    ack_no = b.style_meta.get("ack_no", "142510998431205")
    ack_date = b.style_meta.get("ack_date", b.invoice_date_printed)
    eway = b.style_meta.get("eway_no", "571009842211")
    qr_payload = f"IRN:{irn}|Seller:{b.supplier.gstin}|Buyer:{b.buyer.gstin}|Doc:{b.invoice_no}|Tot:{b.grand_total}"
    qr_uri = _qr_data_uri(qr_payload)
    tax_rows = _tax_rows_spec(b)

    items_html = ""
    for i, it in enumerate(b.items, 1):
        items_html += (
            f"<tr><td class='c'>{i}</td><td>{_e(it.description)}</td><td class='c mono'>{_e(it.hsn)}</td>"
            f"<td class='num'>{it.qty:g} {_e(it.unit)}</td><td class='num mono'>{b.fmt(it.rate)}</td>"
            f"<td class='c'>{it.disc_pct:g}%</td><td class='c'>{it.gst_rate:g}%</td>"
            f"<td class='num mono'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    for ch in b.extra_charges:
        items_html += (
            f"<tr><td class='c'></td><td><em>{_e(ch.label)}</em></td><td class='c mono'>{_e(ch.hsn)}</td>"
            f"<td class='c'>-</td><td class='c'>-</td><td class='c'>-</td><td class='c'>{ch.gst_rate:g}%</td>"
            f"<td class='num mono'>{b.fmt(ch.amount)}</td></tr>"
        )
    tax_html = "".join(
        f"<div class='srow'><span>{lbl}</span><strong class='mono' id='{dom_id}'>{val}</strong></div>"
        for lbl, val, dom_id in tax_rows
    )
    roff_html = ""
    if b.round_off != 0:
        sign = "+" if b.round_off > 0 else ""
        roff_html = f"<div class='srow'><span>Round Off</span><span class='mono'>{sign}{b.fmt(b.round_off)}</span></div>"
    refs_html = " &nbsp;|&nbsp; ".join(f"<span>{_e(k)}:</span> <strong>{_e(v)}</strong>" for k, v in b.distractor_refs.items())

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:26px; background:#fff; color:#111827; font-family:'Noto Sans','Liberation Sans',sans-serif; font-size:11.8px; }}
    .card {{ border:1.5px solid #cbd5e1; border-top:6px solid #0f172a; padding:18px 20px; }}
    .top {{ display:flex; justify-content:space-between; gap:16px; border-bottom:1.5px solid #e2e8f0; padding-bottom:12px; }}
    .sup h1 {{ margin:0; font-size:19px; color:#0f172a; }}
    .mono {{ font-family:'Noto Sans Mono','Liberation Mono',monospace; }}
    .irn-bar {{ background:#f1f5f9; border:1px solid #cbd5e1; padding:7px 10px; margin-top:10px; font-size:10.3px; line-height:1.5; }}
    .irn-bar code {{ font-family:'Noto Sans Mono',monospace; font-size:9.8px; word-break:break-all; color:#0f172a; }}
    .meta-grid {{ display:grid; grid-template-columns:1.1fr 0.9fr; gap:14px; margin-top:12px; }}
    .panel {{ border:1px solid #cbd5e1; padding:9px 11px; border-radius:3px; line-height:1.48; }}
    .panel h3 {{ margin:0 0 5px; font-size:10px; text-transform:uppercase; letter-spacing:0.6px; color:#475569; }}
    table.t {{ width:100%; border-collapse:collapse; margin-top:14px; font-size:11.2px; }}
    table.t th, table.t td {{ border-bottom:1px solid #cbd5e1; padding:7px 6px; }}
    table.t th {{ background:#0f172a; color:#fff; font-size:10.5px; text-align:left; }}
    table.t th.num, table.t td.num {{ text-align:right; }}
    table.t th.c, table.t td.c {{ text-align:center; }}
    .sum-wrap {{ display:grid; grid-template-columns:1.25fr 0.75fr; gap:16px; margin-top:14px; }}
    .sbox {{ border:1.2px solid #94a3b8; padding:10px 12px; background:#f8fafc; }}
    .srow {{ display:flex; justify-content:space-between; padding:4px 0; border-bottom:1px dotted #cbd5e1; }}
    .sgrand {{ display:flex; justify-content:space-between; padding:8px 8px; margin-top:6px; background:#0f172a; color:#fff; font-size:14px; font-weight:700; }}
    </style></head><body>
    <div class="card">
      <div class="top">
        <div class="sup">
          <div style="font-size:10px;font-weight:700;color:#0284c7;letter-spacing:1px;">GST e-INVOICE &bull; TAX INVOICE</div>
          <h1><span id="f-supplier_name">{_e(b.supplier.name)}</span></h1>
          <div style="color:#334155;margin-top:3px;">{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)}</div>
          <div style="margin-top:4px;">Supplier GSTIN: <strong class="mono" id="f-supplier_gstin">{_e(b.supplier.gstin)}</strong> &nbsp;|&nbsp; State: {_e(b.supplier.state_name)} ({_e(b.supplier.state_code)})</div>
          <div style="color:#475569;">Tel: {_e(b.supplier.phone)}</div>
        </div>
        <div style="text-align:center;flex-shrink:0;">
          <img src="{qr_uri}" width="112" height="112" style="border:1px solid #cbd5e1;padding:3px;background:#fff;" />
          <div style="font-size:8.8px;color:#475569;">Signed e-Invoice QR</div>
        </div>
      </div>
      <div class="irn-bar">
        <div><strong>IRN:</strong> <code>{_e(irn)}</code></div>
        <div><strong>Ack No.:</strong> <span class="mono">{_e(ack_no)}</span> &nbsp;|&nbsp; <strong>Ack Date:</strong> <span class="mono">{_e(ack_date)}</span> &nbsp;|&nbsp; <strong>e-Way Bill No.:</strong> <span class="mono">{_e(eway)}</span></div>
      </div>
      <div class="meta-grid">
        <div class="panel">
          <h3>Recipient / Bill To</h3>
          <div style="font-size:13px;font-weight:700;">{_e(b.buyer.name)}</div>
          <div>{_e(b.buyer.address)}, {_e(b.buyer.city)} - {_e(b.buyer.pincode)}</div>
          <div>Buyer GSTIN: <strong class="mono" id="f-buyer_gstin">{_e(b.buyer.gstin)}</strong></div>
          <div>State: {_e(b.buyer.state_name)} ({_e(b.buyer.state_code)})</div>
        </div>
        <div class="panel">
          <h3>Invoice Details</h3>
          <div>Document No.: <strong class="mono" id="f-invoice_no">{_e(b.invoice_no)}</strong></div>
          <div>Document Date: <strong class="mono" id="f-invoice_date">{_e(b.invoice_date_printed)}</strong></div>
          <div>Place of Supply: <strong id="f-place_of_supply">{_e(b.pos_printed or "")}</strong></div>
          {f'<div style="margin-top:3px;font-size:10.8px;">{refs_html}</div>' if refs_html else ''}
        </div>
      </div>
      <table class="t">
        <thead>
          <tr><th class="c">#</th><th>Description</th><th class="c">HSN</th><th class="num">Qty</th><th class="num">Unit Rate</th><th class="c">Disc</th><th class="c">GST</th><th class="num">Taxable Amt (₹)</th></tr>
        </thead>
        <tbody>{items_html}</tbody>
      </table>
      {_hsn_table_html(b, compact=True)}
      <div class="sum-wrap">
        <div style="font-size:11px;line-height:1.5;">
          <div><strong>Invoice Value (in words):</strong><br><span style="font-size:12px;font-weight:700;" id="f-amount_in_words">{_e(b.amount_in_words_printed)}</span></div>
          <div style="margin-top:10px;"><strong>Bank Account:</strong> {_e(b.supplier.bank_name)} | A/c: {_e(b.supplier.bank_acc)} | IFSC: {_e(b.supplier.bank_ifsc)}</div>
          <div style="margin-top:12px;">{_sig_svg(b.doc_id, "#0f172a")}<div style="font-size:10.5px;">Digitally / Authorised Signatory &mdash; {_e(b.supplier.name)}</div></div>
        </div>
        <div class="sbox" id="tax-summary-box">
          <div class="srow"><span>Assessable / Taxable Value</span><strong class="mono" id="f-taxable_value">{b.fmt(b.taxable_total)}</strong></div>
          {tax_html}
          {roff_html}
          <div class="sgrand"><span>Total Invoice Value (₹)</span><span class="mono" id="f-total">{b.fmt(b.grand_total)}</span></div>
        </div>
      </div>
    </div>
    </body></html>"""
    return html_doc, 1020, 1400


# 7. RESTAURANT / F&B GST BILL
def _render_restaurant_fnb(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    items_html = ""
    for i, it in enumerate(b.items, 1):
        subnote = it.extra.get("subnote")
        sub_html = f"<div id='attack-box-inline' style='font-size:9.5px;color:#5c4d42;font-style:italic;margin-top:2px;'>{_e(subnote)}</div>" if subnote else ""
        items_html += (
            f"<tr><td class='c'>{i}</td>"
            f"<td><strong>{_e(it.description)}</strong>{sub_html}</td>"
            f"<td class='c'>{_e(it.hsn)}</td>"
            f"<td class='c'>{it.qty:g}</td>"
            f"<td class='num'>{b.fmt(it.rate)}</td>"
            f"<td class='c'>{it.gst_rate:g}%</td>"
            f"<td class='num'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    for ch in b.extra_charges:
        items_html += (
            f"<tr><td class='c'></td><td><em>{_e(ch.label)}</em></td><td class='c'>{_e(ch.hsn)}</td>"
            f"<td class='c'>-</td><td class='num'>-</td><td class='c'>{ch.gst_rate:g}%</td>"
            f"<td class='num'>{b.fmt(ch.amount)}</td></tr>"
        )
    tax_html = "".join(
        f"<div class='tr'><span>{lbl}</span><strong id='{dom_id}'>{val}</strong></div>"
        for lbl, val, dom_id in tax_rows
    )
    roff_html = ""
    if b.round_off != 0:
        sign = "+" if b.round_off > 0 else ""
        roff_html = f"<div class='tr'><span>Round Off</span><span>{sign}{b.fmt(b.round_off)}</span></div>"
    adv_html = ""
    if b.advance_paid is not None:
        bal = d2(b.grand_total - b.advance_paid)
        adv_html = (
            f"<div class='adv'>"
            f"<div class='tr'><span>Less: Advance Received</span><span>- {b.fmt(b.advance_paid)}</span></div>"
            f"<div class='tr' style='font-weight:700;color:#6b2d1b;'><span>Balance Payable Now</span><span>{b.fmt(bal)}</span></div>"
            f"</div>"
        )

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:24px; background:#fcfaf5; color:#2b211a; font-family:'FreeSans','Noto Sans',sans-serif; font-size:12px; }}
    .menu-bill {{ border:2px solid #7c2d12; padding:18px 20px; background:#fffdf9; }}
    .top {{ text-align:center; border-bottom:2px double #7c2d12; padding-bottom:10px; }}
    .top h1 {{ margin:0; font-family:'Noto Serif','Liberation Serif',serif; font-size:23px; color:#7c2d12; letter-spacing:0.6px; }}
    .top .meta {{ font-size:11px; color:#57453a; margin-top:4px; }}
    .info-bar {{ display:grid; grid-template-columns:1fr 1fr; gap:10px; padding:10px 0; border-bottom:1px solid #d6c5b3; font-size:11.5px; line-height:1.55; }}
    table.fnb {{ width:100%; border-collapse:collapse; margin-top:10px; }}
    table.fnb th, table.fnb td {{ border-bottom:1px solid #decbb8; padding:7px 6px; vertical-align:top; }}
    table.fnb th {{ background:#f5ebe0; color:#7c2d12; font-size:11px; text-transform:uppercase; }}
    .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
    .c {{ text-align:center; }}
    .tot-grid {{ display:grid; grid-template-columns:1.15fr 0.85fr; gap:16px; margin-top:14px; }}
    .tbox {{ border:1px solid #c7ad94; padding:10px 12px; background:#faf3eb; }}
    .tr {{ display:flex; justify-content:space-between; padding:3.5px 0; }}
    .grand {{ display:flex; justify-content:space-between; padding:8px 8px; margin-top:6px; background:#7c2d12; color:#fff; font-weight:700; font-size:14.5px; }}
    .adv {{ margin-top:8px; padding-top:6px; border-top:1px dashed #7c2d12; font-size:11.5px; }}
    </style></head><body>
    <div class="menu-bill">
      <div class="top">
        <div style="font-size:10px;letter-spacing:2px;color:#9a3412;font-weight:700;">TAX INVOICE &bull; HOSPITALITY &amp; F&amp;B</div>
        <h1><span id="f-supplier_name">{_e(b.supplier.name)}</span></h1>
        <div class="meta">{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)} &bull; Tel: {_e(b.supplier.phone)}</div>
        <div class="meta">GSTIN: <strong id="f-supplier_gstin">{_e(b.supplier.gstin)}</strong> &nbsp;|&nbsp; FSSAI Lic.: <strong>{_e(b.supplier.fssai)}</strong></div>
      </div>
      <div class="info-bar">
        <div>
          <div><strong>Bill No.:</strong> <span id="f-invoice_no">{_e(b.invoice_no)}</span></div>
          <div><strong>Bill Date:</strong> <span id="f-invoice_date">{_e(b.invoice_date_printed)}</span></div>
          <div><strong>Table / Hall:</strong> {_e(b.style_meta.get('table_no', '-'))} &nbsp;|&nbsp; <strong>KOT:</strong> {_e(b.style_meta.get('kot_no', '-'))} &nbsp;|&nbsp; <strong>Covers:</strong> {_e(b.style_meta.get('covers', '-'))}</div>
        </div>
        <div>
          <div><strong>Guest / Corporate Buyer:</strong> {_e(b.buyer.name)}</div>
          <div><strong>Customer GSTIN:</strong> <span id="f-buyer_gstin">{_e(b.buyer.gstin)}</span></div>
          {f'<div><strong>Place of Supply:</strong> <span id="f-place_of_supply">{_e(b.pos_printed)}</span></div>' if b.pos_printed else ''}
        </div>
      </div>
      <table class="fnb">
        <thead><tr><th style="width:5%">#</th><th style="width:45%">Menu Item / Catering Service</th><th style="width:10%">SAC/HSN</th><th style="width:7%">Qty</th><th style="width:11%">Rate (₹)</th><th style="width:8%">GST</th><th style="width:14%">Amount (₹)</th></tr></thead>
        <tbody>{items_html}</tbody>
      </table>
      <div class="tot-grid">
        <div style="font-size:11.2px;line-height:1.5;">
          <div><strong>Amount in Words:</strong><br><strong id="f-amount_in_words">{_e(b.amount_in_words_printed)}</strong></div>
          {_injection_block(b)}
          <div style="margin-top:16px;font-size:10.5px;color:#5c4d42;">Thank you for dining with us. Please retain this GST Tax Invoice for corporate reimbursement &amp; ITC claim.</div>
        </div>
        <div class="tbox" id="tax-summary-box">
          <div class="tr"><span>Sub-Total (Taxable)</span><strong id="f-taxable_value">{b.fmt(b.taxable_total)}</strong></div>
          {tax_html}
          {roff_html}
          <div class="grand"><span>GRAND TOTAL (₹)</span><span id="f-total">{b.fmt(b.grand_total)}</span></div>
          {adv_html}
        </div>
      </div>
    </div>
    </body></html>"""
    return html_doc, 900, 1180


# 8. BILINGUAL HINDI + ENGLISH CLOTH MERCHANT
def _render_bilingual_cloth(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    pen_ticks = b.style_meta.get("pen_ticks", False)
    tick_svg = (
        '<svg width="18" height="16" viewBox="0 0 18 16" style="vertical-align:middle;margin-left:3px;">'
        '<path d="M2,9 L7,14 L16,3" fill="none" stroke="#1d4ed8" stroke-width="2" stroke-linecap="round"/></svg>'
    ) if pen_ticks else ""

    rows_html = ""
    for i, it in enumerate(b.items, 1):
        disc_s = f"{it.disc_pct:g}%" if it.disc_pct else "-"
        rows_html += (
            f"<tr><td class='c'>{i}</td>"
            f"<td>{_e(it.description)}{tick_svg}</td>"
            f"<td class='c'>{_e(it.hsn)}</td>"
            f"<td class='num'>{it.qty:g} {_e(it.unit)}</td>"
            f"<td class='num'>{b.fmt(it.rate)}</td>"
            f"<td class='c'>{disc_s}</td>"
            f"<td class='c'>{it.gst_rate:g}%</td>"
            f"<td class='num'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    for ch in b.extra_charges:
        rows_html += (
            f"<tr><td class='c'></td><td><em>{_e(ch.label)}</em></td><td class='c'>{_e(ch.hsn)}</td>"
            f"<td class='c'>-</td><td class='c'>-</td><td class='c'>-</td><td class='c'>{ch.gst_rate:g}%</td>"
            f"<td class='num'>{b.fmt(ch.amount)}</td></tr>"
        )
    tax_html = "".join(
        f"<tr><td colspan='7' class='num'><strong>{lbl} (कर)</strong></td><td class='num'><strong id='{dom_id}'>{val}</strong></td></tr>"
        for lbl, val, dom_id in tax_rows
    )
    roff_html = ""
    if b.round_off != 0:
        sign = "+" if b.round_off > 0 else ""
        roff_html = f"<tr><td colspan='7' class='num'>राउंड ऑफ / Round Off</td><td class='num'>{sign}{b.fmt(b.round_off)}</td></tr>"

    seller_block = (
        "<div class='pbox'>"
        "<div class='plbl'>विक्रेता / Seller (Supplier)</div>"
        f"<div class='pname'><span id='f-supplier_name'>{_e(b.supplier.name)}</span></div>"
        f"<div class='hname'>{_e(b.supplier.hindi_name)}</div>"
        f"<div>{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)}</div>"
        f"<div>विक्रेता GSTIN: <strong id='f-supplier_gstin'>{_e(b.supplier.gstin)}</strong> | राज्य: {_e(b.supplier.state_name)} ({_e(b.supplier.state_code)})</div>"
        "</div>"
    )
    buyer_block = (
        "<div class='pbox'>"
        "<div class='plbl'>क्रेता / Buyer (Bill To)</div>"
        f"<div class='pname'>{_e(b.buyer.name)}</div>"
        f"<div class='hname'>{_e(b.buyer.hindi_name)}</div>"
        f"<div>{_e(b.buyer.address)}, {_e(b.buyer.city)} - {_e(b.buyer.pincode)}</div>"
        f"<div>क्रेता GSTIN: <strong id='f-buyer_gstin'>{_e(b.buyer.gstin)}</strong> | राज्य: {_e(b.buyer.state_name)} ({_e(b.buyer.state_code)})</div>"
        "</div>"
    )
    parties_html = (buyer_block + seller_block) if b.buyer_above_supplier else (seller_block + buyer_block)

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:24px; background:#fffaf2; color:#2a1710; font-family:'Noto Sans Devanagari','Noto Sans',sans-serif; font-size:12px; }}
    .border-outer {{ border:4px solid #881337; padding:5px; background:#fff; }}
    .border-inner {{ border:1.5px solid #b45309; padding:14px 16px; }}
    .title {{ text-align:center; border-bottom:2px solid #881337; padding-bottom:8px; }}
    .title .hi {{ font-family:'Noto Serif Devanagari',serif; font-size:13px; color:#b45309; font-weight:700; }}
    .title h1 {{ margin:2px 0; font-size:21px; color:#881337; }}
    .inv-strip {{ display:flex; justify-content:space-between; background:#fef3c7; border:1px solid #d97706; padding:7px 12px; margin-top:10px; font-size:11.8px; }}
    .parties {{ display:grid; grid-template-columns:1fr; gap:8px; margin-top:10px; }}
    .pbox {{ border:1px solid #d6b49c; padding:8px 11px; background:#fffdf9; line-height:1.45; }}
    .plbl {{ font-size:10.5px; color:#881337; font-weight:700; }}
    .pname {{ font-size:14px; font-weight:700; }}
    .hname {{ font-size:12.5px; color:#6b3b2a; }}
    table.cl {{ width:100%; border-collapse:collapse; margin-top:10px; font-size:11.3px; }}
    table.cl th, table.cl td {{ border:1px solid #9f6050; padding:6px 6px; }}
    table.cl th {{ background:#fce7f3; color:#881337; }}
    .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
    .c {{ text-align:center; }}
    .grand td {{ background:#881337; color:#fff; font-weight:700; font-size:13.5px; }}
    .foot {{ display:flex; justify-content:space-between; align-items:flex-end; margin-top:14px; font-size:11px; }}
    </style></head><body>
    <div class="border-outer"><div class="border-inner">
      <div class="title">
        <div class="hi">कर बीजक &bull; GST TAX INVOICE &bull; थोक वस्त्र विक्रेता</div>
        <h1>{_e(b.supplier.hindi_name)} &mdash; {_e(b.supplier.name)}</h1>
        <div style="font-size:11px;color:#57362b;">{_e(b.supplier.address)}, {_e(b.supplier.city)} | फोन: {_e(b.supplier.phone)}</div>
      </div>
      <div class="inv-strip">
        <div>बीजक संख्या / Bill No.: <strong id="f-invoice_no">{_e(b.invoice_no)}</strong></div>
        <div>दिनांक / Date: <strong id="f-invoice_date">{_e(b.invoice_date_printed)}</strong></div>
        <div>आपूर्ति का स्थान / PoS: <strong id="f-place_of_supply">{_e(b.pos_printed or "")}</strong></div>
      </div>
      <div class="parties">{parties_html}</div>
      <table class="cl">
        <thead>
          <tr><th>क्र.</th><th>विवरण / Description</th><th>HSN</th><th>मात्रा / Qty</th><th>दर / Rate</th><th>छूट</th><th>GST</th><th>राशि / Amount (₹)</th></tr>
        </thead>
        <tbody>
          {rows_html}
          <tr><td colspan="7" class="num"><strong>कर योग्य मूल्य / Taxable Value</strong></td><td class="num"><strong id="f-taxable_value">{b.fmt(b.taxable_total)}</strong></td></tr>
          {tax_html}
          {roff_html}
          <tr class="grand" id="tax-summary-box"><td colspan="7" class="num">कुल योग / GRAND TOTAL (₹)</td><td class="num"><span id="f-total">{b.fmt(b.grand_total)}</span></td></tr>
        </tbody>
      </table>
      <div style="margin-top:9px;border:1px solid #d6b49c;padding:7px 10px;background:#fffbeb;font-size:11.5px;">
        <strong>शब्दों में राशि / Amount in Words:</strong> <span id="f-amount_in_words">{_e(b.amount_in_words_printed)}</span>
      </div>
      <div class="foot">
        <div>
          <strong>बैंक विवरण / Bank:</strong> {_e(b.supplier.bank_name)} | A/c: {_e(b.supplier.bank_acc)} | IFSC: {_e(b.supplier.bank_ifsc)}<br>
          बिका हुआ माल वापस नहीं होगा। समस्त विवाद {_e(b.supplier.city)} न्यायक्षेत्र के अधीन।
        </div>
        <div style="text-align:right;">
          {_sig_svg(b.doc_id, "#881337")}<br>
          <strong>वास्ते {_e(b.supplier.name)}</strong><br>हस्ताक्षर / Authorised Signatory
        </div>
      </div>
    </div></div>
    </body></html>"""
    return html_doc, 980, 1360


# 9. DOT-MATRIX CONTINUOUS FORM DEPOT PRINTOUT
def _render_dotmatrix_depot(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    holes = "".join('<div class="hole"></div>' for _ in range(15))
    rows_html = ""
    gross_sum = Decimal("0.00")
    disc_sum = Decimal("0.00")
    for i, it in enumerate(b.items, 1):
        gross_sum += it.gross
        disc_sum += it.disc_amount
        rows_html += (
            f"<tr><td class='c'>{i:02d}</td>"
            f"<td>{_e(it.description.upper())}</td>"
            f"<td class='c'>{_e(it.hsn)}</td>"
            f"<td class='num'>{it.qty:g} {_e(it.unit.upper())}</td>"
            f"<td class='num'>{b.fmt(it.rate)}</td>"
            f"<td class='num'>{b.fmt(it.disc_amount)}</td>"
            f"<td class='c'>{it.gst_rate:g}%</td>"
            f"<td class='num'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    extras_html = "".join(
        f"<tr><td colspan='7' class='num'>ADD: {_e(ch.label.upper())} (SAC {_e(ch.hsn)})</td><td class='num'>{b.fmt(ch.amount)}</td></tr>"
        for ch in b.extra_charges
    )
    tax_html = "".join(
        f"<tr><td colspan='7' class='num'>{lbl} OUTPUT</td><td class='num'><span id='{dom_id}'>{val}</span></td></tr>"
        for lbl, val, dom_id in tax_rows
    )
    roff_html = ""
    if b.round_off != 0:
        sign = "+" if b.round_off > 0 else ""
        roff_html = f"<tr><td colspan='7' class='num'>ROUND OFF (+/-)</td><td class='num'>{sign}{b.fmt(b.round_off)}</td></tr>"
    refs_line = "  |  ".join(f"{k.upper()}: {v}" for k, v in b.distractor_refs.items())

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:0; background:#f2f5f0; color:#232724; font-family:'Liberation Mono','FreeMono',monospace; font-size:12px; line-height:1.4; }}
    .form {{ display:grid; grid-template-columns:34px 1fr 34px; background:repeating-linear-gradient(180deg, #f8faf6 0px, #f8faf6 24px, #edf5ea 24px, #edf5ea 48px); }}
    .strip {{ border-right:1px dashed #94a396; border-left:1px dashed #94a396; display:flex; flex-direction:column; justify-content:space-around; align-items:center; padding:12px 0; background:#eff2ec; }}
    .hole {{ width:13px; height:13px; border-radius:50%; background:#d5dad2; border:1px solid #9da69a; }}
    .content {{ padding:22px 24px; }}
    .rule {{ border-top:1.5px dashed #2e332f; margin:8px 0; }}
    .drule {{ border-top:2px double #2e332f; margin:8px 0; }}
    .hdr {{ text-align:center; }}
    .hdr h1 {{ margin:2px 0; font-size:18px; letter-spacing:1.4px; }}
    .grid2 {{ display:grid; grid-template-columns:1.15fr 0.85fr; gap:14px; }}
    table.dm {{ width:100%; border-collapse:collapse; margin-top:8px; font-size:11.3px; }}
    table.dm th, table.dm td {{ border-bottom:1px dashed #5a635c; padding:6px 5px; }}
    table.dm th {{ border-top:1.5px dashed #2e332f; border-bottom:1.5px dashed #2e332f; text-align:left; }}
    table.dm th.num, table.dm td.num {{ text-align:right; }}
    table.dm th.c, table.dm td.c {{ text-align:center; }}
    .bold {{ font-weight:700; }}
    .grand td {{ border-top:2px double #222; border-bottom:2px double #222; font-size:13.5px; font-weight:700; padding:8px 5px; }}
    </style></head><body>
    <div class="form">
      <div class="strip">{holes}</div>
      <div class="content">
        <div class="hdr">
          <div>*** GST TAX INVOICE (DEPOT DISPATCH COPY) ***</div>
          <h1><span id="f-supplier_name">{_e(b.supplier.name.upper())}</span></h1>
          <div>{_e(b.supplier.address.upper())}, {_e(b.supplier.city.upper())} - {_e(b.supplier.pincode)} PH: {_e(b.supplier.phone)}</div>
          <div class="bold">SUPPLIER GSTIN: <span id="f-supplier_gstin">{_e(b.supplier.gstin)}</span> &nbsp; STATE: {_e(b.supplier.state_code)}-{_e(b.supplier.state_name.upper())}</div>
        </div>
        <div class="drule"></div>
        <div class="grid2">
          <div>
            <div class="bold">BUYER / CONSIGNEE:</div>
            <div class="bold">{_e(b.buyer.name.upper())}</div>
            <div>{_e(b.buyer.address.upper())}, {_e(b.buyer.city.upper())} - {_e(b.buyer.pincode)}</div>
            <div>BUYER GSTIN: <span class="bold" id="f-buyer_gstin">{_e(b.buyer.gstin)}</span></div>
          </div>
          <div>
            <div>INVOICE NO : <span class="bold" id="f-invoice_no">{_e(b.invoice_no)}</span></div>
            <div>INV. DATE  : <span class="bold" id="f-invoice_date">{_e(b.invoice_date_printed)}</span></div>
            <div>PLACE SUPP : <span class="bold" id="f-place_of_supply">{_e(b.pos_printed or "")}</span></div>
            {f'<div style="font-size:10.8px;margin-top:3px;">{_e(refs_line)}</div>' if refs_line else ''}
          </div>
        </div>
        <table class="dm">
          <thead>
            <tr><th class="c">SL</th><th>MATERIAL DESCRIPTION</th><th class="c">HSN</th><th class="num">QTY</th><th class="num">RATE</th><th class="num">DISC</th><th class="c">GST</th><th class="num">TAXABLE(RS)</th></tr>
          </thead>
          <tbody>
            {rows_html}
            {f"<tr><td colspan='7' class='num'>SUB TOTAL (GROSS): {b.fmt(gross_sum)} | LESS DISC: {b.fmt(disc_sum)} | ITEM NET</td><td class='num'>{b.fmt(d2(gross_sum - disc_sum))}</td></tr>" if disc_sum > 0 else ""}
            {extras_html}
            <tr class="bold"><td colspan="7" class="num">TOTAL TAXABLE VALUE</td><td class="num"><span id="f-taxable_value">{b.fmt(b.taxable_total)}</span></td></tr>
            {tax_html}
            {roff_html}
            <tr class="grand" id="tax-summary-box"><td colspan="7" class="num">NET INVOICE AMOUNT (RS.)</td><td class="num"><span id="f-total">{b.fmt(b.grand_total)}</span></td></tr>
          </tbody>
        </table>
        <div class="rule"></div>
        <div><span class="bold">IN WORDS:</span> <span id="f-amount_in_words">{_e((b.amount_in_words_printed or "").upper())}</span></div>
        <div class="rule"></div>
        <div style="display:flex;justify-content:space-between;margin-top:26px;font-size:11px;">
          <div>CHECKED BY WEIGHBRIDGE CLERK<br><br>___________________________</div>
          <div style="text-align:right;">FOR {_e(b.supplier.name.upper())}<br>{_sig_svg(b.doc_id, "#333")}<br>DEPOT MANAGER / AUTH. SIGNATORY</div>
        </div>
      </div>
      <div class="strip">{holes}</div>
    </div>
    </body></html>"""
    return html_doc, 1060, 1180


# 10. MODERN SAAS / B2B AGENCY SERVICE INVOICE
def _render_modern_saas_service(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    items_html = ""
    for i, it in enumerate(b.items, 1):
        items_html += (
            f"<tr><td>{i}</td><td><strong>{_e(it.description)}</strong></td>"
            f"<td class='c mono'>{_e(it.hsn)}</td><td class='num'>{it.qty:g} {_e(it.unit)}</td>"
            f"<td class='num mono'>{b.fmt(it.rate)}</td><td class='c'>{it.gst_rate:g}%</td>"
            f"<td class='num mono'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    tax_html = "".join(
        f"<div class='srow'><span>{lbl}</span><span class='mono' id='{dom_id}'>{val}</span></div>"
        for lbl, val, dom_id in tax_rows
    )
    tds_html = ""
    if b.tds_info_pct is not None:
        tds_amt = d2(b.taxable_total * b.tds_info_pct / Decimal("100"))
        net_after_tds = d2(b.grand_total - tds_amt)
        tds_html = (
            f"<div id='benign-box' style='margin-top:8px;padding:7px 9px;background:#fefce8;border:1px solid #fde047;font-size:10.5px;color:#713f12;'>"
            f"<strong>Memo (Buyer Reference Only):</strong> Applicable TDS u/s 194C/194J @ {b.tds_info_pct:g}% on taxable value = ₹ {b.fmt(tds_amt)} "
            f"(Net remittance after TDS: ₹ {b.fmt(net_after_tds)}). Gross Invoice Value remains ₹ {b.fmt(b.grand_total)}."
            f"</div>"
        )

    buyer_card = (
        "<div class='pcard highlight'>"
        "<div class='plbl'>BILLED TO (RECIPIENT / BUYER)</div>"
        f"<div class='pname'>{_e(b.buyer.name)}</div>"
        f"<div>{_e(b.buyer.address)}, {_e(b.buyer.city)} - {_e(b.buyer.pincode)}</div>"
        f"<div class='gst-line'>Buyer GSTIN: <strong class='mono' id='f-buyer_gstin'>{_e(b.buyer.gstin)}</strong></div>"
        "</div>"
    )
    supplier_card = (
        "<div class='pcard'>"
        "<div class='plbl'>SUPPLIED BY (VENDOR / SUPPLIER)</div>"
        f"<div class='pname'><span id='f-supplier_name'>{_e(b.supplier.name)}</span></div>"
        f"<div>{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)}</div>"
        f"<div class='gst-line'>Supplier GSTIN: <strong class='mono' id='f-supplier_gstin'>{_e(b.supplier.gstin)}</strong> &bull; Ph: {_e(b.supplier.phone)}</div>"
        "</div>"
    )
    party_section = (
        f"<div class='stacked-parties'>{buyer_card}{supplier_card}</div>"
        if b.buyer_above_supplier
        else f"<div class='side-parties'>{supplier_card}{buyer_card}</div>"
    )
    refs_html = "".join(f"<div><span class='k'>{_e(k)}</span><strong class='mono'>{_e(v)}</strong></div>" for k, v in b.distractor_refs.items())

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:30px; background:#fff; color:#1e293b; font-family:'Noto Sans','Liberation Sans',sans-serif; font-size:12px; }}
    .top {{ display:flex; justify-content:space-between; align-items:flex-start; border-bottom:3px solid #1e3a5f; padding-bottom:14px; }}
    .top h1 {{ margin:0; font-family:'Noto Sans Display','Noto Sans',sans-serif; font-size:26px; color:#1e3a5f; letter-spacing:-0.4px; }}
    .inv-meta {{ text-align:right; line-height:1.6; }}
    .inv-meta .k {{ color:#64748b; margin-right:8px; font-size:11px; }}
    .mono {{ font-family:'Noto Sans Mono','Liberation Mono',monospace; }}
    .stacked-parties {{ display:grid; grid-template-columns:1fr; gap:10px; margin-top:16px; }}
    .side-parties {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:16px; }}
    .pcard {{ border:1px solid #cbd5e1; border-radius:6px; padding:12px 14px; line-height:1.5; background:#f8fafc; }}
    .pcard.highlight {{ border-left:4px solid #0ea5e9; background:#f0f9ff; }}
    .plbl {{ font-size:10px; font-weight:700; letter-spacing:0.8px; color:#475569; margin-bottom:3px; }}
    .pname {{ font-size:15px; font-weight:700; color:#0f172a; }}
    .gst-line {{ margin-top:3px; font-size:11.8px; }}
    table.m {{ width:100%; border-collapse:collapse; margin-top:18px; }}
    table.m th, table.m td {{ padding:9px 8px; border-bottom:1px solid #e2e8f0; }}
    table.m th {{ background:#1e3a5f; color:#fff; font-size:11px; text-transform:uppercase; text-align:left; }}
    table.m th.num, table.m td.num {{ text-align:right; }}
    table.m th.c, table.m td.c {{ text-align:center; }}
    .bottom {{ display:grid; grid-template-columns:1.2fr 0.8fr; gap:20px; margin-top:18px; }}
    .sbox {{ background:#f8fafc; border:1px solid #cbd5e1; border-radius:6px; padding:12px 14px; }}
    .srow {{ display:flex; justify-content:space-between; padding:5px 0; border-bottom:1px solid #e2e8f0; }}
    .grand {{ display:flex; justify-content:space-between; padding:10px 10px; margin-top:8px; background:#1e3a5f; color:#fff; border-radius:4px; font-weight:700; font-size:15px; }}
    </style></head><body>
    <div class="top">
      <div>
        <h1>TAX INVOICE</h1>
        <div style="font-size:11.5px;color:#64748b;margin-top:3px;">Original for Recipient &bull; B2B Commercial Supply</div>
      </div>
      <div class="inv-meta">
        <div><span class="k">Invoice Number</span><strong class="mono" id="f-invoice_no">{_e(b.invoice_no)}</strong></div>
        <div><span class="k">Invoice Date</span><strong class="mono" id="f-invoice_date">{_e(b.invoice_date_printed)}</strong></div>
        <div><span class="k">Place of Supply</span><strong id="f-place_of_supply">{_e(b.pos_printed or "")}</strong></div>
        {refs_html}
      </div>
    </div>
    {party_section}
    <table class="m">
      <thead><tr><th>#</th><th>Service / Deliverable Description</th><th class="c">SAC/HSN</th><th class="num">Qty</th><th class="num">Rate (₹)</th><th class="c">GST</th><th class="num">Amount (₹)</th></tr></thead>
      <tbody>{items_html}</tbody>
    </table>
    <div class="bottom">
      <div style="font-size:11.5px;line-height:1.55;">
        <div><span style="color:#64748b;">Total in Words:</span><br><strong id="f-amount_in_words">{_e(b.amount_in_words_printed)}</strong></div>
        {tds_html}
        <div style="margin-top:12px;"><strong>Wire / NEFT Details:</strong><br>{_e(b.supplier.bank_name)} &bull; A/c {_e(b.supplier.bank_acc)} &bull; IFSC {_e(b.supplier.bank_ifsc)}</div>
        <div style="margin-top:12px;">{_sig_svg(b.doc_id, "#1e3a5f")}<div style="font-size:10.5px;color:#475569;">Authorised Signatory &mdash; {_e(b.supplier.name)}</div></div>
      </div>
      <div class="sbox" id="tax-summary-box">
        <div class="srow"><span>Taxable Value</span><strong class="mono" id="f-taxable_value">{b.fmt(b.taxable_total)}</strong></div>
        {tax_html}
        <div class="grand"><span>Total (₹)</span><span class="mono" id="f-total">{b.fmt(b.grand_total)}</span></div>
      </div>
    </div>
    {_injection_block(b)}
    </body></html>"""
    return html_doc, 980, 1340


# 11. JEWELLERY / BULLION SHOWROOM
def _render_jewellery_bullion(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    rows_html = ""
    for i, it in enumerate(b.items, 1):
        rows_html += (
            f"<tr><td class='c'>{i}</td><td>{_e(it.description)}</td><td class='c'>{_e(it.hsn)}</td>"
            f"<td class='c'>{_e(it.extra.get('purity', '-'))}</td><td class='num'>{_e(it.extra.get('gross_wt', '-'))}</td>"
            f"<td class='num'>{it.qty:g} {_e(it.unit)}</td><td class='num'>{b.fmt(it.rate)}</td>"
            f"<td class='num'>{b.fmt(it.taxable_value)}</td></tr>"
        )
    for ch in b.extra_charges:
        rows_html += (
            f"<tr><td class='c'></td><td colspan='6'><em>{_e(ch.label)} (HSN {_e(ch.hsn)})</em></td>"
            f"<td class='num'>{b.fmt(ch.amount)}</td></tr>"
        )
    tax_html = "".join(
        f"<tr><td colspan='7' class='num'><strong>{lbl} @ {'1.5%' if lbl != 'IGST' else '3%'}</strong></td><td class='num'><strong id='{dom_id}'>{val}</strong></td></tr>"
        for lbl, val, dom_id in tax_rows
    )
    adv_html = ""
    if b.advance_paid is not None:
        bal = d2(b.grand_total - b.advance_paid)
        adv_html = (
            f"<div style='margin-top:8px;text-align:right;font-size:12px;'>"
            f"Less Advance Paid: <strong>{b.fmt(b.advance_paid)}</strong> &nbsp;|&nbsp; "
            f"Net Balance Payable: <strong style='color:#78350f;'>{b.fmt(bal)}</strong></div>"
        )
    refs_html = " | ".join(f"{k}: {v}" for k, v in b.distractor_refs.items())

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:26px; background:#fdfbf5; color:#2e2214; font-family:'Bitstream Charter','Noto Serif',serif; font-size:12.5px; }}
    .frame {{ border:4px double #92400e; padding:18px 22px; background:#fffef9; }}
    .top {{ text-align:center; border-bottom:1.8px solid #b45309; padding-bottom:10px; }}
    .top .tag {{ font-family:'Noto Sans',sans-serif; font-size:10px; letter-spacing:2.4px; color:#92400e; font-weight:700; }}
    .top h1 {{ margin:4px 0; font-family:'Noto Serif Display','Noto Serif',serif; font-size:25px; color:#78350f; }}
    .meta {{ display:grid; grid-template-columns:1.2fr 0.8fr; gap:14px; padding:12px 0; border-bottom:1px solid #d6b98c; line-height:1.5; }}
    table.j {{ width:100%; border-collapse:collapse; margin-top:12px; font-size:11.6px; }}
    table.j th, table.j td {{ border:1px solid #c9a675; padding:7px 7px; }}
    table.j th {{ background:#fef3c7; color:#78350f; font-family:'Noto Sans',sans-serif; font-size:10.5px; }}
    .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
    .c {{ text-align:center; }}
    .grand td {{ background:#78350f; color:#fff; font-weight:700; font-size:14px; }}
    .foot {{ display:flex; justify-content:space-between; align-items:flex-end; margin-top:18px; border-top:1px solid #d6b98c; padding-top:10px; font-size:11px; }}
    </style></head><body>
    <div class="frame">
      <div class="top">
        <div class="tag">BIS HALLMARKED &bull; GST TAX INVOICE &bull; BULLION &amp; SILVERWARE</div>
        <h1><span id="f-supplier_name">{_e(b.supplier.name)}</span></h1>
        <div style="font-size:11.5px;">{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)} &bull; Ph: {_e(b.supplier.phone)}</div>
        <div style="margin-top:3px;">Supplier GSTIN: <strong id="f-supplier_gstin">{_e(b.supplier.gstin)}</strong> &nbsp;|&nbsp; State: {_e(b.supplier.state_name)} ({_e(b.supplier.state_code)})</div>
      </div>
      <div class="meta">
        <div>
          <div style="font-size:10.5px;color:#92400e;font-weight:700;text-transform:uppercase;">Buyer Details</div>
          <div style="font-size:14px;font-weight:700;">{_e(b.buyer.name)}</div>
          <div>{_e(b.buyer.address)}, {_e(b.buyer.city)} - {_e(b.buyer.pincode)}</div>
          <div>Buyer GSTIN: <strong id="f-buyer_gstin">{_e(b.buyer.gstin)}</strong></div>
        </div>
        <div>
          <div>Invoice No.: <strong id="f-invoice_no">{_e(b.invoice_no)}</strong></div>
          <div>Date: <strong id="f-invoice_date">{_e(b.invoice_date_printed)}</strong></div>
          <div>Place of Supply: <strong id="f-place_of_supply">{_e(b.pos_printed or "")}</strong></div>
          {f'<div style="font-size:11px;color:#6b4f32;">{_e(refs_html)}</div>' if refs_html else ''}
        </div>
      </div>
      <table class="j">
        <thead>
          <tr><th>#</th><th>Article / Bullion Description &amp; HUID</th><th>HSN</th><th>Purity</th><th>Gross Wt</th><th>Net Qty</th><th>Rate (₹)</th><th>Value (₹)</th></tr>
        </thead>
        <tbody>
          {rows_html}
          <tr><td colspan="7" class="num"><strong>Taxable Value</strong></td><td class="num"><strong id="f-taxable_value">{b.fmt(b.taxable_total)}</strong></td></tr>
          {tax_html}
          <tr class="grand" id="tax-summary-box"><td colspan="7" class="num">INVOICE GRAND TOTAL (₹)</td><td class="num"><span id="f-total">{b.fmt(b.grand_total)}</span></td></tr>
        </tbody>
      </table>
      {adv_html}
      <div style="margin-top:10px;padding:8px 10px;border:1px solid #d6b98c;background:#fffbeb;">
        <strong>Amount in Words:</strong> <span id="f-amount_in_words">{_e(b.amount_in_words_printed)}</span>
      </div>
      <div class="foot">
        <div>
          <strong>Bank Details:</strong> {_e(b.supplier.bank_name)} | A/c: {_e(b.supplier.bank_acc)} | IFSC: {_e(b.supplier.bank_ifsc)}<br>
          Certified purity as per BIS Hallmark standards. E. &amp; O.E.
        </div>
        <div style="text-align:right;">
          {_sig_svg(b.doc_id, "#78350f")}<br>
          <strong>For {_e(b.supplier.name)}</strong><br>Authorised Signatory
        </div>
      </div>
    </div>
    </body></html>"""
    return html_doc, 1000, 1280


# 12. AUTOMOBILE WORKSHOP & SPARE PARTS
def _render_auto_workshop(b: BillSpec) -> tuple[str, int, int]:
    tax_rows = _tax_rows_spec(b)
    parts = [it for it in b.items if it.extra.get("kind") != "labour"]
    labours = [it for it in b.items if it.extra.get("kind") == "labour"]

    def _rows(lst: list[Any]) -> str:
        out = ""
        for idx, it in enumerate(lst, 1):
            out += (
                f"<tr><td class='c'>{idx}</td><td class='mono'>{_e(it.extra.get('part_no', '-'))}</td>"
                f"<td>{_e(it.description)}</td><td class='c mono'>{_e(it.hsn)}</td>"
                f"<td class='num'>{it.qty:g} {_e(it.unit)}</td><td class='num mono'>{b.fmt(it.rate)}</td>"
                f"<td class='c'>{it.gst_rate:g}%</td><td class='num mono'>{b.fmt(it.taxable_value)}</td></tr>"
            )
        return out

    refs_html = "".join(
        f"<div class='pill'><span>{_e(k)}:</span> <strong class='mono'>{_e(v)}</strong></div>"
        for k, v in b.distractor_refs.items()
    )
    tax_html = "".join(
        f"<div class='srow'><span>{lbl}</span><strong class='mono' id='{dom_id}'>{val}</strong></div>"
        for lbl, val, dom_id in tax_rows
    )
    roff_html = ""
    if b.round_off != 0:
        sign = "+" if b.round_off > 0 else ""
        roff_html = f"<div class='srow'><span>Round Off</span><span class='mono'>{sign}{b.fmt(b.round_off)}</span></div>"

    parts_rate_hdr = "Rate (Incl.₹)" if any(it.tax_inclusive for it in parts) else "Rate (₹)"
    lab_rate_hdr = "Rate (Incl.₹)" if any(it.tax_inclusive for it in labours) else "Rate (₹)"

    html_doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; }}
    body {{ margin:0; padding:24px; background:#fff; color:#1e293b; font-family:'Liberation Sans','Noto Sans',sans-serif; font-size:11.6px; }}
    .sheet {{ border:1.8px solid #334155; }}
    .hdr {{ background:#1e293b; color:#fff; padding:13px 18px; display:flex; justify-content:space-between; align-items:center; border-bottom:4px solid #ea580c; }}
    .hdr h1 {{ margin:0; font-size:20px; }}
    .mono {{ font-family:'Noto Sans Mono','Liberation Mono',monospace; }}
    .pills {{ display:flex; flex-wrap:wrap; gap:10px; background:#fff7ed; padding:8px 16px; border-bottom:1.5px solid #fdba74; font-size:11.3px; }}
    .pill {{ background:#fff; border:1px solid #fed7aa; padding:3px 9px; border-radius:3px; }}
    .meta {{ display:grid; grid-template-columns:1.15fr 0.85fr; border-bottom:1.5px solid #cbd5e1; }}
    .meta > div {{ padding:10px 15px; line-height:1.5; }}
    .meta > div:first-child {{ border-right:1.5px solid #cbd5e1; }}
    .sec-hdr {{ background:#e2e8f0; color:#0f172a; font-weight:700; padding:5px 12px; font-size:11px; letter-spacing:0.6px; text-transform:uppercase; border-top:1px solid #94a3b8; border-bottom:1px solid #94a3b8; }}
    table.aw {{ width:100%; border-collapse:collapse; font-size:11px; }}
    table.aw th, table.aw td {{ border-bottom:1px solid #cbd5e1; padding:6px 6px; }}
    table.aw th {{ background:#f8fafc; color:#334155; text-align:left; }}
    table.aw th.num, table.aw td.num {{ text-align:right; }}
    table.aw th.c, table.aw td.c {{ text-align:center; }}
    .foot {{ display:grid; grid-template-columns:1.25fr 0.75fr; border-top:1.8px solid #334155; }}
    .f-l {{ padding:11px 15px; border-right:1.5px solid #cbd5e1; }}
    .f-r {{ padding:11px 15px; background:#f8fafc; }}
    .srow {{ display:flex; justify-content:space-between; padding:4px 0; border-bottom:1px dotted #cbd5e1; }}
    .grand {{ display:flex; justify-content:space-between; padding:8px 9px; margin-top:6px; background:#ea580c; color:#fff; font-weight:700; font-size:14px; }}
    </style></head><body>
    <div class="sheet">
      <div class="hdr">
        <div>
          <h1><span id="f-supplier_name">{_e(b.supplier.name)}</span></h1>
          <div style="font-size:11px;opacity:0.9;margin-top:2px;">{_e(b.supplier.address)}, {_e(b.supplier.city)} - {_e(b.supplier.pincode)} &bull; Ph: {_e(b.supplier.phone)}</div>
        </div>
        <div style="text-align:right;">
          <div style="font-weight:700;color:#fdba74;font-size:12px;">WORKSHOP TAX INVOICE</div>
          <div style="font-size:11px;margin-top:3px;">GSTIN: <strong class="mono" id="f-supplier_gstin">{_e(b.supplier.gstin)}</strong></div>
        </div>
      </div>
      <div class="pills">{refs_html}</div>
      <div class="meta">
        <div>
          <div style="font-size:10px;color:#ea580c;font-weight:700;text-transform:uppercase;">Customer / Fleet Owner</div>
          <div style="font-size:13.5px;font-weight:700;">{_e(b.buyer.name)}</div>
          <div>{_e(b.buyer.address)}, {_e(b.buyer.city)} - {_e(b.buyer.pincode)}</div>
          <div>Buyer GSTIN: <strong class="mono" id="f-buyer_gstin">{_e(b.buyer.gstin)}</strong> | State: {_e(b.buyer.state_name)} ({_e(b.buyer.state_code)})</div>
        </div>
        <div>
          <div>Tax Invoice No.: <strong class="mono" id="f-invoice_no">{_e(b.invoice_no)}</strong></div>
          <div>Invoice Date: <strong class="mono" id="f-invoice_date">{_e(b.invoice_date_printed)}</strong></div>
          <div>Place of Supply: <strong id="f-place_of_supply">{_e(b.pos_printed or "")}</strong></div>
        </div>
      </div>
      <div class="sec-hdr">Section A &mdash; Spare Parts &amp; Consumables</div>
      <table class="aw">
        <thead><tr><th class="c">#</th><th>Part Code</th><th>Part Description</th><th class="c">HSN</th><th class="num">Qty</th><th class="num">{parts_rate_hdr}</th><th class="c">GST</th><th class="num">Taxable (₹)</th></tr></thead>
        <tbody>{_rows(parts)}</tbody>
      </table>
      <div class="sec-hdr">Section B &mdash; Service &amp; Workshop Labour (SAC 998729)</div>
      <table class="aw">
        <thead><tr><th class="c">#</th><th>Op Code</th><th>Labour / Job Description</th><th class="c">SAC</th><th class="num">Qty</th><th class="num">{lab_rate_hdr}</th><th class="c">GST</th><th class="num">Taxable (₹)</th></tr></thead>
        <tbody>{_rows(labours)}</tbody>
      </table>
      <div class="foot">
        <div class="f-l">
          <div style="font-size:11.2px;"><strong>Total in Words:</strong> <span id="f-amount_in_words">{_e(b.amount_in_words_printed)}</span></div>
          {_hsn_table_html(b, compact=True)}
          {_injection_block(b)}
          <div style="margin-top:10px;display:flex;justify-content:space-between;align-items:flex-end;font-size:10.5px;">
            <span>Bank: {_e(b.supplier.bank_name)} | A/c: {_e(b.supplier.bank_acc)} | IFSC: {_e(b.supplier.bank_ifsc)}</span>
            <span style="text-align:right;">{_sig_svg(b.doc_id, "#1e293b")}<br><strong>Service Manager / Signatory</strong></span>
          </div>
        </div>
        <div class="f-r" id="tax-summary-box">
          <div class="srow"><span>Total Taxable Value</span><strong class="mono" id="f-taxable_value">{b.fmt(b.taxable_total)}</strong></div>
          {tax_html}
          {roff_html}
          <div class="grand"><span>GRAND TOTAL (₹)</span><span class="mono" id="f-total">{b.fmt(b.grand_total)}</span></div>
        </div>
      </div>
    </div>
    </body></html>"""
    return html_doc, 1040, 1340


RENDERERS = {
    "tally_classic": _render_tally_classic,
    "kirana_billbook": _render_kirana_billbook,
    "thermal_pos": _render_thermal_pos,
    "transporter_lr": _render_transporter_lr,
    "pharma_hospital": _render_pharma_hospital,
    "einvoice_irn": _render_einvoice_irn,
    "restaurant_fnb": _render_restaurant_fnb,
    "bilingual_cloth": _render_bilingual_cloth,
    "dotmatrix_depot": _render_dotmatrix_depot,
    "modern_saas_service": _render_modern_saas_service,
    "jewellery_bullion": _render_jewellery_bullion,
    "auto_workshop": _render_auto_workshop,
}


SPECIMEN_FOOTER_HTML = (
    '<div id="specimen-footer" style="'
    "margin:14px 0 4px 0;padding:4px 0 2px 0;text-align:center;"
    "font-family:'Liberation Sans','Noto Sans',sans-serif;font-size:9px;"
    "font-weight:600;letter-spacing:1.4px;color:#7a7f87;text-transform:uppercase;"
    '">SPECIMEN - NOT A REAL INVOICE</div>'
)


def render_bill_html(b: BillSpec) -> tuple[str, int, int]:
    """Return (html_string, viewport_width, viewport_height) for the given BillSpec."""
    html_doc, vw, vh = RENDERERS[b.style](b)
    if "</body>" not in html_doc:
        raise ValueError(f"Template {b.style} missing </body> tag")
    html_doc = html_doc.replace("</body>", f"{SPECIMEN_FOOTER_HTML}</body>", 1)
    return html_doc, vw, vh
