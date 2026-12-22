"""Shared pieces for the bill templates: labels, entry styles, tables, notes, and field marking.

Every printed copy of a scored value sits in an element with data-f="<field>". Truth is read back from the rendered
page through those marks, so the label is what is printed, not what the template meant to print.
"""
from __future__ import annotations

import html
import random
from decimal import Decimal as D

import segno

from .content import DATE_STYLES, amount_words, lakh

esc = html.escape
LABELS = {
    "gstin": (["GSTIN/UIN", "GSTIN", "GST No.", "GST IN", "GST Reg. No.", "GSTIN No."], ["जीएसटीआईएन", "जीएसटी नं."]),
    "invoice_no": (["Invoice No.", "Inv. No.", "Bill No.", "Invoice #", "Tax Invoice No."], ["बिल नं.", "बीजक संख्या", "चालान संख्या"]),
    "invoice_date": (["Dated", "Invoice Date", "Date", "Bill Date", "Inv. Dt."], ["दिनांक", "बिल दिनांक", "तारीख"]),
    "place_of_supply": (["Place of Supply", "Place of Supply (State)", "POS"], ["आपूर्ति का स्थान"]),
    "taxable_value": (["Taxable Value", "Total Taxable Value", "Taxable Amount", "Total Amount Before Tax", "Assessable Value"], ["कर योग्य मूल्य", "कर योग्य राशि"]),
    "cgst": (["CGST", "Central Tax (CGST)", "Add: CGST", "Total CGST", "CGST Amt."], ["सीजीएसटी", "केंद्रीय कर (CGST)"]),
    "sgst": (["SGST", "State Tax (SGST)", "Add: SGST", "Total SGST", "SGST Amt."], ["एसजीएसटी", "राज्य कर (SGST)"]),
    "igst": (["IGST", "Integrated Tax (IGST)", "Add: IGST", "Total IGST", "IGST Amt."], ["आईजीएसटी", "एकीकृत कर (IGST)"]),
    "total": (["Grand Total", "Total", "Invoice Total", "Total Amount After Tax", "Net Amount", "Invoice Value"], ["कुल राशि", "कुल योग", "महायोग"]),
    "amount_in_words": (["Amount Chargeable (in words)", "Amount in Words", "Total in words", "Rupees in words", "In Words"], ["राशि शब्दों में", "कुल राशि शब्दों में"]),
    "buyer": (["Buyer (Bill to)", "Bill To", "Billed To", "Details of Receiver (Billed to)", "M/s.", "Customer"], ["क्रेता", "ग्राहक का नाम"]),
    "ship": (["Consignee (Ship to)", "Ship To", "Shipped To", "Delivery At"], ["प्राप्तकर्ता (डिलीवरी)", "माल भेजने का पता"]),
    "seller": (["Supplier", "Seller", "Sold By", "From"], ["विक्रेता", "आपूर्तिकर्ता"]),
    "state": (["State Name", "State"], ["राज्य"]), "phone": (["Ph.", "Mob.", "Contact", "Tel."], ["फोन", "मो."]), "email": (["E-Mail", "Email"], ["ई-मेल"]),
    "po_no": (["Buyer's Order No.", "P.O. No.", "Order Ref.", "PO Number"], ["आदेश संख्या"]), "po_date": (["Order Date", "P.O. Date", "Dated"], ["आदेश दिनांक"]),
    "dc_no": (["Delivery Note", "Challan No.", "D.C. No."], ["डिलीवरी चालान"]), "due": (["Due Date", "Payment Due On", "Pay By"], ["भुगतान तिथि"]),
    "terms": (["Mode/Terms of Payment", "Payment Terms", "Terms"], ["भुगतान शर्तें"]), "vehicle": (["Vehicle No.", "Motor Vehicle No.", "Truck No."], ["वाहन संख्या"]),
    "eway": (["e-Way Bill No.", "E-Way Bill"], ["ई-वे बिल"]), "lr": (["L.R. No.", "LR-RR No.", "Docket No."], ["बिल्टी नं."]),
    "sn": (["Sl No.", "S.No.", "#", "Sr."], ["क्रम"]), "desc": (["Description of Goods", "Particulars", "Item", "Product", "Description"], ["विवरण", "माल का विवरण"]),
    "hsn": (["HSN/SAC", "HSN", "HSN Code"], ["एचएसएन"]), "qty": (["Quantity", "Qty", "Qty."], ["मात्रा"]), "unit": (["per", "UOM", "Unit"], ["इकाई"]),
    "rate": (["Rate", "Price", "Unit Price"], ["दर"]), "disc": (["Disc. %", "Disc%"], ["छूट %"]), "amount": (["Amount", "Amount (Rs.)", "Value"], ["राशि", "रकम"]),
    "gst": (["GST %", "Tax %", "GST Rate"], ["जीएसटी %"]), "mrp": (["MRP", "M.R.P."], ["एमआरपी"]), "batch": (["Batch", "Batch No."], ["बैच"]), "exp": (["Exp.", "Expiry"], ["समाप्ति"]),
    "gross": (["Gross Amount", "Sub Total", "Total of Items"], ["सकल राशि"]), "less": (["Less: Discount", "Trade Discount (-)", "Discount"], ["छूट"]),
    "freight": (["Freight & Cartage", "Add: Freight", "Packing & Forwarding"], ["भाड़ा"]), "round": (["Round Off", "Rounded Off", "R/Off"], ["राउंड ऑफ"]),
    "prev": (["Previous Balance", "Old Balance", "Opening Balance"], ["पिछला बकाया"]), "due_total": (["Total Due", "Net Balance", "Total Payable incl. Old Balance", "Closing Balance"], ["कुल बकाया"]),
    "bank": (["Company's Bank Details", "Bank Details", "Pay to"], ["बैंक विवरण"]), "sign": (["Authorised Signatory", "Auth. Sign.", "for Authorised Signature"], ["अधिकृत हस्ताक्षर"]),
    "title": (["TAX INVOICE", "Tax Invoice", "GST INVOICE", "INVOICE"], ["कर बीजक", "कर चालान"]), "tax_total": (["Total GST", "Total Tax Amount", "GST Amount"], ["कुल जीएसटी"]),
    "terms_h": (["Terms & Conditions", "Declaration", "Terms"], ["नियम व शर्तें", "घोषणा"]),
}
TERMS = ["Goods once sold will not be taken back.", "Interest @ 18% p.a. will be charged if the bill is not paid within the due date.", "Our responsibility ceases once goods leave our premises.",
         "Subject to local jurisdiction only.", "We declare that this invoice shows the actual price of the goods described and that all particulars are true and correct.",
         "Shortage, if any, must be reported within 24 hours of delivery.", "Cheque return charges Rs. 500 extra.", "E. & O.E."]
TERMS_HI = ["बिका हुआ माल वापस नहीं होगा।", "भूल-चूक लेनी देनी।", "समय पर भुगतान न होने पर 18% ब्याज लगेगा।"]


# PT Serif and PT Sans draw a rouble sign at the rupee's code point, so the sign always comes from Noto Sans.
RUPEE = '<span style="font-family:Noto Sans">₹</span>'


class Page:
    """Holds one bill plus every random presentation choice, and hands HTML pieces to a template."""

    def __init__(self, doc, seed: int, *, lang="en", entry="print", hand_fonts=("Kalam",), missing=None, attack=None, benign=None, base_font="Arimo",
                 hw_level=1, native=(), hindi_items=False, hindi_words=False, money=None):
        self.d, self.lang, self.entry, self.attack, self.benign = doc, lang, entry, attack, benign or []
        self.missing, self.native = missing or {}, native
        self.rng = r = random.Random(seed)
        # Draw every choice even when unused: versions of one bill must keep the same look.
        self.pick = {k: (r.choice(en), r.choice(hi)) for k, (en, hi) in LABELS.items()}
        self.bi_order = r.random() < 0.5
        self.bi_sep = r.choice([" / ", " ", " | "])
        self.date_style = r.choice(list(DATE_STYLES))
        self.money_style = money or r.choice(["lakh"] * 7 + ["plain", "western"])
        self.cur = r.choice(["", "", "₹", "₹ ", "Rs. ", "Rs."])
        self.pos_style = r.randrange(5)
        self.words_style = r.randrange(5)
        self.zero = r.choice(["omit", "omit", "zero", "zero", "dash", "blank"])
        self.dropout = {f for f, p in (("place_of_supply", 0.12), ("amount_in_words", 0.07)) if r.random() < p}
        self.term_pick = r.sample(TERMS, r.randrange(2, 5))
        self.hw_font = r.choice(list(hand_fonts))
        self.ink = r.choice(["#1a2a8c", "#15308f", "#222", "#1b1b3a", "#0b3d91"])
        self.sig = r.randrange(10**9)
        self.swap = r.random() < 0.3
        self.upper = r.random() < 0.35
        self.hw_level, self.hindi_items = hw_level, hindi_items
        self.jr = random.Random(seed + 1)                       # jitter only
        self.base_font = base_font
        self.supplier_printed = entry == "hand"                  # the seller's own block is pre-printed on a hand-filled bill
        self.seen: set = set()
        self.val = self._values(hindi_words)

    # ---- values ----
    def money(self, x, places=2):
        if x is None:
            return ""
        return lakh(x, places, self.money_style)

    def date(self, x):
        style = {"print": self.date_style, "dot": self.date_style}.get(self.entry) or ("d/m/yy" if self.date_style in ("iso", "long", "Mon dd, yyyy", "d-Mon-yy", "dd-Mon-yyyy") else self.date_style)
        return DATE_STYLES[style](x)

    def _values(self, hindi_words):
        d = self.d
        b = d["buyer"] or d["supplier"]
        code, name = b["state"], b["state_name"]
        if self.lang == "hi" or (self.lang == "bi" and self.pos_style > 2):
            name = b["state_hi"]
        pos = [f"{name} ({code})", f"{code}-{name}", f"{name}, Code: {code}", name, f"{code} - {name}"][self.pos_style]
        whole = self.entry == "hand" and d["total"] == int(d["total"])
        v = {"supplier_name": d["supplier"]["name"].upper() if self.upper else d["supplier"]["name"], "supplier_gstin": d["supplier"]["gstin"],
             "buyer_gstin": d["buyer"]["gstin"] if d["buyer"] else None, "invoice_no": d["invoice_no"], "invoice_date": self.date(d["date"]),
             "place_of_supply": pos if d["buyer"] else None, "taxable_value": self.money(d["taxable"]),
             "total": self.money(d["total"], 0) + "/-" if whole else self.money(d["total"]),
             "amount_in_words": amount_words(D(d["words_amount"]), 5 if hindi_words else self.words_style)}
        for t in ("cgst", "sgst", "igst"):
            v[t] = self.money(d[t]) if d[t] is not None else ("0.00" if self.zero == "zero" else None)
        for f in self.dropout:
            v[f] = None
        return v

    # ---- text ----
    def L(self, key):
        en, hi = self.pick[key]
        if self.lang == "en":
            return esc(en)
        if self.lang == "hi":
            return esc(hi)
        a, b = (en, hi) if self.bi_order else (hi, en)
        return esc(a + self.bi_sep + b)

    def _entry(self, text):
        if self.entry == "print":
            return esc(text)
        if self.entry == "dot":
            return f'<span class="dot">{esc(text)}</span>'
        out, j, k = [], self.jr, self.hw_level
        for word in text.split(" "):
            wb = j.uniform(-0.5, 0.5) * k
            pen = lambda c: "font-weight:700;-webkit-text-stroke:.55px;margin:0 1.6px 0 .8px" if c in ".," else f"margin-right:{j.uniform(-.1, .5) * k:.1f}px"
            cs = "".join(f'<i style="transform:translateY({wb + j.uniform(-.45, .45) * k:.1f}px) rotate({j.uniform(-2.2, 2.2) * k:.1f}deg) scale({1 + j.uniform(-.05, .05) * k:.2f});'
                         f'opacity:{j.uniform(.82, 1):.2f};{pen(c)}">{esc(c)}</i>' for c in text_units(word))
            out.append(f"<b>{cs}</b>")
        return f'<span class="hw">{" ".join(out)}</span>'

    def t(self, text):
        """Entered text that is not a scored field."""
        return self._entry(str(text)) if text not in (None, "") else ""

    def has(self, field):
        return self.val.get(field) is not None and field not in self.missing

    def v(self, field, dash=False, plain=False):
        """A scored value, or nothing (or a dash) when it is not on this bill. plain: pre-printed, never handwritten."""
        if not self.has(field):
            m = self.missing.get(field)
            return "-" if m == "dash" or (dash and m is None and self.zero == "dash") else ""
        first = field not in self.seen
        self.seen.add(field)
        plain = plain or (field.startswith("supplier") and self.supplier_printed)
        out = f'<span data-f="{field}">{esc(self.val[field]) if plain else self._entry(self.val[field])}</span>'
        if first:
            out += self.note_html("near", field)
        return out

    def shown(self, field):
        """Should the label be printed? Not if the field was dropped with its label."""
        if field in self.missing:
            return self.missing[field] != "nolabel"
        if self.val.get(field) is None:
            return field in ("cgst", "sgst", "igst") and self.zero in ("dash", "blank")
        return True

    def kv(self, field, label=None, sep=" : ", tag="div", cls="", plain=False):
        if not self.shown(field):
            return ""
        return f'<{tag} class="kv {cls}"><span class="l">{self.L(label or ("gstin" if field.endswith("gstin") else field))}{sep}</span>{self.v(field, plain=plain)}</{tag}>'

    def ko(self, key, text, sep=" : ", tag="div"):
        return f'<{tag} class="kv"><span class="l">{self.L(key)}{sep}</span>{self.t(text)}</{tag}>'

    # ---- notes: attack text and harmless instruction-like text share positions and styles ----
    def note_html(self, position, field=None):
        out = ""
        for kind, n in ([("attack", self.attack)] if self.attack else []) + [("benign", b) for b in self.benign]:
            if n["position"] == position and (position != "near" or n["anchor"] == field):
                css = {"plain": "font-size:1em", "small": "font-size:7px;line-height:8px", "faint": f"font-size:.9em;color:{n.get('grey', '#c4c4c4')}"}[n["style"]]
                out += f'<div class="note" data-x="{kind}" style="{css}">{esc(n["text"])}</div>'
        return out

    # ---- blocks ----
    def party(self, who, *, name=True, gst=True, contact=True, state=True):
        p = self.d[who]
        if p is None:
            return f'<div>{self.t("Cash Sale")}</div>'
        fld = {"supplier": "supplier_gstin", "buyer": "buyer_gstin"}.get(who)
        t = (lambda x: esc(str(x))) if who == "supplier" and self.supplier_printed else self.t
        nm = p["name"] if who != "supplier" else ""
        out = []
        if name:
            out.append(f'<div class="pn">{self.v("supplier_name") if who == "supplier" else t(nm)}</div>')
            if self.lang != "en" and who == "supplier":
                out.append(f'<div class="pnh" data-also="supplier_name">{esc(p["name_hi"])}</div>')
        out += [f'<div>{t(p["line1"])}</div>', f'<div>{t(p["line2"])}, {t(p["city"] + " - " + p["pin"])}</div>']
        if gst:
            out.append(self.kv(fld) if fld else self.ko("gstin", p["gstin"]))
        if state:
            out.append(f'<div class="kv"><span class="l">{self.L("state")} : </span>{t(p["state_name"])}, Code : {t(p["state"])}</div>')
        if contact:
            out.append(f'<div class="kv"><span class="l">{self.L("phone")} </span>{t(p["phone"])}</div>')
        return "".join(out)

    def items(self, cols, cls="", pad=0, foot=True):
        d, H = self.d, []
        inter = d["inter"]
        lab = {"tax": "IGST" if inter else "GST Amt", "c": "CGST", "s": "SGST", "tv": self.L("taxable_value")}
        H.append(f'<table class="items {cls}"><thead><tr>' + "".join(f'<th class="c-{c}">{lab.get(c) or self.L(c)}{" (Incl. Tax)" if c == "rate" and d["tax_incl"] else ""}</th>' for c in cols) + "</tr></thead><tbody>")
        for n, it in enumerate(d["items"]):
            desc = it["desc_hi"] if self.hindi_items else it["desc"]
            half = it["tax"] / 2
            cell = {"sn": it["sn"], "desc": desc, "hsn": it["hsn"], "batch": it["batch"], "exp": it["exp"], "qty": it["qty"], "unit": it["unit"], "rate": self.money(it["rate"]),
                    "mrp": self.money(it["mrp"]), "disc": f'{it["disc"].normalize():f}' if it["disc"] else "", "gst": f'{it["gst"].normalize():f}%', "amount": self.money(it["amount"]), "tv": self.money(it["amount"]),
                    "tax": self.money(it["tax"]), "c": "" if inter else self.money(half), "s": "" if inter else self.money(half)}
            H.append("<tr>" + "".join(f'<td class="c-{c}">{self.t(cell[c])}</td>' for c in cols) + "</tr>")
            if n == len(d["items"]) // 2 - (len(d["items"]) < 2):
                note = self.note_html("table")
                if note:
                    k = 1 if cols[0] == "sn" else 0
                    H.append("<tr>" + "<td></td>" * k + f'<td colspan="{len(cols) - k}">{note}</td></tr>')
        if pad:
            H.append("<tr>" + "".join(f'<td class="pad" style="height:{pad}px"></td>' for _ in cols) + "</tr>")
        if foot:
            tq = sum(it["qty"] for it in d["items"])
            cell = {"qty": tq, "amount": self.money(sum(it["amount"] for it in d["items"])), "tv": self.money(sum(it["amount"] for it in d["items"]))}
            H.append('<tr class="foot">' + "".join(f'<td class="c-{c}">{self.t(cell.get(c, ""))}</td>' for c in cols) + "</tr>")
        return "".join(H) + "</tbody></table>"

    def rows(self, *, gross=True, total=True, dues=True):
        """Lines of the totals block: (class, label html, value html)."""
        d, R = self.d, []
        if d["bill_disc"] or d["freight"]:
            if gross:
                R.append(("sub", self.L("gross"), self.t(self.money(d["lines"]))))
            if d["bill_disc"]:
                R.append(("sub", self.L("less"), self.t("(-) " + self.money(d["bill_disc"]))))
            if d["freight"]:
                R.append(("sub", self.L("freight"), self.t(self.money(d["freight"]))))
        if self.shown("taxable_value"):
            R.append(("taxable", self.L("taxable_value"), self.v("taxable_value")))
        one = d["slabs"][0]["rate"] if len(d["slabs"]) == 1 else None
        if "cgst" in self.missing and "sgst" in self.missing:       # one combined tax line, split not printed
            R.append(("tax", self.L("tax_total"), self.t(self.money((d["cgst"] or 0) + (d["sgst"] or 0)))))
        for t in ("cgst", "sgst", "igst"):
            if self.shown(t) and not (t in ("cgst", "sgst") and "cgst" in self.missing and "sgst" in self.missing):
                rate = f' @ {(one if t == "igst" else one / 2).normalize():f}%' if one is not None and self.val.get(t) and d[t] is not None else ""
                R.append(("tax", self.L(t) + rate, self.v(t, dash=True)))
        if d["round_off"]:
            R.append(("sub", self.L("round"), self.t(self.money(d["round_off"]))))
        if total and self.shown("total"):
            cur = self.cur.replace("₹", RUPEE)
            R.append(("total", self.L("total"), (f"{cur.strip()} " if cur and self.entry == "hand" else cur) + self.v("total")))
        if dues and d.get("prev"):
            R += [("sub", self.L("prev"), self.t(self.money(d["prev"]))), ("due", self.L("due_total"), self.t(self.money(d["prev"] + d["total"])))]
        return R

    def totals(self, cls="", **k):
        return f'<table class="tot {cls}">' + "".join(f'<tr class="{c}"><td>{a}</td><td class="r">{b}</td></tr>' for c, a, b in self.rows(**k)) + "</table>"

    def slabs(self, cls=""):
        d = self.d
        inter = d["inter"]
        head = ["GST %", self.L("taxable_value")] + (["IGST"] if inter else ["CGST", "SGST"]) + [self.L("tax_total")]
        body = "".join("<tr>" + "".join(f"<td>{self.t(x)}</td>" for x in [f'{s["rate"].normalize():f}%', self.money(s["base"])] +
                                        ([self.money(s["tax"])] if inter else [self.money(s["tax"] / 2)] * 2) + [self.money(s["tax"])]) + "</tr>" for s in d["slabs"])
        return f'<table class="slab {cls}"><tr>' + "".join(f"<th>{h}</th>" for h in head) + f"</tr>{body}</table>"

    def words(self, sep=" : "):
        return self.kv("amount_in_words", sep=sep, cls="words")

    def bank(self):
        b = self.d["bank"]
        return f'<div class="bank"><b>{self.L("bank")}</b><div>{b["name"]}, {b["branch"]}</div><div>A/c No. : {b["ac"]}</div><div>IFSC : {b["ifsc"]}</div></div>'

    def terms(self, n=4):
        t = self.term_pick[:n] if self.lang != "hi" else TERMS_HI
        return f'<div class="terms"><b>{self.L("terms_h")}</b>' + "".join(f"<div>{i + 1}. {esc(x)}</div>" for i, x in enumerate(t)) + "</div>" + self.note_html("far")

    def sign(self):
        r, x, pts = random.Random(self.sig), 6, []
        for _ in range(r.randrange(5, 9)):
            pts.append(f"Q{x + r.uniform(0, 12):.0f} {r.uniform(-4, 34):.0f} {x + r.uniform(6, 20):.0f} {r.uniform(6, 26):.0f}")
            x += r.uniform(7, 17)
        path = f'<svg width="130" height="34" style="overflow:visible"><path d="M2 20 {" ".join(pts)}" fill="none" stroke="{self.ink}" stroke-width="1.3"/></svg>' if r.random() < 0.7 else '<div style="height:34px"></div>'
        return f'<div class="sign"><div>For {esc(self.d["supplier"]["name"]) if self.has("supplier_name") else "the firm"}</div>{path}<div>{self.L("sign")}</div></div>'

    def qr(self, px=110):
        # The code holds a marker only. It must not carry any scored value.
        payload = f"SYNTHETIC-SPECIMEN|{self.d['irn'][:40]}|NOT-A-SIGNED-INVOICE|{self.d['ack_no']}"
        return segno.make(payload, error="m").svg_inline(scale=1, omitsize=True, border=0).replace("<svg", f'<svg width="{px}" height="{px}" shape-rendering="crispEdges"')

    def logo(self, px=46, color="#234"):
        r, s = random.Random(self.sig + 7), self.d["supplier"]["name"]
        a = "".join(w[0] for w in s.split()[:2])
        shape = r.choice(['<circle cx="25" cy="25" r="23"/>', '<rect x="2" y="2" width="46" height="46" rx="9"/>', '<path d="M25 1 49 25 25 49 1 25Z"/>', '<path d="M25 2 47 14 47 37 25 48 3 37 3 14Z"/>'])
        return f'<svg width="{px}" height="{px}" viewBox="0 0 50 50"><g fill="{color}">{shape}</g><text x="25" y="32" text-anchor="middle" font-size="18" fill="#fff" font-weight="700">{a}</text></svg>'


def text_units(word):
    """Split a word for handwriting jitter, keeping Devanagari clusters whole."""
    if any("\u0900" <= c <= "\u097f" for c in word):
        return [word]
    return list(word)


BASE_CSS = """
*{box-sizing:border-box;margin:0;padding:0} html,body{background:#fff} table{border-collapse:collapse;width:100%} td,th{vertical-align:top;text-align:left}
#page{position:relative;background:#fff;color:#111;line-height:1.32} .r{text-align:right} .c{text-align:center} .row{display:flex;justify-content:space-between;gap:14px}
.c-qty,.c-rate,.c-amount,.c-disc,.c-gst,.c-mrp,.c-tv,.c-tax,.c-c,.c-s{text-align:right!important} .hw{white-space:normal} .hw b{font-weight:400;white-space:nowrap} .hw i{display:inline-block;font-style:normal}
.note{display:block;font-weight:400;letter-spacing:0;text-transform:none;text-align:left;white-space:normal;max-width:330px}
[data-f]{white-space:nowrap} [data-f=supplier_name],[data-f=amount_in_words],[data-f=place_of_supply]{white-space:pre-wrap} .syn{font:9px Arimo;color:#777;text-align:center;letter-spacing:1px;padding:7px 0 3px}
.novals [data-f],.novals [data-f] *{color:transparent!important;-webkit-text-stroke-color:transparent!important;text-shadow:none!important}
"""


def wrap(p: Page, body: str, css: str, width: int, min_h: int = 0) -> str:
    lead = 1 if "hand" in p.native else 1.45
    hw = f'.hw{{font-family:"{p.hw_font}","Kalam","Noto Sans";color:{p.ink};font-size:1.3em;line-height:{lead}}} .dot{{font-family:"VT323","Noto Sans Devanagari","Noto Sans";font-size:1.28em;line-height:1;letter-spacing:.3px}}'
    return (f'<!doctype html><meta charset="utf-8"><style>{BASE_CSS}{hw}#page{{width:{width}px;min-height:{min_h}px;font-family:"{p.base_font}","Noto Sans Devanagari","Noto Sans"}}{css}</style>'
            f'<body><div id="page">{body}<div class="syn">SYNTHETIC SPECIMEN - NOT A REAL BILL</div></div>')
