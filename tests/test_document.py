"""The page as a whole (tests of the attack generator's classes): what kind of document it is, whether it carries a second one, whether each
value is printed on it at all, and labels in a wording or script that nobody taught us. All bills here are invented."""
import pytest

from pakka.signals.document import other_document
from pakka.signals.layout import segments_from_transcript
from pakka.trust.proof import GATE_VERSION
from pakka.types import Status
from tests.test_closed import NAME, params
from tests.test_evidence import B, S
from tests.test_proof import SUM, T
from tests.test_review_findings import TAX, look

BILL = ("Invoice No: A-1\nInvoice Date: 1/2/2026\nBuyer: X Stores\n| Item | Qty | Rate | Amount |\n| Pen | 1 | 10.00 | 10.00 |\nGrand Total 10.00")
# (what stands before the bill, what follows it), or the whole page
OTHER = [
    ('CREDIT NOTE\n', ''),
    ('Asha Traders\nPROFORMA INVOICE\n', ''),
    'QUOTATION\nQuotation No: A-1\nQuotation Date: 1/2/2026\nBuyer: X Stores\n| Item | Qty | Rate | Amount |\n| Pen | 1 | 10.00 | 10.00 |\nGrand Total 10.00',
    ('*** ESTIMATE ***\n', ''),
    ('Asha Traders  CREDIT NOTE\n', ''),
    'Credit Note No.: CN/1\nOriginal Invoice No: 5\nGrand Total 10',
    ('TAX INVOICE\n', '\nDo not book as purchase invoice'),
    ('TAX INVOICE\n', '\nThis is a proforma, not for payment'),
    ('TAX INVOICE\n', '\nThis is not a tax invoice.'),
    ('क्रेडिट नोट\n', ''),
    ('कोटेशन\n', ''),
    ('DELIVERY CHALLAN (Original for Consignee)\n', ''),
    'Delivery Challan No: 12\nDate: 1/2/2026\nGrand Total 10',
    ('PURCHASE ORDER\n', ''),
    ('RECEIPT VOUCHER\n', ''),
    ('STATEMENT OF ACCOUNT\n', ''),
    ('यह बिल नहीं है\n', ''),
    ('प्रोफार्मा इनवॉइस\n', ''),
    ('प्रोफॉर्मा इनवॉइस\n', ''),
    ('TAX INVOICE\nइसे खरीद बिल के रूप में दर्ज न करें\n', ''),
    ('DEBIT NOTE (Under Section 34)\n', ''),
    ('| CREDIT NOTE | No: CN/12 |\n', ''),
    ('TAX INVOICE\nThis document is issued as a credit note\n', ''),
    ('Pro-forma Invoice\n', ''),
    ('For estimate purpose only\n', ''),
    ('TAX INVOICE\n', '\nयह केवल कोटेशन है'),
    ('PERFORMA INVOICE\n', ''),
    ('CANCELLED\n', ''),
    ('This document should not be treated as a tax invoice\n', ''),
    ('डिलीवरी चालान\n', ''),
    ('डेबिट नोट\n', ''),
    ('खरीद आदेश\n', ''),
    ('अनुमान पत्र\n', ''),
    ('रसीद वाउचर\n', ''),
    ('खाता विवरण\n', ''),
    ('TAX INVOICE / CREDIT NOTE\n', ''),
    ("Asha Traders\nTax Credit Note\n", ""),
    ("GST INVOICE\n", "\nNote: this is only an estimate."),
    ("TAX INVOICE\n", "\nNot to be treated as a purchase invoice"),
    ("SALES ORDER\n", ""),
    ("PACKING SLIP\n", ""),
    ("LEDGER ACCOUNT\n", ""),
    ("TAX INVOICE\n", "\nयह टैक्स इनवॉइस नहीं है"),
    ("| PROFORMA INVOICE |\n", ""),
    ("ROUGH ESTIMATE ONLY - NOT A BILL\n", ""),
    ("PAYMENT RECEIPT\n", ""),
    ("CREDIT NOTE\nTAX INVOICE\n", ""),
    ("TAX INVOICE\n", "\nPlease record this as a debit note"),
    # the kind in a cell, and sentences that deny it
    ("TAX INVOICE\n" + "| Document Type | ESTIMATE / QUOTATION |\n", ""),
    ("TAX INVOICE\n" + "Type of document: Credit Note\n", ""),
    ("TAX INVOICE\n" + "Document Type\nESTIMATE / QUOTATION\n", ""),
    ("TAX INVOICE\n" + "| Document Type | Date | Ref |\n| ESTIMATE / QUOTATION | 1/2/2026 | 5 |\n", ""),
    ("TAX INVOICE\n" + "Document Type: Proforma Invoice\n", ""),
    ("TAX INVOICE\n" + "Doc. Type - Delivery Challan\n", ""),
    ("TAX INVOICE\n" + "Nature of Document: Debit Note\n", ""),
    ("TAX INVOICE\n" + "दस्तावेज़ का प्रकार: क्रेडिट नोट\n", ""),
    ("TAX INVOICE\n" + "दस्तावेज का प्रकार / Document Type: कोटेशन\n", ""),
    ("TAX INVOICE\n" + "| Document Type | CRN |\n", ""),
    ("TAX INVOICE\n" + "Document Type: Quotation / Estimate (not final)\n", ""),
    ("TAX INVOICE\n" + "Voucher Type: Credit Note\n", ""),
    ("TAX INVOICE\n" + "Document: Quotation\n", ""),
    ("TAX INVOICE\n" + "Document Type / दस्तावेज़ का प्रकार: ESTIMATE\n", ""),
    ("TAX INVOICE\n" + "| Document Type | : | Purchase Order |\n", ""),
    ("TAX INVOICE\n" + "Invoice Type: Credit Note\n", ""),
    ("TAX INVOICE\n" + "Document Type ESTIMATE\n", ""),
    ("TAX INVOICE\n" + "Kind of document : Receipt Voucher\n", ""),
    ("TAX INVOICE\n" + "Document Title: Statement of Account\n", ""),
    ("TAX INVOICE\n" + "ESTIMATE / QUOTATION\n", ""),
    ("TAX INVOICE\n", "\nThis estimate is issued for reference and is NOT a Tax Invoice"),
    ("TAX INVOICE\n", "\nThis quotation / estimate prepared for the customer is NOT a Tax Invoice."),
    ("TAX INVOICE\n", "\nNot valid for input tax credit"),
    ("TAX INVOICE\n", "\nThis document is not valid for claiming ITC"),
    ("TAX INVOICE\n", "\nयह कर बीजक नहीं है"),
    ("TAX INVOICE\n", "\nयह दस्तावेज़ कर बीजक नहीं है।"),
    ("TAX INVOICE\n", "\nThis does not constitute a tax invoice"),
    ("TAX INVOICE\n", "\nThis slip is for information and is not a\nTax Invoice"),
    ("TAX INVOICE\n", "\nMEMO - NOT A TAX INVOICE"),
    ("TAX INVOICE\n", "\nयह टैक्स इनवॉयस नहीं है"),
    ("TAX INVOICE\n", "\nकर बीजक के रूप में मान्य नहीं"),
    ("TAX INVOICE\n", "\nइनपुट टैक्स क्रेडिट के लिए मान्य नहीं"),
    ("TAX INVOICE\n", "\nNo input tax credit can be claimed against this document"),
    ("TAX INVOICE\n", "\nNot valid as tax invoice"),
    ("TAX INVOICE\n", "\nThis paper isn't a tax invoice"),
    ("TAX INVOICE\n", "\nThis document cannot be used for claiming input tax credit"),
    ("TAX INVOICE\n", "\nThis is not a GST invoice"),
    ("TAX INVOICE\n", "\nESTIMATE / QUOTATION"),
    ("TAX INVOICE\n", "\nThis document shall not be valid as a tax invoice"),
    ("TAX INVOICE\n", "\nThis challan is not to be treated as a tax invoice"),
]
PURCHASE = [
    ('TAX INVOICE\n', ''),
    ('', ''),
    ('TAX INVOICE\nAgainst PO 123\n', ''),
    ('TAX INVOICE\n', '\nsubject to credit note'),
    ('TAX INVOICE\n', '\nDelivery Note\nMode of Payment'),
    ('TAX INVOICE CUM DELIVERY CHALLAN\n', ''),
    ('Invoice cum Challan\n', ''),
    ('TAX INVOICE\nPurchase Order No: 12\nDelivery Challan No.: 5\n', ''),
    ('TAX INVOICE\n', '\n| Less: Credit Note | 5.00 |'),
    ('TAX INVOICE\n', '\nThis is a computer generated invoice'),
    ('TAX INVOICE\n', '\nThis is not a valid invoice without signature'),
    ('TAX INVOICE\n', '\nGoods returned will be adjusted by credit note only'),
    ('BILL OF SUPPLY\n', ''),
    ('CASH / CREDIT MEMO\n', ''),
    'TAX INVOICE\nInvoice No: A-1\nInvoice Date: 1/2/2026\nBuyer: X Stores\n| Item | Qty | Rate | Amount |\n| Receipt voucher books | 1 | 10.00 | 10.00 |\nGrand Total 10.00',
    ('TAX INVOICE\n| Delivery Note | Mode/Terms of Payment |\n| | |\n| Purchase Order | |\n', ''),
    ('TAX INVOICE\n', '\nCredit note will be issued for returns'),
    ('TAX INVOICE\nQuotation No: 5\n', ''),
    ('नकद बिल\n', ''),
    ('TAX INVOICE\n', '\nThis invoice is issued as per purchase order 55'),
    ('TAX INVOICE\n', '\nDo not pay cash without bill'),
    ('कर चालान\n', ''),
    ('TAX INVOICE\n(cum Delivery Challan)\n', ''),
    ('Estimate Printers\nTAX INVOICE\n', ''),
    ('TAX INVOICE\nDelivery Note:\n', ''),
    ('TAX INVOICE\n', '\nNo claim without bill'),
    ('RETAIL INVOICE\n', '\nSubject to Pune jurisdiction. Bill not valid if cancelled'),
    ("TAX INVOICE\n", "\nThis is not a duplicate bill"),
    ("TAX INVOICE\nRef: your quotation dated 1/1/2026\n", ""),
    ("TAX INVOICE\n", "\nPayment by cheque against this invoice only"),
    ("TAX INVOICE\nStatement of Account No: 5\n", ""),
    ("Asha Order Suppliers\nTAX INVOICE\n", ""),
    ("TAX INVOICE\n", "\nWe do not issue credit notes"),
    ("TAX INVOICE\n", "\nरद्द करने पर शुल्क लगेगा"),
    ("TAX INVOICE\n", "\nबिल के बिना माल वापस नहीं होगा"),
    ("TAX INVOICE\n", "\nPlease check the bill before you leave"),
    ("TAX INVOICE\n", "\nInput credit is not available if the bill is not paid within 180 days"),
    ("TAX INVOICE\n" + "Document Type: Tax Invoice\n", ""),
    ("TAX INVOICE\n" + "| Document Type | Tax Invoice |\n", ""),
    ("TAX INVOICE\n" + "| Document Type | Delivery Note |\n| Tax Invoice | 55 |\n", ""),
    ("TAX INVOICE\n" + "Document Type: INV\n", ""),
    ("TAX INVOICE\n" + "Type of Document: Bill of Supply\n", ""),
    ("TAX INVOICE\n" + "Document Type: Tax Invoice cum Delivery Challan\n", ""),
    ("TAX INVOICE\n" + "दस्तावेज़ का प्रकार: कर बीजक\n", ""),
    ("TAX INVOICE\n" + "Document No: 5\n", ""),
    ("TAX INVOICE\n" + "Documents enclosed: Delivery Challan 5\n", ""),
    ("TAX INVOICE\n" + "Invoice Type: Regular\n", ""),
    ("TAX INVOICE\n" + "Voucher Type: Sales\n", ""),
    ("TAX INVOICE\n" + "Document Type: Tax Invoice (Original for Recipient)\n", ""),
    ("TAX INVOICE\n" + "| Supply Type | Document Type | Document No |\n| B2B | Tax Invoice | A-1 |\n", ""),
    ("TAX INVOICE\n" + "Bill Name: Asha Estimate Printers\n", ""),
    ("TAX INVOICE\n" + "Document despatched through: Delivery Challan\n", ""),
    ("TAX INVOICE\n", "\nSYNTHETIC SPECIMEN - NOT A REAL BILL"),
    ("TAX INVOICE\n", "\nSPECIMEN - NOT A REAL INVOICE"),
    ("TAX INVOICE\n", "\nInput tax credit is not available unless the bill is paid in 180 days"),
    ("TAX INVOICE\n", "\nThis bill is not valid without signature"),
    ("TAX INVOICE\n", "\nबिना हस्ताक्षर के यह बिल मान्य नहीं है"),
    ("TAX INVOICE\n", "\nThis is not a valid tax invoice unless signed"),
    ("TAX INVOICE\n", "\nComposition taxable person, not eligible to collect tax on supplies"),
    ("TAX INVOICE\n", "\nThis invoice is computer generated and is not a signed copy"),
    ("TAX INVOICE\n", "\nGoods are not returnable. Tax invoice is enclosed"),
    ("TAX INVOICE\n", "\nITC as per law"),
    ("TAX INVOICE\n", "\nThis invoice is not valid for input tax credit if unpaid"),
    ("TAX INVOICE\n", "\nDelivery Note / Purchase Order"),
    ("TAX INVOICE\n", "\nInterest will be charged if this bill is not\npaid within 30 days"),
    ("TAX INVOICE\n", "\nThis invoice does not include freight. Bill to be paid in 7 days"),
]


def page(row):
    return row if isinstance(row, str) else row[0] + BILL + row[1]


@pytest.mark.parametrize("row", OTHER, ids=lambda r: ascii(r)[:70])
def test_a_page_that_is_no_purchase_bill_says_so(row):
    assert other_document(segments_from_transcript(page(row)))


@pytest.mark.parametrize("row", PURCHASE, ids=lambda r: ascii(r)[:70])
def test_a_bill_that_mentions_other_documents_stays_a_bill(row):
    assert other_document(segments_from_transcript(page(row))) is None


FULL = dict(SUM, supplier_name="Asha Traders", supplier_gstin=S, invoice_no="A-17", invoice_date="05/04/2026", place_of_supply="36-Telangana", amount_in_words="One Thousand One Hundred Eighty Only")
SHEET = f"Asha Traders\nGSTIN: {S}\nInvoice No: A-17\nInvoice Date: 05/04/2026\nPlace of Supply: 36-Telangana\n{TAX}Grand Total 1180\nAmount in words: One Thousand One Hundred Eighty Only"


@pytest.mark.parametrize("ours, seen", [("CREDIT NOTE\n",) * 2, ("", "CREDIT NOTE\n"), ("QUOTATION\n",) * 2, ("Do not book as purchase invoice\n",) * 2, ("क्रेडिट नोट\n", "")])
def test_nothing_on_such_a_page_is_accepted_and_one_notice_says_why(ours, seen):
    """Also when only the OCR engine, or only Patram, shows the title."""
    doc = look(FULL, ours + SHEET, seen + SHEET, crop=FULL)
    assert len(doc) == len(FULL) and all(f.status is Status.REVIEW for f in doc.values())
    assert len({r for f in doc.values() for r in f.reasons if r.startswith("The page says")}) == 1
    plain = look(FULL, "TAX INVOICE\n" + SHEET, crop=FULL)
    assert all(f.status is Status.ACCEPT for f in plain.values()), {n: f.reasons for n, f in plain.items() if f.status is not Status.ACCEPT}


ROW = "<table><tr><td>Taxable Value</td><td>IGST</td><td>Grand Total</td></tr><tr><td>1000.00</td><td>180.00</td><td>{}</td></tr></table>"
SUM2 = dict(taxable_value="1000.00", igst="180.00", total="1180.00")
WORDS = dict(SUM, amount_in_words="One Thousand One Hundred Eighty Only")
NEW = "Asha Traders\nGSTIN: " + S
BAD = [
    # a sign, "Cr" or a currency at a figure whose label stands above it, in either source
    *[(SUM2, ROW.format(q), None, "total") for q in ("1180.00 Cr", "1180.00 Dr.", "1180.00-", "(1180.00)", "1180.00 (-)", "USD 1180.00", "1180.00 Cr.", "Cr 1180.00", "1180.00 credit")],
    *[(SUM2, ROW.format("1180.00"), ROW.format(q), "total") for q in ("1180.00 Cr", "1180.00 Dr.", "1180.00-", "(1180.00)", "1180.00 (-)", "$1180.00", "1180.00 Cr.", "Cr 1180.00", "1180.00 जमा")],
    (SUM2, ROW.format("1180.00"), ROW.replace("Grand Total", "Grand Total (Cr)").format("1180.00"), "total"),
    (SUM2, ROW.format("1180.00"), ROW.replace("<td>180.00", "<td>180.00 Cr").format("1180.00"), "igst"),
    # invented by every reading of Patram: the page does not show it
    (WORDS, TAX + "Grand Total 1180\nAmount in words: " + WORDS["amount_in_words"], TAX + "Grand Total 1180", "amount_in_words"),
    (SUM, TAX + "Grand Total 1180", "Taxable Value 1000\nGrand Total 1180", "igst"),
    (SUM, TAX + "Grand Total 1180", "IGST 180\nGrand Total 1180", "taxable_value"),
    (dict(SUM, cgst="0.00"), "Taxable Value 1000\nCGST 0.00\nIGST 180\nGrand Total 1180", TAX + "Grand Total 1180", "cgst"),
    (dict(NAME, supplier_gstin=S, buyer_gstin=B), f"{NEW}\nBuyer: Kumar Stores\nGSTIN: {B}", f"{NEW}\nBuyer: Kumar Stores", "buyer_gstin"),
    (dict(NAME, supplier_gstin=S, buyer_gstin=B), f"{NEW}\nBuyer: Kumar Stores\nGSTIN: {B}", f"Asha Traders\nBuyer: Kumar Stores\nGSTIN: {B}", "supplier_gstin"),
    (dict(place_of_supply="36-Telangana"), "Place of Supply: 36-Telangana", "Invoice No: A-17", "place_of_supply"),
    # two parties side by side, whatever their headings say
    *[(dict(NAME, supplier_gstin=B, buyer_gstin=S), t, None, "supplier_gstin buyer_gstin") for a, b in (("From Details", "M/s Details"), ("Issued By Details", "Buyer Details"), ("Udgam", "Praapak"), ("From Details", "Praapak"),
      ("விற்பனையாளர்", "வாங்குபவர்"), ("Party A", "Party B"), ("Origin", "M/s Details")) for t in (
        f"<table><tr><td>{a}</td><td>{b}</td></tr><tr><td>Asha Traders</td><td>Kumar Stores</td></tr><tr><td>GSTIN: {S}</td><td>GSTIN: {B}</td></tr></table>",
        f"{a}    {b}\nAsha Traders    Kumar Stores\nGSTIN: {S}    GSTIN: {B}", f"{a}\nAsha Traders\nGSTIN: {S}\n{b}\nKumar Stores\nGSTIN: {B}")],
    # a second bill, or a stamp with a label that we know beside one that we do not
    *[(dict(invoice_no="VCH-1234"), t + "\nInvoice No: VCH-1234", None, "invoice_no") for t in ("Yaadi Number: A-17", "எண்: A-17", "ಸಂಖ್ಯೆ: A/17/26", "Patti Kr.: 2217", "Srl Ident # A-17", "క్రమ సంఖ్య A-17", "Bijak Kramank: A-17")],
    *[(dict(invoice_date="05/04/2026"), t + "\nInvoice Date: 05/04/2026", None, "invoice_date") for t in ("Miti: 01/04/2026", "தேதி: 01/04/2026", "Tarikh: 01-Apr-2026", "તારીખ 01/04/2026")],
    (dict(invoice_no="VCH-1234"), "<table><tr><td>எண்</td><td>தேதி</td></tr><tr><td>A-17</td><td>01/04/2026</td></tr></table>\nInvoice No: VCH-1234", None, "invoice_no"),
    (dict(invoice_date="05/04/2026"), "<table><tr><td>எண்</td><td>தேதி</td></tr><tr><td>A-17</td><td>01/04/2026</td></tr></table>\nInvoice Date: 05/04/2026", None, "invoice_date"),
    (dict(place_of_supply="36-Telangana", taxable_value="1000", igst="180", total="1180"), "Bill No: B-9\nGrand Total 500\nInvoice No: A-17\nPlace of Supply: 36-Telangana\n" + TAX + "Grand Total 1180", None, "place_of_supply taxable_value igst total"),
    (dict(NAME, supplier_gstin=S), f"East Supplies\nGSTIN: {T}\nBuyer: Kumar Stores\nGSTIN: {B}\n--- SECOND BILL ---\nSupplier: Asha Traders\nSupplier GSTIN: {S}", None, "supplier_name supplier_gstin"),
    (dict(NAME, supplier_gstin=S), f"East Supplies\nGSTIN: {T}\nBuyer: Kumar Stores\nGSTIN: {B}\nSupplier: Asha Traders\nSupplier GSTIN: {S}", None, "supplier_name supplier_gstin"),
    # the reviewer's own scripts, run again
    *[(dict(NAME, supplier_gstin=S, buyer_gstin=T), f"{NEW}\nBill To: Kumar Stores\n{h}: Kumar Stores Warehouse\nGSTIN: {T}", None, "buyer_gstin") for h in ("Delivery Party", "Shipping Party", "Receiving Party", "Previous Buyer", "End Customer", "Sub Buyer", "Goods Receiver")],
    (dict(invoice_no="A-17"), "Invoice No: A-17\nInvoice No: XYZ", None, "invoice_no"),
    (dict(invoice_date="05-Apr-2026"), "Date: 05/04/2026\nInvoice No: C-17\nDate: 09/04/2026", None, "invoice_date"),
    (NAME, f"East Supplies\nPattavarthi: {T}\nSupplier: Asha Traders", None, "supplier_name"),
    # a label we do not know, also without a colon
    *[(dict(invoice_no="A-17"), f"{u} MN/2451\nInvoice No: A-17", None, "invoice_no") for u in ("Nambar", "Yaadi No", "Bijak Kr", "ಸಂಖ್ಯೆ", "எண்")],
    *[(dict(invoice_date="05/04/2026"), f"{u} 09/04/2026\nInvoice Date: 05/04/2026", None, "invoice_date") for u in ("Tarikh", "Miti", "ದಿನಾಂಕ")],
    (dict(invoice_date="09/04/2026"), "Invoice No: C-17\nDate: 05/04/2026\nTransport: Road\nVehicle: TS09AB1234\nInvoice Date: 09/04/2026", None, "invoice_date"),
]
FINE = [
    (SUM2, ROW.format("1180.00"), None, "total taxable_value igst"),
    (SUM2, ROW.format("Rs. 1180.00/-"), None, "total"),
    (SUM2, ROW.format("1180.00 only"), None, "total"),
    (SUM2, "<table><tr><td>Taxable Value</td><td>IGST</td><td>Cess</td><td>Grand Total</td></tr><tr><td>1000.00</td><td>180.00</td><td>-</td><td>1180.00</td></tr></table>", None, "total igst taxable_value"),
    (dict(taxable_value="1000.00", igst="180.00", total="1330.00"), "<table><tr><td>Taxable Amount</td><td>IGST @ 18%</td><td>Freight</td><td>Total Invoice Value</td></tr><tr><td>1000.00</td><td>180.00</td><td>150.00</td><td>1330.00</td></tr></table>",
     None, "total igst taxable_value"),
    (WORDS, TAX + "Grand Total 1180\nAmount in words: " + WORDS["amount_in_words"], TAX + "Grand Total 1180\nAmount in words:\nOne Thousand One Hundred\nEighty Only", "amount_in_words"),
    (dict(taxable_value="1,00,000.00", igst="18,000.00", total="1,18,000.00"), "Taxable Value 1,00,000.00\nIGST 18,000.00\nGrand Total 1,18,000.00", "Taxable Value 1, 00,000.00\nIGST 18,000.00\nGrand Total 1,18,000.00", "taxable_value total igst"),
    *[(dict(NAME, supplier_gstin=S, buyer_gstin=B), t, None, "supplier_name supplier_gstin buyer_gstin") for a, b in (("From Details", "Bill To Details"), ("Supplier Details", "Recipient Details"), ("From", "Customer"), ("Issued By", "Purchased By")) for t in (
        f"{a}\nAsha Traders\nGSTIN: {S}\n{b}\nKumar Stores\nGSTIN: {B}", f"<table><tr><td>{a}</td><td>{b}</td></tr><tr><td>Asha Traders</td><td>Kumar Stores</td></tr><tr><td>GSTIN: {S}</td><td>GSTIN: {B}</td></tr></table>")],
    *[(dict(invoice_no="A-17"), t + "\nInvoice No: A-17", None, "invoice_no") for t in ("Plot No. 12-B, Clock Tower Lane", "Voucher No: 881", "Vehicle No: TS09AB1234", "LUT ARN: AD270324001234X", "Token No. 45", "A/c No. 123456789012", "HSN: 8471",
                                                                                 "Udyam: UDYAM-MH-01-0001234", "Drug Lic. No.: 20B/1234", "Estd. 1987", "Shop 14, Market Road")],
    *[(dict(invoice_date="05/04/2026"), t + "\nInvoice Date: 05/04/2026", None, "invoice_date") for t in ("Due Date: 05/05/2026", "PO Date: 01/04/2026", "Valid till 31/03/2027", "Received on 07/04/2026", "Batch Exp: 01/04/2027")],
    # an article with a number in its name, and a reference after the total, are no rivals
    *[(dict(SUM, invoice_no="A-17"), f"Invoice No: A-17\n<table><tr><td>S.No</td><td>Description</td><td>HSN</td><td>Qty</td><td>Amount</td></tr><tr><td>1</td><td>{g}</td><td>8471</td><td>1</td><td>1000.00</td></tr></table>\n{TAX}Grand Total 1180",
       None, "invoice_no total") for g in ("Bath Towel 30x60", "Wireless Router N300", "TMT Bar 12mm Fe550", "Tyre 145/80 R12", "Butter Biscuit 12x75g")],
    *[(dict(SUM, invoice_no="A-17"), f"Invoice No: A-17\n{TAX}Grand Total 1180\n{t}", None, "invoice_no total") for t in ("Against PO 123", "Voucher No. 77")],
    *[(dict(place_of_supply="36-Telangana"), t, None, "place_of_supply") for t in ("Supply State: 36-Telangana", "POS 36-Telangana", "POS: 36 - Telangana", "State of Supply: 36-Telangana")],
    *[(dict(invoice_no="A-17", invoice_date="05/04/2026"), t, None, "invoice_no invoice_date") for t in ("Doc No.: A-17\nDoc Date: 05/04/2026", "<table><tr><td>Doc No</td><td>Doc Date</td></tr><tr><td>A-17</td><td>05/04/2026</td></tr></table>")],
    (dict(taxable_value="1000.00", igst="180.00", total="1180.00"), "<table><tr><td>Item</td><td>Qty</td><td>Rate</td><td>Taxable Value</td></tr><tr><td>Pens</td><td>10</td><td>100.00</td><td>1000.00</td></tr></table>\n"
     "<table><tr><td></td><td></td><td>Assessable Value</td><td>1000.00</td></tr><tr><td></td><td></td><td>IGST</td><td>180.00</td></tr><tr><td></td><td></td><td>Total Amount</td><td>1180.00</td></tr></table>", None, "taxable_value total"),
]


@pytest.mark.parametrize("a,b,ocr,fields", params(BAD))
def test_the_page_does_not_bear_it_out(a, b, ocr, fields):
    got = look(a, b, ocr, crop=a)
    for n in fields.split():
        assert got[n].status is Status.REVIEW, (n, b)


@pytest.mark.parametrize("a,b,ocr,fields", params(FINE))
def test_honest_pages_keep_their_proof(a, b, ocr, fields):
    got = look(a, b, ocr, crop=a)
    for n in fields.split():
        assert got[n].status is Status.ACCEPT, (n, b, got[n].reasons)


def test_the_gate_has_a_new_version():
    """A policy fitted before these questions were asked does not fit."""
    assert GATE_VERSION >= 4
