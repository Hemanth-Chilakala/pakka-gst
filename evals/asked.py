"""Which questions the current code asks about a page. Evidence made from any other question is refused (evidence.py).

Every question about the whole page is known in advance: its text, its token limit and the image. Closer looks depend on the answers, so for
them only the text and the limit are known; that they are the right ones shows when the evidence is made again (`evals.collect --check`)."""
from __future__ import annotations

from pakka import prompts as P
from pakka.pipeline import TOPK
from pakka.reader.keys import cache_key
from pakka.types import GST_FIELDS

from . import prompts as E

WHOLE = ("page", "second", "native")             # stages that see the whole page; "crop" and "open" are closer looks


def whole(dataset: str, page, image: str) -> dict[str, str]:
    """Cache key -> stage of every call about the whole page. `image`: hash of the page as the model sees it."""
    if dataset == "dude":
        asks = [x for q in page.question.values() for x in (("page", P.qa_direct(q), P.QA_TOKENS), ("second", P.qa_grounded(q), P.QA_GROUNDED_TOKENS))]
        native = [("native", E.qa_native(q), P.QA_TOKENS) for q in page.question.values()]
    elif dataset == "cord":
        asks = [("page", E.RECEIPT_A, E.RECEIPT_TOKENS), ("second", P.READ_B, E.RECEIPT_B_TOKENS)]
        native = [("native", E.RECEIPT_NATIVE, E.RECEIPT_TOKENS)]
    else:
        asks = [("page", P.READ_A, P.READ_A_TOKENS), ("second", P.READ_B, P.READ_B_TOKENS)]
        native = [("native", E.GST_NATIVE, E.GST_TOKENS)]
    out: dict[str, str] = {}
    for stage, prompt, limit in asks + (native if page.role == "test" else []):
        out.setdefault(cache_key([image], prompt, limit, TOPK), stage)
    return out


def parts(dataset: str, page) -> set[tuple[str, int]]:
    """(prompt, token limit) of every closer look that is possible."""
    if dataset == "dude":
        return {(P.qa_direct(q), P.CROP_TOKENS) for q in page.question.values()}
    if dataset == "cord":
        return {(E.receipt_crop(f), P.CROP_TOKENS) for f in E.RECEIPT_WORDS}
    return {(P.crop_question(f), P.CROP_TOKENS) for f in GST_FIELDS} | {(P.READ_B, P.LOWER_TOKENS)}
