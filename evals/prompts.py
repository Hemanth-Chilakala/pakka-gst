"""Prompts that belong to the evaluation only: the native-abstention baseline and the receipt task.

The pipeline's own first read already says "use null if it is not printed". The baseline goes further and asks Patram to
decline whenever it is not certain, which is the strongest form of abstention that a prompt alone can ask for.
"""
from __future__ import annotations

from pakka.prompts import FIELD_WORDS, READ_A_TOKENS, UNKNOWN

_SURE = "A wrong value is much worse than no value. If a value is not printed, cannot be read, is ambiguous, or you are not certain of it, "


def _schema(kind: str, words: dict[str, str], rest: str) -> str:
    return (f"Extract these fields from this {kind} as JSON with exactly these keys:\n"
            + "\n".join(f'"{k}": {v}' for k, v in words.items())
            + "\nCopy every value exactly as it is printed, as a string. Do not calculate, correct or complete anything. " + rest)


RECEIPT_WORDS = {
    "subtotal": "subtotal amount, before discount, service charge and tax",
    "discount": "total discount amount",
    "service_charge": "service charge amount",
    "tax": "tax amount",
    "total": "total amount to pay",
    "cash_paid": "amount paid in cash",
    "change": "change given back",
    "card_paid": "amount paid by credit or debit card",
}
RECEIPT_A = _schema("receipt", RECEIPT_WORDS, "Use null for a field that is not printed or cannot be read.")
RECEIPT_TOKENS = 256
RECEIPT_B_TOKENS = 1536          # Read B is the pipeline's own full-page text prompt

GST_NATIVE = _schema("bill", FIELD_WORDS, _SURE + "use null.")
RECEIPT_NATIVE = _schema("receipt", RECEIPT_WORDS, _SURE + "use null.")
GST_TOKENS = READ_A_TOKENS


def qa_native(question: str) -> str:
    return (f"{question}\nReply with only the answer, in as few words as possible, written as in the document. {_SURE}"
            f"reply: {UNKNOWN}")


def receipt_crop(field: str) -> str:
    return (f"This is a part of a receipt. What is the {RECEIPT_WORDS[field]}? Reply with only the value, exactly as it is printed. "
            f"If it is not in this image or cannot be read, reply: {UNKNOWN}")
