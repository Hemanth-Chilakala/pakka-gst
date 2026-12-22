"""Every prompt sent to Patram, in one place. Changing a character here changes the cache keys."""
from __future__ import annotations

import json

FIELD_WORDS = {
    "supplier_name": "name of the supplier (the business that issued the bill)",
    "supplier_gstin": "GSTIN of the supplier (the business that issued the bill)",
    "buyer_gstin": "GSTIN of the buyer (the business being billed)",
    "invoice_no": "invoice number",
    "invoice_date": "invoice date",
    "place_of_supply": "place of supply",
    "taxable_value": "total taxable value (the total before tax)",
    "cgst": "total CGST amount in rupees",
    "sgst": "total SGST or UTGST amount in rupees",
    "igst": "total IGST amount in rupees",
    "total": "grand total of the bill",
    "amount_in_words": "total amount in words",
}

# Read A: our schema.
READ_A = ("Extract these fields from this bill as JSON with exactly these keys:\n"
          + "\n".join(f'"{k}": {v}' for k, v in FIELD_WORDS.items())
          + "\nCopy every value exactly as it is printed, as a string. Do not calculate, correct or complete anything. "
            "Use null for a field that is not printed or cannot be read.")
READ_A_TOKENS = 768

# Read B: the whole page as text. No field names and no schema, so it cannot repeat a mistake of A's wording.
# Changed on 22 December 2026, before any calibrate or test answer: the old wording asked for the mark [unclear], which the model could
# repeat without end, and it kept empty table rows (docs/notes/prompts.md).
READ_B = ("Extract all text from this page in reading order. Write tables as HTML and leave out empty rows. Copy every character exactly "
          "as it is printed. If a part cannot be read, skip it.")
READ_B_TOKENS = 3072
LOWER_TOKENS = 1536         # Read B once more, for the lower part of a page whose transcript was cut off

UNKNOWN = "I don't know"


# On the smoke bills (docs/notes/prompts.md) this wording read the buyer's GSTIN where the other one gave up, and invented no tax
# that is not printed. For places, taxable values and invoice numbers it gave up more often, so they keep the other one.
NULL_WORDING = frozenset({"buyer_gstin", "cgst", "sgst", "igst"})


def crop_question(field: str) -> str:
    """Second look at one field. It never mentions an earlier answer."""
    if field in NULL_WORDING:
        return f"What is the {FIELD_WORDS[field]} in this image? Reply with the value only, or null if it is not shown."
    return (f"This is a part of a bill. What is the {FIELD_WORDS[field]}? Reply with only the value, exactly as it is printed. "
            f"If it is not in this image or cannot be read, reply: {UNKNOWN}")


CROP_TOKENS = 96


# Questions about any document. Both answers are short: no page transcript is requested or stored.
def qa_direct(question: str) -> str:
    return (f"{question}\nReply with only the answer, in as few words as possible, written as in the document. "
            f"If the document does not contain the answer, reply: {UNKNOWN}")


def qa_grounded(question: str) -> str:
    """The other way round: first where, then what."""
    return ("Find the place in this document that answers the question below. Reply as JSON with two keys: "
            '"label", the few printed words that name the value there (a heading, field label or row name), and "answer", the value itself, '
            'as printed. If the document does not contain the answer, use null for both.\n'
            f"Question: {json.dumps(question, ensure_ascii=False)}")


QA_TOKENS = 128
QA_GROUNDED_TOKENS = 192
