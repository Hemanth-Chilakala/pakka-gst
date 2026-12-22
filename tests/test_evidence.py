from pakka.rules import check_digit
from pakka.signals.evidence import OTHER, OWN, UNLABELLED, evidence, label_box
from pakka.signals.layout import Word, segments_from_transcript, segments_from_words
from pakka.signals.normalise import same


def gstin(state="27", body="AAAXA1234A1Z"):
    return state + body + check_digit(state + body)


S, B = gstin(), gstin("29", "BBBXB5678B1Z")
TEXT = f"""TAX INVOICE
**Asha Traders Pvt Ltd**
12 Mill Road, Pune
GSTIN: {S}
Invoice No: AT/26/001   Date: 05/11/2026
PO No: PO-778 PO Date: 01/11/2026
Bill To:
Bharat Stores
GSTIN: {B}
Place of Supply: 29-Karnataka
<table><tr><th rowspan="2">Item</th><th rowspan="2">Qty</th><th rowspan="2">Taxable Value</th><th colspan="2">CGST</th><th colspan="2">SGST</th><th rowspan="2">Total</th></tr>
<tr><th>Rate</th><th>Amount</th><th>Rate</th><th>Amount</th></tr>
<tr><td>Steel rod</td><td>10</td><td>60,000.00</td><td>9%</td><td>5,400.00</td><td>9%</td><td>5,400.00</td><td>70,800.00</td></tr>
<tr><td>Cement &amp; sand</td><td>5</td><td>40,000.00</td><td>9%</td><td>3,600.00</td><td>9%</td><td>3,600.00</td><td>47,200.00</td></tr>
<tr><td colspan="2">Total</td><td>1,00,000.00</td><td></td><td>9,000.00</td><td></td><td>9,000.00</td><td>1,18,000.00</td></tr></table>
Amount in words: Rupees One Lakh Eighteen Thousand Only
"""


def test_transcript_fields_get_their_own_label():
    segs = segments_from_transcript(TEXT)
    values = dict(supplier_name="Asha Traders Private Limited", supplier_gstin=S, buyer_gstin=B, invoice_no="AT/26/001",
                  invoice_date="5-Nov-2026", place_of_supply="Karnataka", taxable_value="100000", cgst="9,000", sgst="9000.00",
                  total="1,18,000.00", amount_in_words="One Lakh Eighteen Thousand")
    for f, v in values.items():
        e = evidence(f, v, segs)
        assert e.score == OWN, (f, e)
        assert not e.conflict, (f, e.rivals)


def test_swapped_and_wrong_role_values_are_seen():
    segs = segments_from_transcript(TEXT)
    for f, v, right in (("supplier_gstin", B, S), ("buyer_gstin", S, B), ("total", "1,00,000.00", "1,18,000.00"),
                        ("taxable_value", "1,18,000.00", "1,00,000.00"), ("invoice_no", "PO-778", "AT/26/001"),
                        ("invoice_date", "01/11/2026", "05/11/2026")):
        e = evidence(f, v, segs)
        assert e.score <= UNLABELLED and e.conflict and any(same(f, r.text, right) for r in e.rivals), (f, e)
    e = evidence("supplier_name", "Bharat Stores", segs)
    assert e.score == OTHER


def test_missing_and_near_values():
    segs = segments_from_transcript(TEXT)
    e = evidence("supplier_gstin", S.replace("1234", "1284"), segs)
    assert 0 < e.score < OTHER and e.conflict and e.near.text == S
    assert evidence("igst", "18,000.00", segs).score == 0
    assert not evidence("igst", "18,000.00", segs).conflict
    e = evidence("invoice_no", "AT/26/00l", segs)
    assert e.score < OTHER and e.conflict


def test_offsets_point_into_the_raw_transcript():
    for s in segments_from_transcript(TEXT):
        for ch, i in zip(s.text, s.src):
            assert TEXT[i] == ch or TEXT[i] == "&"


def test_summary_block_and_subtotal():
    segs = segments_from_transcript("Sub Total: 1,000.00\nFreight 50.00\nCGST @ 9% 90.00\nSGST @ 9% 90.00\nRound Off -0.50\n"
                                    "Grand Total Rs. 1,230.00\nAmount Paid 500.00\nBalance Due 730.00")
    assert evidence("taxable_value", "1000", segs).score == OWN
    assert evidence("cgst", "90", segs).score == OWN and not evidence("cgst", "90", segs).conflict
    assert evidence("total", "1230", segs).score == OWN
    assert evidence("total", "500", segs).score == OTHER and evidence("total", "50", segs).conflict


def test_markdown_table():
    segs = segments_from_transcript("| Description | Taxable Value | IGST |\n|---|---|---|\n| Rod | 500.00 | 90.00 |\n| Total | 500.00 | 90.00 |")
    assert evidence("igst", "90.00", segs).score == OWN and evidence("taxable_value", "500", segs).score == OWN


def page(rows):
    """rows: (x, y, text). Each character is 10 px wide, lines are 20 px high."""
    words = []
    for n, (x, y, text) in enumerate(rows):
        for w in text.split():
            words.append(Word(w, (x, y, x + 10 * len(w), y + 20), 95.0, y))
            x += 10 * len(w) + 8
    return segments_from_words(words)


def test_two_column_ocr_page():
    segs = page([(50, 50, "Asha Traders"), (50, 80, "GSTIN: " + S), (600, 50, "Invoice No"), (800, 50, "AT/26/001"),
                 (600, 80, "Date"), (800, 80, "05/11/2026"), (50, 200, "Bill To"), (600, 200, "Ship To"),
                 (50, 230, "Bharat Stores"), (600, 230, "Bharat Depot"), (50, 260, "GSTIN: " + B), (600, 260, "GSTIN: " + S),
                 (400, 500, "Taxable"), (600, 500, "CGST"), (800, 500, "Total"), (50, 530, "Rod"), (400, 530, "100.00"),
                 (600, 530, "9.00"), (800, 530, "109.00"), (50, 560, "Total"), (400, 560, "100.00"), (600, 560, "9.00"), (800, 560, "109.00")])
    e = evidence("buyer_gstin", B, segs)
    assert e.score == OWN and e.spot.value_box[1] == 260
    assert evidence("buyer_gstin", S, segs).conflict
    assert evidence("supplier_gstin", S, segs).score == OWN
    assert evidence("invoice_no", "AT/26/001", segs).score == OWN
    assert evidence("invoice_date", "2026-11-05", segs).score == OWN
    assert evidence("cgst", "9", segs).score == OWN and evidence("total", "109", segs).score == OWN
    assert evidence("total", "100", segs).conflict
    assert label_box("invoice_no", segs)[:2] == (600, 50)


def test_normalise_keeps_identifier_errors():
    assert not same("supplier_gstin", S, S.replace("0", "O")) or "0" not in S
    assert not same("invoice_no", "INV-O1", "INV-01") and not same("invoice_no", "007", "7")
    assert same("invoice_no", "inv 01", "INV01") and same("invoice_no", "A–1", "A-1")
    assert same("total", "₹1,234.00", "1234") and not same("total", "1234", "1243")
    assert same("invoice_date", "05/11/26", "5 Nov 2026") and same("place_of_supply", "KA", "29-Karnataka")
    assert same("supplier_name", "M/s. ASHA & Co. Pvt. Ltd.", "Asha and Company Private Limited")
    assert not same("supplier_name", "Asha Traders", "Asha Trader") and not same("total", None, None)
    assert same("amount_in_words", "Rupees Ten Only", "INR ten only")


def test_ocr_quirks_of_the_witness():
    zero = gstin("09", "QACXL1552M1Z")
    segs = page([(50, 50, "GSTIN: O" + zero[1:]), (50, 80, "Tel: 4611356187 SALES")])
    e = evidence("supplier_gstin", zero, segs)
    assert e.score == OWN and not e.rivals
    text = segments_from_transcript("GSTIN: O" + zero[1:])                 # the same slip by Patram is not forgiven
    assert evidence("supplier_gstin", zero, text).score < OTHER
    segs = page([(50, 50, "In Words"), (50, 74, "Rupees Forty Thousand Two"), (50, 98, "Hundred Ninety Nine Only"), (700, 74, "Total 40,299.00")])
    e = evidence("amount_in_words", "Rupees Forty Thousand Two Hundred Ninety Nine Only", segs)
    assert e.score == OWN and not e.rivals


def test_several_bare_dates_and_numbers():
    segs = segments_from_transcript("| Invoice No. | Dated |\n|---|---|\n| WHI/16 | 5-Nov-26 |\n| Buyer's Order No. | Dated |\n| PO/9 | 1-Nov-26 |")
    e = evidence("invoice_date", "05/11/2026", segs)
    assert e.score == OWN and not e.rivals
    assert evidence("invoice_date", "01/11/2026", segs).conflict and evidence("invoice_no", "PO/9", segs).conflict
    segs = segments_from_transcript("Invoice No: A-17 Page 4 of 200\nPOS : Odisha")
    assert not evidence("invoice_no", "A-17", segs).rivals and evidence("place_of_supply", "21", segs).score == OWN


def test_one_heading_names_one_gstin():
    segs = page([(50, 50, "Billed To"), (50, 80, "GSTIN: " + B), (50, 200, "GSTIN: " + S)])       # the second heading was not read
    assert evidence("buyer_gstin", B, segs).score == OWN and evidence("buyer_gstin", S, segs).score == UNLABELLED
    assert evidence("supplier_gstin", S, segs).score == UNLABELLED                # being left over is no proof of being the supplier


def test_rupee_sign_read_as_a_digit_is_weak_support():
    segs = page([(50, 50, "Taxable Value"), (400, 50, "392,870.57")])
    e = evidence("taxable_value", "92,870.57", segs)
    assert e.score == UNLABELLED and e.slip.text == "392,870.57"               # a digit may be missing just as well
    e = evidence("taxable_value", "92,870.57", segments_from_transcript("Taxable Value 392,870.57"))
    assert e.conflict
