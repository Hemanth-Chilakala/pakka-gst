"""Eight more layouts for training (split train_b): other places and other labels for the GSTINs, number, date and taxable value.

Same contract as families_train.py. None is used in any test.
"""
from __future__ import annotations

import random

from bench.gst import gstin as G
from bench.gst.content import AREAS, STREETS
from bench.gst.layout import Page, esc
from bench.gst.templates import F
from bench.gst2.families_train import CELL_CSS, blank, cells, lab, lines, money_rows, second_name, taxes, tot

EXTRA_FONTS = True


def relabel(p: Page, taxable: list[str]):
    """Another English label for the taxable value; no other line of the bill may then carry the same words."""
    r = random.Random(p.sig + 23)
    word = r.choice(taxable)
    p.pick["taxable_value"] = (word, p.pick["taxable_value"][1])
    start = lambda x: x.lower().replace(" ", "").replace("-", "")[:3]                 # "Net Value" above "Net Amount" would be a riddle
    for k, other in (("total", "Grand Total"), ("gross", "Total of Items")):
        if start(p.pick[k][0]) == start(word):
            p.pick[k] = (other, p.pick[k][1])


def own_ship(p: Page, own=.75):
    """A delivery address on every bill, mostly with a registration of its own: a second GSTIN that is not the buyer's."""
    d, r = p.d, random.Random(p.sig + 31)
    if d["buyer"] and not d["ship"]:
        b = d["buyer"]
        d["ship"] = dict(b, line1=f"Godown {r.randrange(2, 40)}, {r.choice(STREETS)}", line2=r.choice(AREAS))
        if r.random() < own:
            d["ship"]["gstin"] = G.make_gstin(b["state"], b["pan"], "3")


def ad(p, q, sep=", "):
    t = (lambda x: esc(str(x))) if q is p.d["supplier"] and p.supplier_printed else p.t
    return sep.join((t(q["line1"]), t(q["line2"]), t(q["city"] + " - " + q["pin"])))


# ---- 1: parties as a table, one column per party, supplier last ------------------------------------------------
def party_matrix(p: Page):
    own_ship(p)
    relabel(p, ["Assessable Value", "Assessable Value", "Value of Supply"])
    d = p.d
    s, b, sh = d["supplier"], d["buyer"], d["ship"]
    c = ["#e8eef7", "#f3ece2", "#e9f3ea"][p.sig % 3]
    line = lambda h, a: f'<tr><th>{h}</th>{"".join(f"<td>{x}</td>" for x in a)}</tr>'
    g = [p.t(sh["gstin"]), p.v("buyer_gstin"), p.v("supplier_gstin")]
    both = p.shown("buyer_gstin") or p.shown("supplier_gstin")
    order = [0, 1, 2] if p.swap else [1, 0, 2]
    pick = lambda a: [a[i] for i in order]
    h = [p.L("ship"), p.L("buyer"), p.L("seller")]
    head = f'<tr><th></th>{"".join(f"<th>{x}</th>" for x in pick(h))}</tr>'
    fv = lambda f: f'<td><small>{p.L(f)}</small><div>{p.v(f) or "&nbsp;"}</div></td>' if p.shown(f) else ""
    body = f'''<div class="row hd"><div class="ti">{p.L("title")}</div><div class="sm">Page 1 / 1<br>{["Original", "Duplicate", "Office Copy"][p.sig % 3]}</div></div>
    <table class="mx">{head}{line("Name", pick([p.t(sh["name"]), p.t(b["name"]), "<b>" + p.v("supplier_name") + "</b>" + second_name(p)]))}{line("Address", pick([ad(p, sh), ad(p, b), ad(p, s)]))}{line(p.L("state"), pick([p.t(x["state_name"]) + " / " + x["state"] for x in (sh, b, s)]))}{line(p.L("gstin"), pick(g)) if both else ""}{line(p.L("phone"), pick([p.t(sh["phone"]), p.t(b["phone"]), s["phone"]]))}</table>
    <table class="mt"><tr>{fv("place_of_supply")}<td><small>{p.L("po_no")}</small><div>{p.t(d["po_no"])}</div></td>{fv("invoice_date")}<td><small>{p.L("eway")}</small><div>{p.t(d["eway"])}</div></td>{fv("invoice_no")}</tr></table>
    {p.items(["sn", "hsn", "desc", "qty", "unit", "rate", "disc", "amount"], pad=30)}<div class="row bt"><div class="lf">{tot(money_rows(p))}</div><div class="rg">{p.words(sep="<br>")}{p.bank()}{p.terms(3)}</div></div>{p.sign()}'''
    css = f'''#page{{font-size:11.5px;padding:28px 30px}}.hd{{border-bottom:2px solid #333;margin-bottom:8px}}.ti{{font-size:20px;font-weight:700}}.sm{{text-align:right;font-size:10px}}.mx th{{background:{c};border:1px solid #777;padding:3px 6px}}.mx td{{border:1px solid #777;padding:3px 6px;width:30%}}.n2{{font-weight:400}}.mt{{margin:8px 0}}.mt td{{border:1px solid #777;padding:3px 6px}}small{{font-size:9.5px;color:#555}}
    .items th{{background:{c};border:1px solid #777;padding:3px 5px}}.items td{{border:1px solid #bbb;padding:3px 5px}}.bt{{margin-top:10px}}.lf{{width:46%}}.rg{{width:50%}}.tot td{{border:1px solid #777;padding:3px 6px}}.total td{{font-weight:700;font-size:14px;background:{c}}}.bank,.terms{{margin-top:8px;font-size:10.5px}}.sign{{text-align:right;margin-top:12px}}'''
    return body, css, 794, 1040


# ---- 2: starts with the buyer; the seller signs with name and number at the bottom right ------------------------
def seller_at_foot(p: Page):
    relabel(p, ["Sub Total", "Sub-Total", "Subtotal (before tax)"])
    d = p.d
    s, b = d["supplier"], d["buyer"]
    col = ["#a33", "#275d8c", "#444", "#2f6b46"][p.sig % 4]
    num = f'{p.L("invoice_no")} {p.v("invoice_no", plain=True)}' if p.shown("invoice_no") else ""       # ink cannot be read on the coloured bar
    dt = f'{p.L("invoice_date")} {p.v("invoice_date")}' if p.shown("invoice_date") else ""
    own = p.t if not p.supplier_printed else lambda x: esc(str(x))
    body = f'''<div class="rb"><span>{p.L("title")}</span><span>{num}</span></div><div class="row"><div class="to"><div class="l">{p.L("buyer")}</div><div class="bn">{p.t(b["name"])}</div><div>{ad(p, b, "<br>")}</div></div><div class="r">{dt}<div>{p.L("terms")} {p.t(d["terms"])}</div><div>{p.L("due")} {p.t(p.date(d["due"]))}</div></div></div>
    <div class="row li">{p.kv("place_of_supply", sep=" ", tag="span")}{p.kv("buyer_gstin", sep=" ", tag="span", cls="end") or "<span></span>"}</div>
    {p.items(["desc", "hsn", "qty", "unit", "rate", "gst", "amount"], pad=24, foot=False)}<div class="row"><div class="w">{p.words(sep="<br>")}</div>{tot(money_rows(p))}</div>
    <div class="row ft"><div class="f1">{p.bank()}{p.terms(2)}</div><div class="bx"><div class="l">{["Issued by", "For and on behalf of", "Yours faithfully"][p.sig % 3]}</div><div class="pn">{p.v("supplier_name")}</div>{second_name(p)}<div>{ad(p, s, "<br>")}</div><div>{own(s["email"])}</div>{p.kv("supplier_gstin", sep=" - ")}<div class="sg">{p.L("sign")}</div></div></div>'''
    css = f'''#page{{font-size:13px;padding:30px 40px}}.rb{{display:flex;justify-content:space-between;background:{col};color:#fff;font-size:16px;padding:9px 14px;margin:0 -40px 24px;padding-left:40px;padding-right:40px}}.l{{color:{col};font-size:12px}}.rb .l{{color:#fff}}.bn{{font-size:18px;font-weight:700}}.li{{border-top:1px solid {col};border-bottom:1px solid {col};margin:16px 0;padding:6px 0}}.kv .l{{font-size:12px}}.items th{{text-align:left;border-bottom:1px solid {col};padding:5px 6px;color:{col}}}.items td{{padding:5px 6px}}.items tr:nth-child(even) td{{background:#f6f6f6}}
    .w{{width:46%;padding-top:10px}}.tot{{width:310px;margin-top:8px}}.tot td{{padding:3px 6px}}.total td{{border-top:2px solid {col};font-size:16px;font-weight:700}}.ft{{margin-top:44px;align-items:flex-end}}.f1{{max-width:330px;font-size:11px}}.bx{{border:1px solid {col};padding:10px 14px;width:310px}}.pn{{font-size:17px;font-weight:700}}.sg{{margin-top:40px;text-align:right;font-size:11px}}.terms{{margin-top:10px}}'''
    return body, css, 794, 1080


# ---- 3: seller in the upper right corner, captions under the values ---------------------------------------------
def caption_below(p: Page):
    relabel(p, ["Net Amount", "Net Value", "Net Amount (before GST)"])
    if p.sig % 2:
        own_ship(p, .6)
    d = p.d
    s, b, sh = d["supplier"], d["buyer"], d["ship"]
    cap = lambda k, x, c="": f'<div class="cp {c}"><div class="x">{x or "&nbsp;"}</div><div class="l">{k}</div></div>'
    f = lambda n, c="": cap(p.L(lab(n)), p.v(n), c) if p.shown(n) else ""
    ship = f'<div class="pt"><i>{p.L("ship")}</i><div class="nm">{p.t(sh["name"])}</div>{ad(p, sh, "<br>")}{cap(p.L("gstin"), p.t(sh["gstin"]))}</div>' if sh else ""
    body = f'''<div class="hd"><div class="lf"><div class="ti">{p.L("title")}</div><div class="g2">{f("invoice_date")}{f("invoice_no")}{f("place_of_supply")}{cap(p.L("dc_no"), p.t(d["dc_no"]))}</div></div><div class="rt"><div class="pn">{p.v("supplier_name")}</div>{second_name(p)}{ad(p, s, "<br>")}<br>{s["phone"]}{f("supplier_gstin")}</div></div>
    <div class="two"><div class="pt"><i>{p.L("buyer")}</i><div class="nm">{p.t(b["name"])}</div>{ad(p, b, "<br>")}{f("buyer_gstin")}</div>{ship}</div>{p.items(["sn", "desc", "hsn", "qty", "rate", "gst", "amount"], pad=36, foot=False)}
    <div class="hz">{"".join(f'<div class="cp {c}"><div class="x">{v or "&nbsp;"}</div><div class="l">{a}</div></div>' for c, a, v in money_rows(p))}</div>{f("amount_in_words", "wd")}<div class="row e"><div>{p.bank()}{p.terms(3)}</div>{p.sign()}</div>'''
    css = '''#page{font-size:12.5px;padding:36px 40px;color:#1c1c28}.hd{display:flex;justify-content:space-between;gap:24px}.lf{width:52%}.rt{text-align:right;width:46%}.ti{font-size:27px;font-weight:300;margin-bottom:14px}.pn{font-size:19px;font-weight:700}.g2{display:grid;grid-template-columns:1fr 1fr;gap:10px}.cp{margin-top:4px}.cp .x{border-bottom:1px solid #888;font-size:13.5px;padding-bottom:1px}.cp .l{font-size:9.5px;color:#555;line-height:1.5}.rt .cp{width:max-content;margin:8px 0 0 auto;text-align:right}
    .two{display:flex;gap:30px;margin:22px 0}.pt{flex:1;max-width:340px}.pt .cp{margin-top:8px;width:200px}.nm{font-weight:700;font-size:14px}.items th{border-top:1px solid #333;border-bottom:1px solid #333;padding:5px;font-weight:600}.items td{padding:4px 5px}.hz{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:14px;border-top:1px solid #333;padding-top:8px}.hz .cp{min-width:86px;text-align:right}.hz .total .x{font-size:18px;font-weight:700}.wd{margin-top:16px}.e{margin-top:28px;font-size:11px}.terms{margin-top:8px}.sign{text-align:center}'''
    return body, css, 794, 1000


# ---- 4: half sheet, TO above FROM, number and date at the foot --------------------------------------------------
def to_from_half(p: Page):
    relabel(p, ["Assessable value", "Sub total", "Total before GST"])
    d = p.d
    s, b, sh = d["supplier"], d["buyer"], d["ship"]
    row = lambda k, x: f'<tr><th>{k}</th><td>{x}</td></tr>'
    code = lambda f: f'<div class="gs">{p.v(f) or "&nbsp;"} <span class="l">({p.L("gstin")})</span></div>' if p.shown(f) else ""       # the label follows the number
    to = row("TO", f'<b>{p.t(b["name"])}</b>, {ad(p, b)}{code("buyer_gstin")}')
    dl = row("DELIVER TO", f'{ad(p, sh)}<div class="gs">{p.t(sh["gstin"])} <span class="l">({p.L("gstin")})</span></div>') if sh else ""
    fr = row("FROM", f'<b>{p.v("supplier_name")}</b>{second_name(p)}<div>{ad(p, s)}</div>{code("supplier_gstin")}')
    it = lambda it, desc: f'<tr><td>{p.t(it["qty"])} {it["unit"]}</td><td>{p.t(desc)}</td><td>{it["hsn"]}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{it["gst"].normalize():f}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    fv = lambda f: f'<td><span class="l">{p.L(f)}</span> <b>{p.v(f)}</b></td>' if p.shown(f) else ""
    body = f'''<table class="pt">{to}{dl}{fr}</table><table class="it"><tr><th>{p.L("qty")}</th><th>{p.L("desc")}</th><th>{p.L("hsn")}</th><th class="r">{p.L("rate")}{" (Incl. Tax)" if d["tax_incl"] else ""}</th><th class="r">GST%</th><th class="r">{p.L("amount")}</th></tr>{lines(p, it, 6)}</table>
    <div class="row"><div class="lw">{p.words(sep=" ")}{p.terms(2)}</div>{tot(money_rows(p))}</div><table class="no"><tr>{fv("invoice_no")}{fv("invoice_date")}{fv("place_of_supply")}</tr></table><div class="row lo"><div class="ti">{p.L("title")}</div>{p.sign()}</div>'''
    css = '''#page{font-size:12px;padding:18px 20px}.pt th{width:92px;border:1px solid #222;padding:4px 6px;font-size:11px;vertical-align:middle}.pt td{border:1px solid #222;padding:4px 8px}.n2{display:inline-block;padding-left:8px}.gs{font-size:14px;letter-spacing:.6px}.l{font-size:10px;letter-spacing:0}.it{margin:8px 0}.it th{border-bottom:1px solid #222;padding:2px 5px;font-size:11px}.it td{padding:2px 5px}.lw{width:50%}.tot{width:46%}.tot td{padding:1px 5px}.total td{border-top:1px solid #222;font-weight:700;font-size:14px}.no{margin:10px 0;border:2px solid #222}.no td{padding:5px 8px;font-size:13px}.ti{font-size:12px;font-weight:700}.lo{align-items:flex-end}.sign{text-align:right}.terms{font-size:10px;margin-top:6px}'''
    return body, css, 700, 500


# ---- 5: challan and invoice in one, filled in by hand, the seller's stamp box at the foot ------------------------
def challan_invoice(p: Page):
    relabel(p, ["Sub Total", "Assessable Value", "Net Amount"])
    own_ship(p, .7)
    d = p.d
    s, b, sh = d["supplier"], d["buyer"], d["ship"]
    ink = ["#14406b", "#5a1a1a", "#1d5130"][p.sig % 3]
    ln = lambda a, x: f'<div class="ln"><span class="l">{a}</span><span class="u">{x or "&nbsp;"}</span></div>'
    fl = lambda f: ln(p.L(lab(f)), p.v(f)) if p.shown(f) else ""
    row = lambda it, desc: f'<tr><td>{p.t(it["sn"])}</td><td>{p.t(desc)}</td><td>{p.t(it["hsn"])}</td><td>{p.t(str(it["qty"]) + " " + it["unit"])}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    no = f'<div class="no">{p.L("invoice_no")} <b>{p.v("invoice_no", plain=True)}</b></div>' if p.shown("invoice_no") else ""      # the number is pre-printed in the book
    gc = f'<div class="gc"><span class="l">{p.L("gstin")}</span> {cells(p, "buyer_gstin")}</div>' if p.shown("buyer_gstin") and p.sig % 2 else fl("buyer_gstin")
    body = f'''<div class="row hd"><div><div class="ti">DELIVERY CHALLAN CUM {p.L("title")}</div>{fl("invoice_date")}</div>{no}</div><div class="two"><div><h4>{p.L("ship")}</h4>{ln("Name", p.t(sh["name"]) if sh else p.t("Self"))}{ln("Place", p.t(sh["line2"] + ", " + sh["city"]) if sh else "")}{ln(p.L("gstin"), p.t(sh["gstin"])) if sh else ""}</div>
    <div><h4>{p.L("buyer")}</h4>{ln("Name", p.t(b["name"]) if b else p.t("Cash"))}{ln("Place", p.t(b["line2"] + ", " + b["city"])) if b else ""}{gc}{fl("place_of_supply")}</div></div><table class="it"><tr><th>{p.L("sn")}</th><th style="width:38%">{p.L("desc")}</th><th>{p.L("hsn")}</th><th>{p.L("qty")}</th><th class="r">{p.L("rate")}</th><th class="r">{p.L("amount")}</th></tr>{lines(p, row, 6)}{blank(6, 7 - len(d["items"]))}</table>
    <div class="bt"><div>{fl("amount_in_words")}<div class="st"><div class="pn">{p.v("supplier_name", plain=True)}</div>{second_name(p)}<div>{ad(p, s)}</div>{p.kv("supplier_gstin", plain=True, sep=": ")}<div>{p.L("phone")} {s["phone"]}</div></div></div><div>{tot(money_rows(p))}{p.sign()}</div></div>{p.terms(2)}'''
    css = CELL_CSS.replace("#555", ink) + f'''#page{{font-size:12.5px;padding:24px 26px;color:{ink}}}.hd{{border-bottom:2px solid {ink};padding-bottom:6px}}.ti{{font-weight:700;font-size:14px}}.no{{font-size:16px;color:#b01818}}.no b{{font-size:20px}}.two{{display:grid;grid-template-columns:1fr 1.25fr;gap:16px;margin:8px 0}}h4{{font-size:11.5px;background:{ink}18;padding:2px 6px}}.ln{{display:flex;flex-wrap:wrap;align-items:flex-end;gap:6px;padding-top:2px}}.l{{font-size:11px}}.u{{flex:1 1 110px;border-bottom:1px solid {ink}88;min-height:22px}}.gc{{padding-top:6px;font-size:11.5px}}
    .it th{{border:1px solid {ink};padding:3px 5px;font-size:11.5px}}.it td{{border-left:1px solid {ink};border-right:1px solid {ink};height:26px;padding:3px 5px 0}}.it{{border-bottom:1px solid {ink}}}.bt{{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:6px}}.tot td{{border-bottom:1px solid {ink}55;padding:2px 5px}}.total td{{font-weight:700;font-size:14px}}.st{{border:2px solid {ink};border-radius:10px;text-align:center;padding:8px;margin-top:14px;font-size:11.5px}}.pn{{font-size:17px;font-weight:700}}.sign{{text-align:right;margin-top:8px}}.terms{{font-size:10px;margin-top:8px}}'''
    return body, css, 720, 860


# ---- 6: paper roll in capitals, every line KEY....VALUE, customer first --------------------------------------------
def leader_slip(p: Page):
    relabel(p, ["Sub Total", "Net Amount", "Assessable Value"])
    d = p.d
    s, b = d["supplier"], d["buyer"]
    ld = lambda a, x, c="": f'<div class="ld {c}"><span>{a}</span><i></i><span>{x}</span></div>'
    fl = lambda f: ld(p.L(lab(f)), p.v(f)) if p.shown(f) else ""
    row = lambda it, desc: f'<tr><td>{p.t(desc)}<br>{it["hsn"]} {p.t(it["qty"])}{it["unit"]} @{p.t(p.money(it["rate"]))} {it["gst"].normalize():f}%</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    cu = f'<div>{p.L("buyer")}: {p.t(b["name"])}</div>{fl("buyer_gstin")}{fl("place_of_supply")}' if b else ld("Customer", "CASH")
    se = f'<div class="pn">{p.v("supplier_name")}</div>{second_name(p)}<div>{esc(s["line2"])}, {s["city"]} {s["pin"]}</div>'
    inv = f'{fl("invoice_date")}{fl("invoice_no")}{ld("Terminal", f"T{p.sig % 9 + 1}-{p.sig % 900 + 100}")}'
    head = inv + "<hr>" + cu if p.swap else cu + "<hr>" + inv
    body = f'''<div class="c tt">{p.L("title")}</div>{head}<hr><table>{lines(p, row, 2)}</table><hr>{"".join(ld(a, v, c) for c, a, v in money_rows(p))}<hr>{p.words(sep=": ")}<div class="c sl">{se}</div>{fl("supplier_gstin")}{ld(p.L("phone"), s["phone"])}{p.note_html("far")}'''
    css = '''#page{font-size:11.5px;padding:14px 12px;line-height:1.38}.tt{font-size:14px;letter-spacing:2px;margin-bottom:6px}hr{border:0;border-top:1px dotted #222;margin:5px 0}.ld{display:flex;flex-wrap:wrap;align-items:baseline}.ld i{flex:1 1 12px;border-bottom:1px dotted #555;margin:0 4px}.ld>span:last-child{text-align:right}.total{font-size:16px;font-weight:700}.sl{margin:10px 0 4px}[data-f=supplier_name]{white-space:normal}.pn{font-size:16px;font-weight:700}td{padding-bottom:3px}td+td{padding-left:8px;vertical-align:bottom}.note{max-width:250px}.syn{font-size:7.5px;letter-spacing:0}'''
    return body, css, 288, 0


# ---- 7: numbers in one strip under their heads, tax table with a column for each rate ------------------------------
def rate_columns(p: Page):
    relabel(p, ["Assessable Value", "Taxable Turnover", "Net Amount"])
    if p.sig % 3:
        own_ship(p, .8)
    d = p.d
    s, b, sh = d["supplier"], d["buyer"], d["ship"]
    inter, T = d["inter"], taxes(p)
    strip = [(f'Our {p.L("gstin")}', p.v("supplier_gstin"))] if p.shown("supplier_gstin") else []
    strip += [(p.L("invoice_no"), p.v("invoice_no"))] if p.shown("invoice_no") else []
    strip += [(p.L("invoice_date"), p.v("invoice_date"))] if p.shown("invoice_date") else []
    strip += [(f'Your {p.L("gstin")}', p.v("buyer_gstin"))] if p.shown("buyer_gstin") else []
    strip += [(f'Consignee {p.L("gstin")}', p.t(sh["gstin"]))] if sh else []
    if p.swap:
        strip.reverse()
    R = [[p.L("taxable_value")] + [p.t(p.money(x["base"])) if p.has("taxable_value") else "" for x in d["slabs"]] + [p.v("taxable_value")]] if p.shown("taxable_value") else []
    for t in T:
        on = (t == "igst") == inter
        R.append([p.L(t)] + [p.t(p.money(x["tax"] if inter else x["tax"] / 2)) if on else "" for x in d["slabs"]] + [p.v(t, dash=True)])
    if not T:
        R.append([p.L("tax_total")] + [p.t(p.money(x["tax"])) for x in d["slabs"]] + [p.t(p.money((d["cgst"] or 0) + (d["sgst"] or 0)))])
    tx = f'<table class="tx"><tr><th>GST</th>{"".join(f"<th>{x["rate"].normalize():f}%</th>" for x in d["slabs"])}<th>All rates</th></tr>' + "".join("<tr>" + "".join(f"<td{' class=k' if i == 0 else ''}>{x}</td>" for i, x in enumerate(r)) + "</tr>" for r in R) + "</table>"
    body = f'''<div class="c ti">{p.L("title")}</div><div class="row"><div class="q"><div class="pn">{p.v("supplier_name")}</div>{second_name(p)}{ad(p, s)}</div><div class="q r"><small>{p.L("buyer")}</small><div class="pn">{p.t(b["name"])}</div>{ad(p, b)}{f"<div><small>{p.L("ship")}</small> {ad(p, sh)}</div>" if sh else ""}</div></div>
    <table class="sp"><tr>{"".join(f"<th>{a}</th>" for a, _ in strip)}</tr><tr>{"".join(f"<td>{x or '&nbsp;'}</td>" for _, x in strip)}</tr></table>{p.items(["sn", "desc", "hsn", "gst", "qty", "unit", "rate", "disc", "amount"], pad=24)}{tot(money_rows(p, ("adj",)), "aj") if d["bill_disc"] or d["freight"] else ""}{tx}<div class="row lo"><div class="w">{p.kv("place_of_supply")}{p.words()}{p.terms(3)}</div><div>{tot(money_rows(p, ("round", "total", "dues")))}{p.sign()}</div></div>'''
    css = '''#page{font-size:11px;padding:22px 26px}.ti{font-size:15px;font-weight:700;border:1px solid #222;padding:3px;margin-bottom:8px}.q{width:48%}.pn{font-size:15px;font-weight:700}small{font-size:9.5px}.sp{margin:10px 0}.sp th{background:#222;color:#fff;font-weight:400;font-size:9.5px;padding:3px 6px;border:1px solid #222}.sp td{border:1px solid #222;padding:4px 6px;font-size:12px}.items th{border-bottom:1px solid #222;border-top:1px solid #222;padding:3px 5px}.items td{padding:2px 5px}.foot td{border-top:1px solid #aaa}
    .tx{margin:8px 0}.tx th,.tx td{border:1px solid #222;padding:3px 7px;text-align:right}.tx .k{text-align:left}.tx td:last-child{font-weight:700}.aj{width:46%;margin-left:auto}.tot td{padding:2px 6px}.lo>div:last-child{width:44%}.w{width:50%}.total td{font-size:16px;font-weight:700;border-top:2px solid #222;border-bottom:2px solid #222}.terms{margin-top:8px;font-size:10px}.sign{text-align:right;margin-top:8px}'''
    return body, css, 794, 980


# ---- 8: bill of an online service, a centred card; seller only in the small print ------------------------------------
def online_card(p: Page):
    relabel(p, ["Subtotal", "Sub total", "Net amount"])
    d = p.d
    s, b = d["supplier"], d["buyer"]
    col = ["#0a7cff", "#7a3cf0", "#e0532b", "#0b9a6d"][p.sig % 4]
    kv = lambda a, x, c="": f'<div class="kr {c}"><span>{a}</span><span>{x}</span></div>'
    fl = lambda f: kv(p.L(lab(f)), p.v(f)) if p.shown(f) else ""
    row = lambda it, desc: f'<tr><td>{p.t(desc)}<div class="g">{it["hsn"]} &middot; {p.t(it["qty"])} {it["unit"]} x {p.t(p.money(it["rate"]))}</div></td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    sub = " &middot; ".join(x for x in (f'{p.L("invoice_no")} {p.v("invoice_no")}' if p.shown("invoice_no") else "", f'{p.L("invoice_date")} {p.v("invoice_date")}' if p.shown("invoice_date") else "") if x)
    sell = [f'{p.L("seller")}: {p.v("supplier_name")}{second_name(p)}', ad(p, s)] + ([f'{p.L("gstin")} {p.v("supplier_gstin")}'] if p.shown("supplier_gstin") else []) + [s["web"]]
    cust = kv(p.L("buyer"), p.t(b["name"])) + kv("Address", ad(p, b)) + fl("buyer_gstin") + fl("place_of_supply")
    body = f'''<div class="cd"><div class="c">{p.logo(50, col)}<div class="ti">{p.L("title")}</div><div class="sb">{sub}</div></div><h3>Order summary</h3><table>{lines(p, row, 2)}</table>{"".join(kv(a, v, c) for c, a, v in money_rows(p))}{f'<div class="wd">{p.L("amount_in_words")}: {p.v("amount_in_words")}</div>' if p.shown("amount_in_words") else ""}
    <h3>Customer</h3>{cust}<h3>Payment</h3>{kv("Method", "Bank transfer")}{kv(p.L("due"), p.t(p.date(d["due"])))}</div><div class="sm">{"<br>".join(sell)}{p.terms(2)}</div>'''
    css = f'''#page{{font-size:13px;padding:34px 60px;background:#f1f3f6}}.cd{{background:#fff;border-radius:12px;border-top:6px solid {col};padding:26px 34px}}.ti{{font-size:22px;font-weight:700;margin-top:6px}}.sb{{color:#444;margin-top:4px}}h3{{font-size:12px;color:{col};margin:20px 0 6px;border-bottom:1px solid #ddd;padding-bottom:3px}}td{{padding:5px 0;border-bottom:1px solid #f0f0f0}}.g{{font-size:11px;color:#666}}.kr{{display:flex;justify-content:space-between;gap:24px;padding:3px 0}}.kr>span:first-child{{color:#555;white-space:nowrap}}.kr>span:last-child{{text-align:right}}.total{{font-size:18px;font-weight:700;border-top:1px solid #333;margin-top:4px;padding-top:6px}}.wd{{font-size:11.5px;color:#444;margin-top:6px}}.sm{{font-size:11px;color:#444;text-align:center;padding:16px 20px;line-height:1.55}}.sm .terms{{margin-top:8px;font-size:10px}}'''
    return body, css, 640, 860


_ALL = ["hardware", "electronics", "grocery", "stationery", "auto", "garment"]
FAMILIES = {
    "party_matrix": F(party_matrix, "train", _ALL, ["Fira Sans", "Arimo", "Carlito", "Noto Sans"], n=(2, 6)),
    "seller_at_foot": F(seller_at_foot, "train", _ALL + ["service", "transport"], ["Bitter", "Lato", "Source Sans 3", "PT Serif"], n=(2, 5)),
    "caption_below": F(caption_below, "train", _ALL + ["service"], ["Nunito Sans", "Open Sans", "Work Sans", "Crimson Text"], n=(2, 5)),
    "to_from_half": F(to_from_half, "train", _ALL + ["transport", "pharma"], ["Arimo", "Tinos", "DM Mono", "Asap Condensed"], n=(2, 5)),
    "challan_invoice": F(challan_invoice, "train", ["hardware", "auto", "garment", "stationery"], ["Barlow", "Tinos", "Fira Sans"], entry="hand", n=(1, 5), b2c=0.1),
    "leader_slip": F(leader_slip, "train", ["grocery", "pharma", "food", "auto"], ["Overpass Mono", "IBM Plex Mono", "Inconsolata", "Saira Condensed"], dpr=3, n=(2, 6), b2c=0.25),
    "rate_columns": F(rate_columns, "train", ["grocery", "stationery", "pharma"], ["Roboto Condensed", "Arimo", "Tinos", "Fira Sans"], dpr=2.1, n=(5, 10)),
    "online_card": F(online_card, "train", ["service", "electronics", "stationery", "garment"], ["DM Sans", "Inter", "Poppins", "Lato"], n=(2, 5)),
}
HAND_OK = ("party_matrix", "seller_at_foot", "to_from_half")
SWAPS = ()
