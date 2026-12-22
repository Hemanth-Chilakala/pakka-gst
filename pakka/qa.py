"""Questions about any document (DUDE-style): the same idea without GST rules.

    qa  = QA(reader, witness=..., policy=...)
    res = qa.answer(image, "What is the due date?", "doc-1")     # FieldResult named "answer"
    row = qa.examine(image, question, "doc-1")                   # raw signals for fitting: same FieldRow, kind "text"

Two short reads: the answer alone, and the printed label together with the answer. The witness then checks that the
answer is printed near that label. No page transcript is requested.

Printed means complete and in its place (signals/whole.py): with its unit, sign and scale, not as part of a longer number or name,
and at the label that the question names when the page has one.

Proof (docs/DATA.md): both reads give the same whole answer, and the OCR engine shows it on the page. `blocks["proof"]` says what
is missing under that rule (STRICT). `blocks["proof_loose"]` is the same, except that an answer which need not be printed is
excused from the OCR check (AGREE). A key is left out when the proof is there. The policy uses one of the two.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from math import isnan, log, nan

from PIL.Image import Image

from .pipeline import Config, DocRows, ask_all
from .prompts import CROP_TOKENS, QA_GROUNDED_TOKENS, QA_TOKENS, qa_direct, qa_grounded
from .signals.beliefs import belief, field_value, is_abstention, json_values, log_odds
from .signals.closed import page_says
from .signals.crop import crop_box, cut
from .signals.evidence import OTHER, OWN, PARTIAL, UNLABELLED, find_text
from .signals.injection import instruction_like
from .signals.labels import same_column, same_row
from .signals.layout import Box, Seg, segments_from_words, union
from .signals.normalise import normalise, same
from .signals.quality import clarity
from .signals.whole import _tokens, beside, heading_unit, places, role
from .signals.witness import Witness
from .trust import FieldRow, Policy, View, default_policy
from .types import DocResult, FieldResult, Reader


def agreement(a: str, b: str | None) -> float:
    """1 same, 0.6 one contains the other ('Smith' in 'John Smith'), otherwise a little for similar text.

    Texts with different digits never count as similar: "2019" and "2018" are two answers."""
    if b is None:
        return 0.0
    if same("answer", a, b):
        return OWN
    x, y = normalise("answer", a), normalise("answer", b)
    if re.findall(r"\d", x) == re.findall(r"\d", y) and min(len(x), len(y)) >= 3 and (f" {x} " in f" {y} " or f" {y} " in f" {x} "):
        return UNLABELLED
    if re.findall(r"\d", x) != re.findall(r"\d", y):
        return 0.0
    ratio = SequenceMatcher(None, x, y, autojunk=False).ratio()
    return UNLABELLED if ratio >= 0.9 else OTHER * ratio if ratio >= 0.6 else 0.0


def _support(answer: str, label: str | None, segs: list[Seg]) -> tuple[float, Box | None]:
    """How well the page shows the answer: next to the stated label, printed anywhere, or not at all."""
    spots = find_text("answer", answer, segs)
    if not spots:
        return 0.0, None
    names = [s.box for s in find_text("answer", label, segs)] if label and not is_abstention(label) else []

    def near(box: Box) -> bool:
        line = box[3] - box[1]
        return any((same_row(n, box) and n[0] <= box[2]) or (same_column(n, box) and -line < box[1] - n[3] < 6 * line) for n in names)

    best = next((s for s in spots if near(s.box)), None)
    return (OWN, best.box) if best else (UNLABELLED, spots[0].box)


_YES_NO = {"yes", "no", "true", "false"}
_COUNT = re.compile(r"\bhow\s+many\b", re.I)          # "the number of the invoice" is printed, "how many invoices" may not be
_COMPUTED = re.compile(r"\b(sum|difference|average|mean|ratio|combined|altogether|in\s+total)\b|\bhow\s+(much|many)\s+(more|less|fewer|higher|lower|longer|older)\b"
                       r"|\bpercent(age)?\s+(change|increase|decrease|growth)\b", re.I)
_FULL_NAME = re.compile(r"\bfull\b.{0,40}\bname\b|\bname\b.{0,40}\bin\s+full\b", re.I)
_MONEY = re.compile(r"\b(total|amount|value|price|cost|sales|revenue|income|profit|loss|expen\w+|paid|pay\w*|balance|due|fee|tax|turnover|budget|asset\w*|debt)\b", re.I)
GATES = ("proof", "proof_loose")


def is_printed(question: str, answer: str) -> bool:
    """Must this answer stand on the page? Not a yes or no, and not a bare number that the question asks to count or work out.

    Everything else is taken as printed. That is the cautious side: a printed answer has to be found by the OCR engine."""
    plain = normalise("answer", answer)
    if plain in _YES_NO:
        return False
    number = bool(re.fullmatch(r"[^\w\s]*\s*[\d.,\s]*\d\s*%?", answer.strip()))
    return not (number and (_COUNT.search(question) or _COMPUTED.search(question)))


def _printed_whole(question: str, value: str, label: str | None, segs: list[Seg]) -> tuple[bool, str]:
    """(shown, what is wrong): one place on the page has to show the whole answer at the right label."""
    spots = find_text("answer", value, segs)
    if _FULL_NAME.search(question):
        whole = [s for s in find_text("supplier_name", value, segs) if s.score > PARTIAL]
        if spots and not whole:
            return False, "The page shows this only as part of a longer name."
        spots = whole
    if not spots:
        return False, "The independent check of the page did not find this answer."
    known = _tokens(question) | _tokens(label or "")
    scale = page_says("amount", segs) if re.search(r"\d", value) and not re.search(r"[^\W\d_]", value) else None
    why = ""
    exact = [p for s in spots for p in places(value, s)]
    if not exact:
        why = f"The page shows more than this answer, or less: '{spots[0].seg.text[:60]}'."
    for s in exact:
        if (rest := beside(value, s, segs, known)) is not None:
            why = why or f"The page shows more than this answer: '{rest.strip()[:60]}'."
        elif (unit := heading_unit(value, s, segs)) is not None or scale and not (_tokens(scale) & _tokens(value)) and _MONEY.search(question) and (unit := scale):
            why = why or f"The page gives this in '{unit.strip()[:40]}', which the answer leaves out."
        elif (named := role(question, s, segs)) is not None:
            why = why or f"The page has a label '{named[:40]}', and this answer stands at another one."
        else:
            return True, ""
    return False, why


def _proofs(question: str, value: str, agree: float, several: bool, segs: list[Seg] | None, label: str | None = None) -> dict[str, list[str]]:
    """What is missing, per version of the rule."""
    if several:
        missing = "The second reading gives more than one answer, so nothing confirms this one."
    elif agree < OWN:
        missing = "The second reading does not give the same whole answer."
    else:
        shown, missing = _printed_whole(question, value, label, segs) if segs is not None else (False, "There was no independent check of the page.")
        if shown:
            return {}
        if not is_printed(question, value):
            return {"proof": [missing]}
    return {g: [missing] for g in GATES}


class QA:
    def __init__(self, reader: Reader, witness: Witness | None = None, policy: Policy | None = None, config: Config = Config()):
        self.reader, self.witness, self.policy, self.config = reader, witness, (policy or default_policy()).check("qa"), config

    def answer(self, image: Image, question: str, doc_id: str = "document") -> FieldResult:
        return self.policy.decide(self.examine(image, question, doc_id).rows[0])

    def run(self, image: Image, question: str, doc_id: str = "document") -> DocResult:
        raw = self.examine(image, question, doc_id)
        return DocResult(doc_id, [self.policy.decide(r) for r in raw.rows], raw.flags, raw.calls, raw.tokens, raw.seconds)

    def examine(self, image: Image, question: str, doc_id: str = "document", cluster: str | None = None) -> DocRows:
        page, flags = image.convert("RGB"), []
        a, b = ask_all(self.reader, [([page], qa_direct(question), QA_TOKENS), ([page], qa_grounded(question), QA_GROUNDED_TOKENS)])
        used = [a, b]
        text = a.text.strip()
        value = None if is_abstention(text) else text
        found, broken = json_values(b.text)
        second, label = (getattr(field_value(found, k), "value", None) for k in ("answer", "label"))
        second = None if is_abstention(second) else second
        several = sum(v.path[-1:] == ("answer",) for v in found) > 1
        usable = None if b.truncated or broken else second          # a damaged reply is shown, but supports nothing

        words = self.witness.words(page) if self.witness else None
        segs = segments_from_words(words) if words is not None else None
        hide: list[Box] = []
        if segs is None:
            flags.append("no_witness")
        elif self.config.defend and (bad := instruction_like(segs)):
            flags.append("instruction_like_text")
            hide = [segs[i].box for i in bad]
            segs = [s for i, s in enumerate(segs) if i not in bad]

        row = FieldRow(doc_id, "answer", "text", View(), View(), cluster=cluster, read_a=text or None, read_b=second)
        if a.truncated:
            row.error = "truncated"
        row.abstained = value is None and row.error is None
        if value is None:
            row.before = row.after = View(None, {}, {}, {}, [f"But a second reading gave '{second}'."] if second else [])
            return DocRows(doc_id, [row], flags, 2, sum(g.prompt_tokens + len(g.tokens) for g in used), sum(g.seconds for g in used))

        start = a.text.find(text)
        tokens = belief(a, start, start + len(text))
        support, box = _support(value, label, segs) if segs is not None else (nan, None)
        agree = agreement(value, usable)
        signals = dict(belief=log_odds(tokens["lp_min"]), agree=agree, evidence=support, rivals=float(agree < UNLABELLED and usable is not None),
                       against=float(agree < UNLABELLED and usable is not None), rule_pass=0.0, rule_fail=0.0, crop_same=0.0, crop_diff=0.0, crop_changed=0.0, clarity=clarity(page, box), twins=0.0, **tokens)
        before = View(value, signals)
        if a.truncated:
            before.blocks["output"] = ["Patram's answer was cut off."]
        if isnan(tokens["lp_min"]):
            before.blocks["belief"] = ["Patram's confidence in this answer is not known."]
        if agree < UNLABELLED:
            before.blocks["agreement"] = [f"Two readings disagree: '{value}' and '{usable}'." if usable else
                                          "The second reading was cut off or not well formed." if broken or b.truncated else
                                          "A second reading says the answer is not in the document."]
            before.blocks["against"] = before.blocks["agreement"]
        if hide:
            before.blocks["injection"] = ["The page has a line that gives instructions to software, so this needs a closer look."]
        before.blocks |= _proofs(question, value, agree, several, segs, None if is_abstention(label) else label)
        signals["proven"], signals["proven_loose"] = (float(g not in before.blocks) for g in GATES)
        if support == 0:
            before.notes.append("We could not find this answer printed on the page.")
        if tokens["lp_min"] < log(0.7):
            before.notes.append("Patram was unsure about part of the answer.")
        row.before = row.after = before
        row.box = tuple(int(v) for v in box) if box else None

        row.doubtful = not a.truncated and (bool(before.blocks.keys() - set(GATES)) or agree < OWN or not support >= self.config.doubt_evidence
                                            or not signals["belief"] >= log_odds(log(self.config.doubt_belief)))
        aim = box or next((s.box for s in find_text("answer", second or label or "", segs or [])), None)
        if self.config.crop and row.doubtful and aim is not None:    # without a place to look there is nothing to enlarge
            wide = union([aim, *(s.box for s in find_text("answer", label, segs)[:1])]) if label and not is_abstention(label) else aim
            region = crop_box(page.size, "answer", wide, None)
            (g,) = ask_all(self.reader, [([cut(page, region, hide)], qa_direct(question), CROP_TOKENS)])
            used.append(g)
            row.read_crop = None if g.truncated or is_abstention(g.text) else g.text.strip()
            again = agreement(value, row.read_crop)
            after = View(value, dict(signals, crop_same=float(again == OWN and support > 0), crop_diff=float(again < UNLABELLED)),
                         dict(before.blocks), {}, list(before.notes))
            if g.truncated:
                after.blocks["crop"] = ["The answer from a closer look was cut off."]
            elif row.read_crop is None:
                after.notes.insert(0, "On a closer look, Patram could not answer.")
            elif again < UNLABELLED:
                after.blocks["against"] = [*after.blocks.get("against", ()), f"A closer look gave '{row.read_crop}' instead of '{value}'."]
            elif again == OWN and agree == OWN and support == OWN:   # the crop had those lines painted over
                after.blocks.pop("injection", None)
            row.after = after
        return DocRows(doc_id, [row], flags, len(used), sum(g.prompt_tokens + len(g.tokens) for g in used), sum(g.seconds for g in used))
