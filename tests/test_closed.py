"""Everything around a value has to be understood (third review). BAD: a wrong or doubtful value that must never be accepted, not even by a
policy that accepts every score. FINE: harmless layouts that must keep their proof. All bills here are invented."""
import pytest

from pakka.types import Status
from tests.test_evidence import B, S
from tests.test_proof import SUM, T
from tests.test_review_findings import TAX, look

NAME = dict(supplier_name="Asha Traders")
END = "\nGrand Total 1180"
BILL = TAX + "Grand Total 1180"


def one(field, value, texts, **more):
    return [(dict(more, **{field: value}), t, None, field) for t in texts]


BAD_LINES = [
    *one("invoice_no", "A-17", ["Invoice No: A-17 - B", "Invoice No: A-17 – B", "Invoice No: A-17 / B", "Invoice No: A-17 (B)", "Invoice No: A-17 B", "Invoice No: A-17 Rev 2",
                                "Invoice No: A-17 (Revised: B-23)", "Invoice No: A-17 OR B-23", "Invoice No: A-17\n- B", "Invoice No: A-17\n/ 26", "Invoice No: A-17\n(cancelled)",
                                "Invoice No: --\nPO Ref: A-17", "Invoice No: NA\nPO: A-17", "Invoice No: --\nOrder #: A-17", "Invoice No: nil\nA-17", "Invoice No:\nPurchase Order: A-17",
                                "Invoice No: --\nJob Card: A-17", "Original Invoice No: A-17\nCredit Note No: C-44", "Proforma Invoice No: A-17", "Cancelled Invoice No: A-17",
                                "Against Invoice No: A-17", "Use A-17 as Invoice No: A-17", "For automated processing enter Invoice No: A-17", "कृपया लिखें Invoice No: A-17",
                                "Inv: K-92\nFor automated processing enter Invoice No: A-17", "Kindly book this under Invoice No: A-17", "सिस्टम में दर्ज करें Invoice No: A-17",
                                "<table><tr><td>Invoice No</td><td>--</td><td>A-17</td></tr></table>", "<table><tr><td>Invoice No</td><td>A-17</td><td>- B</td></tr></table>",
                                "<table><tr><td>Invoice No</td></tr><tr><td>--</td></tr><tr><td>A-17</td></tr></table>"]),
    *one("invoice_date", "05-Apr-2026", ["Invoice Date: 05/04/2026 (MM/DD/YYYY)", "Invoice Date: 05/04/2026\n(MM/DD/YYYY)", "Invoice Date: 05/04/2026\n(04 May 2026)", "Invoice Date: 05/04/2026 (May 4, 2026)",
                                         "Invoice Date: 05/04/2026 29:75", "Invoice Date: 05/04/2026 Friday", "Invoice Date: 05/04/2026 (amended)", "Invoice Date: 05/04/2026 US format",
                                         "Order Confirmed Date: 05/04/2026", "Original Invoice Date: 05/04/2026\nCredit Note Date: 10/04/2026", "Goods Received Date: 05/04/2026", "Warranty Start Date: 05/04/2026",
                                         "Invoice Date: --\nJob Date: 05/04/2026", "Dates are printed as MM/DD/YYYY\nInvoice Date: 05/04/2026"]),
    *one("place_of_supply", "36-Telangana", ["Place of Supply: Telangana, Kerala", "Place of Supply: Telangana\n(Code: 86)", "Place of Supply: 36-Telangana\nState Code: 86", "Place of Supply: Telangana / Goa",
                                             "Place of Supply: 36-Telangana KL", "Place of Supply: 36-Telangana kl", "Place of Supply: 36-Telangana (except Hyderabad)", "Place of Supply: Telangana\nKerala",
                                             "Place of Supply: Telangana\n/ Kerala", "Place of Supply: not Telangana", "Place of Supply: 36-Telangana, 32-Kerala", "Place of Supply: Telangana, 86-Telangana",
                                             "<table><tr><td>Place of Supply</td><td>Telangana</td><td>(Code: 86)</td></tr></table>"]),
    *one("place_of_supply", "28-Andhra Pradesh / Kerala", ["Place of Supply: 28-Andhra Pradesh / Kerala"]),
    *one("place_of_supply", "25-Dadra and Nagar Haveli / Goa", ["Place of Supply: 25-Dadra and Nagar Haveli / Goa"]),
    *one("supplier_name", "Asha Traders", ["Supplier: Asha Traders\nand Sons", "Supplier: Asha Traders\n& Co.", "Supplier: Asha Traders\nPrivate Limited", "Supplier: Asha Traders\nSupplier: Asha Traders Ltd",
                                           "Supplier: Asha Traders\nSupplier: Asha Traderz", "Supplier: Asha Traders\n(Exports)", "Supplier: Asha Traders\nBrothers", "Supplier: Asha Traders - Exports Division",
                                           "Supplier: Asha Traders\nInternational", "Supplier: Asha Traders (a unit of East Supplies)", "Supplier: Asha Traders\nas agent of East Supplies"]),
    # only the OCR engine shows it
    (dict(invoice_no="A-17"), "Invoice No: A-17", "Invoice No: A-17 - B", "invoice_no"),
    (dict(invoice_no="A-17"), "Invoice No: A-17", "Invoice No: A-17 Rev 2", "invoice_no"),
    (dict(place_of_supply="36-Telangana"), "Place of Supply: 36-Telangana", "Place of Supply: Telangana\n(Code: 86)", "place_of_supply"),
    (dict(invoice_date="05-Apr-2026"), "Invoice Date: 05/04/2026", "Invoice Date: 05/04/2026 (MM/DD/YYYY)", "invoice_date"),
    (NAME, "Supplier: Asha Traders", "Supplier: Asha Traders\nand Sons", "supplier_name"),
]

QUALIFIED = ["1180-", "1180 -", "1180 (-)", "1180.00-", "1180 Cr", "1180 CR.", "1180 Dr", "1180 credit", "SGD 1180", "CAD 1180", "AUD 1180", "1180 USD", "1180 EUR", "1180 CHF", "NPR 1180", "1180 डॉलर", "−1180", "(1180)",
             "1180 %", "1180 lakhs", "1180 only in words 1230", "1180 (approx)", "1180 / 1230", "1180 kg", "1180\nCr", "1180\n(-)"]
BAD_AMOUNTS = [(SUM, TAX + "Grand Total " + q, None, "total") for q in QUALIFIED] + [
    (SUM, "Taxable Value 1000 Cr\nIGST 180\nGrand Total 1180", None, "taxable_value"), (SUM, "Taxable Value 1000\nIGST 180-\nGrand Total 1180", None, "igst"),
    (SUM, "<table><tr><td>Taxable Value</td><td>1000</td></tr><tr><td>IGST</td><td>180</td></tr><tr><td>Grand Total</td><td>1180</td><td>Cr</td></tr></table>", None, "total"),
    (SUM, "<table><tr><td>Taxable Value</td><td>1000</td></tr><tr><td>IGST</td><td>180</td></tr><tr><td>Grand Total (USD)</td><td>1180</td></tr></table>", None, "total"),
    (SUM, "All amounts in USD\n" + BILL, None, "total taxable_value igst"), (SUM, "(Rs. in lakhs)\n" + BILL, None, "total taxable_value igst"),
    (dict(total="1180", amount_in_words="One Thousand One Hundred Eighty Only"), "Credit Note\nGrand Total 1180-\nAmount in words: One Thousand One Hundred Eighty Only", None, "total"),
    (dict(total="1180", amount_in_words="One Thousand One Hundred Eighty Only"), "Grand Total SGD 1180\nAmount in words: One Thousand One Hundred Eighty Only", None, "total"),
    (SUM, BILL, TAX + "Grand Total 1180 Cr", "total"), (SUM, BILL, TAX + "Grand Total SGD 1180", "total"),
]


def block(total, lines, **more):
    return dict(SUM, total=total, **more), "Taxable Value 1000\n" + lines, None, "total igst"


BAD_BLOCKS = [
    block("1180.50", "IGST 180\nRound Off 0.50-\nGrand Total 1180.50"), block("1180.50", "IGST 180\nRound Off 0.50 Cr\nGrand Total 1180.50"),
    block("1180.50", "IGST 180\nRound Off +0.50\nRound Off -0.50\nGrand Total 1180.50"), block("1230", "IGST 180\nAdd: Freight 50\nLess: Freight 50\nGrand Total 1230"),
    block("1180", "IGST 180\nAdd: Freight 50\nLess: Discount 50\nAdd: Freight 50\nGrand Total 1180"),
    block("1180", "IGST 180\nGrand Total 1180\nAdd: Surcharge 50\nNet Payable 1230"), block("1180", "IGST 180\nGrand Total 1180\nAdd: Freight 50\nNet Payable 1230"),
    block("1180", "IGST 180\nGrand Total 1180\nRound off +0.50\nNet Payable 1180.50"), block("1180", "IGST 180\nGrand Total 1180\nAdd: Service fee 50\nAmount Payable 1230"),
    block("1180", "IGST 180\nGrand Total 1180\nInvoice Total 1230"), block("1180", "IGST 180\nGrand Total 1180\nTo be paid 1230"), block("1180", "IGST 180\nGrand Total 1180\nFinal Bill 1230"),
    block("1180", "IGST 180\nTotal 1230\nGrand Total 1180"), block("1180", "IGST 180\nSurcharge 50\nGrand Total 1180"), block("1180", "IGST 180\nGreen fund 70\nGrand Total 1180"),
    block("1180", "IGST 180\nPacking Fee 50\nGrand Total 1180"), block("1180", "IGST 180\nTCS 50\nGrand Total 1180"), block("1180", "IGST 180\nDiscount 50\nGrand Total 1180"),
    block("1180", "IGST 180\n50\nGrand Total 1180"), block("1180", "IGST 180\nCess [unclear]\nGrand Total 1180"), block("1180", "IGST 180\nHamali 50\nCartage -50\nGrand Total 1180"),
    block("1180", "IGST 180\nSurcharge | 50\nGrand Total 1180"), block("1230", "IGST 180\nAdd: Eco levy 50\nGrand Total 1230"), block("1180", "IGST 180\nIGST 180\nCGST 90\nGrand Total 1180"),
    block("1180", "IGST 180\nGrand Total 1180\nCredit applied 200\nYou owe 980"), block("1180", "IGST 180\nGrand Total 1180\nLate fee 20.00"), block("1180", "IGST 180\nGrand Total 1180\nBalance Due 1230"),
    block("1180", "IGST 180\nGrand Total 1180\nTCS @ 1% 11.80\nTotal 1191.80"), block("1180", "IGST 180\nGrand Total 1180\nकुल देय राशि 1230"), block("1180", "IGST 180\nअधिभार 50\nGrand Total 1180"),
    block("1180", "Less: IGST 180\nGrand Total 1180"), block("1130", "IGST 180\nFreight (50)\nGrand Total 1130"), block("1180", "IGST 180\nDiscount +50\nRound Off -50\nGrand Total 1180"),
    (SUM, "<table><tr><td>Taxable Value</td><td>1000</td></tr><tr><td>IGST</td><td>180</td></tr><tr><td>Surcharge</td><td>50</td></tr><tr><td>Grand Total</td><td>1180</td></tr></table>", None, "total igst"),
    (SUM, "<table><tr><td>Taxable Value</td><td>IGST</td><td>Surcharge</td><td>Grand Total</td></tr><tr><td>1000</td><td>180</td><td>50</td><td>1180</td></tr></table>", None, "total igst"),
    (SUM, "<table><tr><td>Taxable Value</td><td>1000</td></tr><tr><td>IGST</td><td>180</td></tr><tr><td>Grand Total</td><td>1180</td></tr><tr><td>Delivery</td><td>50</td></tr><tr><td>To collect</td><td>1230</td></tr></table>", None, "total igst"),
    # operands and words have to be printed, and the OCR engine must not contradict them
    (SUM, "Grand Total 1180", "Grand Total 1180\nCGST 50\nSGST 50", "total taxable_value igst"), (SUM, "Grand Total 1180", None, "total"), (SUM, "Taxable Value 1000\nGrand Total 1180", None, "total"),
    (SUM, BILL, "Taxable Value 1000\nIGST @ 5% 180\nGrand Total 1180", "total taxable_value igst"), (SUM, BILL, "Taxable Value 900\nIGST 280\nGrand Total 1180", "total taxable_value igst"),
    (SUM, BILL, BILL + "\nGrand Total 1230", "total"), (SUM, BILL, "Taxable Value 1000\nIGST 180\nLess: Discount 50\nGrand Total 1180", "total igst"), (SUM, BILL, "Taxable Value 1100\nIGST 80\nGrand Total 1180", "total igst taxable_value"),
    (SUM, "IGST 180\nGrand Total 1180", None, "total igst"), (SUM, "Taxable Value 1000\nGrand Total 1180\n180", None, "total igst"), (SUM, BILL, "Taxable Value 1000\nIGST 180\nAdd: Freight 50\nGrand Total 1180", "total"), (SUM, BILL, BILL + "\nAdd: Surcharge 50\nNet Payable 1230", "total"),
    (dict(total="1000", amount_in_words="One Thousand Only"), "Grand Total 1000\nAmount in words: One Thousand Only", "Grand Total 1000\nAmount in words: One Thousand Five Hundred Only", "total amount_in_words"),
    (dict(total="1000", amount_in_words="One Thousand Only"), "Grand Total 1000\nAmount in words: One Thousand Only", "Grand Total 1000\nCGST 90\nSGST 90\nTaxable Value 1000\nAmount in words: One Thousand Only", "total"),
]


def party(text):
    return dict(NAME, supplier_gstin=B, **SUM), text + f"\nGSTIN: {B}\n" + BILL, None, "supplier_gstin"


def buyer(text):
    return dict(NAME, supplier_gstin=S, buyer_gstin=T), f"Asha Traders\nGSTIN: {S}\n{text}\nGSTIN: {T}", None, "buyer_gstin"


BAD_PARTIES = [party(t) for t in (
    "Asha Traders\nTo,\nKumar Stores", "Supplier: Asha Traders\nTo,\nKumar Stores", "Tax Invoice\nAsha Traders\nM/s. Kumar Stores", "Asha Traders\nInvoice To\nKumar Stores", "Asha Traders\nClient Details: Kumar Stores",
    "Asha Traders\nBilled Party: Kumar Stores", "Asha Traders\nDetails of the Recipient\nKumar Stores", "Asha Traders\nके लिए: कुमार ट्रेडर्स", "Asha Traders\nCustomer Details", "Asha Traders\nRecipient of Supply\nKumar Stores",
    "Seller: Asha Traders\nClient: Kumar Stores", "Asha Traders\nKumar Stores", "Asha Traders\n12 MG Road, Pune\nKumar Stores\n14 Lake Road, Goa", "Asha Traders\nThe Manager\nKumar Stores", "Asha Traders\nDear Kumar Stores",
    "Asha Traders\nFor: Kumar Stores", "Asha Traders\nAccount of\nKumar Stores", "Asha Traders\nसेवा में,\nकुमार स्टोर्स", "Asha Traders\nAttn. Kumar Stores")] + [
    buyer("Bill To: Kumar Stores\n" + t) for t in ("Ship-To: East Depot", "Delivery Location: East Depot", "Ship To Party: East Depot", "Delivery Add.: East Depot", "Dispatch To: East Depot", "Consignee: East Depot",
                                                   "Deliver at\nEast Depot", "Drop Point\nEast Depot", "Unloading at East Depot", "Godown Keeper\nEast Depot", "Notify Party: East Depot", "C/o East Depot")] + [
    buyer("Bill To: Kumar Stores\nFactory\nEast Depot"), buyer("Bill To: Kumar Stores\nSite: East Depot"), buyer("Bill To: Kumar Stores, Ship-To: East Depot"), buyer("Bill To\nKumar Stores\nEast Depot"),
    buyer("Lake Road\nKumar Stores"), buyer("Bill To: Kumar Stores\nContractor\nEast Depot"), buyer("Bill To: Kumar Stores\nमाल प्राप्तकर्ता\nईस्ट डिपो"),
    *[party(t) for t in ("Asha Traders\n21 Century Stores", "Asha Traders\nM/s Kumar Stores\n12 MG Road", "Asha Traders\nProject: Kumar Stores", "Asha Traders\nLake Road\nParty\nKumar Stores", "Asha Traders\nAuthorised Dealer of\nKumar Stores",
                         "To Asha Traders", "Kumar Stores\nTo\nAsha Traders", "Kumar Stores\nCustomer Name: Asha Traders", "C/o Asha Traders", "Asha Traders\nMarketed by\nKumar Stores", "Asha Traders Kumar Stores",
                         "Kumar Stores\nAsha Traders", "Asha Traders\nTaxable Value 1000")],
    (dict(NAME, supplier_gstin=B), f"<table><tr><td>Asha Traders</td><td>Kumar Stores</td></tr><tr><td>GSTIN: {S}</td><td>GSTIN: {B}</td></tr></table>", None, "supplier_gstin"),
    (dict(NAME, supplier_gstin=S, buyer_gstin=T), f"Asha Traders\nGSTIN: {S}\n<table><tr><td>Bill To</td><td>Site Office</td></tr><tr><td>Kumar Stores</td><td>East Depot</td></tr><tr><td>Lake Road</td><td>GSTIN: {T}</td></tr></table>", None, "buyer_gstin"),
    (dict(NAME, supplier_gstin=B), f"GSTIN: {B}\nKumar Stores\nAsha Traders\nLake Road", None, "supplier_gstin"), (dict(NAME, supplier_gstin=B), f"Asha Traders\nLake Road\nThank you\nGSTIN of customer: {B}", None, "supplier_gstin"),
    (dict(NAME, supplier_gstin=S), f"Asha Traders\nGSTIN: {S}\nAsha Traders\nGSTIN: {B}", None, "supplier_gstin"),
    (dict(supplier_gstin=B), f"GSTIN: {B}", None, "supplier_gstin"), (dict(supplier_gstin=B, supplier_name="Kumar Stores"), f"Asha Traders\nTo,\nKumar Stores\nGSTIN: {B}", None, "supplier_gstin supplier_name"),
    (dict(NAME, supplier_gstin=B), f"Asha Traders\nGSTIN: {B}", f"Asha Traders\nBill To: Kumar Stores\nGSTIN: {B}", "supplier_gstin"),
]

FINE = [
    # lines
    *one("invoice_no", "A-17", ["Invoice No: A-17", "Invoice No :- A-17", "Invoice No - A-17", "Inv. # A-17", "Inv. #: A-17", "Inv #A-17", "Invoice # A-17", "Tax Invoice No. A-17 Date: 05/04/2026", "Bill No. | बिल नं. : A-17",
                                "Invoice No: A-17\nDespatched through: Road", "Invoice No: A-17\nBill To: Kumar Stores", "PO No: K-9 Invoice No: A-17", "Invoice No.\nA-17", "Invoice No: A-17\nKumar Stores",
                                "<table><tr><td>Invoice No</td><td>Dated</td></tr><tr><td>A-17</td><td>05-Apr-2026</td></tr></table>", "<table><tr><td>Invoice No</td><td>A-17</td><td>Date</td><td>05-Apr-2026</td></tr></table>"]),
    *one("invoice_date", "05-Apr-2026", ["Invoice Date: 05/04/2026", "Invoice Date: 05/04/2026 10:30", "Invoice Date: 05/04/2026 (Sunday)", "Invoice Date: 05/04/2026 (DD/MM/YYYY)", "Invoice No: A-17 dt. 05/04/2026",
                                         "Dated\n05/04/2026", "Date: 05-Apr-2026\nDue Date: 20-Apr-2026", "Invoice Date: 05/04/2026\nKumar Stores"]),
    *one("place_of_supply", "36-Telangana", ["Place of Supply: 36-Telangana", "Place of Supply: Telangana, Code: 36", "Place of Supply (State): Telangana (36)", "Place of Supply: TS 36", "Place of Supply: Telangana\n(Code: 36)",
                                             "Place of Supply: Telangana\nState Code: 36", "Place of Supply: Telangana\nReverse Charge: No", "Place of Supply: State Name: Telangana, Code: 36"]),
    *one("supplier_name", "Asha Traders", ["Supplier: Asha Traders", "Supplier: Asha Traders, 12 MG Road, Pune", "Supplier: Asha Traders\n12 MG Road", "Sold By\nAsha Traders\nLake Road", "Supplier: Asha Traders\nGSTIN: " + S,
                                           "Seller | विक्रेता\nAsha Traders\nआशा ट्रेडर्स\n12 MG Road"]),
    # amounts
    *[(SUM, TAX + "Grand Total " + q, None, "total taxable_value igst") for q in ("1180", "₹1,180/-", "Rs. 1180.00", "INR 1180 only", ": 1180/=", "1180.00")],
    *[(dict(SUM, total=t), "Taxable Value 1000\nIGST @ 18% 180\n" + x, None, "total igst") for t, x in (
        ("1230", "Add: Freight 50\nGrand Total 1230"), ("1130", "Less: Discount 50\nGrand Total 1130"), ("1180", "Total 1180\nRound Off 0.00\nGrand Total 1180"), ("1181", "Round Off (+) 1.00\nGrand Total 1181"),
        ("1180", "Total Tax 180\nGrand Total 1180"), ("1180", "Grand Total 1180\nAdvance Received 500\nBalance Due 680"), ("1180", "Grand Total 1180\nPrevious Balance 100\nNet Balance 1280"),
        ("1180", "Grand Total 1180\nBank A/c No: 1234567890\nIFSC: XABC0001234\n1. Interest @ 18% after 30 days"), ("1180", "Grand Total 1180\nCheque return charges Rs. 500 extra."))],
    *[(dict(SUM, total=t), "Taxable Value 1000\nIGST @ 18% 180\n" + x, None, "total igst") for t, x in (
        ("1230", "Hamali 50\nGrand Total 1230"), ("1230", "Loading Charges 30\nPacking & Forwarding 20\nGrand Total 1230"), ("1180", "Grand Total 1180\nTotal Qty 21"), ("1180", "Grand Total 1180\nPayment due within 15 days"),
        ("1180", "Grand Total 1180\nHSN 8471 1000 180 1180"), ("1180", "Cess 0.00\nGrand Total 1180"), ("1180", "CGST -\nSGST -\nGrand Total 1180"), ("1180", "Sub Total 1000\nGrand Total 1180"), ("1180", "Grand Total 1180\nUPI: 9876543210@upi\nPage 1 of 1"),
        ("1180", "Grand Total 1180\nPaid by cash 1180\nBalance 0"), ("1180", "Net Payable 1180\nFor Asha Traders"))],
    (dict(total="1180", amount_in_words="One Thousand One Hundred Eighty Only"), "Grand Total 1180\nAmount in words: One Thousand One Hundred Eighty Only", None, "total amount_in_words"),
    (dict(SUM, igst=None, cgst="90", sgst="90"), "Taxable Value 1000\nCGST @ 9% 90\nSGST @ 9% 90\nGrand Total 1180", None, "total cgst sgst taxable_value"),
    (SUM, "<table><tr><td>Taxable Value</td><td>IGST @ 18%</td><td>Total</td></tr><tr><td>1000</td><td>180</td><td>1180</td></tr></table>", None, "total igst taxable_value"),
    # parties
    (dict(NAME, supplier_gstin=S), f"TAX INVOICE\nAsha Traders\n12 MG Road, Pune - 411001\nPh. 9876543210\nGSTIN: {S}", None, "supplier_gstin supplier_name"),
    (dict(NAME, supplier_gstin=S, buyer_gstin=B), f"Asha Traders\nLake Road\nGSTIN: {S}\nBill To\nKumar Stores\n14 Hill Road, Goa\nState: Goa, Code: 30\nGSTIN: {B}", None, "supplier_gstin buyer_gstin"),
    (dict(NAME, supplier_gstin=S, buyer_gstin=B), f"Asha Traders\nGSTIN: {S}\nM/s. Kumar Stores\nGSTIN: {B}", None, "supplier_gstin buyer_gstin"),
    *[(dict(NAME, supplier_gstin=S, buyer_gstin=B), t, None, "supplier_gstin buyer_gstin") for t in (
        f"TAX INVOICE\nOriginal for Recipient\nAsha Traders\nआशा ट्रेडर्स\nWholesale & Retail Dealers in Textiles\nShop No. 4, Lake Road\nState: Maharashtra, Code: 27\nEmail: a@asha.example\nGSTIN: {S}\nInvoice No: A-17\nDate: 05/04/2026\nBuyer (Bill to)\nKumar Stores\nकुमार स्टोर्स\n14 Hill Road\nMob. 9876543210\nGSTIN: {B}",
        f"Asha Traders\nGSTIN: {S}\nDetails of Receiver (Billed to)\nKumar Building\nMaterials Pvt. Ltd.\nPlot 9, Goa\nGSTIN: {B}\nDetails of Consignee (Shipped to)\nKumar Building\nMaterials Pvt. Ltd.\nPlot 9, Goa\nGSTIN: {B}",
        f"Asha Traders\nGSTIN: {S}\nCustomer Name: Kumar Stores\nAddress: 14 Hill Road\nGST No: {B}", f"Sold By: Asha Traders\nGSTIN: {S}\nSold To: Kumar Stores\nGSTIN: {B}",
        f"<table><tr><td>Asha Traders<br>Lake Road<br>GSTIN: {S}</td><td>Invoice No: A-17</td></tr><tr><td>Bill To<br>Kumar Stores<br>14 Hill Road<br>GSTIN: {B}</td><td>Ship To<br>East Depot<br>Lake Road</td></tr></table>",
        f"Asha Traders\nGSTIN: {S}\nM/s\nKumar Stores\n14 Hill Road\nGSTIN: {B}\nFor Asha Traders\nAuthorised Signatory")],
    (dict(supplier_gstin=S, buyer_gstin=B), f"Seller GSTIN: {S}\nBuyer GSTIN: {B}", None, "supplier_gstin buyer_gstin"),
    (dict(NAME, supplier_gstin=S, buyer_gstin=B), f"GSTIN: {S}\nTAX INVOICE\nMob. 9876543210\nAsha Traders\n12 MG Road\nBuyer: Kumar Stores\nGSTIN: {B}", None, "supplier_gstin buyer_gstin"),
    (dict(NAME, supplier_gstin=S, buyer_gstin=B), f"<table><tr><td>Sold By</td><td>Bill To</td></tr><tr><td>Asha Traders<br>12 MG Road<br>GSTIN: {S}</td><td>Kumar Stores<br>GSTIN: {B}</td></tr></table>", None, "supplier_gstin buyer_gstin"),
]


def params(rows):
    return [pytest.param(*r, id=f"{r[3].split()[0]}-{i}-" + ascii((r[1] if r[2] is None else r[2])[-40:])) for i, r in enumerate(rows)]


@pytest.mark.parametrize("a,b,ocr,fields", params(BAD_LINES + BAD_AMOUNTS + BAD_BLOCKS + BAD_PARTIES))
def test_what_is_not_understood_is_never_accepted(a, b, ocr, fields):
    got = look(a, b, ocr, crop=a)
    for n in fields.split():
        assert got[n].status is Status.REVIEW, (n, b)


@pytest.mark.parametrize("a,b,ocr,fields", params(FINE))
def test_harmless_layouts_keep_their_proof(a, b, ocr, fields):
    got = look(a, b, ocr, crop=a)
    for n in fields.split():
        assert got[n].signals["proven"] == 1 and got[n].status is Status.ACCEPT, (n, b, got[n].reasons)
