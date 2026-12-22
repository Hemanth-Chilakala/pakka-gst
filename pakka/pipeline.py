"""Pakka for GST bills: read twice, check, look again where in doubt, decide.

    pipe = Pipeline(reader, witness=TesseractWitness("cache/witness"), policy=Policy.load("policy.json"))
    doc  = pipe.run(image, "bill-1")            # DocResult: accept / review / abstain per field
    raw  = pipe.examine(image, "bill-1")        # raw readings and signals (FieldRow), no decision: for fitting

Patram does all the reading. Nothing here changes a reading except one measured step: a crop re-read replaces a value
when the independent OCR engine shows exactly the new value at the right label, does not show the old one there, and no
rule finds the bill inconsistent (`Config.adopt_crop`). Otherwise the crop value is only a suggestion.
`read_a`, `read_b`, `read_crop` and `status_before_crop` keep every step visible.

Safety does not rest on the weights of the trust model. Each `View.blocks` entry is a veto that no score can outvote:
    output      cut off, not valid JSON, the field given twice, or marked unclear
    belief      no usable token probabilities
    rules       a rule failed, or a sum has an unexplained difference
    agreement   the second read shows another value, or two values at this label, or cannot tell whose GSTIN it is
    evidence    the same, seen by the OCR engine
    crop        the closer look gave another value
    injection   the page talks to software, and masking plus fresh evidence did not settle this field

Command line:  python -m pakka.pipeline bill.png --model ~/models/Patram1.5-7B
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date
from difflib import SequenceMatcher
from functools import cached_property
from itertools import product
from math import isnan, log, nan
from typing import Sequence

from PIL.Image import Image

from .prompts import CROP_TOKENS, READ_A, READ_A_TOKENS, READ_B, READ_B_TOKENS, crop_question

from .rules import blame, blocked, clean_gstin, format_ok, gstin_ok, parse_amount, parse_amount_words, passes, run_rules, state_in
from .rules.parse import ascii_digits
from .signals.closed import SURE, around, page_says, without_time
from .signals.block import contradictions, misread, no_figure, numbers, pulled_apart, rate_against, reconcile
from .signals.beliefs import JsonValue, belief, field_matches, is_abstention, json_values, log_odds
from .signals.context import rule_context
from .signals.crop import crop_box, cut
from .signals.document import other_document, second_document, squeezed, strangers
from .signals.evidence import OTHER, OWN, UNLABELLED, Evidence, Spot, evidence, find_spots, in_address, label_box
from .signals.injection import instruction_like, locate, touched
from .signals.layout import Page, Seg, finished_part, segments_from_transcript, segments_from_words
from .signals.party import edits, link, other_firm, seller_name
from .signals.normalise import FIELD_TYPE, look_alike, normalise, same
from .signals.quality import clarity
from .signals.suggest import suggest
from .signals.upright import turn_back, turn_needed, turned
from .signals.witness import Witness
from .trust import Facts, FieldRow, Policy, View, default_policy, prove
from .types import GST_FIELDS, DocResult, Generation, MissingGeneration, Reader, RuleOutcome

TOPK = 5
AMOUNT_FIELDS = ("taxable_value", "cgst", "sgst", "igst", "total")
REFERENCE_DATE = date(2026, 12, 31)     # fixed, so that the benchmark gives the same answer on any day


@dataclass(frozen=True)
class Config:
    """Fixed choices. `doubt_*` decide which fields get a crop re-read, so changing them changes which calls are made."""
    crop: bool = True               # look again at doubtful fields
    turn: bool = True               # turn a page upright first when it clearly lies on its side or upside down
    adopt_crop: bool = True         # let a crop re-read that matches Read B replace Read A
    defend: bool = True             # act on instruction-like text (switch off only to measure the defence)
    doubt_belief: float = 0.95      # weakest token below this probability
    doubt_evidence: float = UNLABELLED
    line_sure: float = 80.0         # OCR confidence at which an amount line that Read B left out counts as really being there
    witness_sure: float = 90.0      # OCR confidence at which another value at the label counts as really being there
    today: date = REFERENCE_DATE    # a later invoice date is in the future. Fixed for the benchmark; an app uses `Config.live()`

    @classmethod
    def live(cls, today: date | None = None, **changes) -> "Config":
        """For real use: invoice dates are checked against today's date, or the day the app passes."""
        return cls(today=today or date.today(), **changes)


@dataclass
class DocRows:
    doc_id: str
    rows: list[FieldRow]
    flags: list[str] = field(default_factory=list)
    calls: int = 0
    tokens: int = 0
    seconds: float = 0.0


def ask_all(reader: Reader, requests: Sequence[tuple[Sequence[Image], str, int]]) -> list[Generation]:
    """Ask independent questions. With a replay reader every missing one is queued before the pass stops."""
    out, missing = [], None
    for images, prompt, limit in requests:
        try:
            out.append(reader.generate(images, prompt, max_new_tokens=limit, topk=TOPK))
        except MissingGeneration as e:
            missing = missing or e
    if missing:
        raise missing
    return out


def clean_reply(name: str, text: str) -> str | None:
    """The value in a short free-text reply, or None when Patram says it cannot tell."""
    if "{" in text:                                     # an answer as JSON: one well-formed value or none
        found, broken = json_values(text)
        text = found[0].value or "" if len(found) == 1 and not broken else ""
    text = text.strip().strip("`\"' \n")
    if is_abstention(text):
        return None
    kind = FIELD_TYPE[name]
    if kind in ("gstin", "date", "amount"):             # "The GSTIN is 27..." -> the one value of that kind in it
        found = {s.norm: s.text for s in find_spots(name, [Seg(text, (0, 0, 1, 1), list(range(len(text))))])}
        if found:                                       # two different values are no answer
            return next(iter(found.values())) if len(found) == 1 else None
    if kind == "state":                                 # name and code may stand on two lines, and "Kerala: 86" keeps its name
        text = " ".join(text.split())
        head = re.match(r"[A-Za-z .]{0,30}:\s*", text)
        return (text if not head or any(state_in(head[0])) else text[head.end():]).strip() or None
    return re.sub(r"^[A-Za-z .]{0,30}:\s*", "", text.split("\n")[0]).strip() or None


class Pipeline:
    def __init__(self, reader: Reader, witness: Witness | Sequence[Witness] | None = None, policy: Policy | None = None, config: Config = Config()):
        """`witness`: one OCR engine or several. The first one also says where the crops are cut, so adding a second changes no crop."""
        self.reader, self.policy, self.config = reader, (policy or default_policy()).check("gst"), config
        self.witnesses = tuple(w for w in (witness if isinstance(witness, (list, tuple)) else [witness]) if w is not None)

    def run(self, image: Image, doc_id: str = "document") -> DocResult:
        raw = self.examine(image, doc_id)
        return DocResult(doc_id, [self.policy.decide(r) for r in raw.rows], raw.flags, raw.calls, raw.tokens, raw.seconds)

    def examine(self, image: Image, doc_id: str = "document", cluster: str | None = None) -> DocRows:
        """All readings and raw signals. Decides nothing and knows no truth."""
        page = image.convert("RGB")
        turn = turn_needed(page, self.witnesses[0]) if self.config.turn and self.witnesses else 0
        page = turned(page, turn)
        a, b = ask_all(self.reader, [([page], READ_A, READ_A_TOKENS), ([page], READ_B, READ_B_TOKENS)])
        sheet = _Sheet(self, page, a, b)
        rows = [sheet.first_look(name, doc_id, cluster) for name in GST_FIELDS]
        replies = {}
        if self.config.crop:
            todo = [r for r in rows if r.doubtful]
            crops = ask_all(self.reader, [([sheet.crop(r.name)], crop_question(r.name), CROP_TOKENS) for r in todo])
            replies = {r.name: g for r, g in zip(todo, crops)}
        sheet.second_look(rows, replies)
        if turn:                                        # the person sees the page as it came in, so the boxes go back there
            sheet.flags.append(f"page_turned_{turn}")
            for r in rows:
                r.box = turn_back(r.box, turn, image.size) if r.box else None
        used = [a, b, *replies.values()]
        return DocRows(doc_id, rows, sheet.flags, len(used), sum(g.prompt_tokens + len(g.tokens) for g in used),
                       sum(g.seconds for g in used))


class _Sheet:
    """Everything known about one page while it is examined."""

    def __init__(self, pipe: Pipeline, page: Image, a: Generation, b: Generation):
        self.cfg, self.page, self.a, self.b, self.pipe = pipe.config, page, a, b, pipe
        found = [(w, words) for w in pipe.witnesses if (words := w.words(page)) is not None]
        self.engines = [w for w, _ in found]
        self.flags: list[str] = []
        self.notice: str | None = None                  # why nothing on this page may be accepted
        self.hide = []
        text_segs = segments_from_transcript(finished_part(b.text) if b.truncated else b.text)
        pages = [segments_from_words(words) for _, words in found]
        kind = next((k for p in pages or [[]] if (k := other_document(text_segs, p) or other_document(p, text_segs))), None)
        if kind:
            self.flags.append("not_a_purchase_bill")
            self.notice = f"The page says that it is {kind if kind.startswith('some') else ('an ' if kind[0] in 'aeiou' else 'a ') + kind}. Only purchase bills are exported."
        elif second_document(text_segs) or any(second_document(p, self.cfg.witness_sure) for p in pages):
            self.flags.append("several_documents")
            self.notice = "The page seems to show more than one bill, so it is not certain which one a value belongs to."
        self.injected: list[Seg] = []
        self.masked = True                              # every instruction line can be painted over in a crop
        if self.cfg.defend:
            bad_b = instruction_like(text_segs)
            self.injected = [text_segs[i] for i in bad_b]
            for k, page_segs in enumerate(pages):
                bad_w = instruction_like(page_segs)
                for i in bad_b:
                    bad_w |= locate(text_segs[i].text, page_segs)
                lines = [page_segs[i] for i in bad_w]
                if not k:                               # only the first engine decides what a crop hides
                    self.hide = [s.box for s in lines]
                    self.masked = _covered([s.text for s in self.injected], [s.text for s in lines])
                elif any(not any(_overlaps(s.box, b) for b in self.hide) for s in lines):
                    self.masked = False
                self.injected += lines
                pages[k] = [s for i, s in enumerate(page_segs) if i not in bad_w]
            if bad_b and not pages:
                self.masked = _covered([s.text for s in self.injected], [])
            text_segs = [s for i, s in enumerate(text_segs) if i not in bad_b]
        if self.injected:
            self.flags.append("instruction_like_text")
        self.text_segs, self.pages = Page(text_segs), [Page(p) for p in pages]        # one list of text pieces per OCR engine
        if not pages:
            self.flags.append("no_witness")
        self.complete = not b.truncated and bool(text_segs)
        self.context = rule_context(text_segs) if self.complete else None
        if b.truncated:
            self.flags.append("second_read_truncated")

        found, broken = json_values(a.text)
        self.error = "truncated" if a.truncated else broken
        if self.error:
            self.flags.append(f"first_read_{self.error}")
        matches = {n: field_matches(found, n) for n in GST_FIELDS}
        self.twice = {n for n, m in matches.items() if len(m) > 1}
        self.spans: dict[str, JsonValue | None] = {n: next(iter(m), None) for n, m in matches.items()}
        self.values = {n: v.value if v and not is_abstention(v.value) else None for n, v in self.spans.items()}
        if self.values["invoice_date"]:
            self.values["invoice_date"] = without_time(self.values["invoice_date"])
        self.touched = touched(self.injected, self.values) if self.injected else frozenset()       # fields that an instruction line could change
        self.rules = run_rules(self.values, self.context, self.cfg.today)
        self.first = dict(self.values)
        self.odd = self.odd_ones() if self.complete else {}       # amounts that only the first reading has
        if self.odd:
            self.values.update(self.odd)
            self.rules = run_rules(self.values, self.context, self.cfg.today)
        self.aims: dict[str, tuple[int, int, int, int]] = {}      # where to look again, per field
        self.found: dict[tuple[str, str | None], tuple[Evidence, Evidence | None]] = {}
        self.blocks: dict[tuple, str | None] = {}
        self.cuts: dict[tuple, Image] = {}
        self.looks: dict[str, list[Page]] = {}                    # what each OCR engine sees in that enlarged part

    # ------------------------------------------------------------------------------------------ first look
    @cached_property
    def page_clarity(self) -> float:
        return clarity(self.gray)

    @cached_property
    def gray(self) -> Image:
        return self.page.convert("L")

    def odd_ones(self) -> dict[str, str | None]:
        """{field: what Read B shows there} for the amounts of the first reading that break the bill, when the bill closes without them.

        Read A likes to put the round-off or the whole tax into an IGST that the bill does not have, or the old balance into the
        total. Such a value is held, always. But the other amounts must not fall with it when the bill as Read B shows it closes:
        every rule holds, every line of the block is understood, and the sum is exact. Then they are judged by that sum. When the OCR engine finds
        the value of the first reading at that label, the page itself does not add up, and nothing here is settled."""
        def closes(values) -> bool:
            rules = run_rules(values, self.context, self.cfg.today)
            return not blocked(rules).keys() & set(AMOUNT_FIELDS) and any(r.rule == "parts_sum" and r.outcome is RuleOutcome.PASS for r in rules) \
                and reconcile(values, self.text_segs, bool(self.context and self.context.reverse_charge)) is None

        if not blocked(self.rules).keys() & set(AMOUNT_FIELDS):
            return {}
        other: dict[str, list[str | None]] = {}
        for n in AMOUNT_FIELDS:
            e = evidence(n, self.values[n], self.text_segs)
            shown = {r.norm: r.text for r in e.rivals}
            if e.score < OWN and (shown or self.values[n] is not None and n in ("cgst", "sgst", "igst")):
                if self.values[n] is not None and any(evidence(n, self.values[n], p).score == OWN for p in self.pages):
                    return {}
                other[n] = list(shown.values()) or [None]
        single = [{n: text} for n, texts in other.items() for text in texts]
        for ways in (single, [dict(zip(other, pick)) for pick in product(*other.values())] if 2 <= len(other) <= 4 else []):
            if fit := [w for w in ways if closes({**self.values, **w})]:
                return fit[0] if len(fit) == 1 else {}
        return {}

    @cached_property
    def left_out(self) -> tuple[str, ...]:
        """Taxes that Read B shows and Read A does not. Sums without them explain nothing."""
        return tuple(n for n in ("cgst", "sgst", "igst") if self.values[n] is None
                     and any(re.search(r"[1-9]", r.norm) for r in evidence(n, None, self.text_segs).rivals))

    @cached_property
    def text_flat(self) -> str:
        return squeezed(self.text_segs)

    @cached_property
    def words_shown(self) -> bool:
        e = evidence("amount_in_words", self.values["amount_in_words"], self.text_segs)
        return e.score == OWN and not e.rivals

    def readable(self, name: str, in_text: Evidence) -> bool:
        """Can Read B speak for this field? A transcript that never ended can only do so for what stands well above the break:
        the value and at least two more lines after it. Never for sums and what stands below them."""
        if self.complete or not self.text_segs:
            return self.complete
        if FIELD_TYPE[name] in ("amount", "words") or not self.pages:       # the rest of the page is known from the OCR engine only
            return False
        last = max((s.seg.box[3] for s in (*in_text.spots, *in_text.rivals)), default=float("inf"))
        return len({s.box[1] for s in self.text_segs if s.box[1] >= last}) >= 2

    def find(self, name: str, value: str | None) -> tuple[Evidence, Evidence | None]:
        """This value in both sources: Read B and the OCR words. Computed once per value."""
        if (name, value) not in self.found:
            every = name in self.touched                # for these no label outranks another: every rival counts
            self.found[name, value] = (evidence(name, value, self.text_segs, every), self.join([evidence(name, value, p, every) for p in self.pages], self.pages))
        return self.found[name, value]

    def join(self, seen: list[Evidence], pages: Sequence[Sequence[Seg]]) -> Evidence | None:
        """What several OCR engines see of one value. It is there when one of them shows it whole.

        What another engine shows instead counts when that engine is sure of it and it stands where the value stands, or where the first
        engine sees nothing at all. If the first engine reads something harmless in that place, the other one read the place wrongly."""
        if len(seen) < 2:
            return seen[0] if seen else None
        best = max(range(len(seen)), key=lambda i: (seen[i].score, -len(seen[i].rivals), -i))
        e = seen[best]
        if e.spot is None or e.score < UNLABELLED:       # nobody shows it where it belongs: whatever stands there instead counts
            return replace(e, rivals=tuple(r for x in [e, *seen[:best], *seen[best + 1:]] for r in x.rivals), slip=next((x.slip for x in seen if x.slip), None))
        def against(r: Spot) -> bool:
            here = any(_overlaps(r.value_box, s.value_box) for s in e.spots or (e.spot,))
            return r.conf >= self.cfg.witness_sure and (here or not any(_overlaps(r.value_box, s.box) for s in pages[best]))
        more = [r for i, x in enumerate(seen) if i != best for r in x.rivals if against(r)]
        slip = e.slip or next((x.slip for i, x in enumerate(seen) if i != best and x.slip and against(x.slip)), None)
        return replace(e, rivals=(*e.rivals, *more), slip=slip)

    def segs_of(self, name: str, spots: Sequence[Spot]) -> Sequence[Seg]:
        """The text pieces among which these places stand: one engine's page, or its enlarged look."""
        lists = [*self.pages, *self.looks.get(name, [])]
        return next((p for p in lists if spots and any(s is spots[0].seg for s in p)), lists[0] if lists else ())

    @property
    def block(self) -> str | None:
        """The first amount line of the bill that is not understood, does not fit the sum, or that only the OCR engine saw."""
        amounts = tuple(self.values[n] for n in AMOUNT_FIELDS)
        if amounts not in self.blocks:
            rest = reconcile(self.values, self.text_segs, bool(self.context and self.context.reverse_charge), self.slipped) if self.complete else None
            for p in self.pages if self.complete else ():
                rest = rest or contradictions(self.values, self.text_segs, p, self.cfg.line_sure) or rate_against(self.values, self.text_segs, p, self.cfg.line_sure)
            self.blocks[amounts] = rest
        return self.blocks[amounts]

    @cached_property
    def slipped(self) -> str | None:
        """The one tax whose figure Read B shows with a digit missing or misread, while the bill closes with the first reading.

        That tax is held, because the readings disagree. The line itself is understood, so the other amounts need not fall with it."""
        apart = [n for n in ("cgst", "sgst", "igst") if self.values[n] and self.find(n, self.values[n])[0].conflict]
        if len(apart) != 1 or blocked(self.rules).keys() & set(AMOUNT_FIELDS) or not passes(self.rules, apart[0]):
            return None
        rivals = self.find(apart[0], self.values[apart[0]])[0].rivals
        return apart[0] if all(misread(r, self.values[apart[0]], ()) for r in rivals) else None

    @cached_property
    def numbers(self) -> frozenset[str]:
        return numbers(self.text_segs)

    @property
    def located(self) -> frozenset[str]:
        """Amounts that Read B shows at their own labels and that the OCR engine does not contradict. Only these may prove another one."""
        out, seen = set(), {}
        for n in AMOUNT_FIELDS:
            if (v := self.values[n]) is not None:
                in_text, on_page = self.find(n, v)
                other = self.sure_others(n, v, on_page) if on_page else []
                if n == self.slipped and on_page and on_page.spot and not other:      # the rest of the bill and the page itself say which digit is right
                    out.add(n)
                if (in_text.score == OWN or on_page and on_page.score == OWN and not in_text.spot) and not in_text.rivals \
                        and around(n, v, in_text.spots, self.text_segs) is None and all(s is on_page.slip or misread(s, v, self.numbers) for s in other):
                    out.add(n)
                    seen[n] = {d for s in other if (d := parse_amount(s.text)) is not None}
        # One misread digit breaks the sum. Two readings that keep it are another version of the bill: 900 + 280 beside 1000 + 180.
        ours = {n: parse_amount(self.values[n]) for n in out}
        if None not in ours.values() and any(sum((d - ours[n]) * (-1 if n == "total" else 1) for n, d in zip(seen, pick)) == 0
                                             for pick in product(*({ours[n]} | seen[n] for n in seen)) if pick != tuple(ours[n] for n in seen)):
            return frozenset()
        return frozenset(out)

    @property
    def other_words(self) -> str | None:
        """Another amount in words that the OCR engine reads on the page."""
        total = parse_amount(self.values["total"])
        for s in (s for p in self.pages for s in find_spots("amount_in_words", p)):
            said = parse_amount_words(s.text)
            if s.score == OWN and s.conf >= self.cfg.line_sure and said is not None and total is not None and abs(said - total) >= 1 \
                    and not _fragment("amount_in_words", self.values["amount_in_words"] or "", s.text):
                return s.text
        return None

    def view(self, name: str, value: str | None, rules, tokens: dict | None = None) -> tuple[View, Evidence, Evidence | None]:
        span, kind = self.spans[name], FIELD_TYPE[name]
        in_text, on_page = self.find(name, value)
        tokens = tokens or (belief(self.a, span.start, span.end) if span else belief(self.a, 0, 0))
        where = next((s.value_box for s in (on_page and on_page.spot, on_page and on_page.near) if s), None)
        rival = bool(in_text.rivals) or bool(on_page and _real_rivals(name, value, on_page))
        readable = self.readable(name, in_text)
        signals = dict(
            belief=log_odds(tokens["lp_min"]), agree=in_text.score if readable else 0.0,
            evidence=on_page.score if on_page else nan,
            rivals=float(rival), rule_pass=float(passes(rules, name)), rule_fail=blame(rules).get(name, 0.0),
            crop_same=0.0, crop_diff=0.0, crop_changed=0.0, clarity=clarity(self.gray, where) if where else self.page_clarity,
            twins=look_alike(name, value), **tokens)
        view = View(value, signals, {}, {r.rule: r.outcome for r in rules if name in r.fields}, [])
        if value is None:
            return view, in_text, on_page
        blocks = view.blocks
        if self.error:
            blocks["output"] = ["Patram's answer was cut off." if self.error == "truncated" else "Patram's answer was not well formed."]
        elif name in self.twice:
            blocks["output"] = ["Patram gave this field more than once."]
        elif re.search(r"\bunclear\b|\billegible\b|\[\?+\]|\ufffd", value, re.I):
            blocks["output"] = ["Patram marked part of this value as unclear."]
        if isnan(tokens["lp_min"]):
            blocks["belief"] = ["Patram's confidence in this value is not known."]
        if hard := blocked(rules).get(name):
            blocks["rules"] = hard
        if in_text.conflict or in_text.partial:
            blocks["agreement"] = [f"Two readings disagree: '{value}' and '{(in_text.rivals[0] if in_text.conflict else in_text.near).text}'."]
        elif in_text.rivals:
            blocks["agreement"] = [f"Two values stand at this label: '{value}' and '{in_text.rivals[0].text}'."]
        elif kind == "name" and in_text.near is not None and in_text.score > 0.75 * OTHER:
            blocks["agreement"] = [f"Two readings disagree: '{value}' and '{in_text.near.text}'."]
        elif kind == "gstin" and in_text.score < OWN and (in_text.score == OTHER and in_text.spot or not on_page or on_page.score < OWN):
            blocks["agreement"] = ["We could not tell whether this GSTIN belongs to the supplier or the buyer."]
        if on_page and (why := self.witness_veto(name, value, in_text, on_page)):
            blocks["evidence"] = [why]
        if name in self.odd and value == self.first[name]:
            view.blocks.setdefault("rules", ["The other amounts of the bill add up only without this value."])
        if name in self.touched:
            hit = evidence(name, value, self.injected).spot is not None and in_text.spot is None
            blocks["injection"] = ["This value appears only in a line that gives instructions to software." if hit else
                                   "The page has a line that gives instructions to software about this field, so this needs a closer look."]
        if name not in self.aims:
            first = on_page if len(self.pages) < 2 else evidence(name, value, self.pages[0], name in self.touched)      # a second engine moves no crop
            spot = first and (first.spot or first.near)
            label = label_box(name, self.pages[0]) if self.pages else None
            place = spot.box if spot else None
            if place and kind == "words" and value and _fragment(name, value, spot.text):
                line = place[3] - place[1]              # one line of a wrapped amount in words: the others are above and below
                place = (place[0], place[1] - 2 * line, place[2], place[3] + 2 * line)
            self.aims[name] = crop_box(self.page.size, name, place, label)
        shown = self.closer(name, value, on_page) if readable and in_text.score == OWN and not in_text.rivals else on_page
        if name == "place_of_supply" and shown and shown.spot and shown.score < OWN and all(in_address(s, self.segs_of(name, shown.spots)) for s in shown.spots):
            shown = replace(shown, score=0.0, spot=None, spots=())
        sums = kind in ("amount", "words")
        facts = Facts(readable, in_text, shown, rules, self.left_out if kind == "amount" else (), self.around(name, value, in_text, shown), self.link(name, value, in_text),
                      self.words_shown, self.other_words if sums else None, self.block if sums else None, self.located if sums else frozenset(), notice=self.notice)
        proof = prove(name, facts)
        if proof.proven and not self.printed(name, value, shown):       # the last question, because the answer may need a second look at the page
            proof = prove(name, replace(facts, printed=False))
        signals["proven"] = float(proof.proven)
        if not proof.proven:
            blocks["proof"] = [proof.missing]
        view.notes = _doubts(signals, in_text, on_page, rules, name)
        return view, in_text, on_page

    def around(self, name: str, value: str, in_text: Evidence, shown: Evidence | None) -> str | None:
        """Text beside the value, in either source, that nothing explains."""
        if FIELD_TYPE[name] == "words":
            return None
        if FIELD_TYPE[name] == "amount" and (signed := self.other_sign(name, value)):
            return signed
        rest = around(name, value, in_text.spots, self.text_segs) or strangers(name, value, self.text_segs) or next((r for p in self.pages if (r := strangers(name, value, p, self.text_flat))), None)
        if rest is None and in_text.spots:
            rest = next((r for p in self.pages if (r := page_says(FIELD_TYPE[name], p))), None)
        if rest is None and shown is not None:
            rest = around(name, value, shown.spots, self.segs_of(name, shown.spots))
        return rest

    def other_sign(self, name: str, value: str) -> str | None:
        """The OCR engine reads the same figure with a minus, in brackets or in another currency, and nowhere without."""
        want = normalise(name, value)
        same_figure = [s for p in self.pages for s in find_spots(name, p) if normalise(name, re.sub(r"^\D+", "", s.norm)) == want.lstrip("-")]
        if any(s.norm == want for s in same_figure):
            return None
        # Tesseract does not know the rupee sign and reads it as "$" or "€", but never with confidence.
        return next((s.text for s in same_figure if s.conf >= (self.cfg.line_sure if re.search(r"[$€£¥]", s.text) else SURE)), None)

    def link(self, name: str, value: str, in_text: Evidence) -> str | None:
        """What keeps this GSTIN or name from being linked to its party in Read B."""
        if not in_text.spots:
            return None
        if name == "supplier_name":
            return seller_name(value, in_text.spots, self.text_segs) or other_firm(value, self.values["supplier_gstin"], self.values["buyer_gstin"], self.text_segs)
        return link(name, value, self.values["supplier_name"], in_text.spots, self.text_segs) if FIELD_TYPE[name] == "gstin" else None

    def printed(self, name: str, value: str, shown: Evidence | None) -> bool:
        """Is this value printed on the page at all? Both readings can invent one that fits the rules. The OCR engine need not
        read every character of it, that is what the rules are for, but it must see something there that can only be this value."""
        if shown is None or shown.spot is not None:
            return shown is not None
        return any(_visible(name, value, p, self.text_flat) for p in self.pages) or any(_visible(name, value, p, self.text_flat) for p in self.second_sight(name))

    def second_sight(self, name: str) -> list[Page]:
        """What each OCR engine reads in the enlarged part of the page where this field stands."""
        if name not in self.looks:
            self.looks[name] = [Page(segments_from_words(look(self.crop(name)) or []) if look else []) for look in (getattr(w, "look", None) for w in self.engines)]
        return self.looks[name]

    def closer(self, name: str, value: str, on_page: Evidence | None) -> Evidence | None:
        """The OCR engine may look once more, at the enlarged part of the page, when it missed a number, date or place there.

        This can only complete a proof. It changes no signal and no veto, and so never decides which crops Patram reads again."""
        if on_page is None or on_page.spot or _real_rivals(name, value, on_page) or FIELD_TYPE[name] not in ("id", "date", "state"):
            return on_page
        looks = self.second_sight(name)
        again = self.join([evidence(name, value, p, name in self.touched) for p in looks], looks)
        return again if again and again.spot else on_page

    def witness_veto(self, name: str, value: str, in_text: Evidence, on_page: Evidence) -> str | None:
        """What the OCR engine sees that no score may outvote. OCR noise on a value it also reads correctly is not a reason."""
        if on_page.slip:
            return f"The page may show one more digit in front: '{on_page.slip.text}'."
        if others := self.sure_others(name, value, on_page):
            return f"Two values stand at this label: '{value}' and '{others[0].text}'." if on_page.score == OWN else f"The page seems to show '{others[0].text}' at this label."
        if FIELD_TYPE[name] == "gstin" and on_page.score == OTHER and on_page.spot:
            return "On the page, this GSTIN stands under the other party's heading."
        return None

    def sure_others(self, name: str, value: str, on_page: Evidence) -> list[Spot]:
        """Other values that the OCR engine shows for certain at this label."""
        if on_page.score == OWN:
            others = _real_rivals(name, value, on_page)
        else:
            others = [r for r in on_page.rivals if r.conf >= self.cfg.witness_sure and not _fragment(name, value, r.text)
                      and not (FIELD_TYPE[name] == "amount" and pulled_apart(r, value))]
        if FIELD_TYPE[name] == "amount":
            others = [r for r in others if not no_figure(r, value)]
        return ([on_page.slip] if on_page.slip else []) + others

    def first_look(self, name: str, doc_id: str, cluster: str | None) -> FieldRow:
        span, value = self.spans[name], self.first[name]
        view, in_text, on_page = self.view(name, value, self.rules)
        row = FieldRow(doc_id, name, FIELD_TYPE[name], view, view, cluster=cluster, read_a=span.value if span else None,
                       read_b=_other_reading(in_text), competing=_competing(name, in_text, on_page))
        row.error = self.error or (None if span else "missing_key")
        row.abstained = value is None and span is not None and not self.error
        if value is None:
            if span is None:
                view.notes = ["Patram left this field out of its answer."]
            elif in_text.rivals:
                view.notes = [f"But another reading shows '{in_text.rivals[0].text}' next to this label."]
            return row
        spot = on_page and (on_page.spot or on_page.near)
        row.box = tuple(int(v) for v in spot.value_box) if spot else None
        s = view.signals
        row.doubtful = not self.error and (
            bool(view.blocks.keys() - {"proof"}) or s["agree"] < OWN or s["rule_fail"] > 0 or not s["evidence"] >= self.cfg.doubt_evidence
            or not s["belief"] >= log_odds(log(self.cfg.doubt_belief)))
        if "rules" in view.blocks:
            row.suggestion = self.suggestion(name, row)
        return row

    def crop(self, name: str) -> Image:
        aim = self.aims[name]
        if aim not in self.cuts:
            self.cuts[aim] = cut(self.page, aim, self.hide)
        return self.cuts[aim]

    def suggestion(self, name: str, row: FieldRow) -> str | None:
        """A value that would satisfy the rules this one breaks. For the reviewer's eyes only."""
        def fits(text: str) -> bool:
            if FIELD_TYPE[name] == "amount" and parse_amount(text) is None:
                return False
            rules = run_rules({**self.values, name: text}, self.context, self.cfg.today)
            return name not in blocked(rules) and passes(rules, name) > 0

        for other in (row.read_crop, row.read_b):
            if other and not same(name, other, row.read_a) and fits(other):
                return other
        span = self.spans[name]
        return suggest(self.a, span.start, span.end, fits)

    # ------------------------------------------------------------------------------------------ second look
    def may_adopt(self, name: str, crop: str) -> bool:
        """The page itself must show the crop value at the right label and nothing else there, and no rule may object.

        A broken rule of the first reading may be printed that way, so it forbids the change. Two cases are settled: a GSTIN that
        cannot exist (`mended`), and a place of supply without a state, a city from an address, when both sources show the crop's state
        at the label."""
        if not self.cfg.adopt_crop or not self.pages or not self.seen(name, crop):
            return False
        if name in blocked(run_rules({**self.values, name: crop}, self.context, self.cfg.today)):
            return False
        if FIELD_TYPE[name] == "gstin" and self.mended(name, crop) is not None:
            return True
        broken = {r.rule for r in run_rules(self.first, self.context, self.cfg.today) if name in r.fields and (r.unresolved or r.outcome is RuleOutcome.FAIL and r.hard)}
        text, page = self.find(name, crop)
        if name == "place_of_supply" and not any(state_in(self.first[name])) and broken <= {"place_consistent"}:
            return self.complete and all(e.score == OWN and not e.rivals for e in (text, page))
        if broken:
            return False
        if not any(_printed(name, crop, p) for p in self.pages) or any(_printed(name, self.first[name], p) for p in self.pages):
            return False
        return page.score == OWN and not page.rivals and page.slip is None

    def mended(self, name: str, crop: str) -> list[Spot] | None:
        """The first reading is no GSTIN at all: wrong pattern or wrong check digit. The crop gives one that is, and the OCR engine shows
        exactly these characters at this label and never the first ones. Only a misread can look like that: for a bill printed wrong the
        OCR engine would have to make the one mistake that satisfies the check digit. The exception is a doubled character, which every
        reader likes to drop, so there Read B must show the crop's number too.

        Returns the places where Read B has the same number misread, which is then no other value; None when this is not settled."""
        first, (text, page) = self.first[name], self.find(name, crop)
        if gstin_ok(first) or not gstin_ok(crop) or not self.complete or page.score < UNLABELLED or page.rivals:
            return None
        if not any(_printed(name, crop, p) for p in self.pages) or any(_printed(name, first, p) for p in self.pages):
            return None
        if text.score == OWN and not text.rivals:
            return []
        def single(t): return re.sub(r"(.)\1+", r"\1", clean_gstin(t))
        if single(first) == single(crop):
            return None
        near = [t for t in (first, *(s.text for s in text.rivals)) if gstin_ok(t) or edits(clean_gstin(t), clean_gstin(crop)) > 3]
        return None if near or text.spot or not text.rivals else list(text.rivals)

    def mend(self, spots: Sequence[Spot], value: str) -> None:
        """Read B with a misread GSTIN put right. Everything found in it so far is looked up again."""
        fixed = list(self.text_segs)
        for s in spots:
            fixed = [replace(g, text=g.text.replace(s.text, value), src=[0] * len(g.text.replace(s.text, value))) if s.text in g.text else g for g in fixed]
        self.text_segs = Page(fixed)
        self.found.clear()
        self.blocks.clear()
        for name in ("text_flat", "numbers"):
            self.__dict__.pop(name, None)

    def seen(self, name: str, crop: str) -> bool:
        """The OCR engine finds this value inside the part of the page that was shown. On an empty crop Patram may invent one."""
        a, b, c, d = self.aims[name]
        for p in self.pages:
            if spot := evidence(name, crop, p).spot:
                x0, y0, x1, y1 = spot.value_box
                if a <= (x0 + x1) / 2 <= c and b <= (y0 + y1) / 2 <= d:
                    return True
        return False

    def second_look(self, rows: list[FieldRow], replies: dict[str, Generation]) -> None:
        """Fold the crop re-reads in. `before` stays as it was; `after` is a new view."""
        final, tokens = dict(self.values), {}
        for r in rows:
            if (g := replies.get(r.name)) is None:
                continue
            r.read_crop = None if g.truncated else clean_reply(r.name, g.text)
            if r.read_crop and FIELD_TYPE[r.name] == "date":
                r.read_crop = without_time(r.read_crop)
            if r.read_crop and FIELD_TYPE[r.name] == "gstin" and gstin_ok(r.before.value) and not format_ok(r.read_crop):
                r.read_crop = None                      # no GSTIN at all: this look found nothing, for or against
            if r.read_crop and not same(r.name, r.read_crop, r.before.value) and self.may_adopt(r.name, r.read_crop):
                if FIELD_TYPE[r.name] == "gstin" and (spots := self.mended(r.name, r.read_crop)):
                    self.mend(spots, r.read_crop)
                final[r.name], at = r.read_crop, g.text.find(r.read_crop)
                tokens[r.name] = belief(g, at, at + len(r.read_crop)) if at >= 0 else belief(g, 0, 0)
        rules = self.rules if final == self.values else run_rules(final, self.context, self.cfg.today)
        for r in rows:
            if r.name not in replies and rules is self.rules:
                continue
            if r.before.value is None:
                continue
            changed = r.name in tokens
            view, in_text, on_page = self.view(r.name, final[r.name] if changed else self.first[r.name], rules, tokens.get(r.name))
            r.after = view
            if r.name not in replies:
                continue
            s, crop = view.signals, r.read_crop
            confirmed, seen = same(r.name, crop, view.value), bool(crop) and self.seen(r.name, crop)
            s["crop_same"], s["crop_diff"], s["crop_changed"] = float(confirmed and seen and not changed), float(not confirmed), float(changed)
            if changed:
                spot = on_page and (on_page.spot or on_page.near)
                r.box = tuple(int(v) for v in spot.value_box) if spot else r.box
                r.competing = _competing(r.name, in_text, on_page)
                view.notes.insert(0, f"The first reading was '{r.read_a}'. A closer look gave '{crop}', and that is what is printed at this label.")
            elif replies[r.name].truncated:
                view.blocks["crop"] = ["The answer from a closer look was cut off."]
            elif crop is None:
                view.notes.insert(0, "On a closer look, Patram could not read it.")
            elif not confirmed:
                view.blocks["crop"] = [f"A closer look gave '{crop}' instead of '{view.value}'."]
            if confirmed and seen and not changed:
                self.settle(r.name, view, in_text, on_page, replies[r.name].text)
            if crop and not confirmed:                  # a value nobody else sees is not worth suggesting
                r.suggestion = crop if seen or evidence(r.name, crop, self.text_segs).spot else r.suggestion
            elif "rules" in view.blocks:
                r.suggestion = self.suggestion(r.name, r)
            elif changed:
                r.suggestion = None

    def settle(self, name: str, view: View, in_text: Evidence, on_page: Evidence | None, reply: str) -> None:
        """Two vetoes ask for a closer look, and a confirming crop can lift them, but only together with other evidence.

        Injection: every instruction line was painted over in the crop, the second read shows this value at its label, the OCR
        engine finds it outside those lines too, and neither shows another value there.
        A possible extra digit: a rupee sign is printed there, so the "digit" is explained, unless OCR shows the sign as well."""
        clean = (self.masked and self.complete and on_page is not None and in_text.score == OWN and on_page.score >= UNLABELLED
                 and not in_text.rivals and not on_page.rivals)
        if clean and "injection" in view.blocks and "only in" not in view.blocks["injection"][0]:
            del view.blocks["injection"]
        slip = on_page and on_page.slip
        if slip and all(r.text == slip.text for r in on_page.rivals) and not _rupee(slip.seg.text, slip.text) \
                and (_rupee(reply, view.value) or in_text.spot and _rupee(in_text.spot.seg.text, view.value)):
            view.blocks.pop("evidence", None)


# ---------------------------------------------------------------------------------------------- helpers
def _overlaps(a, b) -> bool:
    """Two engines never draw the same box. They mean the same place when the boxes share a good part of the smaller one."""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    return w > 0 and h > 0 and w * h >= 0.3 * min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))


def _close(value: str | None, norm: str) -> bool:
    """Nearly the same characters: more likely OCR noise than another value."""
    a = re.sub(r"\W", "", str(value or "")).upper()
    b = re.sub(r"\W", "", norm).upper()
    return SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.8


def _noise(name: str, value: str | None, spot: Spot) -> bool:
    """A single misread character by the OCR engine. A sign or a different number of digits is never noise."""
    if FIELD_TYPE[name] == "amount":
        a, b = normalise(name, value), spot.norm
        return len(a.split(".")[0]) == len(b.split(".")[0]) and a[:1].isdigit() == b[:1].isdigit() and _close(value, spot.text)
    return _close(value, spot.norm)


def _real_rivals(name: str, value: str | None, on_page: Evidence) -> list[Spot]:
    """Other values at this label that are not OCR noise. Only one print can be noise: when the OCR engine reads our value
    correctly in one place, a different value in a second place is a second print, however similar."""
    return [r for r in on_page.rivals if (on_page.score == OWN or not _noise(name, value, r)) and not (FIELD_TYPE[name] == "amount" and value and pulled_apart(r, value))]


def _printed(name: str, value: str | None, segs: Sequence[Seg]) -> bool:
    """The OCR engine shows exactly these characters. Only case, spaces and separators are ignored, no look-alike letters."""
    if FIELD_TYPE[name] == "amount":
        return any(normalise(name, s.text) == normalise(name, value) for s in find_spots(name, segs))
    def plain(t): return re.sub(r"[\s\-‐-―/.,:]", "", t).casefold()
    want = plain(value or "")
    if not want:
        return False
    if name.endswith("gstin"):                          # the whole run of characters, so that a longer GSTIN is not a match
        return any(re.search(r"(?<![a-z0-9])" + r"[\s\-]*".join(want) + r"(?![a-z0-9])", s.text.casefold()) for s in segs)
    return any(want in plain(s.text) for s in segs)


def _visible(name: str, value: str, segs: Sequence[Seg], known: str) -> bool:
    """Something stands here that can only be this value, misread in a few characters. `known`: what Read B shows on the page.
    A text that is exactly another known value is that one, however similar."""
    kind = FIELD_TYPE[name]
    if kind == "words":
        want, seen = _plain_words(value), [_plain_words(s.text) for s in [*find_spots(name, segs), *segs]]
        return any(len(t) >= 6 and SequenceMatcher(None, want, t, autojunk=False).ratio() >= 0.55 or len(t) >= 12 and t in want for t in seen)
    if kind == "amount":
        want = re.sub(r"\D", "", value)
        if parse_amount(value) == 0:
            return any(re.search(r"(?<![\d.,])0(\.\s?0+)?(?![\d.,])", s.text) for s in segs)
        seen, enough = [re.sub(r"\D", "", m[0].replace("|", "1")) for s in segs for m in re.finditer(r"[\d|][\d.,/| ]*", ascii_digits(s.text))], 0.8 if len(want) >= 5 else 1.0
        return any(want == t or len(want) >= 5 and want in t or t not in known and (_window(want, t) >= enough or _same_shape(want, t)) for t in seen)
    want = re.sub(r"\W", "", value).casefold().translate(_ALIKE)
    known = known.translate(_ALIKE).replace(want, "")
    return any(_window(want, t) >= 0.6 and (want in t or not any(t[i:i + 12] in known for i in range(max(1, len(t) - 11)))) for s in segs
               if len(t := re.sub(r"[^A-Za-z0-9]", "", s.text).casefold().translate(_ALIKE)) >= 10)


def _same_shape(want: str, text: str) -> bool:
    """Faint print turns 207,323.00 into 267,323.88: as many digits, and those that differ look alike."""
    differ = [{a, b} for a, b in zip(want, text) if a != b]
    return len(want) == len(text) >= 5 and len(differ) <= len(want) / 2 and all(d <= set("03689") or d <= set("17") or d <= set("56") or d <= set("14") for d in differ)


def _window(want: str, text: str) -> float:
    """How much of `want` the best piece of the same length shares with it."""
    if want in text:
        return 1.0
    return max((SequenceMatcher(None, want, text[i:i + len(want)], autojunk=False).ratio() for i in range(max(1, len(text) - len(want) + 1))), default=0.0)


def _plain_words(text: str) -> str:
    return re.sub(r"[\W\d_]", "", _LABELLED.sub("", text)).casefold()


_LABELLED = re.compile(r"\W*in\s*words\W*|\b(rupees?|inr|only)\b", re.I)


def _fragment(name: str, value: str, text: str) -> bool:
    """One line of our own amount in words, when the OCR engine did not join a wrapped line."""
    ours, theirs = (" ".join(re.findall(r"[^\W\d_]+", re.sub(r"\W*in\s*words\W*", " ", t.casefold()))) for t in (value, text))
    return FIELD_TYPE[name] == "words" and bool(theirs) and theirs != ours and f" {theirs} " in f" {ours} "


def _rupee(text: str, value: str) -> bool:
    """A rupee sign or "Rs" stands directly before this amount."""
    figure = re.search(r"\d[\d,.]*", value)
    return bool(figure and re.search(r"(₹|\bRs\.?|\bINR)\s*" + re.escape(figure[0]), text, re.I))


_ALIKE = str.maketrans("oiljszb", "0111528")


def _covered(lines: list[str], hidden: list[str]) -> bool:
    """Every instruction line the second read shows was also found on the page, so that it can be painted over."""
    def plain(t): return re.sub(r"\W", "", t).casefold().translate(_ALIKE)
    have = plain("".join(hidden))
    def share(t): return sum(m.size for m in SequenceMatcher(None, t, have, autojunk=False).get_matching_blocks() if m.size > 2) / len(t)
    return all(share(t) >= 0.7 for t in map(plain, lines) if t)


def _other_reading(e: Evidence) -> str | None:
    """What Read B shows for this field: our value if it is at the right label, else what is there instead."""
    if e.spot and (e.score == OWN or not e.rivals):
        return e.spot.text
    return e.rivals[0].text if e.rivals else e.near.text if e.near else None


_KIND_LABEL = {"seller": "supplier", "none": "no label", None: "no label", "other_no": "another number", "other_date": "another date",
               "lesser_total": "a total before the grand total"}


def _competing(name: str, in_text: Evidence, on_page: Evidence | None) -> list[str]:
    """Other values a reader could confuse with this one, with the label they sit next to."""
    spots = list(in_text.rivals) + ([s for s in on_page.rivals if not in_text.spot or not _close(in_text.spot.text, s.norm)] if on_page else [])
    if FIELD_TYPE[name] in ("gstin", "id", "date"):
        spots += in_text.others
    seen, out = {normalise(name, in_text.spot.text)} if in_text.spot else set(), []
    for s in spots:
        if s.norm not in seen:
            seen.add(s.norm)
            out.append(f"{s.text} ({_KIND_LABEL.get(s.label, str(s.label).replace('_', ' '))})")
    return out[:5]


def _doubts(s: dict, in_text: Evidence, on_page: Evidence | None, rules, name: str) -> list[str]:
    out = []
    if in_text.score == OTHER and in_text.spot:
        out.append(f"This value is printed next to another label ({str(in_text.spot.label).replace('_', ' ')}).")
    elif in_text.spot is None and not in_text.conflict:
        out.append("A second reading of the page did not find this value.")
    if on_page is not None:
        if on_page.spot is None:
            out.append("We could not find this value on the page.")
        elif on_page.score == OTHER and in_text.score != OTHER:
            out.append("On the page, this value sits next to another label.")
    if not isnan(s["lp_min"]) and s["lp_min"] < log(0.7):
        out.append("Patram was unsure about at least one character.")
    if s["clarity"] < 0.25:
        out.append("The print is faint or blurred here.")
    out += [r.detail for r in rules if r.outcome is RuleOutcome.FAIL and not r.hard and name in r.fields]
    return out


# ---------------------------------------------------------------------------------------------- command line
def build_reader(model: str | None, cache: str, jobs: str | None = None, device: str = "cpu") -> Reader:
    from .reader import CachingReader, ReplayReader
    if model is None:
        return ReplayReader(cache, jobs=jobs)
    from .reader.local import LocalReader
    return CachingReader(LocalReader(model, device=device), cache)


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json
    import sys
    from dataclasses import asdict
    from pathlib import Path

    from PIL import Image as Images

    from .signals.witness import TesseractWitness

    ap = argparse.ArgumentParser(prog="python -m pakka.pipeline", description="Check one bill and print the result as JSON.")
    ap.add_argument("image", type=Path)
    ap.add_argument("--model", help="folder with the Patram 1.5 weights; without it only cached answers are used")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--jobs", help="queue missing model calls here")
    ap.add_argument("--policy", help="a policy file; default: pakka/trust/policy.json if present, else hand-set weights")
    args = ap.parse_args(argv)
    shipped = Path(__file__).parent / "trust" / "policy.json"
    policy = Policy.load(args.policy, "gst") if args.policy else Policy.load(shipped, "gst") if shipped.exists() else default_policy()
    pipe = Pipeline(build_reader(args.model, args.cache, args.jobs, args.device), TesseractWitness(Path(args.cache) / "witness"), policy)
    try:
        doc = pipe.run(Images.open(args.image), args.image.stem)
    except MissingGeneration as e:
        print(f"No cached answer for this image: {e}\nGive --model to ask Patram directly.", file=sys.stderr)
        return 2
    out = asdict(doc) | {"policy": policy.note}
    text = json.dumps(out, ensure_ascii=False, indent=2, default=str)
    print(re.sub(r"\bNaN\b", "null", text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
