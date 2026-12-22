"""Twenty bill layouts. Each takes a layout.Page and returns (body html, css, width in css px, minimum height)."""
from __future__ import annotations

from .layout import Page, esc

SANS = ["Arimo", "Carlito", "Roboto", "Open Sans", "Noto Sans", "Source Sans 3"]
SERIF = ["Tinos", "PT Serif", "Crimson Text", "Merriweather"]


def _lr(R, cls=""):
    return "".join(f'<div class="ln {c} {cls}"><span>{a}</span><span>{b}</span></div>' for c, a, b in R)


# ---- fit ----------------------------------------------------------------------------------------------------
def tally_grid(p: Page):
    d = p.d
    who = [f'<div class="b">{p.party("supplier")}</div>']
    if d["ship"]:
        who.append(f'<div class="b"><small>{p.L("ship")}</small>{p.party("ship")}</div>')
    who.append(f'<div class="b"><small>{p.L("buyer")}</small>{p.party("buyer")}{p.kv("place_of_supply")}</div>')
    if p.swap:
        who = who[1:] + [f'<div class="b"><small>{p.L("seller")}</small>{p.party("supplier")}</div>']
    cell = lambda a, b: f'<tr><td>{a}</td><td>{b}</td></tr>'
    two = lambda k, x: f'<small>{p.L(k)}</small><br><b>{p.t(x)}</b>'
    fv = lambda f: f'<small>{p.L(f)}</small><br><b>{p.v(f)}</b>' if p.shown(f) else ""
    right = "<table class='g'>" + cell(fv("invoice_no"), fv("invoice_date")) + cell(two("dc_no", d["dc_no"]), two("terms", d["terms"])) + \
        cell(two("po_no", d["po_no"]), two("po_date", p.date(d["po_date"]))) + cell(two("eway", d["eway"]), two("vehicle", d["vehicle"])) + cell("<small>Terms of Delivery</small>", "") + "</table>"
    body = f'''<div class="c h">{p.L("title")}</div><div class="fr"><div class="top"><div class="w">{"".join(who)}</div><div class="w2">{right}</div></div>
    {p.items(["sn", "desc", "hsn", "gst", "qty", "rate", "unit", "disc", "amount"], pad=60)}{p.totals()}
    <div class="b">{p.words(sep="<br>")}</div>{p.slabs()}<div class="top"><div class="w" style="padding:4px">{p.terms(3)}</div><div class="w2" style="padding:4px">{p.bank()}{p.sign()}</div></div></div>
    <div class="c" style="font-size:9px;padding-top:4px">This is a Computer Generated Invoice</div>'''
    css = '''#page{font-size:11.5px;padding:26px 30px}.h{font-weight:700;font-size:13px;padding-bottom:4px}.fr{border:1px solid #000}.top{display:flex}.w{width:50%;border-right:1px solid #000}.w2{width:50%}
    .b{padding:4px 5px;border-bottom:1px solid #000}.pn{font-weight:700;font-size:13px}.g td{border:1px solid #000;height:33px;padding:2px 5px;width:50%}.g tr:first-child td{border-top:0}.g td:last-child{border-right:0}.g td:first-child{border-left:0}
    small{font-size:10px}.items td,.items th{border-left:1px solid #000;padding:2px 5px}.items td:first-child,.items th:first-child{border-left:0}.items th{border-bottom:1px solid #000;font-weight:400;text-align:center}.items .c-desc{font-weight:700;width:34%}
    .foot td{border-top:1px solid #000}.tot{border-top:1px solid #000;border-bottom:1px solid #000}.tot td{padding:1px 5px}.tot td:first-child{text-align:right;width:82%;font-style:italic}.tot .total td{border-top:1px solid #000;font-weight:700;font-size:13px;font-style:normal}.words{font-weight:700}.words .l{font-weight:400}
    .slab td,.slab th{border:1px solid #000;padding:2px 5px;text-align:right;font-weight:400}.slab{margin-top:-1px}.sign{text-align:right}'''
    return body, css, 794, 1123


def thermal_80mm(p: Page):
    d = p.d
    rows = "".join(f'<tr><td colspan="4">{p.t(it["desc_hi"] if p.hindi_items else it["desc"])}</td></tr><tr class="s"><td>{it["hsn"]}</td><td class="r">{p.t(it["qty"])}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
                   + (f'<tr><td colspan="4">{p.note_html("table")}</td></tr>' if i == 0 else "") for i, it in enumerate(d["items"]))
    s = d["supplier"]
    cust = f'<div>{p.L("buyer")} {p.t(d["buyer"]["name"])}</div>{p.kv("buyer_gstin", sep=": ")}{p.kv("place_of_supply", sep=": ")}<hr>' if d["buyer"] else ""
    body = f'''<div class="c"><div class="pn">{p.v("supplier_name")}</div>{f'<div data-also="supplier_name">{esc(s["name_hi"])}</div>' if p.lang != "en" else ""}<div>{esc(s["line1"])}</div><div>{esc(s["line2"])}, {s["city"]}</div><div>{p.L("phone")} {s["phone"]}</div>{p.kv("supplier_gstin", sep=": ")}</div>
    <hr><div class="c">{p.L("title")}</div><hr>{p.kv("invoice_no", sep=": ")}<div class="row">{p.kv("invoice_date", sep=": ")}<span>{10 + p.sig % 10}:{10 + p.sig % 49}</span></div><hr>{cust}
    <table><tr class="s"><td>HSN</td><td class="r">{p.L("qty")}</td><td class="r">{p.L("rate")}</td><td class="r">{p.L("amount")}</td></tr>{rows}</table><hr>{_lr(p.rows())}<hr>{p.words(sep=": ")}
    <div class="c" style="margin-top:8px">{p.term_pick[0]}<br>THANK YOU VISIT AGAIN</div>{p.note_html("far")}'''
    css = '''#page{font-size:11px;padding:14px 12px;line-height:1.35}.pn{font-size:15px;font-weight:700}hr{border:0;border-top:1px dashed #111;margin:4px 0}.ln{display:flex;justify-content:space-between}.total{font-size:15px;font-weight:700;border-top:1px dashed #111;border-bottom:1px dashed #111;margin:3px 0;padding:2px 0}.note{max-width:270px}'''
    return body, css, 302, 0


def letterhead_serif(p: Page):
    d = p.d
    col = ["#7a1f1f", "#1d3f72", "#2c5a3a", "#5a3b7a"][p.sig % 4]
    s = d["supplier"]
    head = f'''<div class="hd"><div>{p.logo(58, col)}</div><div class="c" style="flex:1"><div class="pn">{p.v("supplier_name")}</div>{f'<div data-also="supplier_name">{esc(s["name_hi"])}</div>' if p.lang != "en" else ""}<div>{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]} - {s["pin"]}</div><div>{p.L("phone")} {s["landline"]}, {s["phone"]} &nbsp; {s["email"]}</div></div></div>'''
    meta = f'<div class="mt">{p.kv("invoice_no")}{p.kv("invoice_date")}{p.ko("po_no", d["po_no"])}{p.ko("po_date", p.date(d["po_date"]))}{p.ko("due", p.date(d["due"]))}</div>'
    to = f'<div class="to"><i>{p.L("buyer")}</i>{p.party("buyer")}{p.kv("place_of_supply")}</div>'
    body = f'''{head}<div class="row gs"><div>{p.kv("supplier_gstin")}</div><div>PAN : {s["pan"]}</div><div>{p.L("state")} : {s["state_name"]}</div></div><div class="c ti">{p.L("title")}</div>
    <div class="row">{(meta + to) if p.swap else (to + meta)}</div>{p.items(["sn", "desc", "hsn", "qty", "unit", "rate", "gst", "amount"], pad=20)}
    <div class="row"><div style="flex:1">{p.words()}<br>{p.bank()}</div>{p.totals()}</div><div class="row" style="margin-top:26px"><div style="flex:1">{p.terms()}</div>{p.sign()}</div>'''
    css = f'''#page{{font-size:13px;padding:34px 44px}}.hd{{display:flex;align-items:center;border-bottom:3px double {col};padding-bottom:8px;color:{col}}}.pn{{font-size:26px;font-weight:700;letter-spacing:.5px}}.to .pn{{font-size:14px}}.gs{{font-size:12px;padding:4px 0;border-bottom:1px solid {col}}}
    .ti{{font-size:16px;letter-spacing:3px;margin:12px 0;color:{col};font-weight:700}}.to{{width:52%}}.items{{margin:14px 0}}.items th{{background:{col};color:#fff;padding:5px 6px;font-weight:400}}.items td{{padding:4px 6px;border-bottom:1px solid #ccc}}.tot{{width:300px}}.tot td{{padding:3px 6px}}.tot .total td{{border-top:2px solid {col};border-bottom:2px solid {col};font-weight:700;font-size:15px}}.terms{{font-size:11px;color:#444}}.sign{{text-align:center}}'''
    return body, css, 794, 1123


def _billbook(p: Page, tint, ink, landscape=False):
    d = p.d
    s = d["supplier"]
    blank = max(0, 11 - len(d["items"]))
    it = p.items(["sn", "desc", "hsn", "qty", "rate", "amount"], pad=0, foot=False)
    it = it.replace("</tbody>", ("<tr>" + "<td>&nbsp;</td>" * 6 + "</tr>") * blank + "</tbody>")
    line = lambda a, b, w="100%": f'<div class="dl" style="width:{w}"><span class="l">{a}</span><span class="dots">{b}</span></div>'
    fl = lambda f, w="100%", lab=None: line(p.L(lab or ("gstin" if f.endswith("gstin") else f)), p.v(f), w) if p.shown(f) else ""
    b = d["buyer"]
    body = f'''<div class="bx"><div class="row sm"><span>{p.kv("supplier_gstin", plain=True)}</span><b>{p.L("title")}</b><span>{p.L("phone")} {s["phone"]}</span></div>
    <div class="c"><div class="pn">{p.v("supplier_name", plain=True)}</div>{f'<div data-also="supplier_name" class="hi">{esc(s["name_hi"])}</div>' if p.lang != "en" else ""}<div class="ad">{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]} - {s["pin"]}</div></div>
    <div class="row">{fl("invoice_no", "46%")}{fl("invoice_date", "46%")}</div>{line(p.L("buyer"), p.t(b["name"]) if b else p.t("Cash"))}{line("Address", p.t(b["line2"] + ", " + b["city"]) if b else "")}
    <div class="row">{fl("buyer_gstin", "56%")}{fl("place_of_supply", "42%")}</div>{it}
    <div class="top"><div class="lw">{fl("amount_in_words")}<div class="sm">{p.bank()}</div></div><div class="rt">{p.totals()}</div></div><div class="row sm" style="padding:6px"><div>{p.terms(2)}</div>{p.sign()}</div></div>'''
    css = f'''#page{{font-size:13px;padding:22px;background:{tint};color:{ink}}}.bx{{border:2px solid {ink};border-radius:8px;padding:8px 0 0}}.sm{{font-size:11px;padding:0 10px}}.pn{{font-size:27px;font-weight:700;line-height:1.25}}.hi{{font-size:17px}}.ad{{font-size:12px;border-bottom:1px solid {ink};padding-bottom:5px;margin-bottom:8px}}
    .row{{padding:0 10px}}.dl{{display:flex;flex-wrap:wrap;align-items:flex-end;padding:3px 10px;gap:6px}}.row .dl{{padding:3px 0}}.dots{{flex:1 1 130px;border-bottom:1px dotted {ink};min-height:23px}}.l{{white-space:nowrap}}.items{{margin-top:8px;border-top:1.5px solid {ink}}}.items th{{border-bottom:1.5px solid {ink};padding:4px 6px;font-size:12px}}.items td{{border-right:1px solid {ink};height:27px;padding:3px 6px 0;border-bottom:1px solid {ink}33}}.items th{{border-right:1px solid {ink}}}
    .top{{display:flex;border-top:1.5px solid {ink}}}.lw{{flex:1;border-right:1px solid {ink};padding-top:6px}}.lw .dl{{flex-wrap:wrap}}.rt{{width:44%}}.tot td{{border-bottom:1px solid {ink};padding:3px 8px;height:25px}}.tot .total{{font-weight:700;font-size:15px}}.tot td+td{{border-left:1px solid {ink}}}.sign{{text-align:center}}'''
    return body, css, 700, 940


def billbook_ruled(p: Page):
    return _billbook(p, ["#fdfcf4", "#f7fbf2", "#fff8f0"][p.sig % 3], ["#8a1c1c", "#1c3a7a", "#20602f"][p.sig % 3])


def bilingual_trader(p: Page):
    d = p.d
    s = d["supplier"]
    box = lambda t, x: f'<div class="q"><div class="qt">{t}</div>{x}</div>'
    a, b = box(p.L("seller"), p.party("supplier")), box(p.L("buyer"), p.party("buyer") + p.kv("place_of_supply"))
    body = f'''<div class="c"><div class="hi">{esc(s["name_hi"])}</div><div class="sub">{esc(FORM_LINE[p.sig % len(FORM_LINE)])}</div><div class="ti">{p.L("title")}</div></div>
    <div class="row m">{p.kv("invoice_no")}{p.kv("invoice_date")}{p.ko("dc_no", d["dc_no"])}</div><div class="two">{b + a if p.swap else a + b}</div>
    {p.items(["sn", "desc", "hsn", "qty", "unit", "rate", "amount"], pad=30)}<div class="two"><div class="q">{p.words()}{p.slabs()}{p.bank()}</div><div class="q" style="padding:0">{p.totals()}</div></div><div class="row"><div>{p.terms()}</div>{p.sign()}</div>'''
    css = '''#page{font-size:12.5px;padding:28px}.hi{font-size:25px;font-weight:700;color:#a3230f}.sub{font-size:12px}.ti{display:inline-block;background:#a3230f;color:#fff;padding:2px 16px;border-radius:10px;margin:6px}.m{border:1px solid #a3230f;padding:5px 8px;margin-bottom:6px}
    .two{display:grid;grid-template-columns:1fr 1fr;border:1px solid #a3230f}.q{padding:0 8px 6px;border-right:1px solid #a3230f}.q:last-child{border:0}.qt{background:#fbe9e4;margin:0 -8px 4px;padding:2px 8px;font-weight:700}.pn{font-weight:700;font-size:14px}.items{margin:8px 0}.items td,.items th{border:1px solid #a3230f;padding:4px 6px}.items th{background:#fbe9e4}
    .tot td{padding:4px 8px;border-bottom:1px solid #e0b4aa}.tot .total{background:#fbe9e4;font-weight:700;font-size:15px}.slab td,.slab th{border:1px solid #ddd;font-size:10.5px;padding:2px 4px}.slab,.bank{margin-top:8px}.sign{text-align:center;padding-top:14px}.terms{padding-top:14px;font-size:11px}'''
    return body, css, 794, 1123


FORM_LINE = ["थोक एवं फुटकर विक्रेता | Wholesale & Retail", "उचित दाम - उत्तम माल", "सभी प्रकार का सामान उचित दर पर मिलता है", "|| शुभ लाभ ||"]


# ---- calibrate ----------------------------------------------------------------------------------------------
def einvoice_portal(p: Page):
    d = p.d
    R = p.rows()
    kv3 = f'''<table class="k"><tr><td>{p.kv("invoice_no") or "&nbsp;"}</td><td>Category : B2B</td><td>IRN : <span class="irn">{d["irn"]}</span></td></tr><tr><td>{p.kv("invoice_date") or "&nbsp;"}</td><td>{p.kv("place_of_supply") or "&nbsp;"}</td><td>Ack No. : {d["ack_no"]}</td></tr><tr><td>Document Type : Tax Invoice</td><td>IGST on Intra : No</td><td>Ack Date : {p.date(d["date"])} 1{p.sig % 9}:2{p.sig % 7}</td></tr></table>'''
    a = f'<td><b>{p.L("seller")}</b>{p.party("supplier")}</td>'
    b = f'<td><b>{p.L("buyer")}</b>{p.party("buyer")}</td>'
    c = f'<td><b>{p.L("ship")}</b>{p.party("ship")}</td>' if d["ship"] else ""
    body = f'''<div class="row"><div><div class="big">e-Invoice</div><div>1. e-Invoice Details</div></div>{p.qr(130)}</div><div class="bar">2. Document Details</div>{kv3}<div class="bar">3. Party Details</div><table class="k"><tr>{b + a + c if p.swap else a + b + c}</tr></table>
    <div class="bar">4. Details of Goods / Services</div>{p.items(["sn", "desc", "hsn", "qty", "unit", "rate", "disc", "amount", "gst", "tax"])}<table class="hz"><tr>{"".join(f"<th>{x}</th>" for _, x, _ in R)}</tr><tr>{"".join(f"<td class='{c}'>{x}</td>" for c, _, x in R)}</tr></table>
    <div style="margin:8px 0">{p.words()}</div><div class="bar">5. Generated By : e-Bill utility</div><div class="row"><div style="max-width:62%">{p.terms(2)}{p.bank()}</div>{p.sign()}</div>'''
    css = '''#page{font-size:10.5px;padding:30px}.big{font-size:22px;font-weight:700}.bar{background:#e4e9ef;font-weight:700;padding:3px 6px;margin:8px 0 3px;border:1px solid #9aa}.k td{border:1px solid #bbb;padding:4px 6px;width:33%}.irn{word-break:break-all}.pn{font-weight:700}
    .items td,.items th{border:1px solid #aaa;padding:3px 4px}.items th{background:#f2f4f7}.hz{margin-top:6px}.hz td,.hz th{border:1px solid #aaa;padding:4px;text-align:right;font-size:10px}.hz .total{font-weight:700;font-size:12px}.sign{text-align:center;margin-top:8px}.terms,.bank{margin-top:8px}'''
    return body, css, 794, 900


def dotmatrix_continuous(p: Page):
    d = p.d
    n = 26
    holes = "".join('<i></i>' for _ in range(n))
    s = d["supplier"]
    body = f'''<div class="hl">{holes}</div><div class="in"><div class="c w">{p.v("supplier_name")}</div>{f'<div class="c" data-also="supplier_name">{esc(s["name_hi"])}</div>' if p.lang != "en" else ""}<div class="c">{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]}-{s["pin"]}</div><div class="c row" style="justify-content:center">{p.kv("supplier_gstin", sep=": ")} <span>{p.L("phone")} {s["phone"]}</span></div><div class="c w2">*** {p.L("title")} ***</div>
    <div class="row"><div>{p.L("buyer")}<br>{p.party("buyer", contact=False)}{p.kv("place_of_supply", sep=": ")}</div><div>{p.kv("invoice_no", sep=": ")}{p.kv("invoice_date", sep=": ")}{p.ko("po_no", d["po_no"], sep=": ")}{p.ko("dc_no", d["dc_no"], sep=": ")}{p.ko("vehicle", d["vehicle"], sep=": ")}</div></div>
    {p.items(["sn", "desc", "hsn", "gst", "qty", "unit", "rate", "amount"])}<div class="row"><div style="width:48%">{p.words(sep=": ")}{p.terms(3)}</div><div style="width:46%">{_lr(p.rows())}</div></div><div class="row"><span></span>{p.sign()}</div></div><div class="hl">{holes}</div>'''
    css = '''#page{display:flex;flex-wrap:wrap;font-size:17px;line-height:1.12;color:#2b2b38;background:repeating-linear-gradient(#fff 0 54px,#eef6ee 54px 108px)}.hl{width:34px;display:flex;flex-direction:column;justify-content:space-around;align-items:center}.hl:first-child{border-right:1px dashed #ccc}.hl+.syn{width:100%}.in+.hl{border-left:1px dashed #ccc}.hl i{width:13px;height:13px;border-radius:50%;background:#d8d8d8;border:1px solid #bbb}
    .in{width:826px;padding:22px 20px}.w{font-size:27px;letter-spacing:3px}.w2{margin:8px}.items{margin:8px 0;border-top:1px dashed #333;border-bottom:1px dashed #333}.items th{border-bottom:1px dashed #333;font-weight:400}.items td,.items th{padding:1px 5px}.foot td{border-top:1px dashed #333}.ln{display:flex;justify-content:space-between}.total{border-top:1px dashed #333;border-bottom:1px dashed #333;font-size:21px}.terms{font-size:14px;margin-top:10px}.syn{width:100%}'''
    return body, css, 894, 760


def pharma_dense(p: Page):
    d = p.d
    s = d["supplier"]
    body = f'''<table class="o"><tr><td style="width:36%">{p.party("supplier")}<div>D.L. No.: 20B-{s["phone"][1:7]}, 21B-{s["phone"][2:8]}</div></td><td class="c" style="width:26%"><div class="ti">{p.L("title")}</div>CREDIT{p.kv("invoice_no", sep=": ")}{p.kv("invoice_date", sep=": ")}{p.ko("due", p.date(d["due"]), sep=": ")}</td><td><small>{p.L("buyer")}</small>{p.party("buyer")}{p.kv("place_of_supply", sep=": ")}</td></tr></table>
    {p.items(["sn", "desc", "hsn", "batch", "exp", "mrp", "qty", "rate", "disc", "tv", "gst", "c", "s"] if not d["inter"] else ["sn", "desc", "hsn", "batch", "exp", "mrp", "qty", "rate", "disc", "tv", "gst", "tax"], pad=40)}
    <table class="o"><tr><td style="width:44%">{p.slabs()}{p.words(sep=": ")}</td><td style="width:26%">{p.terms(3)}</td><td>{p.totals()}</td></tr></table><div class="row"><div>{p.bank()}</div>{p.sign()}</div>'''
    css = '''#page{font-size:10.5px;padding:18px 20px}.o td{border:1px solid #333;padding:4px 6px}.pn{font-weight:700;font-size:14px}.ti{font-weight:700;font-size:14px;text-decoration:underline}.items td,.items th{border:1px solid #333;padding:2px 4px}.items th{background:#ddd;font-size:9.5px}.tot td,.slab td,.slab th{border:0!important;padding:1px 3px!important}.slab th{border-bottom:1px solid #333!important;font-size:9px}.words{margin-top:6px;font-weight:700}.tot .total td{border-top:1px solid #333!important;font-size:15px;font-weight:700}.terms{font-size:9px}.sign{text-align:right}'''
    return body, css, 960, 640


def modern_saas(p: Page):
    d = p.d
    col = ["#5b4bdb", "#0f8f83", "#d2552d", "#256fd1"][p.sig % 4]
    s = d["supplier"]
    cardb = f'<div class="cd"><h4>{p.L("buyer")}</h4>{p.party("buyer")}</div>'
    cards = f'<div class="cd"><h4>{p.L("seller")}</h4>{p.party("supplier")}</div>'
    body = f'''<div class="row"><div class="big">{p.L("title")}</div>{p.logo(56, col)}</div><div class="mm">{p.kv("invoice_no", sep="")}{p.kv("invoice_date", sep="")}{p.ko("due", p.date(d["due"]), sep="")}{p.ko("po_no", d["po_no"], sep="")}</div><div class="two">{cardb + cards if p.swap else cards + cardb}</div>{p.kv("place_of_supply", sep=": ")}
    {p.items(["desc", "hsn", "gst", "qty", "rate", "amount"], foot=False)}<div class="row"><div style="width:52%">{p.words(sep="<br>")}{p.bank()}</div>{p.totals()}</div>{p.terms()}<div class="row"><span>{s["web"]}</span>{p.sign()}</div>'''
    css = f'''#page{{font-size:12.5px;padding:46px 50px;color:#333}}.big{{font-size:30px;color:{col};font-weight:500}}.mm{{display:grid;grid-template-columns:repeat(4,auto);gap:12px;margin:18px 0}}.mm .l{{display:block;color:#888;font-size:11px}}.two{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:10px}}.cd{{background:{col}14;border-radius:8px;padding:12px}}h4{{color:{col};font-weight:500;margin-bottom:4px;font-size:14px}}.pn{{font-weight:700}}
    .items{{margin:16px 0}}.items th{{background:{col};color:#fff;padding:8px;font-weight:500}}.items td{{padding:8px;border-bottom:1px solid #eee}}.tot{{width:290px}}.tot td{{padding:5px 4px}}.tot .total td{{border-top:1.5px solid #333;font-size:18px;font-weight:700}}.words .l{{color:#888}}.bank{{margin-top:14px;background:{col}14;padding:10px;border-radius:8px}}.terms{{margin-top:24px;font-size:11px;color:#666}}.sign{{text-align:center}}'''
    return body, css, 794, 1123


def transport_consignment(p: Page):
    d = p.d
    s = d["supplier"]
    b = d["buyer"]
    rows = "".join(f'<tr><td>{p.t(p.d["lr_no"] if i == 0 else "")}</td><td>{p.t(it["desc_hi"] if p.hindi_items else it["desc"])}</td><td>{it["hsn"]}</td><td class="r">{p.t(it["qty"])}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>' + (f'<tr><td></td><td colspan="5">{p.note_html("table")}</td></tr>' if i == 0 and p.note_html("table") else "") for i, it in enumerate(d["items"]))
    body = f'''<div class="hd"><div class="pn">{p.v("supplier_name")}</div>{f'<div data-also="supplier_name">{esc(s["name_hi"])}</div>' if p.lang != "en" else ""}<div>FLEET OWNERS &amp; TRANSPORT CONTRACTORS</div><div>{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]} - {s["pin"]} | {p.L("phone")} {s["phone"]}</div></div>
    <div class="g3"><div>{p.kv("supplier_gstin")}<div>PAN : {s["pan"]}</div></div><div class="c"><b>FREIGHT BILL / {p.L("title")}</b></div><div>{p.kv("invoice_no")}{p.kv("invoice_date")}</div></div>
    <div class="g3" style="grid-template-columns:1fr 1fr"><div><b>{p.L("buyer")}</b>{p.party("buyer")}</div><div>{p.ko("lr", d["lr_no"])}{p.ko("vehicle", d["vehicle"])}{p.ko("eway", d["eway"])}<div>From : {p.t(s["city"])} &nbsp; To : {p.t(b["city"])}</div>{p.kv("place_of_supply")}<div>Reverse Charge : {p.t("No")}</div></div></div>
    <table class="items"><tr><th>{p.L("lr")}</th><th>{p.L("desc")}</th><th>SAC</th><th>{p.L("qty")}</th><th>{p.L("rate")}</th><th>{p.L("amount")}</th></tr>{rows}<tr><td class="pad" style="height:70px"></td><td></td><td></td><td></td><td></td><td></td></tr></table><div class="fx"><div>{p.words()}{p.bank()}{p.terms(3)}</div><div>{p.totals()}{p.sign()}</div></div>'''
    css = '''#page{font-size:12.5px;padding:24px}.hd{text-align:center;background:#f4c430;padding:8px;border:2px solid #111}.pn{font-size:25px;font-weight:700}.g3 .pn{font-size:14px}.g3{display:grid;grid-template-columns:1fr 1fr 1fr;border:2px solid #111;border-top:0}.g3>div{padding:5px 8px;border-right:1px solid #111}.g3>div:last-child{border:0}.items{border:2px solid #111;border-top:0}.items th,.items td{border-right:1px solid #111;padding:4px 7px}.items th{border-bottom:1px solid #111;background:#eee}
    .fx{display:grid;grid-template-columns:1.2fr 1fr;border:2px solid #111;border-top:0}.fx>div{padding:6px}.fx>div:first-child{border-right:1px solid #111}.tot td{padding:3px;border-bottom:1px solid #999}.tot .total{font-weight:700;font-size:15px}.bank,.terms{margin-top:9px;font-size:11px}.sign{text-align:right;margin-top:12px}'''
    return body, css, 820, 800


def app_themed(p: Page):
    d = p.d
    col = ["#c2185b", "#00796b", "#3949ab", "#ef6c00"][p.sig % 4]
    s = d["supplier"]
    left = f'<div style="flex:1"><div class="pn">{p.v("supplier_name")}</div>{f"""<div data-also="supplier_name">{esc(s["name_hi"])}</div>""" if p.lang != "en" else ""}<div>{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]}</div><div>{p.L("phone")} {s["phone"]}</div>{p.kv("supplier_gstin", sep=": ")}{p.L("state")}: {s["state"]}-{s["state_name"]}</div>'
    body = f'''<div class="c ti">{p.L("title")}</div><div class="hd">{left + p.logo(64, col) if p.swap else p.logo(64, col) + left}</div><div class="bar g"><span>{p.L("buyer")}</span><span>{p.L("ship")}</span><span class="r">Invoice Details</span></div>
    <div class="g" style="padding:6px 8px">{f'<div>{p.party("buyer")}</div>'}<div>{p.party("ship") if d["ship"] else p.t("Same as billing address")}</div><div class="r">{p.kv("invoice_no", sep=": ")}{p.kv("invoice_date", sep=": ")}{p.kv("place_of_supply", sep=": ")}{p.ko("po_no", d["po_no"], sep=": ")}</div></div>
    {p.items(["sn", "desc", "hsn", "qty", "unit", "rate", "gst", "tax", "amount"])}<div class="row"><div style="flex:1"><div class="bar">{p.L("amount_in_words") if p.shown("amount_in_words") else "Notes"}</div><div style="padding:6px 8px">{p.v("amount_in_words")}</div><div class="bar">{p.L("terms_h")}</div><div style="padding:6px 8px">{p.terms(2)}</div>{p.bank()}</div><div style="width:44%"><div class="bar">Amounts</div>{p.totals()}{p.sign()}</div></div>'''
    css = f'''#page{{font-size:12px;padding:30px}}.ti{{font-weight:700;font-size:16px;color:{col};padding-bottom:6px}}.hd{{display:flex;gap:14px;border-top:2px solid {col};padding:9px 0}}.hd .pn{{font-size:20px;font-weight:700}}.g .pn{{font-weight:700}}.bar{{background:{col};color:#fff;padding:4px 8px;font-weight:700}}.g{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px}}.items th{{background:{col};color:#fff;padding:5px}}.items td{{padding:5px;border-bottom:1px solid {col}44}}.items{{margin-bottom:12px}}
    .tot td{{padding:4px 8px}}.tot .total{{background:{col};color:#fff;font-weight:700;font-size:14px}}.sign{{text-align:center;margin-top:16px}}.bank{{padding:6px 8px}}'''
    return body, css, 794, 1000


def hindi_billbook(p: Page):
    return _billbook(p, ["#fff3f6", "#fffbe8"][p.sig % 2], ["#9b1b5a", "#7c2d12"][p.sig % 2])


# ---- test ---------------------------------------------------------------------------------------------------
def erp_multi_hsn(p: Page):
    d = p.d
    s = d["supplier"]
    m = [p.kv("invoice_no", sep=": "), p.kv("invoice_date", sep=": "), p.ko("po_no", d["po_no"], sep=": "), p.ko("po_date", p.date(d["po_date"]), sep=": "), p.ko("dc_no", d["dc_no"], sep=": "), p.ko("eway", d["eway"], sep=": "), p.ko("vehicle", d["vehicle"], sep=": "), p.ko("terms", d["terms"], sep=": ")]
    three = [f'<div><u>{p.L("buyer")}</u>{p.party("buyer")}</div>', f'<div><u>{p.L("ship")}</u>{p.party("ship") if d["ship"] else p.party("buyer", gst=False)}</div>', f'<div>{"".join(m)}</div>']
    if p.swap:
        three = [three[2], three[0], three[1]]
    cols = ["sn", "desc", "hsn", "qty", "unit", "rate", "disc", "tv", "gst"] + (["tax"] if d["inter"] else ["c", "s"])
    body = f'''<div class="row"><div>{p.party("supplier", contact=False)}</div><div class="r"><div class="ti">{p.L("title")}</div><div>(ORIGINAL FOR RECIPIENT)</div><div>Page 1 of 1</div>{p.kv("place_of_supply", sep=": ")}</div></div><div class="th">{"".join(three)}</div>
    {p.items(cols)}<div class="row" style="margin-top:6px"><div style="width:38%">{p.slabs()}</div><div style="width:30%">{p.bank()}{p.terms(3)}</div><div style="width:29%">{p.totals()}</div></div><div class="row bt"><div>{p.words(sep=": ")}</div>{p.sign()}</div>'''
    css = '''#page{font-size:10px;padding:22px 26px}.pn{font-weight:700;font-size:15px}.th .pn{font-size:11px}.ti{font-size:16px;font-weight:700}.th{display:grid;grid-template-columns:1fr 1fr 1fr;border:1px solid #555;margin:6px 0}.th>div{padding:4px 6px;border-right:1px solid #555}.items th{background:#cfd8dc;border:1px solid #555;padding:2px 4px}.items td{border-left:1px solid #555;border-right:1px solid #555;padding:1.5px 4px}.items tr:nth-child(even) td{background:#f5f7f8}.items{border-bottom:1px solid #555}.foot td{border-top:1px solid #555;font-weight:700}
    .slab td,.slab th{border:1px solid #999;padding:1px 4px;text-align:right}.tot td{border:1px solid #999;padding:2px 5px}.tot .total{font-weight:700;font-size:12px;background:#cfd8dc}.bt{border-top:1px solid #555;margin-top:6px;padding-top:6px}.sign{text-align:right}.terms{font-size:8.5px;margin-top:4px}'''
    return body, css, 1123, 760


def einvoice_corporate(p: Page):
    d = p.d
    s = d["supplier"]
    body = f'''<div class="row top0">{p.qr(118)}<div class="ir"><div>IRN No : {d["irn"][:32]}<br>{d["irn"][32:]}</div><div>Ack No : {d["ack_no"]} &nbsp; Ack Dt : {d["date"]:%Y-%m-%d} 1{p.sig % 9}:41:00</div></div>{p.logo(60, "#39424e")}</div>
    <h2>{p.L("title")}</h2><table class="a"><tr><td>{p.L("invoice_no") if p.shown("invoice_no") else ""}</td><td><b>{p.v("invoice_no")}</b></td><td>{p.L("po_no")}</td><td>{p.t(d["po_no"])}</td></tr><tr><td>{p.L("invoice_date") if p.shown("invoice_date") else ""}</td><td><b>{p.v("invoice_date")}</b></td><td>{p.L("po_date")}</td><td>{p.t(p.date(d["po_date"]))}</td></tr><tr><td>{p.L("place_of_supply") if p.shown("place_of_supply") else ""}</td><td>{p.v("place_of_supply")}</td><td>{p.L("due")}</td><td>{p.t(p.date(d["due"]))}</td></tr></table>
    <div class="three"><div><h5>{p.L("buyer")}</h5>{p.party("buyer")}</div><div><h5>{p.L("ship")}</h5>{p.party("ship") if d["ship"] else p.party("buyer", gst=False)}</div></div>{p.items(["sn", "hsn", "desc", "qty", "unit", "rate", "amount"], pad=30)}
    <div class="row"><div style="width:50%">{p.words(sep="<br>")}{p.bank()}{p.terms(3)}</div>{p.totals()}</div><div class="row"><span></span>{p.sign()}</div><div class="ft"><b>{p.v("supplier_name")}</b> | {esc(s["line1"])}, {esc(s["line2"])}, {s["city"]} {s["pin"]}<br>{p.kv("supplier_gstin", sep=": ", tag="span")} | PAN: {s["pan"]} | {s["email"]}</div>'''
    css = '''#page{font-size:11.5px;padding:32px 38px;color:#1f262e}.ir{flex:1;font-size:9.5px;word-break:break-all}h2{font-weight:600;font-size:19px;border-bottom:2px solid #39424e;margin:10px 0 6px}.a td{padding:3px 6px;border-bottom:1px solid #d5dae0;width:25%}.three{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:12px 0}h5{font-size:11px;color:#667}.pn{font-weight:700}.items th{border-top:2px solid #39424e;border-bottom:1px solid #39424e;padding:5px}.items td{padding:4px 5px}.foot td{border-top:1px solid #39424e;border-bottom:2px solid #39424e}
    .tot{width:300px;margin-top:8px}.tot td{padding:3px 6px}.tot .total{background:#39424e;color:#fff;font-size:14px;font-weight:700}.bank,.terms{margin-top:10px;font-size:10.5px}.sign{text-align:center;margin:10px 0}.ft{border-top:1px solid #39424e;text-align:center;font-size:10.5px;padding-top:6px}.ft .kv{display:inline}.words{margin-top:8px}'''
    return body, css, 794, 1123


def thermal_restaurant(p: Page):
    d = p.d
    s = d["supplier"]
    rows = "".join(f'<tr><td>{p.t(it["desc_hi"] if p.hindi_items else it["desc"])}</td><td class="r">{p.t(it["qty"])}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>' for it in d["items"])
    tb = p.note_html("table")
    body = f'''<div class="c"><div class="pn">{p.v("supplier_name")}</div>{f'<div data-also="supplier_name">{esc(s["name_hi"])}</div>' if p.lang != "en" else ""}{esc(s["line2"])}, {s["city"]}<br>{p.L("phone")} {s["landline"]}</div><div class="eq"></div><div class="row"><span>Table: {p.sig % 24 + 1}</span><span>Covers: {p.sig % 5 + 1}</span><span>KOT {p.sig % 900 + 20}</span></div>
    <div class="row">{p.kv("invoice_no", sep=":")}{p.kv("invoice_date", sep=":")}</div><div>Cashier: C{p.sig % 7 + 1}</div>{f'<div>{p.L("buyer")} {p.t(d["buyer"]["name"])}</div>{p.kv("buyer_gstin", sep=":")}{p.kv("place_of_supply", sep=":")}' if d["buyer"] else ""}<div class="eq"></div><table><tr class="hh"><td>{p.L("desc")}</td><td class="r">{p.L("qty")}</td><td class="r">{p.L("rate")}</td><td class="r">{p.L("amount")}</td></tr>{rows}</table>{tb}<div class="eq"></div>{_lr(p.rows())}<div class="eq"></div>{p.words(sep=": ")}
    <div class="c" style="font-size:11px">{p.kv("supplier_gstin", sep=": ")}FSSAI No: {s["phone"]}{s["pin"][:4]}<br>SAC: 996331<br>* * Please Visit Again * *</div>{p.note_html("far")}'''
    css = '''#page{font-size:12.5px;padding:18px 14px;line-height:1.3;color:#26262b}.pn{font-size:18px}.eq{border-top:3px double #333;margin:5px 0}.hh td{border-bottom:1px solid #333}td+td{padding-left:9px}.ln{display:flex;justify-content:space-between}.total{font-size:20px;border-top:1px solid #333;padding-top:3px}.row{gap:6px}.note{max-width:290px}'''
    return body, css, 330, 0


def carbon_copy_book(p: Page):
    d = p.d
    s, b = d["supplier"], d["buyer"]
    f = lambda k, w: f'<div class="u" style="width:{w}"><span class="l">{p.L("gstin" if k.endswith("gstin") else k)}</span>&nbsp;{p.v(k, plain=k == "supplier_gstin")}</div>' if p.shown(k) else ""
    blank = max(0, 8 - len(d["items"]))
    it = p.items(["qty", "desc", "hsn", "rate", "amount"], foot=False).replace("</tbody>", ("<tr>" + "<td>&nbsp;</td>" * 5 + "</tr>") * blank + "</tbody>")
    body = f'''<div class="row"><div><div class="pn">{p.v("supplier_name", plain=True)}</div>{f'<div data-also="supplier_name">{esc(s["name_hi"])}</div>' if p.lang != "en" else ""}{esc(s["line1"])}, {esc(s["line2"])}<br>{s["city"]} - {s["pin"]} &nbsp; {p.L("phone")} {s["phone"]}</div><div class="dup">DUPLICATE<br>{p.L("title")}</div></div>
    <div class="w">{f("supplier_gstin", "56%")}{f("invoice_no", "40%")}{f("invoice_date", "40%")}{f("place_of_supply", "56%")}<div class="u" style="width:100%"><span class="l">{p.L("buyer")}</span>&nbsp;{p.t(b["name"]) if b else ""}</div>{f("buyer_gstin", "100%")}</div>{it}
    <div class="row"><div style="width:50%">{f("amount_in_words", "100%")}{p.terms(2)}</div><div style="width:46%">{p.totals()}</div></div><div class="row"><span>Receiver's Signature</span>{p.sign()}</div>'''
    css = '''#page{font-size:13px;padding:26px 24px;background:#fbdde4;color:#3c3c55}.pn{font-size:23px;font-weight:700}.dup{text-align:center;border:1px solid #3c3c55;padding:4px 12px;height:44px;white-space:nowrap}.w{display:flex;flex-wrap:wrap;justify-content:space-between;margin:12px 0}.u{border-bottom:1px solid #3c3c55;min-height:29px;padding-top:7px}.items th{border-top:2px solid #3c3c55;border-bottom:2px solid #3c3c55;padding:4px}.items td{border-bottom:1px solid #3c3c5566;height:30px;padding:5px 6px 0}.items .c-qty{width:60px}.c-qty{text-align:left!important}
    .tot td{border-bottom:1px solid #3c3c5588;padding:4px;height:28px}.total{font-weight:700}.sign{text-align:right}.terms{margin-top:14px;font-size:11px}.hw{filter:blur(.25px)}'''
    return body, css, 620, 860


def mandi_bilingual(p: Page):
    d = p.d
    s = d["supplier"]
    body = f'''<div class="om">॥ श्री गणेशाय नमः ॥</div><div class="row hd"><div><div class="hi" data-also="supplier_name">{esc(s["name_hi"])}</div><div class="pn">{p.v("supplier_name")}</div><div>{esc(s["line1"])}, {esc(s["line2"])}, {esc(s["city"])}</div></div><div class="r">{p.kv("supplier_gstin", sep=": ")}<div>{p.L("phone")} {s["phone"]}</div><div>{p.L("state")}: {s["state_hi"]}</div></div></div>
    <table class="a"><tr><td style="width:55%"><b>{p.L("buyer")}</b>{p.party("buyer")}</td><td><div class="ti">{p.L("title")}</div>{p.kv("invoice_no")}{p.kv("invoice_date")}{p.kv("place_of_supply")}{p.ko("vehicle", d["vehicle"])}{p.ko("lr", d["lr_no"])}</td></tr></table>
    {p.items(["sn", "desc", "hsn", "qty", "unit", "rate", "gst", "amount"], pad=24)}<table class="a"><tr><td style="width:55%">{p.words()}<div style="height:8px"></div>{p.slabs()}{p.terms(2)}</td><td>{p.totals()}</td></tr></table><div class="row">{p.bank()}{p.sign()}</div>'''
    css = '''#page{font-size:12px;padding:24px 28px;color:#14213d}.om{text-align:center;color:#b3261e}.hi{font-size:24px}.pn{font-size:15px;font-weight:700}.hd{border-bottom:2px solid #14213d;padding-bottom:6px}.a td{border:1px solid #14213d;padding:5px 7px}.a .tot td,.a .slab td{border:0}.ti{font-size:16px;font-weight:700;text-align:center;border-bottom:1px solid #14213d}.items th{border:1px solid #14213d;padding:4px;background:#e8eefc}.items td{border-left:1px solid #14213d;border-right:1px solid #14213d;padding:4px 6px}.foot td{border-top:1px solid #14213d}
    .slab th,.slab td{font-size:10px;padding:1px 3px}.tot td{padding:3px 2px!important;border-bottom:1px dotted #14213d!important}.tot .total{font-size:16px;font-weight:700;color:#b3261e}.terms{font-size:10.5px;margin-top:8px}.sign{text-align:center;padding-top:12px}.bank{padding-top:10px}'''
    return body, css, 794, 1000


def preprinted_dot_overlay(p: Page):
    """A pre-printed form filled by an impact printer: entries sit a little off their boxes."""
    d = p.d
    s = d["supplier"]
    dx, dy = p.jr.uniform(-5, 6), p.jr.uniform(-3, 2.5)
    c = lambda lab, x, span=1: f'<td colspan="{span}"><small>{lab}</small><div class="e">{x}</div></td>'
    fc = lambda f, span=1, lab=None: c(p.L(lab or ("gstin" if f.endswith("gstin") else f)) if p.shown(f) else "", p.v(f, plain=f == "supplier_gstin"), span)
    b = d["buyer"]
    R = p.rows()
    body = f'''<div class="row hd"><div>{p.logo(50, "#0b5d3b")}</div><div style="flex:1"><div class="pn">{p.v("supplier_name", plain=True)}</div>{f'<div data-also="supplier_name">{esc(s["name_hi"])}</div>' if p.lang != "en" else ""}{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]} {s["pin"]}</div><div class="ti">{p.L("title")}<br><small>Rule 46 of CGST Rules</small></div></div>
    <table class="a"><tr>{fc("supplier_gstin", 2)}{fc("invoice_no")}{fc("invoice_date")}</tr><tr>{c(p.L("buyer"), p.t(b["name"]) + "<br>" + p.t(b["line2"] + ", " + b["city"]), 2)}{c(p.L("po_no"), p.t(d["po_no"]))}{c(p.L("po_date"), p.t(p.date(d["po_date"])))}</tr><tr>{fc("buyer_gstin", 2)}{fc("place_of_supply", 2)}</tr></table>
    <div class="e">{p.items(["sn", "desc", "hsn", "qty", "unit", "rate", "amount"], pad=50, foot=False)}</div><div class="row" style="gap:0"><table class="a" style="width:52%"><tr>{c(p.L("amount_in_words") if p.shown("amount_in_words") else "Remarks", p.v("amount_in_words"))}</tr><tr><td>{p.bank()}{p.terms(2)}</td></tr></table><div style="width:48%">{f'<table class="a tot">' + "".join(f'<tr class="{k}"><td>{a}</td><td class="r"><div class="e">{v}</div></td></tr>' for k, a, v in R) + "</table>"}</div></div><div class="row"><span></span>{p.sign()}</div>'''
    css = f'''#page{{font-size:12px;padding:26px 30px;color:#0b5d3b}}.e{{color:#33333f;position:relative;left:{dx:.1f}px;top:{dy:.1f}px;min-height:19px}}.e .items th{{color:#0b5d3b}}.pn{{font-size:22px;font-weight:700}}.ti{{text-align:center;border:1px solid #0b5d3b;padding:5px 10px;font-weight:700}}.hd{{padding-bottom:10px}}.a td{{border:1px solid #0b5d3b;padding:3px 7px}}.items th{{border:1px solid #0b5d3b;padding:5px}}.items td{{border-left:1px solid #0b5d3b;border-right:1px solid #0b5d3b;padding:2px 6px}}.items{{border-bottom:1px solid #0b5d3b}}.total{{font-weight:700}}.bank,.terms{{font-size:10.5px;margin:4px 0}}.sign{{text-align:center;margin-top:10px}}'''
    return body, css, 794, 940


def telecom_prev_balance(p: Page):
    d = p.d
    s = d["supplier"]
    prev = d["prev"] or 0
    box = lambda a, b, c="": f'<div class="bx {c}"><small>{a}</small><b>{b}</b></div>'
    body = f'''<div class="row hd">{p.logo(54, "#c62828")}<div class="r"><div class="pn">{p.v("supplier_name")}</div>{f'<div data-also="supplier_name">{esc(s["name_hi"])}</div>' if p.lang != "en" else ""}{esc(s["line1"])}, {s["city"]} {s["pin"]}{p.kv("supplier_gstin", sep=": ")}</div></div>
    <div class="row"><div class="to">{p.party("buyer")}{p.kv("place_of_supply", sep=": ")}</div><div class="mt"><div class="ti">{p.L("title")}</div>{p.kv("invoice_no", sep=": ")}{p.kv("invoice_date", sep=": ")}<div class="kv">Account No. : {s["phone"][:9]}</div><div class="kv">Billing Period : {p.date(d["po_date"])} to {p.date(d["date"])}</div></div></div>
    <div class="five">{box(p.L("prev"), p.money(prev))}<i>-</i>{box("Payments", p.money(prev if p.sig % 3 == 0 else prev // 2))}<i>+</i>{box("Current Charges", p.money(d["total"]))}<i>=</i>{box(p.L("due_total"), p.money(d["total"] + prev - (prev if p.sig % 3 == 0 else prev // 2)), "hot")}{box(p.L("due"), p.date(d["due"]))}</div>
    <h3>Summary of current charges</h3>{p.items(["desc", "hsn", "qty", "rate", "gst", "amount"], foot=False)}<div class="row"><div style="width:48%">{p.words(sep="<br>")}</div>{p.totals(dues=False)}</div><div class="slip"><b>Payment slip</b><div class="row"><div>{p.bank()}</div><div>Cheque in favour of "{esc(s["name"])}"</div></div></div>{p.terms(3)}<div class="row"><span></span>{p.sign()}</div>'''
    css = '''#page{font-size:12px;padding:34px 40px;color:#222}.pn{font-size:17px;font-weight:700}.to{width:48%}.mt{width:46%;background:#f6f6f6;padding:8px}.hd{border-bottom:4px solid #c62828;padding-bottom:8px;margin-bottom:14px}.ti{font-weight:700;color:#c62828}.five{display:flex;align-items:center;gap:7px;margin:16px 0}.bx{flex:1;border:1px solid #bbb;border-radius:5px;padding:6px;text-align:center}.bx b{display:block;font-size:14px}.hot{background:#c62828;color:#fff}h3{font-size:14px;color:#c62828}.items th{border-bottom:2px solid #c62828;padding:5px}.items td{padding:5px;border-bottom:1px solid #ddd}
    .tot{width:310px;margin-top:8px}.tot td{padding:4px}.tot .total td{border-top:1px solid #222;border-bottom:3px double #222;font-weight:700}.slip{border-top:1px dashed #888;margin:22px 0 10px;padding-top:8px;font-size:11px}.terms{font-size:10px;color:#555}.sign{text-align:center}.words{margin-top:8px}'''
    return body, css, 794, 1060


def purchase_voucher(p: Page):
    """Printed by the buyer: the buyer's name is the letterhead and the supplier is a party inside the bill."""
    d = p.d
    b, s = d["buyer"], d["supplier"]
    p.supplier_printed = False                                           # here the buyer's block is the printed one
    body = f'''<div class="hd"><div class="bn">{esc(b["name"].upper())}</div><div>{esc(b["line1"])}, {esc(b["line2"])}, {b["city"]} - {b["pin"]}</div>{p.kv("buyer_gstin", sep=": ", plain=True)}</div><div class="c ti">PURCHASE BILL</div>
    <table class="a"><tr><td style="width:55%"><b>{p.L("seller")}</b>{p.party("supplier")}</td><td>{p.ko("po_no", d["po_no"])}{p.ko("po_date", p.date(d["po_date"]))}<div>GRN No. : {p.t("GRN-" + d["dc_no"][3:])}</div><div class="hl0">Supplier {p.kv("invoice_no", tag="span")}</div><div>Supplier {p.kv("invoice_date", tag="span")}</div>{p.kv("place_of_supply")}<div>Entry Date : {p.t(p.date(d["due"]))}</div></td></tr></table>
    {p.items(["sn", "hsn", "desc", "batch", "qty", "unit", "rate", "disc", "amount"], pad=20)}<div class="row"><div style="width:52%">{p.slabs()}<div style="height:8px"></div>{p.words()}</div>{p.totals()}</div><table class="a sg"><tr><td>Prepared by</td><td>Checked by</td><td>Passed for payment</td></tr></table>{p.terms(1)}'''
    css = '''#page{font-size:12px;padding:30px 34px}.hd{text-align:center;border-bottom:1px solid #000;padding-bottom:6px}.bn{font-size:20px;font-weight:700}.ti{font-weight:700;letter-spacing:2px;padding:6px;font-size:14px}.pn{font-weight:700;font-size:13px}.a td{border:1px solid #000;padding:5px 7px}.kv.l{}.items{margin:8px 0}.items th{border-top:1px solid #000;border-bottom:1px solid #000;padding:4px}.items td{padding:3px 4px}.foot td{border-top:1px solid #000;border-bottom:1px solid #000}.slab td,.slab th{border:1px dotted #000;padding:2px 4px;font-size:10.5px}
    .tot{width:290px}.tot td{padding:2px 4px}.tot .total td{border-top:1px solid #000;border-bottom:3px double #000;font-weight:700;font-size:14px}.sg{margin-top:24px}.sg td{height:62px;vertical-align:bottom;text-align:center;width:33%}.terms{margin-top:8px;font-size:10px}'''
    return body, css, 794, 1000


MONO = ["Cousine", "IBM Plex Mono", "Share Tech Mono", "Roboto Mono"]
HAND_A = ["Kalam", "Patrick Hand", "Handlee", "Architects Daughter", "Indie Flower", "Dekko"]
HAND_B = ["Caveat", "Shadows Into Light", "Gochi Hand", "Mansalva", "Covered By Your Grace"]
_ALL = ["hardware", "electronics", "grocery", "stationery", "auto", "garment"]


def F(fn, split, trades, fonts, dpr=2.0, entry="print", lang="en", n=(3, 7), **k):
    return dict(fn=fn, split=split, trades=trades, fonts=fonts, dpr=dpr, entry=entry, lang=lang, n=n, **k)


FAMILIES = {
    "tally_grid": F(tally_grid, "fit", _ALL, ["Arimo", "Carlito"], n=(3, 8)),
    "thermal_80mm": F(thermal_80mm, "fit", ["grocery", "stationery", "pharma"], MONO, dpr=3, b2c=0.5),
    "letterhead_serif": F(letterhead_serif, "fit", _ALL + ["service"], SERIF),
    "billbook_ruled": F(billbook_ruled, "fit", ["hardware", "grocery", "auto"], ["Tinos", "Oswald", "Arimo"], entry="hand", n=(2, 5), b2c=0.15),
    "bilingual_trader": F(bilingual_trader, "fit", ["grocery", "garment", "hardware"], ["Mukta", "Hind", "Noto Sans Devanagari"], lang="bi"),
    "einvoice_portal": F(einvoice_portal, "calibrate", _ALL + ["service"], ["Open Sans", "Roboto", "Carlito"], line_tax=True),
    "dotmatrix_continuous": F(dotmatrix_continuous, "calibrate", ["pharma", "auto", "grocery"], ["VT323"], dpr=1.8),
    "pharma_dense": F(pharma_dense, "calibrate", ["pharma"], ["Archivo Narrow", "Roboto Condensed", "PT Sans Narrow"], n=(5, 11), line_tax=True),
    "modern_saas": F(modern_saas, "calibrate", ["service", "electronics", "stationery"], ["Poppins", "Inter", "Lato"], n=(2, 5)),
    "transport_consignment": F(transport_consignment, "calibrate", ["transport"], ["Barlow", "Oswald", "Arimo"], n=(1, 4)),
    "app_themed": F(app_themed, "calibrate", _ALL, ["Roboto", "Noto Sans", "Lato"], line_tax=True),
    "hindi_billbook": F(hindi_billbook, "calibrate", ["garment", "grocery", "hardware"], ["Baloo 2", "Yatra One", "Mukta"], entry="hand", lang="bi", n=(2, 5), b2c=0.15),
    "erp_multi_hsn": F(erp_multi_hsn, "test", ["auto", "pharma", "hardware", "stationery"], ["Arimo", "Noto Sans", "IBM Plex Sans"], dpr=1.9, n=(9, 18), line_tax=True),
    "einvoice_corporate": F(einvoice_corporate, "test", _ALL + ["service"], ["IBM Plex Sans", "Source Sans 3", "Work Sans"]),
    "thermal_restaurant": F(thermal_restaurant, "test", ["food"], ["Inconsolata", "Anonymous Pro", "Space Mono"], dpr=3, b2c=0.5),
    "carbon_copy_book": F(carbon_copy_book, "test", ["garment", "auto", "stationery"], ["Libre Baskerville", "PT Serif"], entry="hand", n=(2, 5), b2c=0.15),
    "mandi_bilingual": F(mandi_bilingual, "test", ["grocery", "garment", "hardware"], ["Noto Serif Devanagari", "Tiro Devanagari Hindi", "Hind"], lang="bi"),
    "preprinted_dot_overlay": F(preprinted_dot_overlay, "test", ["auto", "electronics", "hardware"], ["Arimo", "Barlow"], entry="dot"),
    "telecom_prev_balance": F(telecom_prev_balance, "test", ["service"], ["Work Sans", "Open Sans", "Inter"], n=(2, 5), prev=1.0),
    "purchase_voucher": F(purchase_voucher, "test", _ALL + ["pharma"], ["Courier Prime", "Cutive Mono", "Tinos"]),
}


def build(name: str, page: Page):
    return FAMILIES[name]["fn"](page)
