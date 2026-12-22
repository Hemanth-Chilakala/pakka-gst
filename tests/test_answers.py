"""Questions: an answer is proven only if the page shows all of it, at the label that the question names (third review)."""
import json

import pytest

from pakka.qa import GATES, is_printed
from pakka.signals.layout import Word
from pakka.qa import QA
from tests.test_pipeline import Answers, Page, image
from tests.test_review_findings import drawn


def row(question, answer, page, label="", second=None):
    witness = Page()
    words = drawn(page) if "<td" in page else Page([(t, 40 + 40 * i) for i, t in enumerate(page.split("\n"))]).words(None)
    witness.words = lambda im: [Word(w.text, w.box, w.conf, w.line) for w in words]
    return QA(Answers(answer, json.dumps(dict(label=label, answer=second or answer)), answer), witness).examine(image(), question).rows[0]


def table(*rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"


CHANGE = [("What is the change?", "5", "Change: " + t, "Change") for t in (
    "5%", "5 %", "$5", "$ 5", "€5", "USD 5", "5 USD", "5 kg", "5kg", "5.0 mg", "5 million", "5 Lakhs", "5 lakh", "(5)", "(5", "5-", "5 -", "-5", "- 5", "−5", "–5", "+5", "~5", "<5", ">5", "5 Cr", "5 Dr", "5/8", "3/5", "5:30", "5.5", "5,5",
    "5.00%", "5 percent", "5 per cent", "5 bps", "5 points", "5x", "5 hours", "5 pm", "5°C", "5 ° C", "5th", "No5", "A-5", "5-A", "5(-)", "5 (-)", "5 thousand", "5k", "5 bn", "5 sq. ft", "5 प्रतिशत", "5 लाख")]
WRONG = CHANGE + [
    ("What is the invoice number?", "17", "Invoice No: AB-17", "Invoice No"), ("What is the invoice number?", "17", "Invoice No: AB/17", "Invoice No"), ("What is the invoice number?", "17", "Invoice No: 17/26", "Invoice No"),
    ("What is the total?", "100", "Subtotal 100\nTotal 118", "Total"), ("What is the total?", "100", "Subtotal 100\nTotal 118", "Subtotal"), ("What is the total?", "100", table(("Subtotal", "100"), ("Total", "118")), "Total"),
    ("What is the due date?", "11/05/2025", "Invoice Date: 11/05/2025\nDue Date: 30/05/2025", "Due Date"), ("What is the due date?", "11/05/2025", table(("Invoice Date", "Due Date"), ("11/05/2025", "30/05/2025")), "Due Date"),
    ("What is the net profit?", "40", "Gross Profit: 40\nNet Profit: 12", ""), ("What is the opening balance?", "900", "Opening Balance 100\nClosing Balance 900", ""), ("Who is the buyer?", "Asha", "Seller: Asha\nBuyer: Kumar", "Buyer"),
    ("What is the supplier name?", "Asha", "Supplier: Asha Traders", "Supplier"), ("Who is the author?", "Traders", "Author: Asha Traders", "Author"), ("What is the full name?", "Asha", "Name: Asha Traders", "Name"),
    ("Who is the supplier?", "Asha Traders", "Supplier: Asha Traders\nand Sons", "Supplier"), ("Who is the supplier?", "Asha Traders", "Supplier: Asha Traders & Co.", "Supplier"), ("Which city?", "Delhi", "City: New Delhi", "City"),
    ("What is the date?", "May", "Date: May 10 2026", "Date"), ("What is the date?", "10", "Date: May 10 2026", "Date"), ("What is the year?", "2026", "Date: 10/05/2026", "Date"),
    ("What are the sales?", "500", "All figures in Rs. lakhs\nSales 500", "Sales"), ("What are the sales?", "500", table(("Item", "Sales (Rs. in crores)"), ("Pens", "500")), "Sales"), ("What are the sales?", "500", "Sales (USD): 500", "Sales"),
    ("What is the quantity?", "500", table(("Quantity", "500", "kg")), "Quantity"), ("What is the balance?", "500", table(("Balance", "500", "Cr")), "Balance"), ("What is the balance?", "500", "Balance 500\nCr", "Balance"),
    ("What is the weight?", "500", table(("Weight (kg)", "500")), "Weight"), ("What is the growth?", "12", table(("Year", "Growth %"), ("2025", "12")), "Growth"),
    ("What is the account number of the beneficiary?", "123", "Account No: 456", ""), ("What is the number of the invoice?", "123", "Invoice no: 456", ""), ("What is the count number?", "123", "Count No: 456", ""),
    ("What is the number of employees?", "12", "Employees: 21", ""), ("What is the discount?", "$5", "Discount: 5%", "Discount"), ("What is the discount?", "5%", "Discount: 5", "Discount"), ("What is the change?", "-5", "Change: 5", "Change"),
]
FINE = [
    ("What is the change?", "5", "Change: 5", "Change"), ("What is the change?", "5%", "Change: 5%", "Change"), ("What is the change?", "5 %", "Change: 5%", "Change"),
    ("What is the change?", "$5", "Change: $5", "Change"), ("What is the change?", "-5", "Change: -5", "Change"), ("What is the weight?", "5 kg", "Weight: 5 kg", "Weight"),
    ("What is the total?", "118", "Subtotal 100\nTotal 118", "Total"), ("What is the total?", "₹118", "Total Rs. 118", "Total"), ("What is the total?", "118", "Total ₹118/-", "Total"), ("What is the total?", "118", "Total 118.", "Total"), ("What is the total?", "118", table(("Subtotal", "Total"), ("100", "118")), "Total"),
    ("What is the due date?", "30/05/2025", "Invoice Date: 11/05/2025\nDue Date: 30/05/2025", "Due Date"), ("What is the due date?", "30/05/2025", "Payment due date is 30/05/2025 for all goods sent to Pune", "due date"),
    ("How many employees are there?", "12", "The firm has 12 employees in Pune", ""), ("When was it founded?", "1994", "The firm was founded in 1994 by two brothers from Pune", ""), ("When was it founded?", "1994", "It was founded in Pune in 1994, and grew quickly", ""),
    ("Who is the supplier?", "Asha Traders", "Supplier: Asha Traders", "Supplier"), ("Who is the supplier?", "Asha Traders", "Supplier: Asha Traders, 12 MG Road", "Supplier"), ("Who is the supplier?", "Asha Traders", "Supplier: Asha Traders\n12 MG Road", "Supplier"),
    ("Who founded it?", "Ravi Kumar", "The firm was founded by Ravi Kumar in 1994", ""), ("What is the invoice number?", "AB-17", "Invoice No: AB-17 Date: 10/05/2026", "Invoice No"), ("What is the invoice number?", "AB-17", "Invoice No. AB-17", "Invoice No"),
    ("What is the account number of the beneficiary?", "123", "Account No: 123", "Account No"), ("What colour is it?", "dark blue", "Colour: dark blue cotton", "Colour"), ("What is the date?", "10 May 2026", "Date: 10 May 2026", "Date"),
    ("What is the phone number?", "98765 43210", "Phone: 98765 43210", "Phone"), ("What are the sales?", "500 lakhs", "Sales: 500 lakhs", "Sales"), ("What is the growth?", "12%", table(("Year", "Growth %"), ("2025", "12%")), "Growth"),
]


@pytest.mark.parametrize("question,answer,page,label", WRONG, ids=ascii)
def test_an_incomplete_or_misplaced_answer_has_no_proof(question, answer, page, label):
    for view in (row(question, answer, page, label).before, row(question, answer, page, label).after):
        assert view.blocks.get("proof") and view.signals["proven"] == 0
        assert view.blocks.get("proof_loose") and view.signals["proven_loose"] == 0


@pytest.mark.parametrize("question,answer,page,label", FINE, ids=ascii)
def test_a_complete_answer_at_its_label_is_proven(question, answer, page, label):
    view = row(question, answer, page, label).before
    assert not {*GATES} & view.blocks.keys() and view.signals["proven"] == view.signals["proven_loose"] == 1, view.blocks


def test_only_how_many_is_excused_from_print():
    assert not is_printed("How many items are listed?", "3") and not is_printed("Is it signed?", "Yes")
    for q in ("What is the number of the invoice?", "What is the account number of the beneficiary?", "What is the count?", "What is the number of items?"):
        assert is_printed(q, "3")
    view = row("How many items are listed?", "3", "Pens\nInk").before
    assert view.blocks["proof"] and "proof_loose" not in view.blocks and (view.signals["proven"], view.signals["proven_loose"]) == (0, 1)
