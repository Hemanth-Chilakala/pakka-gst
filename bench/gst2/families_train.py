"""Ten layouts for the training split of version 2. None is used in any test.

Each function takes a bench.gst.layout.Page and returns (body html, css, width in css px, minimum height), like bench/gst/templates.py.
"""
from __future__ import annotations

import random
import unicodedata
from decimal import Decimal as D

from bench.gst.content import amount_words
from bench.gst.layout import RUPEE, Page, esc
from bench.gst.templates import F

EXTRA_FONTS = True
HAND_FONTS = ["Kalam", "Patrick Hand", "Handlee", "Architects Daughter", "Indie Flower", "Dekko", "Coming Soon", "Gloria Hallelujah", "Nothing You Could Do", "Cedarville Cursive"]

# Labels in Gujarati and Marathi; every key that the layouts of these two languages print.
GU = {"gstin": ["જીએસટીઆઈએન", "જીએસટી નં."], "invoice_no": ["બિલ નં.", "ઇન્વોઇસ નં."], "invoice_date": ["તારીખ", "બિલ તારીખ"], "place_of_supply": ["સપ્લાયનું સ્થળ"],
      "taxable_value": ["કરપાત્ર રકમ", "કરપાત્ર મૂલ્ય"], "cgst": ["સીજીએસટી"], "sgst": ["એસજીએસટી"], "igst": ["આઈજીએસટી"], "total": ["કુલ રકમ", "ચોખ્ખી રકમ"], "amount_in_words": ["રકમ શબ્દોમાં", "અંકે રૂપિયા"],
      "buyer": ["ખરીદનાર", "ગ્રાહકનું નામ"], "ship": ["માલ મોકલવાનું સ્થળ"], "seller": ["વેચનાર"], "state": ["રાજ્ય"], "phone": ["ફોન", "મો."], "sn": ["ક્રમ"], "desc": ["માલની વિગત", "વિગત"], "hsn": ["એચએસએન"],
      "qty": ["નંગ", "જથ્થો"], "unit": ["એકમ"], "rate": ["ભાવ"], "disc": ["વળતર %"], "amount": ["રકમ"], "gst": ["જીએસટી %"], "gross": ["સરવાળો"], "less": ["વળતર"], "freight": ["ભાડું"], "round": ["રાઉન્ડ ઓફ"],
      "prev": ["અગાઉની બાકી"], "due_total": ["કુલ બાકી"], "bank": ["બેંકની વિગત"], "sign": ["અધિકૃત સહી"], "title": ["ટેક્સ ઇન્વોઇસ", "વેચાણ બિલ"], "tax_total": ["કુલ જીએસટી"], "terms_h": ["શરતો"], "lr": ["એલ.આર. નં."], "dc_no": ["ચલણ નં."]}
MR = {"gstin": ["जीएसटी क्रमांक", "जीएसटीआयएन"], "invoice_no": ["बिल क्र.", "पावती क्र."], "invoice_date": ["दिनांक", "तारीख"], "place_of_supply": ["पुरवठ्याचे ठिकाण"], "taxable_value": ["करपात्र रक्कम", "करपात्र मूल्य"],
      "cgst": ["सीजीएसटी"], "sgst": ["एसजीएसटी"], "igst": ["आयजीएसटी"], "total": ["एकूण रक्कम", "एकूण"], "amount_in_words": ["अक्षरी रुपये", "रक्कम अक्षरी"], "buyer": ["ग्राहकाचे नाव", "श्री./मे."], "ship": ["माल पाठविण्याचे ठिकाण"],
      "seller": ["विक्रेता"], "state": ["राज्य"], "phone": ["फोन", "मो."], "sn": ["अ.क्र."], "desc": ["मालाचा तपशील", "तपशील"], "hsn": ["एचएसएन"], "qty": ["नग", "प्रमाण"], "unit": ["एकक"], "rate": ["दर"], "disc": ["सूट %"],
      "amount": ["रक्कम"], "gst": ["जीएसटी %"], "gross": ["बेरीज"], "less": ["सूट"], "freight": ["वाहतूक खर्च"], "round": ["राउंड ऑफ"], "prev": ["मागील बाकी"], "due_total": ["एकूण बाकी"], "bank": ["बँक तपशील"],
      "sign": ["अधिकृत सही"], "title": ["कर बीजक", "विक्री बिल"], "tax_total": ["एकूण जीएसटी"], "terms_h": ["अटी"], "lr": ["बिल्टी क्र."], "dc_no": ["चलन क्र."]}


# ---- shared pieces --------------------------------------------------------------------------------------------
def to_gujarati(s: str) -> str:
    """Devanagari to Gujarati, letter by letter: the two blocks have the same order, 0x180 apart."""
    return "".join(chr(ord(c) + 0x180) if "\u0900" <= c <= "\u0963" else c for c in unicodedata.normalize("NFD", s))


def regional(p: Page, labels: dict, gujarati=False):
    """Swap the Hindi labels of a page for another language. Values stay in English, as on most such bills."""
    r = random.Random(p.sig + 11)
    own = {k: r.choice(v) for k, v in labels.items()}
    only, pick, first, sep = p.lang == "hi", p.pick, p.bi_order, p.bi_sep

    def label(key):
        en = pick[key][0]
        if key not in own:
            return esc(en)
        return esc(own[key] if only else en + sep + own[key] if first else own[key] + sep + en)

    p.L, p.lang = label, "bi"
    d = p.d
    if p.val["amount_in_words"]:
        p.val["amount_in_words"] = amount_words(D(d["words_amount"]), p.words_style)
    if gujarati:
        d["supplier"]["name_hi"] = to_gujarati(d["supplier"]["name_hi"])
        for it in d["items"]:
            it["desc_hi"] = to_gujarati(it["desc_hi"])
        if p.val["place_of_supply"]:
            b = d["buyer"]
            n, c = b["state_name"], b["state"]
            p.val["place_of_supply"] = [f"{n} ({c})", f"{c}-{n}", f"{n}, Code: {c}", n, f"{c} - {n}"][p.pos_style]


def second_name(p: Page, cls="n2"):
    return f'<div class="{cls}" data-also="supplier_name">{esc(p.d["supplier"]["name_hi"])}</div>' if p.lang != "en" else ""


def cells(p: Page, field: str, n=15):
    """A code with one box per character; empty boxes when nothing is entered."""
    if not p.has(field):
        dash = p.v(field)
        return '<span class="cx">' + "".join(f'<u class="cb">{dash if i == 0 and dash else "&nbsp;"}</u>' for i in range(n)) + "</span>"
    first = field not in p.seen
    p.seen.add(field)
    plain = field.startswith("supplier") and p.supplier_printed
    out = f'<span class="cx" data-f="{field}">' + "".join(f'<u class="cb">{esc(c) if plain else p._entry(c)}</u>' for c in p.val[field]) + "</span>"
    return out + (p.note_html("near", field) if first else "")


CELL_CSS = ".cx{display:inline-block;white-space:nowrap;padding-left:1px}.cb{display:inline-block;width:1.36em;text-align:center;border:1px solid #555;margin-left:-1px;text-decoration:none;line-height:1.45}.cb .hw{font-size:1.12em;line-height:1}"


def lab(field):
    return "gstin" if field.endswith("gstin") else field


def up(p: Page, field, cls=""):
    """Label above the value."""
    return f'<div class="up {cls}"><div class="l">{p.L(lab(field))}</div><div class="x">{p.v(field) or "&nbsp;"}</div></div>' if p.shown(field) else ""


def upo(p: Page, key, text):
    return f'<div class="up"><div class="l">{p.L(key)}</div><div class="x">{p.t(text)}</div></div>'


def taxes(p: Page):
    return [] if "cgst" in p.missing and "sgst" in p.missing else [t for t in ("cgst", "sgst", "igst") if p.shown(t)]


def money_rows(p: Page, parts=("adj", "taxable", "tax", "round", "total", "dues")):
    """Page.rows, but only the named parts: (class, label, value)."""
    d, R = p.d, []
    if "adj" in parts and (d["bill_disc"] or d["freight"]):
        R.append(("sub", p.L("gross"), p.t(p.money(d["lines"]))))
        if d["bill_disc"]:
            R.append(("sub", p.L("less"), p.t("(-) " + p.money(d["bill_disc"]))))
        if d["freight"]:
            R.append(("sub", p.L("freight"), p.t(p.money(d["freight"]))))
    if "taxable" in parts and p.shown("taxable_value"):
        R.append(("taxable", p.L("taxable_value"), p.v("taxable_value")))
    if "tax" in parts:
        one = d["slabs"][0]["rate"] if len(d["slabs"]) == 1 else None
        if not taxes(p) and not d["inter"]:
            R.append(("tax", p.L("tax_total"), p.t(p.money((d["cgst"] or 0) + (d["sgst"] or 0)))))
        for t in taxes(p):
            rate = f' {(one if t == "igst" else one / 2).normalize():f}%' if one is not None and p.val.get(t) and d[t] is not None else ""
            R.append(("tax", p.L(t) + rate, p.v(t, dash=True)))
    if "round" in parts and d["round_off"]:
        R.append(("sub", p.L("round"), p.t(p.money(d["round_off"]))))
    if "total" in parts and p.shown("total"):
        R.append(("total", p.L("total"), cur(p) + p.v("total")))
    if "dues" in parts and d.get("prev"):
        R += [("sub", p.L("prev"), p.t(p.money(d["prev"]))), ("due", p.L("due_total"), p.t(p.money(d["prev"] + d["total"])))]
    return R


def cur(p):
    c = p.cur.replace("₹", RUPEE)
    return f"{c.strip()} " if c and p.entry == "hand" else c


def tot(R, cls=""):
    return f'<table class="tot {cls}">' + "".join(f'<tr class="{c}"><td>{a}</td><td class="r">{b}</td></tr>' for c, a, b in R) + "</table>"


def tax_summary(p: Page, cls="", foot="Total"):
    """Tax per rate; the scored taxable value and taxes stand in the last line, under their column heads."""
    d, T, tv = p.d, taxes(p), p.shown("taxable_value")
    heads = ["GST %"] + [p.L("taxable_value")] * tv + [p.L(t) for t in T] + [p.L("tax_total")]
    body = ""
    for s in d["slabs"]:
        part = {"igst": s["tax"]} if d["inter"] else {"cgst": s["tax"] / 2, "sgst": s["tax"] / 2}
        row = [f'{s["rate"].normalize():f}%'] + [p.money(s["base"])] * tv + [p.money(part[t]) if t in part else "" for t in T] + [p.money(s["tax"])]
        body += "<tr>" + "".join(f'<td class="r">{p.t(x)}</td>' for x in row) + "</tr>"
    last = [foot] + [p.v("taxable_value")] * tv + [p.v(t, dash=True) for t in T] + [p.t(p.money(sum(d[t] or 0 for t in ("cgst", "sgst", "igst"))))]
    return f'<table class="ts {cls}"><tr>' + "".join(f'<th class="r">{h}</th>' for h in heads) + f'</tr>{body}<tr class="last">' + "".join(f'<td class="r">{x}</td>' for x in last) + "</tr></table>"


def lines(p: Page, row, note_cols: int):
    """Item rows made by row(item), with the note that belongs into the table."""
    out, its = [], p.d["items"]
    for n, it in enumerate(its):
        out.append(row(it, it["desc_hi"] if p.hindi_items else it["desc"]))
        if n == (len(its) // 2 if len(its) > 1 else 0) and (note := p.note_html("table")):
            out.append(f'<tr><td colspan="{note_cols}">{note}</td></tr>')
    return "".join(out)


def blank(n, k):
    return ("<tr class='e'>" + "<td>&nbsp;</td>" * n + "</tr>") * max(0, k)


# ---- 1: the printed GST form of 2017, codes in boxes -----------------------------------------------------------
def gst_form_boxed(p: Page):
    d = p.d
    s, b = d["supplier"], d["buyer"]
    t = (lambda x: esc(str(x))) if p.supplier_printed else p.t
    code = lambda x: f'<span class="cx">{"".join(f"<u class=cb>{esc(c)}</u>" for c in x)}</span>'
    cx = lambda f: f'<div class="ln"><span class="l">{p.L("gstin")}</span> {cells(p, f)}</div>' if p.shown(f) else ""
    ln = lambda a, x: f'<div class="ln"><span class="l">{a}</span> {x}</div>'
    fv = lambda f: ln(p.L(f), p.v(f)) if p.shown(f) else ""
    who = lambda h, q, g: f'<td><div class="hh">{h}</div>{ln("Name", p.t(q["name"]))}{ln("Address", p.t(q["line1"] + ", " + q["line2"] + ", " + q["city"]))}{g}{ln(p.L("state"), p.t(q["state_name"]) + " &nbsp; Code " + code(q["state"]))}</td>'
    con = d["ship"] or b
    g2 = f'<div class="ln"><span class="l">{p.L("gstin")}</span> {p.t(con["gstin"])}</div>' if d["ship"] else ln(p.L("gstin"), "As above" if p.has("buyer_gstin") else "")
    two = [who(p.L("buyer"), b, cx("buyer_gstin")), who(p.L("ship"), con, g2)]
    inter = d["inter"]
    cols = ["sn", "desc", "hsn", "unit", "qty", "rate", "amount", "gst"] + (["tax"] if inter or not taxes(p) else ["c", "s"])
    body = f'''<div class="fr"><div class="row p">{cx("supplier_gstin") or "<span></span>"}<div class="cp">{["Original for Recipient", "Duplicate for Transporter", "Triplicate for Supplier"][p.sig % 3]}</div></div>
    <div class="c"><div class="pn">{p.v("supplier_name")}</div>{second_name(p)}<div>{t(s["line1"])}, {t(s["line2"])}, {t(s["city"])} - {t(s["pin"])}</div><div>{p.L("phone")} {s["phone"]}, {s["email"]}</div></div><div class="ti">{p.L("title")}</div>
    <table class="a"><tr><td>{fv("invoice_no")}{fv("invoice_date")}{ln("Reverse Charge (Y/N)", p.t("N"))}{ln(p.L("state"), esc(s["state_name"]) + " &nbsp; Code " + code(s["state"]))}</td><td>{ln("Transport Mode", p.t("Road"))}{ln(p.L("vehicle"), p.t(d["vehicle"]))}{ln("Date of Supply", p.t(p.date(d["dc_date"])))}{fv("place_of_supply")}</td></tr><tr>{"".join(two)}</tr></table>
    {p.items(cols, pad=46)}<table class="a z"><tr><td>{f'<div class="hh">{p.L("amount_in_words")}</div><div class="wd">{p.v("amount_in_words")}</div>' if p.shown("amount_in_words") else ""}{p.bank()}</td><td class="n">{tot(money_rows(p))}</td></tr>
    <tr><td>{p.terms(3)}</td><td class="c"><small>Certified that the particulars given above are true and correct</small>{p.sign()}</td></tr></table></div>'''
    css = CELL_CSS + '''#page{font-size:11.5px;padding:24px 26px}.fr{border:2px solid #333}.p{padding:7px 8px;align-items:center}.cp{border:1px solid #333;padding:2px 8px;font-size:10px}.pn{font-size:24px;font-weight:700}.n2{font-size:15px}.ti{text-align:center;font-weight:700;font-size:14px;background:#e6e6e6;border-top:1px solid #333;border-bottom:1px solid #333;margin-top:6px;padding:2px}
    .a td{border:1px solid #333;padding:4px 6px;width:50%}.a tr:first-child>td{border-top:0}.a td:first-child{border-left:0}.a td:last-child{border-right:0}.ln{padding:2px 0}.ln .l{display:inline-block;min-width:86px;color:#333}.hh{text-align:center;font-weight:700;background:#f0f0f0;margin:-4px -6px 3px;padding:2px;border-bottom:1px solid #333}
    .items th{background:#e6e6e6;border:1px solid #333;padding:3px 4px;text-align:center}.items td{border-left:1px solid #333;border-right:1px solid #333;padding:2px 5px}.items .foot td{border-top:1px solid #333;font-weight:700}.items{border-bottom:1px solid #333}.z .n{padding:0}.z .tot td{border:0;border-bottom:1px solid #999;padding:3px 7px;width:auto}.tot .total{font-weight:700;font-size:14px}.wd{min-height:32px}.bank{margin-top:6px}.terms{font-size:10px}.sign{text-align:right}'''
    return body, css, 794, 1060


# ---- 2: 58 mm paper roll ---------------------------------------------------------------------------------------
def roll_58mm(p: Page):
    d = p.d
    s, b = d["supplier"], d["buyer"]
    row = lambda it, desc: f'<tr><td colspan="3">{it["sn"]}. {p.t(desc)}</td></tr><tr class="q"><td>{p.t(it["qty"])} x {p.t(p.money(it["rate"]))}</td><td>{it["hsn"]}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    pair = lambda f: f'<div class="pr"><span>{p.L(lab(f))}</span><span>{p.v(f)}</span></div>' if p.shown(f) else ""
    R = money_rows(p, ("adj", "round", "total", "dues"))
    adj, rest = [r for r in R if r[0] == "sub" and r[1] in (p.L("gross"), p.L("less"), p.L("freight"))], []
    rest = [r for r in R if r not in adj]
    ln = lambda R: "".join(f'<div class="pr {c}"><span>{a}</span><span>{v}</span></div>' for c, a, v in R)
    tax = ln(money_rows(p, ("taxable", "tax")))
    body = f'''<div class="c"><div class="pn">{p.v("supplier_name")}</div>{second_name(p)}{esc(s["line2"])}<br>{s["city"]}-{s["pin"]}<br>{p.L("phone")} {s["phone"]}</div>{f'<div class="c">{p.L("gstin")}</div><div class="c gs">{p.v("supplier_gstin") or "&nbsp;"}</div>' if p.shown("supplier_gstin") else ""}<div class="st">**************************</div><div class="c">{p.L("title")}</div>
    {pair("invoice_no")}{pair("invoice_date")}{f'<div>{p.L("buyer")}</div><div>{p.t(b["name"])}</div>{pair("buyer_gstin")}{pair("place_of_supply")}' if b else ""}<hr><table>{lines(p, row, 3)}</table><hr>{ln(adj)}{tax}{ln(rest)}<hr>{f'<div class="w"><span class="l">{p.L("amount_in_words")}:</span> {p.v("amount_in_words")}</div>' if p.shown("amount_in_words") else ""}
    <div class="c">Items: {len(d["items"])} &nbsp; Counter {p.sig % 6 + 1}<br>{["No Exchange No Return", "Thank You !", "Home Delivery Available"][p.sig % 3]}</div>{p.note_html("far")}'''
    css = '''#page{font-size:10.5px;padding:10px 7px;line-height:1.3}[data-f=supplier_name]{white-space:normal}.pn{font-size:14px;font-weight:700;line-height:1.15}.gs{font-size:12px;font-weight:700}.st{overflow:hidden;white-space:nowrap;height:11px}hr{border:0;border-top:1px solid #222;margin:3px 0}.pr{display:flex;flex-wrap:wrap;justify-content:space-between;column-gap:6px}.pr span:last-child{margin-left:auto;text-align:right}.q td{padding-bottom:3px}.total{font-size:14px;font-weight:700;border-top:1px dashed #222;border-bottom:1px dashed #222;padding:2px 0;margin:2px 0}.note{max-width:205px;font-size:.95em}.w{margin-bottom:5px}.syn{font-size:7px;letter-spacing:0}'''
    return body, css, 222, 0


# ---- 3: a bill written as a letter -----------------------------------------------------------------------------
def letter_prose(p: Page):
    d = p.d
    s, b = d["supplier"], d["buyer"]
    iv = lambda f: p.v(f) or '<span class="bl"></span>'
    say = lambda f, text: text.format(l=p.L(lab(f)), v=iv(f)) if p.shown(f) else ""
    row = lambda it, desc: f'<tr><td>{p.t(desc)} <span class="g">({it["hsn"]}, GST {it["gst"].normalize():f}%)</span></td><td class="r">{p.t(it["qty"])} {it["unit"]}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    R = money_rows(p)
    own = say("supplier_gstin", ["We are registered under GST and our {l} is {v}.", "This firm holds {l} {v} in the State of " + esc(s["state_name"]) + "."][p.sig % 2])
    body = f'''<div class="hd"><div class="pn">{p.v("supplier_name")}</div>{second_name(p)}<div class="ad">{esc(s["line1"])} &middot; {esc(s["line2"])} &middot; {s["city"]} {s["pin"]} &middot; {s["landline"]}</div></div>
    <div class="row"><div>{say("invoice_no", "{l} {v}")}</div><div>{say("invoice_date", "{l} {v}")}</div></div><div class="to">To,<br>{p.t(b["name"])}<br>{p.t(b["line1"])}, {p.t(b["line2"])}<br>{p.t(b["city"])} - {p.t(b["pin"])}</div><div class="su">Sub: {p.L("title")} against your {p.L("po_no")} {p.t(d["po_no"])} of {p.t(p.date(d["po_date"]))}</div>
    <p>Dear Sir / Madam,</p><p>With reference to the above we submit our bill for the items listed below. {say("buyer_gstin", "Your {l} as per our record is {v}.")} {say("place_of_supply", "{l} is {v}.")}</p>
    <table class="it"><tr><th>{p.L("desc")}</th><th class="r">{p.L("qty")}</th><th class="r">{p.L("rate")}{" (Incl. Tax)" if d["tax_incl"] else ""}</th><th class="r">{p.L("amount")}</th></tr>{lines(p, row, 4)}{"".join(f'<tr class="m {c}"><td></td><td colspan="2" class="r">{a}</td><td class="r">{v}</td></tr>' for c, a, v in R)}</table>
    <p>{say("amount_in_words", "{l}: {v}.")} Kindly arrange payment on or before {p.t(p.date(d["due"]))}. {own}</p>{p.bank()}<div class="row e"><div>{p.terms(2)}</div>{p.sign()}</div>'''
    css = '''#page{font-size:14px;padding:52px 64px;line-height:1.5}.hd{text-align:right;border-bottom:1px solid #444;padding-bottom:8px;margin-bottom:22px}.pn{font-size:22px;letter-spacing:.4px}.ad{font-size:12px;color:#444}.to{margin:20px 0}.su{font-weight:700;margin-bottom:12px}p{margin:10px 0}.bl{display:inline-block;width:150px;border-bottom:1px solid #333}.it{margin:14px 0}.it th{font-weight:400;font-style:italic;border-bottom:1px solid #444}.it td{padding:3px 0 3px 8px}.it td:first-child{padding-left:0}.g{color:#555;font-size:12px}
    .m td{padding:1px 0 1px 8px}.total td{font-weight:700;padding-top:4px}.total td+td{border-top:1px solid #444}.bank{font-size:12.5px}.e{margin-top:30px}.terms{font-size:11px;color:#444;max-width:360px}.sign{text-align:center}'''
    return body, css, 794, 1123


# ---- 4: coloured side column, labels above the values ----------------------------------------------------------
def side_rail(p: Page):
    d = p.d
    s, b = d["supplier"], d["buyer"]
    dark = ["#1f2a44", "#22463c", "#4a1f3d", "#2d2d2d", "#0d4f6b"][p.sig % 5]
    ad = lambda q: f'<div>{p.t(q["line1"])}</div><div>{p.t(q["line2"])}</div><div>{p.t(q["city"])} {p.t(q["pin"])}</div><div>{p.t(q["state_name"])} ({q["state"]})</div>'
    sup = f'<div class="bk"><h4>{p.L("seller")}</h4><div class="nm">{p.v("supplier_name")}</div>{second_name(p)}{ad(s)}{up(p, "supplier_gstin")}</div>'
    buy = f'<div class="bk"><h4>{p.L("buyer")}</h4><div class="nm">{p.t(b["name"])}</div>{ad(b)}{up(p, "buyer_gstin")}{up(p, "place_of_supply")}</div>'
    rail = f'{p.logo(52, "#ffffff33")}{buy + sup if p.swap else sup + buy}<div class="bk sm">{p.bank()}</div>'
    row = lambda it, desc: f'<tr><td>{p.t(desc)}<div class="g">{p.L("hsn")} {it["hsn"]}</div></td><td class="r">{p.t(it["qty"])} {it["unit"]}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{it["gst"].normalize():f}%</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    big = f'<div class="big"><div class="l">{p.L("total")}</div><div>{cur(p)}{p.v("total")}</div></div>' if p.shown("total") else ""
    body = f'''<div class="rl">{rail}</div><div class="mn"><div class="ti">{p.L("title")}</div><div class="mm">{up(p, "invoice_no")}{up(p, "invoice_date")}{upo(p, "po_no", d["po_no"])}{upo(p, "due", p.date(d["due"]))}</div>{big}
    <table class="it"><tr><th>{p.L("desc")}</th><th class="r">{p.L("qty")}</th><th class="r">{p.L("rate")}{" (Incl. Tax)" if d["tax_incl"] else ""}</th><th class="r">GST</th><th class="r">{p.L("amount")}</th></tr>{lines(p, row, 5)}</table><div class="tr">{tot(money_rows(p))}</div>{up(p, "amount_in_words", "wd")}<div class="ft">{p.terms(3)}</div>{p.sign()}</div>'''
    css = f'''#page{{font-size:12px;padding-left:256px}}.rl{{position:absolute;left:0;top:0;bottom:0;width:256px;background:{dark};color:#fff;padding:30px 20px}}.mn{{padding:34px 34px 10px 30px}}h4{{font-weight:400;font-size:11px;letter-spacing:1px;border-bottom:1px solid #ffffff66;margin-bottom:6px;padding-bottom:2px}}.bk{{margin-top:22px}}.nm{{font-size:15px;font-weight:700}}.up{{margin-top:7px}}.up .l{{font-size:10px;opacity:.75}}.rl .x{{font-size:13.5px}}.sm{{font-size:11px}}
    .ti{{font-size:25px;color:{dark}}}.mm{{display:grid;grid-template-columns:1fr 1fr;gap:4px 18px;margin:8px 0 14px}}.big{{border-left:5px solid {dark};padding:4px 12px;font-size:23px;margin-bottom:18px}}.big .l{{font-size:11px;color:#666}}.it th{{border-bottom:2px solid {dark};padding:5px 4px}}.it td{{padding:6px 4px;border-bottom:1px solid #ddd}}.g{{font-size:10px;color:#666}}.tr{{display:flex;justify-content:flex-end;margin:10px 0}}.tot{{width:290px}}.tot td{{padding:3px 4px}}.total{{font-weight:700;font-size:15px}}.ft{{margin:26px 0;font-size:10.5px;color:#555}}.sign{{text-align:right}}.syn{{margin-left:0}}'''
    return body, css, 794, 1050


# ---- 5: Gujarati and English, stacked parties, GST number in a band ---------------------------------------------
def gujarati_market(p: Page):
    regional(p, GU, gujarati=True)
    d = p.d
    s, b = d["supplier"], d["buyer"]
    c1 = ["#7b1e3a", "#14532d", "#1e3a8a"][p.sig % 3]
    band = f'<div class="bd">{p.kv("supplier_gstin", tag="span") or "<span></span>"}<span>{p.L("state")} : {s["state_name"]} ({s["state"]})</span></div>'
    body = f'''<div class="fr"><div class="c sl">{["॥ શ્રી ગણેશાય નમઃ ॥", "॥ શ્રી ૧ા ॥", "॥ જય અંબે ॥"][p.sig % 3]}</div><div class="c"><div class="n2" data-also="supplier_name">{esc(s["name_hi"])}</div><div class="pn">{p.v("supplier_name")}</div><div>{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]} - {s["pin"]}. {p.L("phone")} {s["phone"]}</div></div>{band if p.swap else ""}<div class="c"><span class="ti">{p.L("title")}</span></div>
    <div class="who"><b>{p.L("buyer")}</b> &nbsp; <span class="bn">{p.t(b["name"])}</span><div>{p.t(b["line1"])}, {p.t(b["line2"])}, {p.t(b["city"])} - {p.t(b["pin"])}</div><div class="row">{p.kv("buyer_gstin", tag="span")}{p.kv("place_of_supply", tag="span")}</div></div>
    <div class="row mt">{p.kv("invoice_no", tag="span")}{p.kv("invoice_date", tag="span")}{p.ko("dc_no", d["dc_no"], tag="span")}{p.ko("lr", d["lr_no"], tag="span")}</div>{p.items(["sn", "desc", "hsn", "qty", "unit", "rate", "disc", "amount"], pad=70)}
    <div class="bt"><div>{p.words(sep=":<br>")}{p.bank()}</div><div>{tot(money_rows(p))}</div></div>{"" if p.swap else band}<div class="row lo"><div>{p.terms(3)}</div>{p.sign()}</div></div>'''
    css = f'''#page{{font-size:12.5px;padding:20px 24px;color:{c1}}}.fr{{border:4px double {c1};padding-top:6px}}.sl{{font-size:12px}}.n2{{font-size:27px;font-weight:700;line-height:1.3}}.pn{{font-size:17px;font-weight:700}}.ti{{display:inline-block;border:1px solid {c1};border-radius:4px;padding:1px 18px;margin:6px;font-weight:700}}.bd{{display:flex;justify-content:space-between;background:{c1};color:#fff;padding:4px 10px;font-size:13px;margin-top:6px}}.who{{border-top:1px solid {c1};padding:6px 10px}}.bn{{font-size:15px;font-weight:700}}.mt{{border-top:1px solid {c1};padding:5px 10px;flex-wrap:wrap}}
    .items th{{border:1px solid {c1};border-left:0;padding:4px 5px;background:{c1}14}}.items td{{border-right:1px solid {c1};padding:4px 6px;color:#1a1a1a}}.items td:last-child,.items th:last-child{{border-right:0}}.items .foot td{{border-top:1px solid {c1};border-bottom:1px solid {c1};font-weight:700}}.bt{{display:grid;grid-template-columns:1.15fr 1fr}}.bt>div:first-child{{padding:6px 10px;border-right:1px solid {c1}}}.tot td{{padding:3px 8px;border-bottom:1px dotted {c1}}}.tot .r{{color:#1a1a1a}}.tot .total td{{font-weight:700;font-size:16px;border-top:1px solid {c1}}}.words [data-f]{{color:#1a1a1a}}.who [data-f],.mt [data-f]{{color:#1a1a1a}}.bank{{margin-top:12px;font-size:11.5px}}.lo{{padding:8px 10px;font-size:11px}}.sign{{text-align:center}}'''
    return body, css, 794, 1000


# ---- 6: Marathi cash memo, filled in by hand, half a page wide -------------------------------------------------
def marathi_cashmemo(p: Page):
    regional(p, MR)
    d = p.d
    s, b = d["supplier"], d["buyer"]
    ink = ["#b3261e", "#1d4e89", "#5b2a86"][p.sig % 3]
    ln = lambda a, x, w="100%": f'<div class="dl" style="width:{w}"><span class="l">{a}</span><span class="dt">{x}</span></div>'
    fl = lambda f, w="100%": ln(p.L(lab(f)), p.v(f), w) if p.shown(f) else ""
    row = lambda it, desc: f'<tr><td>{p.t(it["sn"])}</td><td>{p.t(desc)}</td><td>{p.t(it["hsn"])}</td><td class="r">{p.t(it["qty"])}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    R = money_rows(p)
    n = max(len(R), 6 - len(d["items"]))
    body = f'''<div class="hd"><div class="lf"><div class="n2" data-also="supplier_name">{esc(s["name_hi"])}</div><div class="pn">{p.v("supplier_name", plain=True)}</div></div><div class="rt"><div class="ti">{p.L("title")}</div>{esc(s["line1"])}<br>{esc(s["line2"])}, {s["city"]}<br>{p.L("phone")} {s["phone"]}</div></div>
    <div class="g"><div class="l1">{ln(p.L("buyer"), p.t(b["name"]) if b else p.t("Cash"))}{fl("buyer_gstin")}{fl("place_of_supply")}</div><div class="l2">{fl("invoice_no")}{fl("invoice_date")}</div></div>
    <table class="it"><tr><th>{p.L("sn")}</th><th style="width:40%">{p.L("desc")}</th><th>{p.L("hsn")}</th><th class="r">{p.L("qty")}</th><th class="r">{p.L("rate")}</th><th class="r">{p.L("amount")}</th></tr>{lines(p, row, 6)}{blank(6, 5 - len(d["items"]))}{"".join(f'<tr class="m {c}"><td colspan="5" class="r">{a}</td><td class="r">{v}</td></tr>' for c, a, v in R)}</table>
    {fl("amount_in_words")}<div class="row lo"><div>{p.terms(2)}</div>{p.sign()}</div><div class="gb">{p.kv("supplier_gstin", tag="span", plain=True) or "&nbsp;"}</div>'''
    css = f'''#page{{font-size:13px;padding:18px 22px;color:{ink};background:{["#fffdf5", "#fff", "#f8fbff"][p.sig % 3]}}}.hd{{display:flex;justify-content:space-between;border-bottom:2px solid {ink};padding-bottom:6px;gap:14px}}.n2{{font-size:28px;font-weight:700;line-height:1.3}}.pn{{font-size:15px}}.rt{{text-align:right;font-size:11.5px}}.ti{{font-weight:700;font-size:15px}}.g{{display:grid;grid-template-columns:1.5fr 1fr;gap:20px;margin:6px 0}}.dl{{display:flex;flex-wrap:wrap;align-items:flex-end;gap:6px;padding:2px 0}}.dt{{flex:1 1 140px;border-bottom:1px dashed {ink};min-height:23px}}
    .it th{{border:1px solid {ink};padding:3px 6px;font-size:12px}}.it td{{border:1px solid {ink}88;padding:2px 6px;height:25px}}.m td{{border-color:{ink}}}.total td{{font-weight:700;font-size:15px;background:{ink}12}}.lo{{margin-top:6px;font-size:11px}}.sign{{text-align:center}}.gb{{border:2px solid {ink};text-align:center;font-size:16px;font-weight:700;padding:3px;margin-top:8px}}'''
    return body, css, 760, 560


# ---- 7: very dense landscape page of a distributor --------------------------------------------------------------
def dense_distributor(p: Page):
    d = p.d
    s, b = d["supplier"], d["buyer"]
    sh = d["ship"] or b
    pr = lambda q: f'{p.t(q["line1"])}, {p.t(q["line2"])}, {p.t(q["city"])}-{p.t(q["pin"])}, {q["state_name"]}({q["state"]}) {p.L("phone")} {q["phone"]}'
    A = f'<td style="width:34%"><div class="pn">{p.v("supplier_name")}</div>{second_name(p)}{pr(s)}<div class="row">{p.kv("supplier_gstin", sep=":", tag="span")}<span>PAN:{s["pan"]}</span></div></td>'
    B = f'<td><b>{p.L("buyer")}</b> <span class="pn">{p.t(b["name"])}</span><div>{pr(b)}</div>{p.kv("buyer_gstin", sep=":")}<div class="sp"><b>{p.L("ship")}</b> {p.t(sh["line1"])}, {p.t(sh["city"])}{" " + p.L("gstin") + ":" + p.t(sh["gstin"]) if d["ship"] and p.has("buyer_gstin") else ""}</div></td>'
    C = f'<td style="width:25%"><b>{p.L("title")}</b> CREDIT{p.kv("invoice_no", sep=":")}{p.kv("invoice_date", sep=":")}{p.kv("place_of_supply", sep=":")}{p.ko("dc_no", d["dc_no"], sep=":")}{p.ko("po_no", d["po_no"], sep=":")}{p.ko("due", p.date(d["due"]), sep=":")}</td>'
    split = d["inter"] or not taxes(p)
    cols = ["sn", "hsn", "desc", "batch", "exp", "qty", "unit", "mrp", "rate", "disc", "tv", "gst"] + (["tax"] if split else ["c", "s"])
    tail = f'<div>{p.words(sep=": ")}</div>'
    body = f'''<table class="o"><tr>{(C + B + A) if p.swap else (A + B + C)}</tr></table>{p.items(cols, pad=60)}<div class="bt"><div class="x1">{tax_summary(p)}{tail}</div><div class="x2">{p.bank()}{p.terms(3)}</div><div class="x3">{tot(money_rows(p, ("adj", "round", "total", "dues")))}{p.sign()}</div></div>'''
    css = '''#page{font-size:9.6px;padding:14px 16px;line-height:1.22}.o td{border:1px solid #444;padding:3px 5px}.pn{font-size:12.5px;font-weight:700}.sp{border-top:1px dotted #888;margin-top:2px}.items th{border:1px solid #444;padding:1px 3px;font-size:9px}.items td{border-left:1px dotted #777;border-right:1px dotted #777;padding:1px 3px}.items{border-bottom:1px solid #444}.foot td{border-top:1px solid #444;font-weight:700}.bt{display:grid;grid-template-columns:1.7fr 1.1fr 1fr;border:1px solid #444;border-top:0}.bt>div{padding:3px 5px;border-right:1px solid #444}.bt>div:last-child{border:0}
    .ts td,.ts th{padding:1px 4px;font-size:9.4px}.ts th{border-bottom:1px solid #444}.ts .last td{border-top:1px solid #444;border-bottom:1px solid #444;font-weight:700}.words{margin-top:4px}.tot td{padding:1px 3px}.tot .total td{font-size:14px;font-weight:700;border-top:1px solid #444;border-bottom:1px solid #444}.terms{font-size:8.5px;margin-top:3px}.sign{text-align:right}'''
    return body, css, 1080, 620


# ---- 8: job card of a garage, filled in by hand, codes in boxes --------------------------------------------------
def garage_jobcard(p: Page):
    d = p.d
    s, b = d["supplier"], d["buyer"]
    ink = ["#0f3d3e", "#7a3b00", "#232f7a", "#333"][p.sig % 4]
    bx = lambda a, x: f'<div class="q"><div class="l">{a}</div><div class="x">{x or "&nbsp;"}</div></div>'
    fb = lambda f: bx(p.L(f), p.v(f)) if p.shown(f) else ""
    gb = f'<div class="gc"><span class="l">Customer {p.L("gstin")}</span> {cells(p, "buyer_gstin")}</div>' if p.shown("buyer_gstin") else ""
    row = lambda it, desc: f'<tr><td>{p.t(desc)}</td><td>{p.t(it["hsn"])}</td><td class="r">{p.t(it["qty"])}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    chk = "".join(f"<span>&#9633; {x}</span>" for x in ("Spares", "Labour", "Warranty", "Cash", "Credit"))
    body = f'''<div class="hd"><div>{p.logo(58, ink)}</div><div class="c f"><div class="pn">{p.v("supplier_name", plain=True)}</div>{second_name(p)}<div>{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]} - {s["pin"]}</div><span class="pill">{p.kv("supplier_gstin", tag="span", plain=True) or p.L("phone") + " " + s["phone"]}</span></div></div>
    <div class="ck"><b>{p.L("title")} / JOB CARD</b>{chk}</div><div class="g4">{fb("invoice_no")}{fb("invoice_date")}{bx(p.L("vehicle"), p.t(d["vehicle"]))}{fb("place_of_supply")}</div><div class="g1">{bx(p.L("buyer"), p.t(b["name"] + ", " + b["city"]) if b else p.t("Cash"))}</div>{gb}
    <table class="it"><tr><th style="width:46%">{p.L("desc")}</th><th>{p.L("hsn")}</th><th class="r">{p.L("qty")}</th><th class="r">{p.L("rate")}</th><th class="r">{p.L("amount")}</th></tr>{lines(p, row, 5)}{blank(5, 9 - len(d["items"]))}</table>
    <div class="bt"><div>{bx(p.L("amount_in_words"), p.v("amount_in_words")) if p.shown("amount_in_words") else ""}<div class="tm">{p.terms(2)}</div></div>{tot(money_rows(p))}</div><div class="row lo"><span>Customer's Signature</span>{p.sign()}</div>'''
    css = CELL_CSS.replace("#555", ink) + f'''#page{{font-size:12.5px;padding:22px 24px;color:{ink}}}.hd{{display:flex;gap:12px;align-items:center}}.f{{flex:1}}.pn{{font-size:25px;font-weight:700;line-height:1.2}}.pill{{display:inline-block;border:1.5px solid {ink};border-radius:14px;padding:2px 16px;margin-top:4px;font-weight:700;font-size:14px}}.ck{{display:flex;justify-content:space-between;background:{ink};color:#fff;padding:4px 10px;margin:10px 0 6px;font-size:11.5px}}.g4{{display:grid;grid-template-columns:1fr 1fr;gap:6px}}.g1{{margin:6px 0}}.q{{border:1px solid {ink};border-radius:4px;padding:2px 7px 3px}}.l{{font-size:10.5px}}.x{{min-height:23px}}.gc{{padding:5px 0;font-size:14px}}
    .it{{margin-top:6px;border:1.5px solid {ink}}}.it th{{border-bottom:1.5px solid {ink};border-right:1px solid {ink};padding:4px 6px}}.it td{{border-right:1px solid {ink};border-bottom:1px dotted {ink}77;height:27px;padding:3px 6px 0}}.bt{{display:grid;grid-template-columns:1fr 1.05fr;gap:8px;margin-top:6px}}.tot{{border:1.5px solid {ink}}}.tot td{{border-bottom:1px solid {ink}66;padding:3px 7px}}.total td{{font-weight:700;font-size:15px}}.tm{{margin-top:8px;font-size:10.5px}}.lo{{margin-top:12px;align-items:flex-end}}.sign{{text-align:center}}'''
    return body, css, 660, 900


# ---- 9: 4 inch slip of a mart, tax by rate at the end, GST number at the foot -----------------------------------
def mart_slip(p: Page):
    d = p.d
    s, b = d["supplier"], d["buyer"]
    mark = {x["rate"]: "ABCDE"[i] for i, x in enumerate(d["slabs"])}
    row = lambda it, desc: f'<tr><td>{mark[it["gst"]]}</td><td>{p.t(desc)}<div class="g">{it["hsn"]}</div></td><td class="r">{p.t(it["qty"])}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    R = money_rows(p, ("adj", "round", "dues"))
    k = 1 + bool(d["bill_disc"]) + bool(d["freight"]) if d["bill_disc"] or d["freight"] else 0
    pr = lambda R: "".join(f'<div class="pr {c}"><span>{a}</span><span>{v}</span></div>' for c, a, v in R)
    r = random.Random(p.sig + 3)
    bars = "".join(f'<i style="width:{r.choice([1, 2, 3])}px;margin-right:{r.choice([1, 2, 3])}px"></i>' for _ in range(52))
    inv = f'<div>{p.kv("invoice_no", sep=": ")}{p.kv("invoice_date", sep=": ")}<div>Till {p.sig % 9 + 1} / Cashier {p.sig % 80 + 11}</div></div>'
    cu = f'<div>{p.L("buyer")}: {p.t(b["name"])}{p.kv("buyer_gstin", sep=": ")}{p.kv("place_of_supply", sep=": ")}</div>' if b else "<div>Walk-in customer</div>"
    body = f'''<div class="hd">{p.logo(44, "#111")}<div><div class="pn">{p.v("supplier_name")}</div>{second_name(p)}{esc(s["line1"])}, {s["city"]} {s["pin"]}</div></div><div class="ti">{p.L("title")}</div><div class="two">{cu + inv if p.swap else inv + cu}</div>
    <table class="it"><tr><th></th><th>{p.L("desc")}</th><th class="r">{p.L("qty")}</th><th class="r">{p.L("rate")}</th><th class="r">{p.L("amount")}</th></tr>{lines(p, row, 5)}</table>{pr(R[:k])}{pr([x for x in R[k:] if x[1] == p.L("round")])}{f'<div class="big"><span>{p.L("total")}</span><span>{cur(p)}{p.v("total")}</span></div>' if p.shown("total") else ""}{pr([x for x in R[k:] if x[1] != p.L("round")])}
    <div class="c">{" ".join(f"{m} = GST {q.normalize():f}%" for q, m in mark.items())}</div>{tax_summary(p, foot="Sum")}{p.words(sep=": ")}<div class="c"><div class="bar">{bars}</div>{p.kv("supplier_gstin", sep=": ", cls="gs")}{p.L("phone")} {s["landline"]} | {s["web"]}<br>{p.term_pick[0]}</div>{p.note_html("far")}'''
    css = '''#page{font-size:11.5px;padding:16px 14px}.hd{display:flex;gap:10px;align-items:center}.pn{font-size:18px;font-weight:700;line-height:1.15}.ti{text-align:center;border-top:1px solid #111;border-bottom:1px solid #111;margin:7px 0;letter-spacing:3px}.two{display:grid;grid-template-columns:1fr 1fr;gap:10px;font-size:10.5px}.it{margin-top:7px}.it th{border-top:1px dashed #111;border-bottom:1px dashed #111;padding:2px 3px}.it td{padding:2px 3px}.g{font-size:9px;color:#444}.pr{display:flex;justify-content:space-between;padding:0 3px}.big{display:flex;flex-wrap:wrap;justify-content:space-between;background:#111;color:#fff;font-size:19px;font-weight:700;padding:3px 8px;margin:5px 0}
    .due{font-weight:700}.ts{margin:4px 0;font-size:10px}.ts th{border-bottom:1px solid #111;font-weight:400}.ts td,.ts th{padding:1px 2px}.ts .last td{border-top:1px solid #111;font-weight:700}.bar{height:34px;overflow:hidden;white-space:nowrap;margin:8px 0 4px}.bar i{display:inline-block;height:34px;background:#111}.gs{font-size:13px}'''
    return body, css, 400, 0


# ---- 10: a bill typed into a spreadsheet -----------------------------------------------------------------------
def spreadsheet_bill(p: Page):
    d = p.d
    s, b = d["supplier"], d["buyer"]
    col = ["#fff2a8", "#d9ead3", "#cfe2f3", "#f4cccc"][p.sig % 4]
    pair = lambda f, a=2, x=2: f'<td colspan="{a}" class="k">{p.L(lab(f))}</td><td colspan="{x}">{p.v(f)}</td>' if p.shown(f) else f'<td colspan="{a}"></td><td colspan="{x}"></td>'
    oth = lambda k, v, a=2, x=2: f'<td colspan="{a}" class="k">{k}</td><td colspan="{x}">{p.t(v)}</td>'
    row = lambda it, desc: f'<tr><td>{it["sn"]}</td><td colspan="2">{p.t(desc)}</td><td>{p.t(it["hsn"])}</td><td class="r">{p.t(it["qty"])}</td><td>{it["unit"]}</td><td class="r">{p.t(p.money(it["rate"]))}</td><td class="r">{p.t(p.money(it["amount"]))}</td></tr>'
    P = [f'<tr>{oth("Party Name", b["name"], 2, 6)}</tr><tr>{oth("Address", b["line1"] + ", " + b["line2"] + ", " + b["city"] + " " + b["pin"], 2, 6)}</tr><tr>{pair("buyer_gstin")}{pair("place_of_supply")}</tr>',
         f'<tr>{pair("invoice_no")}{pair("invoice_date")}</tr><tr>{oth(p.L("po_no"), d["po_no"])}{oth(p.L("vehicle"), d["vehicle"])}</tr>']
    if p.swap:
        P.reverse()
    heads = "".join(f'<th{" colspan=2" if k == "desc" else ""}>{p.L(k)}{" (Incl. Tax)" if k == "rate" and d["tax_incl"] else ""}</th>' for k in ("sn", "desc", "hsn", "qty", "unit", "rate", "amount"))
    R = "".join(f'<tr class="{c}"><td></td><td colspan="2"></td><td></td><td colspan="3">{a}</td><td class="r">{v}</td></tr>' for c, a, v in money_rows(p))
    bk = d["bank"]
    body = f'''<table class="sh"><tr>{"<td class='z'></td>" * 8}</tr><tr><td colspan="8" class="t1">{p.v("supplier_name")}{second_name(p)}</td></tr><tr><td colspan="8" class="c">{esc(s["line1"])}, {esc(s["line2"])}, {s["city"]} - {s["pin"]}, {s["state_name"]}</td></tr><tr>{pair("supplier_gstin")}{oth(p.L("phone"), s["phone"])}</tr><tr><td colspan="8" class="y">{p.L("title")}</td></tr>{"".join(P)}<tr><td colspan="8">&nbsp;</td></tr>
    <tr class="y2">{heads}</tr>{lines(p, row, 8)}{('<tr>' + '<td>&nbsp;</td><td colspan="2"></td>' + '<td></td>' * 5 + '</tr>') * max(1, 8 - len(d["items"]))}{R}<tr>{pair("amount_in_words", 2, 6)}</tr><tr>{oth("Bank", bk["name"] + ", " + bk["branch"])}{oth("A/c No. / IFSC", bk["ac"] + " / " + bk["ifsc"])}</tr></table><div class="row lo"><div>{p.terms(2)}</div>{p.sign()}</div>'''
    css = f'''#page{{font-size:13px;padding:36px 34px}}.sh{{table-layout:fixed;border:1.5px solid #000}}.sh td,.sh th{{border:1px solid #888;padding:2px 5px;height:21px;vertical-align:middle;overflow-wrap:break-word}}.sh .z{{height:0;padding:0;border:0}}.t1{{text-align:center;font-size:21px;font-weight:700}}.sh .n2{{font-size:15px}}.y{{background:{col};text-align:center;font-weight:700;font-size:15px}}.y2 th{{background:{col};text-align:center}}.k{{font-weight:700}}.total td{{font-weight:700;background:{col}}}.due td{{font-weight:700}}.lo{{margin-top:14px;font-size:11.5px}}.sign{{text-align:right}}'''
    return body, css, 794, 1000


_ALL = ["hardware", "electronics", "grocery", "stationery", "auto", "garment"]
FAMILIES = {
    "gst_form_boxed": F(gst_form_boxed, "train", _ALL, ["Arimo", "Tinos", "Fira Sans", "Bitter"], n=(2, 6)),
    "roll_58mm": F(roll_58mm, "train", ["grocery", "stationery", "pharma", "food"], ["DM Mono", "Overpass Mono", "Cousine", "Saira Condensed"], dpr=3.4, n=(2, 5), b2c=0.35),
    "letter_prose": F(letter_prose, "train", ["service", "electronics", "transport", "stationery"], ["Martel", "Crimson Text", "Bitter", "Tinos"], n=(1, 4)),
    "side_rail": F(side_rail, "train", ["service", "electronics", "garment", "stationery"], ["DM Sans", "Nunito Sans", "Lato", "Fira Sans"], n=(2, 5)),
    "gujarati_market": F(gujarati_market, "train", ["garment", "grocery", "hardware"], ["Hind Vadodara", "Mukta Vaani", "Noto Sans Gujarati"], lang="bi", n=(2, 6)),
    "marathi_cashmemo": F(marathi_cashmemo, "train", ["hardware", "grocery", "auto"], ["Mukta", "Hind", "Martel"], entry="hand", lang="bi", n=(1, 4), b2c=0.12),
    "dense_distributor": F(dense_distributor, "train", ["pharma", "auto", "stationery", "hardware"], ["Asap Condensed", "Saira Condensed", "Roboto Condensed", "Archivo Narrow"], dpr=2.2, n=(8, 16), line_tax=True),
    "garage_jobcard": F(garage_jobcard, "train", ["auto", "electronics", "hardware"], ["Fira Sans", "Barlow", "Nunito Sans"], entry="hand", n=(2, 5), b2c=0.12),
    "mart_slip": F(mart_slip, "train", ["grocery", "stationery", "garment", "pharma"], ["Roboto Condensed", "Arimo", "DM Sans"], dpr=2.6, n=(3, 8), b2c=0.35),
    "spreadsheet_bill": F(spreadsheet_bill, "train", _ALL + ["service", "transport"], ["Carlito", "Arimo", "Tinos"], n=(2, 6)),
}
HAND_OK = ("gst_form_boxed", "letter_prose", "spreadsheet_bill")
SWAPS = ("side_rail", "dense_distributor")
