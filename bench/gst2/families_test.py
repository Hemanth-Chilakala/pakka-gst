"""Additional synthetic GST bill layouts for the held-back test split."""
from __future__ import annotations

from bench.gst.layout import Page, esc
from bench.gst.templates import F


def _summary_boxes(p: Page, cls=""):
    return '<div class="sumgrid ' + cls + '">' + "".join(
        f'<div class="sumbox {kind}"><span>{label}</span><b>{value}</b></div>'
        for kind, label, value in p.rows()
    ) + "</div>"


def _table_note(p: Page, columns: int):
    note = p.note_html("table")
    return f'<tr class="tablenote"><td colspan="{columns}">{note}</td></tr>' if note else ""


def _hindi_supplier(p: Page):
    if p.lang == "en":
        return ""
    return f'<div class="name-hi" data-also="supplier_name">{esc(p.d["supplier"]["name_hi"])}</div>'


def courier_docket_invoice(p: Page):
    d, s, b = p.d, p.d["supplier"], p.d["buyer"]
    consignor = f'<section><h3>CONSIGNOR / {p.L("seller")}</h3>{p.party("supplier", gst=False)}</section>'
    consignee = f'<section><h3>CONSIGNEE / {p.L("buyer")}</h3>{p.party("buyer")}</section>'
    parties = consignee + consignor if p.swap else consignor + consignee
    destination = b["city"] if b else "Counter delivery"
    route = (
        f'<div>{p.ko("lr", d["lr_no"])}</div><div>{p.ko("vehicle", d["vehicle"])}</div>'
        f'<div>{p.ko("eway", d["eway"])}</div><div>{p.kv("place_of_supply")}</div>'
        f'<div class="route-line"><b>ROUTE</b><br>{p.t(s["city"])} &nbsp;→&nbsp; {p.t(destination)}</div>'
    )
    body = f'''
    <header><div class="brand">{p.logo(54, "#153c52")}<div><div class="doc">COURIER / FREIGHT BILL</div>
      <div class="subtitle">Door-to-door cargo and logistics services</div>{p.kv("supplier_gstin")}</div></div>
      <div class="docmeta"><div><span>{p.L("title")}</span><b>ORIGINAL</b></div>
      {p.kv("invoice_no")}{p.kv("invoice_date")}{p.ko("terms", d["terms"])}</div></header>
    <div class="parties">{parties}</div><div class="route">{route}</div>
    {p.items(["sn", "desc", "hsn", "qty", "unit", "rate", "amount"], pad=18)}
    {_summary_boxes(p)}
    <div class="words-band">{p.words(sep="<br>")}</div>
    <footer><div>{p.bank()}{p.terms(2)}</div><div class="received">Received in good order<br><br>Receiver's signature</div>{p.sign()}</footer>'''
    css = '''#page{font-size:11px;padding:22px 24px;color:#15242b}header{display:grid;grid-template-columns:1.65fr 1fr;border:2px solid #153c52}.brand{display:flex;gap:12px;padding:10px;align-items:center}.doc{font-size:20px;font-weight:800;letter-spacing:.7px;color:#153c52}.subtitle{font-size:10px;margin-bottom:5px}.docmeta{border-left:2px solid #153c52;padding:8px 10px}.docmeta>div:first-child{display:flex;justify-content:space-between;color:#153c52;margin-bottom:5px}.parties{display:grid;grid-template-columns:1fr 1fr;border:1px solid #153c52;border-top:0}.parties section{padding:7px 9px}.parties section+section{border-left:1px solid #153c52}.parties h3{font-size:10px;color:#52707c;border-bottom:1px solid #b7c4ca;margin-bottom:4px}.pn{font-size:14px;font-weight:700}.route{display:grid;grid-template-columns:1fr 1.15fr 1.35fr 1.5fr;border:1px solid #153c52;border-top:0}.route>div{padding:5px 8px;border-right:1px solid #b7c4ca}.route-line{grid-column:1/-1;border-top:1px solid #b7c4ca;border-right:0!important;background:#eef3f5}.items{margin-top:9px;font-size:10.5px}.items th{background:#153c52;color:#fff;padding:4px 6px}.items td{padding:4px 6px;border-bottom:1px solid #ccd6da}.foot td{font-weight:700}.sumgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(104px,1fr));border:1px solid #153c52;margin-top:7px}.sumbox{padding:5px 8px;border-right:1px solid #b7c4ca}.sumbox span{display:block;font-size:9px;color:#52707c}.sumbox b{display:block;text-align:right;font-size:12px}.sumbox.total{background:#dfebef;color:#153c52}.sumbox.total span{color:#153c52}.words-band{border:1px solid #153c52;border-top:0;padding:7px 9px;min-height:44px}footer{display:grid;grid-template-columns:1.4fr .75fr 1fr;gap:14px;margin-top:12px;font-size:9.5px}.received{text-align:center;padding-top:8px}.sign{text-align:center;font-size:10px}.terms{margin-top:8px}'''
    return body, css, 780, 650


def pharma_batch_card(p: Page):
    d, s = p.d, p.d["supplier"]
    rows = []
    for i, it in enumerate(d["items"]):
        desc = it["desc_hi"] if p.hindi_items else it["desc"]
        disc = f'{it["disc"].normalize():f}' if it["disc"] else ""
        rows.append(
            f'<tr><td class="c">{it["sn"]}</td><td class="medicine"><b>{p.t(desc)}</b><small>HSN {it["hsn"]}</small></td>'
            f'<td class="batch"><b>{p.t(it["batch"])}</b><small>{p.L("exp")} {p.t(it["exp"])}</small></td>'
            f'<td class="r">{p.t(p.money(it["mrp"]))}</td><td class="r">{p.t(it["qty"])} {p.t(it["unit"])}</td>'
            f'<td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(disc)}</td>'
            f'<td class="r">{p.t(it["gst"].normalize())}%</td><td class="r net">{p.t(p.money(it["amount"]))}</td></tr>'
        )
        if i == len(d["items"]) // 2 - (len(d["items"]) < 2):
            rows.append(_table_note(p, 9))
    tq = sum(it["qty"] for it in d["items"])
    ta = p.money(sum(it["amount"] for it in d["items"]))
    body = f'''
    <header><div><div class="eyebrow">MEDICAL DISTRIBUTION · GST TAX INVOICE</div>{p.party("supplier", gst=False)}{p.kv("supplier_gstin")}
      <div class="dl">D.L. No. 20B-{s["phone"][1:7]} / 21B-{s["phone"][2:8]}</div></div>
      <div class="meta"><div class="title">{p.L("title")}</div>{p.kv("invoice_no")}{p.kv("invoice_date")}{p.ko("due", p.date(d["due"]))}{p.ko("po_no", d["po_no"])}</div></header>
    <div class="buyer"><div><h3>{p.L("buyer")}</h3>{p.party("buyer", contact=False)}</div><div class="pos">{p.kv("place_of_supply")}{p.ko("dc_no", d["dc_no"])}</div></div>
    <table class="medicines"><thead><tr><th>#</th><th>Medicine / HSN</th><th>{p.L("batch")} / {p.L("exp")}</th><th>{p.L("mrp")}</th><th>{p.L("qty")}</th><th>{p.L("rate")}</th><th>{p.L("disc")}</th><th>{p.L("gst")}</th><th>{p.L("amount")}</th></tr></thead>
      <tbody>{''.join(rows)}<tr class="grand"><td colspan="4">TOTAL PACKS / ITEMS</td><td class="r">{p.t(tq)}</td><td colspan="3"></td><td class="r">{p.t(ta)}</td></tr></tbody></table>
    <div class="after"><div>{p.slabs()}<div class="words">{p.words(sep="<br>")}</div></div><div>{p.totals()}</div></div>
    <footer><div>{p.bank()}</div><div>{p.terms(2)}</div>{p.sign()}</footer>'''
    css = '''#page{font-size:10.2px;padding:22px 24px;color:#192c33}header{display:grid;grid-template-columns:1.7fr 1fr;border-top:5px solid #187268;border-bottom:1px solid #187268;padding:9px 0}.eyebrow{font-size:9px;letter-spacing:1.2px;color:#187268;font-weight:700}.pn{font-size:18px;font-weight:800;margin:2px 0}.dl{font-size:9px;margin-top:3px}.meta{border-left:1px solid #a9c8c3;padding-left:14px}.title{font-size:17px;font-weight:800;color:#187268;margin-bottom:7px}.buyer{display:grid;grid-template-columns:1.7fr 1fr;background:#edf6f4;border-bottom:1px solid #187268;padding:7px 9px}.buyer h3{font-size:9px;color:#187268}.buyer .pn{font-size:12px}.pos{border-left:1px solid #b8d2ce;padding-left:12px}.medicines{margin-top:10px;table-layout:fixed}.medicines th{background:#187268;color:#fff;padding:4px 3px;font-size:8.7px}.medicines td{padding:4px 3px;border-bottom:1px solid #c8d8d5}.medicines th:nth-child(1){width:26px}.medicines th:nth-child(2){width:165px}.medicines th:nth-child(3){width:79px}.medicines th:nth-child(4){width:62px}.medicines th:nth-child(5){width:67px}.medicines th:nth-child(6){width:68px}.medicines th:nth-child(7){width:45px}.medicines th:nth-child(8){width:45px}.medicine small,.batch small{display:block;font-size:8.5px;color:#58716f;margin-top:2px}.net{font-weight:700}.grand td{border-top:1.5px solid #187268;border-bottom:1.5px solid #187268;font-weight:700}.after{display:grid;grid-template-columns:1.35fr 1fr;gap:18px;margin-top:10px}.slab{font-size:9px}.slab td,.slab th{border:1px solid #a9c8c3;padding:3px 4px;text-align:right}.words{border-top:1px solid #a9c8c3;margin-top:8px;padding-top:6px}.tot td{padding:3px 5px;border-bottom:1px solid #d8e3e1}.tot .total td{background:#187268;color:#fff;font-size:14px;font-weight:800}footer{display:grid;grid-template-columns:1fr 1.2fr 1fr;gap:14px;margin-top:16px;font-size:9px}.sign{text-align:center}.tablenote td{background:#fff8df}'''
    return body, css, 794, 1040


def service_station_counter(p: Page):
    d, s, b = p.d, p.d["supplier"], p.d["buyer"]
    customer = p.party("buyer", gst=False, contact=False, state=False) if b else '<div class="cash">CASH / COUNTER SALE</div>'
    body = f'''
    <div class="topline"><span>AUTO SUPPLY · SERVICE STATION</span><b>{p.L("title")}</b><span>ORIGINAL</span></div>
    <header>{p.logo(48, "#da6b20")}<div class="station">{p.v("supplier_name")}{_hindi_supplier(p)}<div>{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]} - {s["pin"]}</div></div>
      <div class="numbers">{p.kv("supplier_gstin")}{p.kv("invoice_no")}{p.kv("invoice_date")}</div></header>
    <div class="customer"><div><b>{p.L("buyer")}</b>{customer}{p.kv("buyer_gstin") if b else ""}</div>
      <div>{p.ko("vehicle", d["vehicle"])}{p.kv("place_of_supply")}{p.ko("terms", d["terms"])}</div></div>
    <div class="work"><div class="goods">{p.items(["sn", "desc", "qty", "unit", "rate", "amount"], foot=False)}<div class="counter-note">Please check oil, parts and quantity before leaving the counter.</div></div>
      <aside>{p.totals()}<div class="paid">PAYMENT / CHANGE<br><br></div>{p.bank()}</aside></div>
    <div class="words">{p.words(sep="<br>")}</div>
    <footer><span>{p.L("phone")} {s["phone"]}</span><span>{p.terms(1)}</span>{p.sign()}</footer>'''
    css = '''#page{font-size:10.5px;padding:18px 20px;color:#262626}.topline{display:flex;justify-content:space-between;border-top:3px solid #da6b20;border-bottom:1px solid #da6b20;padding:3px 1px;font-size:9px;letter-spacing:.6px}.topline b{font-size:12px}header{display:grid;grid-template-columns:52px 1.35fr 1fr;gap:9px;padding:9px 0;border-bottom:1px solid #999;align-items:center}.station>[data-f=supplier_name]{font-size:17px;font-weight:800;display:block}.station{font-size:9.5px}.numbers{border-left:1px solid #bbb;padding-left:10px}.customer{display:grid;grid-template-columns:1.5fr 1fr;border-bottom:1px solid #999;padding:6px 0}.customer>div+div{border-left:1px solid #ccc;padding-left:10px}.customer .pn{font-size:11px}.work{display:grid;grid-template-columns:1.5fr .9fr;gap:12px;margin-top:8px}.items{font-size:10px}.items th{background:#f3dfcf;border-top:1px solid #da6b20;border-bottom:1px solid #da6b20;padding:4px}.items td{padding:5px 4px;border-bottom:1px dotted #aaa;height:31px}.counter-note{font-size:8.5px;margin-top:7px;color:#655f5a}.tot td{padding:4px 3px;border-bottom:1px solid #ddd}.tot .total td{font-size:16px;font-weight:800;border-top:2px solid #da6b20;border-bottom:2px solid #da6b20}.paid{border:1px dashed #999;text-align:center;font-size:9px;margin:8px 0;height:43px;padding:4px}.bank{font-size:8.7px}.words{border-top:1px solid #999;border-bottom:1px solid #999;padding:6px 2px;min-height:39px}footer{display:grid;grid-template-columns:.8fr 1.4fr 1fr;gap:12px;font-size:8.5px;margin-top:8px}.sign{text-align:center}.terms{margin-top:0}.name-hi{font-size:13px}'''
    return body, css, 680, 480


def marketplace_dispatch_invoice(p: Page):
    d = p.d
    sold = f'<section><h3>{p.L("seller")}</h3>{p.party("supplier")}</section>'
    billed = f'<section><h3>{p.L("buyer")}</h3>{p.party("buyer")}</section>'
    parties = billed + sold if p.swap else sold + billed
    ship = p.party("ship", contact=False) if d["ship"] else (p.party("buyer", gst=False, contact=False) if d["buyer"] else p.t("Counter collection"))
    body = f'''
    <div class="orderbar"><div><small>MARKETPLACE ORDER</small><b>{p.t(d["po_no"])}</b></div><div><small>ORDER DATE</small><b>{p.t(p.date(d["po_date"]))}</b></div>
      <div><small>FULFILMENT</small><b>SELLER DISPATCH</b></div><div class="doc">{p.L("title")}</div></div>
    <div class="document">{p.kv("invoice_no")}{p.kv("invoice_date")}{p.ko("dc_no", d["dc_no"])}{p.ko("due", p.date(d["due"]))}</div>
    <div class="parties">{parties}</div>
    <div class="shipment"><div><h3>{p.L("ship")}</h3>{ship}</div><div><h3>DELIVERY / TAX DETAILS</h3>{p.kv("place_of_supply")}{p.ko("eway", d["eway"])}<div>Package count: {len(d["items"])}</div></div></div>
    {p.items(["sn", "desc", "hsn", "qty", "rate", "disc", "gst", "amount"], pad=12)}
    <div class="bottom"><div class="returns"><b>RETURNS &amp; BUYER SUPPORT</b><p>Report a wrong, damaged or missing item to the seller within the marketplace return window. Keep the dispatch label available.</p>{p.words(sep="<br>")}{p.terms(1)}</div><div>{p.totals()}</div></div>
    <footer><div>{p.bank()}</div><div class="market-note">For order support, quote the marketplace order number and this seller invoice number.</div>{p.sign()}</footer>'''
    css = '''#page{font-size:11px;padding:26px 30px;color:#252a32}.orderbar{display:grid;grid-template-columns:1.3fr 1fr 1fr 1.1fr;background:#202b45;color:#fff}.orderbar>div{padding:9px 11px;border-right:1px solid #65708a}.orderbar small{display:block;font-size:8px;color:#bac5df;letter-spacing:.8px}.orderbar b{display:block;margin-top:3px}.orderbar .kv{color:#fff}.doc{font-size:16px;font-weight:800;align-self:center;text-align:right}.document{display:grid;grid-template-columns:repeat(4,1fr);border:1px solid #202b45;border-top:0}.document>.kv{padding:6px 9px;border-right:1px solid #ccd1dc}.parties{display:grid;grid-template-columns:1fr 1fr;margin-top:12px;border:1px solid #ccd1dc}.parties section{padding:8px 10px}.parties section+section{border-left:1px solid #ccd1dc}.parties h3,.shipment h3{font-size:9px;color:#53617e;text-transform:uppercase;border-bottom:2px solid #53617e;padding-bottom:2px;margin-bottom:4px}.pn{font-size:13px;font-weight:700}.shipment{display:grid;grid-template-columns:1.4fr 1fr;background:#f0f2f7;border:1px solid #ccd1dc;border-top:0}.shipment>div{padding:7px 10px}.shipment>div+div{border-left:1px solid #ccd1dc}.items{margin-top:12px}.items th{background:#53617e;color:#fff;padding:5px 6px}.items td{padding:5px 6px;border-bottom:1px solid #d9dde5}.foot td{font-weight:700}.bottom{display:grid;grid-template-columns:1.2fr 1fr;gap:22px;margin-top:10px}.returns{border:1px solid #ccd1dc;padding:9px;font-size:9.5px}.returns p{margin:5px 0 12px}.returns .words{font-size:11px;border-top:1px solid #ccd1dc;padding-top:7px}.tot td{padding:4px 6px;border-bottom:1px solid #e0e3e9}.tot .total td{background:#202b45;color:#fff;font-size:16px;font-weight:800}footer{display:grid;grid-template-columns:1fr 1.3fr 1fr;gap:15px;border-top:1px solid #53617e;margin-top:14px;padding-top:8px;font-size:9px}.market-note{color:#5b6372}.sign{text-align:center}'''
    return body, css, 794, 1040


def jobwork_measurement_bill(p: Page):
    d = p.d
    supplier = f'<section><h3>JOB WORKER / {p.L("seller")}</h3>{p.party("supplier")}</section>'
    buyer = f'<section><h3>MANUFACTURER / {p.L("buyer")}</h3>{p.party("buyer")}</section>'
    refs = f'''<section><h3>WORK ORDER &amp; DOCUMENT</h3>{p.kv("invoice_no")}{p.kv("invoice_date")}{p.ko("po_no", d["po_no"])}{p.ko("po_date", p.date(d["po_date"]))}{p.ko("dc_no", d["dc_no"])}{p.kv("place_of_supply")}</section>'''
    parties = buyer + supplier + refs if p.swap else supplier + buyer + refs
    rows = []
    for i, it in enumerate(d["items"]):
        desc = it["desc_hi"] if p.hindi_items else it["desc"]
        rows.append(
            f'<tr><td>{it["sn"]}</td><td class="particular"><b>{p.t(desc)}</b><small>Job / lot ref. {p.t(it["batch"])}</small></td><td>{it["hsn"]}</td>'
            f'<td>{p.t(it["unit"])}</td><td class="r">{p.t(it["qty"])}</td><td class="r"><b>{p.t(p.money(it["rate"]))}</b><small>GST {it["gst"].normalize()}%</small></td>'
            f'<td class="r amount">{p.t(p.money(it["amount"]))}</td></tr>'
        )
        if i == len(d["items"]) // 2 - (len(d["items"]) < 2):
            rows.append(_table_note(p, 7))
    body = f'''
    <header><div><div class="doc">JOB WORK / MEASUREMENT BILL</div><div>Work executed against customer order · {p.L("title")}</div></div><div class="stamp">CERTIFIED MEASUREMENT<br>PAGE 1 / 1</div></header>
    <div class="parties">{parties}</div>
    <table class="works"><thead><tr><th>{p.L("sn")}</th><th>WORK PARTICULARS / LOT</th><th>{p.L("hsn")}</th><th>{p.L("unit")}</th><th>{p.L("qty")}</th><th>{p.L("rate")}</th><th>{p.L("amount")}</th></tr></thead>
      <tbody>{''.join(rows)}<tr class="blank"><td colspan="7"></td></tr></tbody></table>
    <div class="taxarea"><div><h3>RATE-WISE TAX ABSTRACT</h3>{p.slabs()}</div><div>{p.totals()}</div></div>
    <div class="words">{p.words(sep="<br>")}</div>
    <footer><div>{p.bank()}</div><div>{p.terms(2)}</div><div class="cert">Measurements checked and work received<br><br>Customer's signature</div>{p.sign()}</footer>'''
    css = '''#page{font-size:10.5px;padding:22px 26px;color:#20262c}header{display:flex;justify-content:space-between;align-items:center;border-bottom:3px double #38505c;padding-bottom:7px}.doc{font-size:21px;font-weight:800;color:#38505c;letter-spacing:.5px}.stamp{border:1px solid #38505c;padding:5px 9px;text-align:center;font-size:8.5px}.parties{display:grid;grid-template-columns:1fr 1fr 1.1fr;border:1px solid #38505c;border-top:0}.parties section{padding:6px 8px;border-right:1px solid #91a0a8}.parties h3,.taxarea h3{font-size:8.5px;color:#38505c;border-bottom:1px solid #91a0a8;margin-bottom:4px}.pn{font-size:12px;font-weight:700}.works{margin-top:9px;table-layout:fixed}.works th{background:#dfe6e9;border:1px solid #38505c;padding:4px 5px}.works td{border-left:1px solid #6f7e85;border-bottom:1px solid #b7c0c5;padding:4px 5px}.works td:last-child,.works th:last-child{border-right:1px solid #6f7e85}.works th:nth-child(1){width:35px}.works th:nth-child(2){width:285px}.works th:nth-child(3){width:85px}.works th:nth-child(4){width:58px}.works th:nth-child(5){width:65px}.works th:nth-child(6){width:100px}.particular small,.works td small{display:block;font-size:8.5px;color:#5d6a71;margin-top:2px}.amount{font-weight:700}.blank td{height:28px}.taxarea{display:grid;grid-template-columns:1.35fr 1fr;gap:18px;margin-top:8px}.slab td,.slab th{border:1px solid #91a0a8;padding:3px 5px;text-align:right}.tot td{padding:3px 5px;border-bottom:1px solid #b7c0c5}.tot .total td{font-size:15px;font-weight:800;background:#dfe6e9;color:#20262c}.words{border-top:1px solid #38505c;border-bottom:1px solid #38505c;padding:6px;margin-top:8px;min-height:39px}footer{display:grid;grid-template-columns:1fr 1.2fr .9fr 1fr;gap:15px;font-size:8.7px;margin-top:10px}.cert{text-align:center}.sign{text-align:center}.tablenote td{background:#fff8df}'''
    return body, css, 960, 680


def caterer_event_statement(p: Page):
    d, s = p.d, p.d["supplier"]
    venue = p.t("Same as billing address")
    if d["ship"]:
        sh = d["ship"]
        venue = f'{p.t(sh["line1"])}<br>{p.t(sh["line2"])}, {p.t(sh["city"])} - {p.t(sh["pin"])}'
    body = f'''
    <header><div class="seller"><h3>{p.L("seller")}</h3>{p.party("supplier")}</div><div class="eventdoc"><div>HOTEL / CATERING</div><b>{p.L("title")}</b><span>Food &amp; event services</span></div>
      <div class="meta">{p.kv("invoice_no")}{p.kv("invoice_date")}{p.ko("due", p.date(d["due"]))}</div></header>
    <div class="event"><div><h3>{p.L("buyer")}</h3>{p.party("buyer", contact=False, state=False)}</div><div><h3>VENUE / {p.L("ship")}</h3>{venue}</div>
      <div><h3>SERVICE &amp; TAX DETAILS</h3>{p.kv("place_of_supply")}{p.ko("po_no", d["po_no"])}<div>Service category: Food / catering</div></div></div>
    <div class="menu-title">FUNCTION / ORDER PARTICULARS</div>
    {p.items(["sn", "desc", "hsn", "qty", "unit", "rate", "amount"], pad=20)}
    <div class="words">{p.words(sep="<br>")}</div>{_summary_boxes(p)}
    <footer><div>{p.bank()}</div><div><b>EVENT NOTES</b><br>Please confirm service quantities and venue details before the function. {p.terms(2)}</div>{p.sign()}</footer>'''
    css = '''#page{font-size:11px;padding:28px 32px;color:#312923}header{display:grid;grid-template-columns:1.35fr 1fr 1fr;border-top:4px solid #7d4930;border-bottom:1px solid #7d4930;padding:9px 0}.seller h3,.event h3{font-size:8.5px;color:#7d4930;letter-spacing:.7px;border-bottom:1px solid #d8c4b8;margin-bottom:4px}.pn{font-size:13px;font-weight:700}.eventdoc{text-align:center;border-left:1px solid #d8c4b8;border-right:1px solid #d8c4b8;color:#7d4930;padding:3px 9px}.eventdoc div{font-size:9px;letter-spacing:1.5px}.eventdoc b{display:block;font-size:17px;margin:3px 0}.eventdoc span{font-size:9px}.meta{padding-left:12px}.event{display:grid;grid-template-columns:1.1fr 1fr 1.15fr;background:#faf4ef;border-bottom:1px solid #7d4930}.event>div{padding:7px 9px;border-right:1px solid #d8c4b8}.event .pn{font-size:12px}.menu-title{font-size:9px;letter-spacing:1.2px;color:#7d4930;font-weight:700;margin:11px 0 4px}.items th{background:#7d4930;color:#fff;padding:5px 6px;font-weight:400}.items td{padding:5px 6px;border-bottom:1px solid #e1d4cc}.foot td{font-weight:700}.words{padding:8px 4px;border-bottom:1px solid #7d4930;min-height:43px}.sumgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));border-bottom:1px solid #7d4930}.sumbox{padding:6px 8px;border-right:1px solid #d8c4b8}.sumbox span{display:block;font-size:8.5px;color:#7d6253}.sumbox b{display:block;text-align:right;font-size:12px}.sumbox.total{background:#7d4930;color:#fff}.sumbox.total span{color:#fff}footer{display:grid;grid-template-columns:1fr 1.35fr 1fr;gap:18px;margin-top:14px;font-size:9px}.terms{margin-top:5px}.sign{text-align:center}'''
    return body, css, 794, 950


def produce_weighment_note(p: Page):
    d, s, b = p.d, p.d["supplier"], p.d["buyer"]
    total_qty = sum(it["qty"] for it in d["items"])
    buyer = p.party("buyer", contact=False) if b else '<div class="cash">नकद बिक्री / CASH SALE</div>'
    body = f'''
    <header><div class="docno">{p.kv("invoice_no")}{p.kv("invoice_date")}</div><div class="firm"><div class="dev">थोक माल · उठाव बीजक</div>
      <div class="name-hi" data-also="supplier_name">{esc(s["name_hi"])}</div><div class="pn">{p.v("supplier_name")}</div>
      <div>{esc(s["line1"])}, {esc(s["line2"])}, {esc(s["city"])}</div></div><div class="taxid"><b>{p.L("title")}</b>{p.kv("supplier_gstin")}<div>{p.L("phone")} {s["phone"]}</div></div></header>
    <div class="buyer"><div><h3>{p.L("buyer")}</h3>{buyer}</div><div>{p.kv("place_of_supply")}{p.ko("vehicle", d["vehicle"])}{p.ko("lr", d["lr_no"])}</div></div>
    <div class="weigh"><span>कुल मात्रा / TOTAL QUANTITY <b>{p.t(total_qty)}</b></span><span>LOTS <b>{len(d["items"])}</b></span><span>WEIGHMENT VERIFIED AT DISPATCH</span></div>
    {p.items(["sn", "desc", "qty", "unit", "rate", "gst", "amount"], pad=14)}
    <div class="after"><div>{p.slabs()}</div><div>{p.totals()}</div></div>
    <div class="words">{p.words(sep="<br>")}</div>
    <footer><div>{p.bank()}</div><div>{p.terms(2)}</div>{p.sign()}</footer>'''
    css = '''#page{font-size:11.5px;padding:22px 26px;color:#263124;background:#fffefa}header{display:grid;grid-template-columns:1fr 1.55fr 1fr;border:2px solid #4e6c3f;padding:7px 9px;align-items:start}.docno{border-right:1px solid #a8b79e;padding-right:10px}.firm{text-align:center;padding:0 10px}.dev{font-size:12px;color:#4e6c3f;font-weight:700}.name-hi{font-size:20px;font-weight:700}.pn{font-size:12px;font-weight:700}.firm>div:last-child{font-size:9.5px}.taxid{border-left:1px solid #a8b79e;padding-left:10px}.taxid>b{display:block;color:#4e6c3f;margin-bottom:5px}.buyer{display:grid;grid-template-columns:1.6fr 1fr;border:1px solid #4e6c3f;border-top:0}.buyer>div{padding:6px 8px}.buyer>div+div{border-left:1px solid #a8b79e}.buyer h3{font-size:10px;color:#4e6c3f;border-bottom:1px solid #a8b79e}.buyer .pn{font-size:12px}.weigh{display:flex;justify-content:space-between;gap:8px;background:#e9efdf;border:1px solid #4e6c3f;border-top:0;padding:5px 9px;font-size:9.5px}.items{margin-top:9px}.items th{background:#4e6c3f;color:#fff;padding:5px 6px}.items td{padding:5px 6px;border-bottom:1px solid #c8d1bd}.items tr:nth-child(even) td{background:#f3f6ee}.foot td{font-weight:700}.after{display:grid;grid-template-columns:1.3fr 1fr;gap:16px;margin-top:9px}.slab td,.slab th{border:1px solid #a8b79e;padding:3px 4px;text-align:right;font-size:10px}.tot td{padding:4px 5px;border-bottom:1px solid #c8d1bd}.tot .total td{font-size:16px;font-weight:800;background:#e9efdf;color:#263124}.words{border-top:1px solid #4e6c3f;border-bottom:1px solid #4e6c3f;margin-top:8px;padding:7px 3px;min-height:42px}footer{display:grid;grid-template-columns:1fr 1.2fr 1fr;gap:15px;font-size:9px;margin-top:10px}.sign{text-align:center}'''
    return body, css, 720, 800


def computer_serial_sidebar(p: Page):
    d, s = p.d, p.d["supplier"]
    rows = []
    for i, it in enumerate(d["items"]):
        desc = it["desc_hi"] if p.hindi_items else it["desc"]
        rows.append(
            f'<tr><td class="product"><b>{p.t(desc)}</b><small>HSN {it["hsn"]} · GST {it["gst"].normalize()}%</small></td>'
            f'<td class="serial">{p.t(it["batch"])}</td><td class="r">{p.t(it["qty"])}<small>{p.t(it["unit"])}</small></td>'
            f'<td class="r">{p.t(p.money(it["rate"]))}</td><td class="r value">{p.t(p.money(it["amount"]))}</td></tr>'
        )
        if i == len(d["items"]) // 2 - (len(d["items"]) < 2):
            rows.append(_table_note(p, 5))
    body = f'''<div class="shell"><aside><div class="seller-label">{p.L("seller")}</div>{p.logo(58, "#176b87")}{p.party("supplier")}
      <div class="sidebank">{p.bank()}</div><div class="sideterms">{p.terms(2)}</div><div class="support">SUPPORT<br>{s["email"]}<br>{s["web"]}</div></aside>
    <main><div class="title"><div><small>COMPUTER &amp; ELECTRONICS</small><b>{p.L("title")}</b></div><span>ORIGINAL FOR CUSTOMER</span></div>
      <div class="meta">{p.kv("invoice_no")}{p.kv("invoice_date")}{p.ko("po_no", d["po_no"])}{p.ko("due", p.date(d["due"]))}</div>
      <div class="buyer"><div><h3>{p.L("buyer")}</h3>{p.party("buyer", contact=False)}</div><div>{p.kv("place_of_supply")}{p.ko("dc_no", d["dc_no"])}</div></div>
      <table class="assets"><thead><tr><th>ITEM / HSN / TAX</th><th>SERIAL / ASSET NO.</th><th>{p.L("qty")}</th><th>{p.L("rate")}</th><th>{p.L("amount")}</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
      <div class="serial-note">Serial / asset numbers are recorded from the supplied item labels. Verify them at delivery.</div>
      {p.totals()}<div class="words">{p.words(sep="<br>")}</div><div class="signrow"><span>Customer received the listed serial numbers</span>{p.sign()}</div>
    </main></div>'''
    css = '''#page{font-size:10.5px;padding:0;color:#1d3038}.shell{display:flex;align-items:stretch;min-height:1010px}aside{width:205px;flex:0 0 205px;background:#e8f2f4;border-right:3px solid #176b87;padding:24px 18px}.seller-label{font-size:9px;letter-spacing:1px;color:#176b87;font-weight:700;margin-bottom:12px}aside .pn{font-size:17px;font-weight:800;margin-top:10px}.sidebank{border-top:1px solid #9ab8c1;margin-top:18px;padding-top:10px;font-size:9px}.sideterms{font-size:8.5px;margin-top:14px}.support{border-top:1px solid #9ab8c1;margin-top:18px;padding-top:9px;font-size:8.5px;word-break:break-word}main{flex:1;min-width:0;padding:24px 22px}.title{display:flex;justify-content:space-between;align-items:end;border-bottom:2px solid #176b87;padding-bottom:7px}.title small{display:block;font-size:8px;color:#176b87;letter-spacing:.8px}.title b{display:block;font-size:22px;color:#176b87}.title>span{font-size:8px}.meta{display:grid;grid-template-columns:1fr 1fr;gap:0 14px;margin:9px 0}.buyer{display:grid;grid-template-columns:1.25fr 1fr;background:#f2f6f7;border:1px solid #b4c8ce}.buyer>div{padding:7px 8px}.buyer>div+div{border-left:1px solid #b4c8ce}.buyer h3{font-size:8.5px;color:#176b87;border-bottom:1px solid #b4c8ce;margin-bottom:3px}.buyer .pn{font-size:11px}.assets{margin-top:11px;table-layout:fixed}.assets th{background:#176b87;color:#fff;padding:5px 4px;font-size:8.5px}.assets td{padding:5px 4px;border-bottom:1px solid #c2d2d7}.assets th:nth-child(1){width:175px}.assets th:nth-child(2){width:88px}.assets th:nth-child(3){width:45px}.assets th:nth-child(4){width:82px}.product small,.assets td small{display:block;font-size:8px;color:#5a737c;margin-top:2px}.serial{font-family:monospace;font-size:9.5px;word-break:break-all}.value{font-weight:700}.serial-note{font-size:8px;margin:5px 0 10px;color:#5a737c}.tot{width:100%;margin-top:6px}.tot td{padding:4px 6px;border-bottom:1px solid #d2dfe2}.tot td:first-child{width:64%;text-align:right}.tot .total td{background:#176b87;color:#fff;font-size:14px;font-weight:800}.words{border-top:1px solid #176b87;border-bottom:1px solid #176b87;margin-top:9px;padding:7px 2px;min-height:44px}.signrow{display:flex;justify-content:space-between;gap:12px;font-size:8px;margin-top:10px;align-items:end}.sign{text-align:center}.tablenote td{background:#fff8df}'''
    return body, css, 794, 1050


FAMILIES = {
    "courier_docket_invoice": F(courier_docket_invoice, "test", ["transport"], ["Barlow", "Archivo Narrow", "Roboto Condensed"], n=(1, 4), line_tax=True),
    "pharma_batch_card": F(pharma_batch_card, "test", ["pharma"], ["Arimo", "Carlito", "Roboto Condensed"], n=(4, 8), line_tax=True),
    "service_station_counter": F(service_station_counter, "test", ["auto"], ["Barlow", "Oswald", "Arimo"], n=(2, 5), b2c=0.25),
    "marketplace_dispatch_invoice": F(marketplace_dispatch_invoice, "test", ["hardware", "electronics", "grocery", "stationery", "garment"], ["Inter", "Work Sans", "Source Sans 3"], n=(2, 6), b2c=0.15),
    "jobwork_measurement_bill": F(jobwork_measurement_bill, "test", ["hardware", "service"], ["IBM Plex Sans", "Arimo", "Carlito"], n=(2, 6)),
    "caterer_event_statement": F(caterer_event_statement, "test", ["food"], ["PT Serif", "Source Sans 3", "Merriweather"], n=(3, 8), b2c=0.15),
    "produce_weighment_note": F(produce_weighment_note, "test", ["grocery"], ["Mukta", "Hind", "Noto Sans Devanagari"], lang="bi", n=(2, 6), b2c=0.10),
    "computer_serial_sidebar": F(computer_serial_sidebar, "test", ["electronics"], ["IBM Plex Sans", "Roboto", "Noto Sans"], n=(2, 5)),
}

HAND_OK = (
    "courier_docket_invoice",
    "service_station_counter",
    "jobwork_measurement_bill",
    "produce_weighment_note",
)

SWAPS = (
    "courier_docket_invoice",
    "marketplace_dispatch_invoice",
    "jobwork_measurement_bill",
)

__all__ = ["FAMILIES", "HAND_OK", "SWAPS"]
