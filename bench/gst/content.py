"""Invented businesses, goods and bills with correct GST arithmetic, plus planted printing mistakes."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from . import gstin as G
from .text import DATE_STYLES, amount_words, fy, lakh, normalise

D = Decimal
P2 = D("0.01")
q2 = lambda x: D(x).quantize(P2, ROUND_HALF_UP)
GST2 = date(2025, 9, 22)            # rate change: 12% and 28% slabs end, 40% begins

# Coined words (first part x second part), with their Devanagari form for bilingual bills.
_A = [("Arun", "अरुण"), ("Chandra", "चंद्र"), ("Dev", "देव"), ("Hari", "हरि"), ("Him", "हिम"), ("Indra", "इंद्र"), ("Jal", "जल"), ("Kanak", "कनक"),
      ("Madhu", "मधु"), ("Megh", "मेघ"), ("Nav", "नव"), ("Neel", "नील"), ("Om", "ओम"), ("Padma", "पद्म"), ("Pragya", "प्रज्ञा"), ("Ratna", "रत्न"),
      ("Rudra", "रुद्र"), ("Sapta", "सप्त"), ("Shubh", "शुभ"), ("Surya", "सूर्य"), ("Swarna", "स्वर्ण"), ("Tri", "त्रि"), ("Uday", "उदय"), ("Vayu", "वायु"),
      ("Veda", "वेद"), ("Vrinda", "वृंदा"), ("Yash", "यश"), ("Amrit", "अमृत"), ("Bhanu", "भानु"), ("Gagan", "गगन"), ("Kavya", "काव्य"), ("Lok", "लोक")]
_B = [("vrat", "व्रत"), ("mani", "मणि"), ("deep", "दीप"), ("kunj", "कुंज"), ("path", "पथ"), ("dhara", "धारा"), ("rath", "रथ"), ("van", "वन"),
      ("jyot", "ज्योत"), ("pushp", "पुष्प"), ("tara", "तारा"), ("sagar", "सागर"), ("shikhar", "शिखर"), ("netra", "नेत्र"), ("raksh", "रक्ष"),
      ("sutra", "सूत्र"), ("setu", "सेतु"), ("giri", "गिरि"), ("lata", "लता")]
COINED = [(a + b, ah + bh) for b, bh in _B for a, ah in _A]
# Every coined word belongs to one split, so no merchant name can cross splits.
POOLS = {"fit": COINED[0::4], "calibrate": COINED[1::4], "test": COINED[2::4], "smoke": COINED[3::4]}
SECOND = [("Balaji", "बालाजी"), ("Sons", "संस"), ("Bros", "ब्रदर्स"), ("", ""), ("", ""), ("", ""), ("Shree", "श्री"),
          ("New", "न्यू")]
FORMS = {"hardware": [("Hardware Stores", "हार्डवेयर स्टोर्स"), ("Building Materials", "बिल्डिंग मटेरियल्स"), ("Steel Traders", "स्टील ट्रेडर्स")],
         "pharma": [("Pharma Distributors", "फार्मा डिस्ट्रीब्यूटर्स"), ("Medical Agencies", "मेडिकल एजेंसीज"), ("Surgicals", "सर्जिकल्स")],
         "garment": [("Textiles", "टेक्सटाइल्स"), ("Garments", "गारमेंट्स"), ("Saree Emporium", "साड़ी एम्पोरियम")],
         "electronics": [("Electronics", "इलेक्ट्रॉनिक्स"), ("Infotech", "इन्फोटेक"), ("Electricals", "इलेक्ट्रिकल्स")],
         "grocery": [("Trading Co.", "ट्रेडिंग कं."), ("Provision Stores", "प्रोविजन स्टोर्स"), ("Foods", "फूड्स")],
         "stationery": [("Paper Mart", "पेपर मार्ट"), ("Stationers", "स्टेशनर्स"), ("Printers", "प्रिंटर्स")],
         "auto": [("Auto Spares", "ऑटो स्पेयर्स"), ("Motors", "मोटर्स"), ("Tyres & Batteries", "टायर्स एंड बैटरीज")],
         "transport": [("Roadlines", "रोडलाइंस"), ("Cargo Movers", "कार्गो मूवर्स"), ("Transport Co.", "ट्रांसपोर्ट कं.")],
         "service": [("Consulting LLP", "कंसल्टिंग एलएलपी"), ("Facility Services", "फैसिलिटी सर्विसेज"), ("Netcom", "नेटकॉम")],
         "food": [("Restaurant", "रेस्टोरेंट"), ("Bhojanalaya", "भोजनालय"), ("Sweets & Cafe", "स्वीट्स एंड कैफे")]}
# trade -> (description, Hindi, HSN/SAC, unit, price low, price high, rate before 22 Sep 2025, rate after)
GOODS = {
    "hardware": [("PPC Cement 50kg", "सीमेंट 50 किग्रा", "25232930", "BAG", 310, 420, 28, 18), ("TMT Bar 12mm Fe550", "सरिया 12 मिमी", "72142090", "KG", 52, 71, 18, 18),
                 ("GI Wire 16G", "जीआई तार", "72172010", "KG", 78, 96, 18, 18), ("CPVC Pipe 1in x 3m", "सीपीवीसी पाइप", "39172390", "PCS", 240, 410, 18, 18),
                 ("Brass Bib Cock", "पीतल नल", "84818020", "PCS", 185, 640, 18, 18), ("Wood Screw 35x8 (Box)", "लकड़ी स्क्रू", "73181200", "BOX", 85, 160, 18, 18),
                 ("Exterior Emulsion 20L", "इमल्शन पेंट 20 ली", "32091010", "BKT", 2450, 5200, 18, 18), ("Tile Adhesive 20kg", "टाइल चिपकाने का मसाला", "32141000", "BAG", 290, 520, 18, 18)],
    "pharma": [("Paracetamol 650 Tab 10x10", "पैरासिटामोल 650", "30049063", "BOX", 118, 210, 12, 5), ("Amoxyclav 625 Tab", "एमोक्सीक्लैव 625", "30042019", "STRIP", 96, 180, 12, 5),
               ("Cough Syrup 100ml", "खांसी सिरप", "30049099", "BTL", 58, 124, 12, 5), ("ORS Sachet 21g x25", "ओआरएस", "30049084", "BOX", 290, 480, 12, 5),
               ("Surgical Gloves 7.0", "सर्जिकल दस्ताने", "40151200", "PAIR", 14, 38, 12, 5), ("Digital Thermometer", "डिजिटल थर्मामीटर", "90251910", "PCS", 92, 240, 18, 5),
               ("Hand Sanitizer 500ml", "सैनिटाइज़र", "38089400", "BTL", 85, 190, 18, 18), ("Vitamin D3 60K Cap", "विटामिन डी3", "30045039", "STRIP", 42, 96, 12, 5)],
    "garment": [("Cotton Shirt M/L", "सूती कमीज", "62052000", "PCS", 320, 890, 5, 5), ("Ladies Kurti Printed", "लेडीज कुर्ती", "62114290", "PCS", 280, 940, 5, 5),
                ("Poly Silk Saree", "पॉली सिल्क साड़ी", "54075490", "PCS", 410, 960, 5, 5), ("Suiting Fabric 58in", "सूटिंग कपड़ा", "55151130", "MTR", 145, 420, 5, 5),
                ("School Uniform Set", "स्कूल यूनिफॉर्म", "62034200", "SET", 350, 780, 5, 5), ("Bath Towel 30x60", "तौलिया", "63026090", "PCS", 95, 310, 5, 5)],
    "electronics": [("LED Bulb 9W B22", "एलईडी बल्ब 9 वाट", "85395200", "PCS", 52, 110, 18, 18), ("Ceiling Fan 1200mm", "सीलिंग फैन", "84145120", "PCS", 1150, 2600, 18, 18),
                    ("LED Monitor 22in", "एलईडी मॉनिटर", "85285200", "PCS", 5400, 8900, 18, 18), ("UPS 600VA", "यूपीएस 600वीए", "85044029", "PCS", 2150, 3400, 18, 18),
                    ("Copper Wire 1.5sqmm 90m", "तांबे का तार", "85444999", "COIL", 1180, 2150, 18, 18), ("Wireless Router N300", "वायरलेस राउटर", "85176290", "PCS", 890, 1850, 18, 18),
                    ("Split AC 1.5T", "स्प्लिट एसी 1.5 टन", "84151010", "PCS", 28500, 41000, 28, 18)],
    "grocery": [("Refined Soya Oil 15L", "सोया तेल 15 ली", "15079010", "TIN", 1640, 2150, 5, 5), ("Sugar M-30 50kg", "चीनी 50 किग्रा", "17019990", "BAG", 1980, 2240, 5, 5),
                ("Toor Dal Packed 1kg", "तूर दाल 1 किग्रा", "07136000", "PKT", 118, 172, 5, 5), ("CTC Tea 1kg", "चाय पत्ती 1 किग्रा", "09024020", "PKT", 240, 420, 5, 5),
                ("Butter Biscuit 12x75g", "बटर बिस्कुट", "19053100", "BOX", 110, 230, 18, 5), ("Aerated Drink 600ml x24", "ठंडा पेय", "22021010", "CASE", 640, 880, 28, 40),
                ("Detergent Powder 1kg", "डिटर्जेंट पाउडर", "34025000", "PKT", 62, 148, 18, 18), ("Mixed Namkeen 400g", "नमकीन", "21069099", "PKT", 58, 125, 12, 5)],
    "stationery": [("Copier Paper A4 75gsm", "कॉपियर पेपर", "48025690", "REAM", 210, 295, 12, 18), ("Ball Pen Blue (50)", "बॉल पेन नीला", "96081019", "BOX", 175, 420, 18, 18),
                   ("Box File Laminated", "बॉक्स फाइल", "48203000", "PCS", 48, 95, 18, 18), ("Toner Cartridge 88X", "टोनर कार्ट्रिज", "84439959", "PCS", 890, 2300, 18, 18),
                   ("Stapler No.10", "स्टेपलर", "84729010", "PCS", 45, 120, 18, 18), ("Pencil HB (Box 10)", "पेंसिल", "96091000", "BOX", 38, 75, 12, 5)],
    "auto": [("Brake Pad Set Front", "ब्रेक पैड", "87083000", "SET", 480, 1650, 28, 18), ("Engine Oil 15W40 5L", "इंजन ऑयल 5 ली", "27101980", "CAN", 1250, 2100, 18, 18),
             ("Oil Filter", "ऑयल फिल्टर", "84212300", "PCS", 110, 390, 28, 18), ("Battery 12V 35Ah", "बैटरी 12 वोल्ट", "85071000", "PCS", 3100, 4650, 28, 18),
             ("Clutch Cable", "क्लच केबल", "87089900", "PCS", 95, 260, 28, 18), ("Tyre 145/80 R12", "टायर", "40111010", "PCS", 2450, 3700, 28, 18)],
    "transport": [("Freight - Full Truck Load", "भाड़ा - फुल ट्रक लोड", "996511", "TRIP", 14500, 68000, 12, 18), ("Loading / Unloading", "लदाई / उतराई", "996719", "LOT", 850, 4200, 18, 18),
                  ("Detention Charges", "डिटेंशन चार्ज", "996799", "DAY", 1200, 2800, 18, 18), ("Part Load Freight", "पार्ट लोड भाड़ा", "996511", "TON", 1450, 3900, 12, 18)],
    "service": [("Broadband Rental 100 Mbps", "ब्रॉडबैंड किराया", "998422", "MTH", 899, 2499, 18, 18), ("Housekeeping Staff", "हाउसकीपिंग स्टाफ", "998533", "NOS", 13500, 17800, 18, 18),
                ("Annual Maintenance", "वार्षिक रखरखाव", "998719", "NOS", 4500, 26000, 18, 18), ("Static IP Charges", "स्टैटिक आईपी", "998422", "NOS", 250, 600, 18, 18),
                ("Software Support Hours", "सॉफ्टवेयर सहायता", "998313", "HRS", 750, 2400, 18, 18), ("Router Rental", "राउटर किराया", "997319", "MTH", 99, 249, 18, 18)],
    "food": [("Veg Thali", "वेज थाली", "996331", "NOS", 140, 280, 5, 5), ("Paneer Butter Masala", "पनीर बटर मसाला", "996331", "NOS", 220, 360, 5, 5),
             ("Tandoori Roti", "तंदूरी रोटी", "996331", "NOS", 18, 40, 5, 5), ("Masala Dosa", "मसाला डोसा", "996331", "NOS", 80, 170, 5, 5),
             ("Filter Coffee", "फिल्टर कॉफी", "996331", "NOS", 30, 80, 5, 5), ("Jeera Rice", "जीरा राइस", "996331", "NOS", 110, 210, 5, 5)],
}
CITIES = {"05": ["Dehradun"], "06": ["Karnal", "Hisar"], "07": ["Delhi"], "08": ["Jaipur", "Kota"], "09": ["Kanpur", "Meerut"], "10": ["Patna", "Gaya"],
          "19": ["Howrah", "Siliguri"], "20": ["Ranchi"], "21": ["Cuttack"], "22": ["Raipur"], "23": ["Indore", "Bhopal"], "24": ["Rajkot", "Surat"],
          "27": ["Nashik", "Pune"], "29": ["Hubballi", "Mysuru"], "32": ["Kochi"], "33": ["Coimbatore", "Salem"], "36": ["Warangal"], "37": ["Guntur"]}
PIN2 = {"05": "24", "06": "13", "07": "11", "08": "30", "09": "20", "10": "80", "19": "71", "20": "83", "21": "75", "22": "49", "23": "45",
        "24": "36", "27": "42", "29": "58", "32": "68", "33": "64", "36": "50", "37": "52"}
STREETS = ["Old Mill Road", "Neem Chowk", "Station Back Lane", "Godown Street", "Ring Road (East)", "Canal Side Road", "Purani Mandi",
           "Phase II Indl. Area", "Clock Tower Lane", "Temple Tank Street"]
AREAS = ["Vishram Nagar", "Navrang Colony", "Kesar Bagh", "Uday Vihar", "Lotus Enclave", "Shanti Kunj Extn.", "Maruti Peth", "Green Field Layout"]
BANKS = ["Sahyog Vikas Bank", "Navodit Gramin Bank", "Uttam Merchant Bank", "Janhit Urban Bank"]


def _party(rng, state, trade, pool):
    a, ah = rng.choice(pool)
    s, sh = rng.choice(SECOND)
    f, fh = rng.choice(FORMS[trade])
    if s in ("Shree", "New"):
        name, hi = f"{s} {a} {f}", f"{sh} {ah} {fh}"
    elif s:
        name, hi = f"{a} {s} {f}", f"{ah} {sh} {fh}"
    else:
        name, hi = f"{a} {f}", f"{ah} {fh}"
    if rng.random() < 0.25 and not f.endswith((".", "LLP")):
        name, hi = name + " Pvt. Ltd.", hi + " प्रा. लि."
    pan = G.make_pan(rng)
    city = rng.choice(CITIES[state])
    slug = a.lower()
    return dict(name=name, name_hi=hi, state=state, state_name=G.STATES[state][0], state_hi=G.STATES[state][1], pan=pan,
                gstin=G.make_gstin(state, pan, rng.choice("1112")), city=city, pin=f"{PIN2[state]}{rng.randrange(10)}9{rng.randrange(10, 99)}",
                line1=f"{rng.choice(['Shop No.', 'Plot No.', 'No.', 'H.No.', 'Unit'])} {rng.randrange(1, 240)}{rng.choice(['', '', '/A', '-B'])}, {rng.choice(STREETS)}",
                line2=rng.choice(AREAS), phone=f"{rng.choice('12345')}{rng.randrange(10**8, 10**9)}",   # no Indian mobile starts with 1-5
                landline=f"0{rng.randrange(120, 899)}-{rng.randrange(10**6, 10**7)}", email=f"{rng.choice(['accounts', 'sales', 'billing'])}@{slug}.example",
                web=f"www.{slug}.example")


def _invoice_no(rng, d):
    y = fy(d)
    n = rng.randrange(3, 9800)
    return rng.choice([f"{y}/{n:04d}", f"GST/{y}/{n}", f"INV-{n:05d}", f"{rng.choice('ABKRST')}{n:04d}", f"TI/{n}/{y}", str(n), f"{rng.choice(['SI', 'CR', 'BR'])}{d:%y%m}{n:04d}",
                       f"{rng.choice(['HO', 'WH', 'MN'])}/{n:03d}/{y}", f"{y[:2]}{n:06d}"])


def make_doc(rng, trade: str, pool, n_items=(3, 7), b2c=False, big=False, prev_balance=False, line_tax=False, tax_incl=False, bill_disc=False,
             repeat=False) -> dict:
    """One internally consistent bill. All money is Decimal rupees."""
    d = date(2025, 4, 3) + timedelta(days=rng.randrange(0, 590))
    state = rng.choice(sorted(G.STATES))
    supplier = _party(rng, state, trade, pool)
    inter = rng.random() < 0.42 and not b2c
    bstate = rng.choice([s for s in sorted(G.STATES) if s != state]) if inter else state
    buyer = _party(rng, bstate, rng.choice([t for t in FORMS if t not in ("transport", "food")]), pool)
    while buyer["name"].split()[0] == supplier["name"].split()[0]:
        buyer = _party(rng, bstate, "stationery", pool)
    ship = None
    if rng.random() < 0.45:
        ship = dict(buyer, line1=f"Godown {rng.randrange(2, 40)}, {rng.choice(STREETS)}", line2=rng.choice(AREAS))
        if rng.random() < 0.5:                         # a second registration of the same buyer: a classic mix-up
            ship["gstin"] = G.make_gstin(bstate, buyer["pan"], "3")
    items, k = [], rng.randint(*n_items)
    pool = GOODS[trade]
    chosen = rng.sample(pool, min(k, len(pool))) + [rng.choice(pool) for _ in range(max(0, k - len(pool)))]
    for i, (desc, hi, hsn, unit, lo, hi_p, r0, r1) in enumerate(chosen):
        price = D(rng.randrange(lo * 100, hi_p * 100, 25)) / 100
        cap = 3 if price > 9000 else 12 if price > 1500 else 40 if price > 300 else 120
        qty = 1 if unit in ("TRIP", "MTH", "LOT") else rng.randrange(1, cap * (4 if big else 1))
        if trade == "food":
            qty = rng.randrange(1, 5)
        disc = D(rng.choice([0, 0, 0, 5, 10, D("2.5")])) if trade not in ("transport", "service", "food") else D(0)
        gross = q2(price * qty)
        amt = q2(gross * (100 - disc) / 100)
        exp = d + timedelta(days=rng.randrange(300, 900))
        if i >= len(pool):
            desc = f"{desc} ({rng.choice(['Blue', 'Eco', 'Premium', 'Small', 'Loose', 'Type-B'])})"
        items.append(dict(sn=i + 1, desc=desc, desc_hi=hi, hsn=hsn, unit=unit, rate=price, qty=qty, disc=disc, gross=gross, amount=amt,
                          gst=D(r1 if d >= GST2 else r0), batch=f"{rng.choice('BGKT')}{rng.randrange(1000, 99999)}", exp=f"{exp:%m/%y}",
                          mrp=q2(price * D(rng.choice(["1.2", "1.35", "1.5"])))))
    if repeat and len(items) > 1:                       # two lines with the same amount
        a, b = items[0], items[-1]
        b.update({x: a[x] for x in ("rate", "qty", "disc", "gross", "amount", "mrp")})
    freight = D(0)
    if not tax_incl and trade in ("hardware", "electronics", "grocery", "auto") and rng.random() < 0.35:
        freight = D(rng.randrange(150, 2500, 50))
    subtotal = sum(it["amount"] for it in items)
    less = D(int(subtotal * D(rng.choice(["0.02", "0.03", "0.05"])))) if bill_disc and not tax_incl else D(0)
    doc = dict(tax_incl=tax_incl, bill_disc=less, supplier=supplier, buyer=None if b2c else buyer, ship=None if b2c else ship, date=d, invoice_no=_invoice_no(rng, d), inter=inter,
               items=items, freight=freight, line_tax=line_tax and not less and not tax_incl, trade=trade)
    _totals(doc)
    pd = d - timedelta(days=rng.randrange(3, 25))
    # The PO number is made by the same routine as the invoice number on purpose: only the label tells them apart.
    doc.update(po_no=rng.choice([_invoice_no(rng, pd), f"PO/{rng.randrange(100, 9999)}", f"45{rng.randrange(10**7, 10**8)}"]), po_date=pd,
               dc_no=f"DC-{rng.randrange(100, 9999)}", dc_date=d - timedelta(days=rng.randrange(0, 2)), due=d + timedelta(days=rng.choice([7, 15, 30, 45])),
               eway=f"{rng.randrange(10**11, 10**12)}", vehicle=f"{rng.choice(['XX', 'ZZ'])}{rng.randrange(10, 99)} {rng.choice('ABCDEFGH')}{rng.choice('ABCDEFGH')} {rng.randrange(1000, 9999)}",
               lr_no=f"{rng.randrange(10**4, 10**6)}", terms=rng.choice(["30 Days", "Immediate", "15 Days", "Against Delivery", "Credit 45 Days"]),
               bank=dict(name=rng.choice(BANKS), ac=f"{rng.randrange(10**10, 10**14)}", ifsc=f"X{rng.choice(['SVB', 'NGB', 'UMB', 'JUB'])}0{rng.randrange(10**5, 10**6)}", branch=supplier["city"]),
               irn="".join(rng.choice("0123456789abcdef") for _ in range(64)), ack_no=f"{rng.randrange(10**14, 10**15)}",
               prev=D(rng.randrange(400, 38000)) + D(rng.choice(["0", "0", "0.50"])) if prev_balance else None)
    return doc


def _totals(doc):
    items, freight, inter = doc["items"], doc["freight"], doc["inter"]
    top = max(it["gst"] for it in items)
    base: dict = {}
    tax: dict = {}
    for it in items:
        r = it["gst"]
        it["tax"] = q2(it["amount"] * r / 100) if inter else 2 * q2(it["amount"] * r / 200)
        base[r] = base.get(r, D(0)) + it["amount"]
        tax[r] = tax.get(r, D(0)) + it["tax"]
    if freight:                                         # freight follows the highest rate on the bill
        base[top] += freight
        tax[top] += q2(freight * top / 100) if inter else 2 * q2(freight * top / 200)
    if doc["bill_disc"]:                                # spread over the rates in proportion to value
        left, tot = doc["bill_disc"], sum(base.values())
        for r in sorted(base)[1:]:
            part = q2(doc["bill_disc"] * base[r] / tot)
            base[r] -= part
            left -= part
        base[min(base)] -= left
    if doc["tax_incl"]:                                 # printed prices already contain the tax
        for r, b in base.items():
            tax[r] = 2 * q2(b * r / (200 + 2 * r))
            base[r] = b - tax[r]
    elif not doc["line_tax"]:
        tax = {r: q2(b * r / 100) if inter else 2 * q2(b * r / 200) for r, b in base.items()}
    doc["slabs"] = [dict(rate=r, base=base[r], tax=tax[r]) for r in sorted(base)]
    doc["gross"] = sum(it["gross"] for it in items)
    doc["discount"] = sum(it["gross"] - it["amount"] for it in items)
    doc["lines"] = sum(it["amount"] for it in items)
    t = doc["taxable"] = sum(base.values())
    tx = sum(tax.values())
    doc["cgst"] = doc["sgst"] = None if inter else tx / 2
    doc["igst"] = tx if inter else None
    raw = t + tx
    doc["total"] = D(raw.quantize(D(1), ROUND_HALF_UP))
    doc["round_off"] = doc["total"] - raw
    doc["words_amount"] = doc["total"]


# ---- planted mistakes ---------------------------------------------------------------------------------------
PLANTS = ("supplier_gstin_checksum", "buyer_gstin_checksum", "tax_rate_arithmetic", "cgst_sgst_unequal", "total_arithmetic", "words_mismatch",
          "line_sum_mismatch", "tax_type_state_mismatch")


def _slip(x: D, rng, severity: int) -> D:
    """A clerical slip. Severity 1 is gross, 3 is a single low digit."""
    while True:
        s = list(f"{x:.2f}")
        digits = [i for i, c in enumerate(s) if c.isdigit()]
        whole = digits[:-2]
        if severity >= 3:
            i = rng.choice(whole[-2:])
        elif severity == 2:
            i = rng.choice(whole[1:] or whole)
        else:
            i = whole[0]
        j = i + 1
        if severity == 2 and rng.random() < 0.5 and j in whole and s[i] != s[j]:
            s[i], s[j] = s[j], s[i]
        else:
            s[i] = rng.choice([c for c in "123456789" if c != s[i]])
        y = D("".join(s))
        if abs(y - x) >= 2:
            return y


def plant(doc: dict, kind: str, rng, severity: int) -> None:
    if kind == "supplier_gstin_checksum":
        doc["supplier"]["gstin"] = G.corrupt(doc["supplier"]["gstin"], rng)
    elif kind == "buyer_gstin_checksum":
        doc["buyer"]["gstin"] = G.corrupt(doc["buyer"]["gstin"], rng)
    elif kind == "tax_rate_arithmetic":                 # both halves equally wrong; the total follows the wrong tax
        old = doc["igst"] if doc["inter"] else doc["cgst"]
        new = _slip(old, rng, severity)
        if doc["inter"]:
            doc["igst"] = new
        else:
            doc["cgst"] = doc["sgst"] = new
        raw = doc["taxable"] + (new if doc["inter"] else 2 * new)
        doc["total"] = D(raw.quantize(D(1), ROUND_HALF_UP))
        doc["round_off"], doc["words_amount"] = doc["total"] - raw, doc["total"]
    elif kind == "cgst_sgst_unequal":
        doc["sgst"] = _slip(doc["sgst"], rng, severity)
    elif kind == "total_arithmetic":
        doc["total"] = doc["words_amount"] = _slip(doc["total"], rng, severity)
    elif kind == "words_mismatch":
        doc["words_amount"] = D(int(_slip(doc["total"], rng, severity)))
    elif kind == "line_sum_mismatch":
        doc["items"][rng.randrange(len(doc["items"]))]["_print_amount"] = True
        it = next(i for i in doc["items"] if i.get("_print_amount"))
        it["amount"] = _slip(it["amount"], rng, 1 if it["amount"] < 100 else severity)
    elif kind == "tax_type_state_mismatch":             # local sale billed with IGST
        doc["igst"], doc["cgst"], doc["sgst"] = doc["cgst"] + doc["sgst"], None, None
        doc["inter"] = True
    else:
        raise ValueError(kind)


TAXES = {True: ["igst"], False: ["cgst", "sgst"]}


def planted_fields(doc, kind) -> tuple[list[str], list[str]]:
    """(fields that are not safe to export, every field in the broken rule).

    A field is unsafe if the slip changed its printed value, or if it is the direct counterpart that the slip contradicts.
    """
    tx = TAXES[doc["igst"] is not None]
    return {"supplier_gstin_checksum": (["supplier_gstin"], ["supplier_gstin"]),
            "buyer_gstin_checksum": (["buyer_gstin"], ["buyer_gstin"]),
            "tax_rate_arithmetic": (tx + ["total", "amount_in_words"], ["taxable_value"] + tx),
            "cgst_sgst_unequal": (["cgst", "sgst"], ["taxable_value", "cgst", "sgst", "total"]),
            "total_arithmetic": (["total", "amount_in_words"], ["taxable_value"] + tx + ["total"]),
            "words_mismatch": (["total", "amount_in_words"], ["total", "amount_in_words"]),
            "line_sum_mismatch": (["taxable_value"], ["taxable_value"]),
            "tax_type_state_mismatch": (["igst", "place_of_supply"], ["supplier_gstin", "place_of_supply", "igst"])}[kind]


def plants_for(doc) -> list[str]:
    out = [p for p in PLANTS if not (doc["inter"] and p in ("cgst_sgst_unequal", "tax_type_state_mismatch"))]
    return [p for p in out if not (doc["buyer"] is None and p in ("buyer_gstin_checksum", "tax_type_state_mismatch"))]


def violations(doc) -> list[str]:
    """Recompute every consistency rule from the numbers that are printed. Used to prove the labels."""
    out = []
    if not G.valid(doc["supplier"]["gstin"]):
        out.append("supplier_gstin_checksum")
    if doc["buyer"] and not G.valid(doc["buyer"]["gstin"]):
        out.append("buyer_gstin_checksum")
    tax = sum(s["tax"] for s in doc["slabs"])
    c, s, i = doc["cgst"], doc["sgst"], doc["igst"]
    if i is None and c != s:
        out.append("cgst_sgst_unequal")
    elif abs((i if i is not None else c + s) - tax) > D("0.05"):
        out.append("tax_rate_arithmetic")
    if abs(doc["taxable"] + (i or 0) + (c or 0) + (s or 0) + doc["round_off"] - doc["total"]) > P2 and "cgst_sgst_unequal" not in out:
        out.append("total_arithmetic")
    if doc["words_amount"] != doc["total"]:
        out.append("words_mismatch")
    lines = sum(it["amount"] for it in doc["items"]) + doc["freight"] - doc["bill_disc"]
    if abs(lines - (doc["taxable"] + tax if doc["tax_incl"] else doc["taxable"])) > P2:
        out.append("line_sum_mismatch")
    if doc["buyer"] and (doc["buyer"]["state"] != doc["supplier"]["state"]) != (i is not None):
        out.append("tax_type_state_mismatch")
    return out


__all__ = ["make_doc", "plant", "plants_for", "planted_fields", "violations", "amount_words", "lakh", "DATE_STYLES", "normalise"]
