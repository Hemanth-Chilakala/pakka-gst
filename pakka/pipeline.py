"""Pakka for GST bills: read twice, check, look again where in doubt, decide.

    pipe = Pipeline(reader, witness=TesseractWitness("cache/witness"), policy=Policy.load("policy.json"))
    doc  = pipe.run(image, "bill-1")            # DocResult: accept / review / abstain per field
    raw  = pipe.examine(image, "bill-1")        # raw readings and signals (FieldRow), no decision: for fitting

Patram does all the reading. Nothing here changes a reading except one measured step: another reading of Patram
(the second one or the crop) replaces a value when a check digit, a sum or the amount in words confirms it, an OCR engine
shows exactly it at the right label, and neither holds for the first (`Config.adopt_crop`). Otherwise it is a suggestion.
`read_a`, `read_b`, `read_crop` and `status_before_crop` keep every step visible.

Safety does not rest on the weights of the trust model. Each `View.blocks` entry is a veto that no score can outvote:
    output      cut off, not valid JSON, the field given twice, or marked unclear
    belief      no usable token probabilities
    checks      a rule failed, after looking for the one amount that was misread
    against     another value is shown at the label, or the page shows this one with a sign, currency or unit, or not at all
    document    the page is no purchase bill, or several
    crop        a closer look was needed and is missing, or gave another value
    proof       no positive proof, see pakka/trust/proof.py. Only the GATE version goes by it; for SIGNAL it is a signal
    rules, agreement    the plain forms of `checks` and `against`. Only the baselines go by them
    injection   the page talks to software, and masking plus fresh evidence did not settle this field

Command line:  python -m pakka.pipeline bill.png --model ~/models/Patram1.5-7B
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, fields, replace
from datetime import date
from functools import cached_property
from itertools import combinations, product
from math import isnan, log, nan
from typing import Sequence

from PIL.Image import Image

from .prompts import CROP_TOKENS, LOWER_TOKENS, READ_A, READ_A_TOKENS, READ_B, READ_B_TOKENS, crop_question
from .reader.views import lower_part
from .rules import Adjustment, RuleResult, blame, blocked, clean_gstin, format_ok, gstin_ok, parse_amount, parse_amount_words, parse_state, passes, run_rules, state_in
from .signals.closed import SURE, around, marked, page_says, without_time
from .signals.block import contradictions, misread, no_figure, numbers, pulled_apart, rate_against, reconcile, unheard
from .signals.beliefs import JsonValue, belief, field_matches, is_abstention, json_values, log_odds
from .signals.compare import close, covered, fragment, garbled, overlaps, printed, real_rivals, rupee
from .signals.context import rule_context
from .signals.crop import crop_box, cut
from .signals.document import other_document, second_document, squeezed, strangers
from .signals.evidence import OTHER, OWN, UNLABELLED, Evidence, Spot, evidence, find_spots, in_address, label_box
from .signals.injection import instruction_like, locate, touched
from .signals.layout import Page, Seg, finished_part, level, segments_from_transcript, segments_from_words, tilt
from .signals.party import edits, link, other_firm, seller_name
from .signals.normalise import FIELD_TYPE, look_alike, normalise, same
from .signals.prints import Source, another_gstin, confirmed, glued, in_print, longer, joined, lost_digits, names_the_supply, not_the_supplier, placed, rate_conflict, restated, round_offs
from .signals.quality import clarity
from .signals.suggest import suggest
from .signals.upright import turn_back, turn_needed, turned
from .signals.witness import Witness
from .trust import Facts, FieldRow, Policy, Proof, View, default_policy, prove
from .types import GST_FIELDS, DocResult, Generation, MissingGeneration, Reader, RuleOutcome

TOPK = 5
AMOUNT_FIELDS = ("taxable_value", "cgst", "sgst", "igst", "total")
TAXES = AMOUNT_FIELDS[1:4]
SUM_FIELDS = {*AMOUNT_FIELDS, "amount_in_words"}
MIN_SIDE = 64                          # pixels; a smaller image holds no readable bill
WELL_READ = 0.5                        # the OCR engines find this share of the other values: then one that they do not find is not there
REFERENCE_DATE = date(2026, 12, 31)     # fixed, so that the benchmark gives the same answer on any day


@dataclass(frozen=True)
class Config:
    """Fixed choices. `doubt_*` decide which fields get a crop re-read, so changing them changes which calls are made."""
    crop: bool = True               # look again at doubtful fields
    turn: bool = True               # turn a page upright first when it clearly lies on its side or upside down
    lower_share: float = 0.35       # when Read B was cut off, read this lower part of the page once more (docs/notes/prompts.md); 0: never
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


def setup_of(config: Config, engines: Sequence) -> dict:
    """Everything beside the policy that decides what is accepted, as plain data. It is stored in the policy (`Policy.setup`).

    `today` is not part of it: a real bill has to be checked against the real day."""
    return {**{f.name: getattr(config, f.name) for f in fields(config) if f.name != "today"}, "engines": [type(w).__name__ for w in engines]}


def config_from(setup: dict | None, **changes) -> Config:
    """The configuration that a policy was measured with."""
    known = {f.name for f in fields(Config)}
    return Config(**{k: v for k, v in (setup or {}).items() if k in known} | changes)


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
        self.reader, self.config = reader, config
        self.witnesses = tuple(w for w in (witness if isinstance(witness, (list, tuple)) else [witness]) if w is not None)
        self.policy = (policy or default_policy()).check("gst").under(setup_of(config, self.witnesses))

    def run(self, image: Image, doc_id: str = "document") -> DocResult:
        raw = self.examine(image, doc_id)
        certified = self.policy.certified and not {"ocr_missing", "image_too_small"} & set(raw.flags)
        return DocResult(doc_id, [self.policy.decide(r) for r in raw.rows], raw.flags, raw.calls, raw.tokens, raw.seconds, certified)

    def examine(self, image: Image, doc_id: str = "document", cluster: str | None = None) -> DocRows:
        """All readings and raw signals. Decides nothing and knows no truth."""
        if min(image.size) < MIN_SIDE:
            return _too_small(doc_id, cluster)
        page = image.convert("RGB")
        turn = turn_needed(page, self.witnesses[0]) if self.config.turn and self.witnesses else 0
        page = turned(page, turn)
        a, b = ask_all(self.reader, [([page], READ_A, READ_A_TOKENS), ([page], READ_B, READ_B_TOKENS)])
        sheet = _Sheet(self, page, a, b)
        rows = [sheet.first_look(name, doc_id, cluster) for name in GST_FIELDS]
        replies, below = {}, []
        if self.config.crop:
            todo = [r for r in rows if r.doubtful]
            lower = [([lower_part(page, self.config.lower_share)], READ_B, LOWER_TOKENS)] if b.truncated and self.config.lower_share else []
            answers = ask_all(self.reader, [([sheet.crop(r.name)], crop_question(r.name), CROP_TOKENS) for r in todo] + lower)
            replies, below = {r.name: g for r, g in zip(todo, answers)}, answers[len(todo):]
            sheet.read_below(*below)
        sheet.second_look(rows, replies)
        if turn:                                        # the person sees the page as it came in, so the boxes go back there
            sheet.flags.append(f"page_turned_{turn}")
            for r in rows:
                r.box = turn_back(r.box, turn, image.size) if r.box else None
        used = [a, b, *replies.values(), *below]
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
        self.tilt = tilt(found[0][1]) if found else 0.0
        plain = segments_from_words(found[0][1]) if found else []          # the first engine's page as it is: it aims the crops and serves the baseline
        pages = [segments_from_words(level(words, self.tilt)) if self.tilt else plain if not i else segments_from_words(words) for i, (_, words) in enumerate(found)]
        # What the page is as a whole: Read B says so, or every OCR engine does. One engine alone has too often read a word wrongly.
        # An engine that found no words, or few beside the other one, has not read the page and has no say.
        size = [sum(len(s.text) for s in p) for p in pages]
        voters = [p for p, n in zip(pages, size) if n and n >= max(size) / 2]
        every = [other_document(p, text_segs) for p in voters]
        kind = next((k for p in pages or [[]] if (k := other_document(text_segs, p))), None) or (every[0] if every and all(every) else None)
        if kind:
            self.flags.append("not_a_purchase_bill")
            self.notice = f"The page says that it is {kind if kind.startswith('some') else ('an ' if kind[0] in 'aeiou' else 'a ') + kind}. Only purchase bills are exported."
        elif second_document(text_segs) or voters and all(second_document(p, self.cfg.witness_sure) for p in voters):
            self.flags.append("several_documents")
            self.notice = "The page seems to show more than one bill, so it is not certain which one a value belongs to."
        elif not text_segs and not voters:
            self.flags.append("no_second_source")
            self.notice = "Neither a second reading nor the OCR found any text on this page, so nothing confirms a value."
        self.injected: list[Seg] = []
        self.masked = True                              # every instruction line can be painted over in a crop
        if self.cfg.defend:
            bad_b = instruction_like(text_segs)
            self.injected = [text_segs[i] for i in bad_b]
            def lines_of(page_segs):
                bad_w = instruction_like(page_segs)
                for i in bad_b:
                    bad_w |= locate(text_segs[i].text, page_segs)
                return [page_segs[i] for i in bad_w], [s for i, s in enumerate(page_segs) if i not in bad_w]

            first_lines, plain = lines_of(plain)
            for k, page_segs in enumerate(pages):
                lines, pages[k] = lines_of(page_segs)
                if not k:                               # only the first engine decides what a crop hides
                    lines = first_lines
                    self.hide = [s.box for s in lines]
                    self.masked = covered([s.text for s in self.injected], [s.text for s in lines])
                elif any(not any(overlaps(self.on_paper(s.box), b) for b in self.hide) for s in lines):
                    self.masked = False
                self.injected += lines
            if bad_b and not pages:
                self.masked = covered([s.text for s in self.injected], [])
            text_segs = [s for i, s in enumerate(text_segs) if i not in bad_b]
        if self.injected:
            self.flags.append("instruction_like_text")
        self.plain = [Page(plain)] if pages else []
        self.text_segs, self.pages = Page(text_segs), [Page(p) for p in pages if p]        # one list of text pieces per OCR engine that found any
        # One record per independent look at the page. It is never changed: corrections and repairs are kept in `values` and `odd`.
        self.sources = (Source("read_b", self.text_segs, False), *(Source(f"engine_{i}", p, True) for i, p in enumerate(self.pages)))
        if not pages:
            self.flags.append("no_witness")
        if len(pages) < len(pipe.witnesses):            # an engine that could not run: the page is not examined as it was in the measurement
            self.flags.append("ocr_missing")
        self.complete = not b.truncated and bool(text_segs)
        self.context = rule_context(text_segs) if self.complete else None      # what Read B says between the amounts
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
        self.first = dict(self.values)
        # The rules as the baseline applies them: the first reading, Read B and the first engine, and no correction. Pakka's own are `checks`.
        self.rules = run_rules(self.values, self.context, self.cfg.today)
        self.rules_odd = self.odd_ones() if self.complete else {}       # amounts that only the first reading has
        if self.rules_odd:
            self.rules = run_rules({**self.values, **self.rules_odd}, self.context, self.cfg.today)
        self.aims: dict[str, tuple[int, int, int, int]] = {}      # where to look again, per field
        self.prints: dict[str, dict[str, str]] = {}
        self.said: dict[tuple[str, str], str | None] = {}
        self.places: dict[tuple[str, str], bool] = {}
        self.found: dict[tuple[str, str | None], tuple[Evidence, Evidence | None]] = {}
        self.blocks: dict[tuple, str | None] = {}
        self.cuts: dict[tuple, Image] = {}
        self.looks: dict[str, list[Page]] = {}                    # what each OCR engine sees in that enlarged part
        self.below: Page | None = None                            # the lower part of the page, read once more because Read B was cut off
        self.asked: dict[str, set[str]] = {}                      # vetoes that ask for a closer look; the others are only a decision
        self.crops: dict[str, str] = {}                           # what a closer look gave, where it says something about this field
        self.work_out(self.first)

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
                if self.values[n] is not None and any(evidence(n, self.values[n], p).score == OWN for p in self.plain):
                    return {}
                other[n] = list(shown.values()) or [None]
        single = [{n: text} for n, texts in other.items() for text in texts]
        for ways in (single, [dict(zip(other, pick)) for pick in product(*other.values())] if 2 <= len(other) <= 4 else []):
            if fit := [w for w in ways if closes({**self.values, **w})]:
                return fit[0] if len(fit) == 1 else {}
        return {}

    # ------------------------------------------------------------------------------------------ Pakka's own checks
    def on_paper(self, box):
        """A box of the levelled page, back where it is on the image."""
        shift = self.tilt * (box[0] + box[2]) / 2
        return (box[0], box[1] + shift, box[2], box[3] + shift)

    def work_out(self, values: dict[str, str | None]) -> None:
        """Take these values as the state of the bill: apply the rules, and when a sum fails look for the one amount that was misread."""
        self.values, self.odd = dict(values), {}
        self._forget()
        self.checks = self.check(self.values)
        if self.odd_amounts():
            self.values.update(self.odd)
            self._forget()
            self.checks = self.check(self.values)

    def _forget(self) -> None:
        self.blocks.clear()
        for name in ("left_out", "words_shown", "slipped", "print_checks"):
            self.__dict__.pop(name, None)

    def check(self, values) -> list[RuleResult]:
        """The rules of the bill. When Read B was cut off, nobody looked for the printed rates; then a tax without a rate is no question if the sum works."""
        rules = run_rules(values, self.paper, self.cfg.today)
        if self.context and any(r.rule == "parts_sum" and r.outcome is not RuleOutcome.PASS for r in rules):
            # The round-off line may be misread, or a transcript that lists the labels first gives it the figure of another row. The sum is
            # right without it when the total is the sum rounded to the rupee. A round-off that an OCR engine shows too is printed like that.
            other = run_rules(values, replace(self.paper, adjustments=tuple(a for a in self.paper.adjustments if a.kind != "round_off" or abs(a.amount) in self.round_offs)), self.cfg.today)
            rules = other if any(r.rule == "parts_sum" and r.outcome is RuleOutcome.PASS for r in other) else rules
        works = self.context is None and any(r.rule == "parts_sum" and r.outcome is RuleOutcome.PASS for r in rules)
        return [replace(r, unresolved=False) if works and r.rule == "taxable_x_rate" else r for r in rules]

    @cached_property
    def paper(self):
        """What stands between the amounts of the bill: as Read B says, and each charge or discount that only an OCR engine shows. A line that
        Patram overlooked twice is still printed, so it counts in every sum, before a sum corrects or proves anything."""
        if self.context is None:
            return None
        more = {}
        for p in self.pages:
            base = min((s.seg.box[1] for s in evidence("taxable_value", self.first["taxable_value"], p).spots if s.score == OWN), default=None)
            for kind, amount, explicit, y in unheard(self.text_segs, p, self.cfg.line_sure):
                more.setdefault((kind, amount), Adjustment(amount, kind, None if base is None else y[0] > base, explicit=explicit))
        # What is printed after the taxable value belongs in the sum, with or without the word "Add".
        every = tuple(replace(a, explicit=a.explicit or bool(a.outside) and a.kind in ("charge", "discount")) for a in (*self.context.adjustments, *more.values()))
        return replace(self.context, adjustments=every)

    @cached_property
    def round_offs(self) -> frozenset:
        return frozenset(abs(v) for p in self.pages for v in round_offs(p))

    def stands(self, name: str, value: str | None) -> bool:
        """This amount is really printed at its own label: an OCR engine shows it there, and no two sources show another one. When only
        Read B has another one, it may have put a printed mistake right. A tax is never negative: that is the round-off."""
        if value is None or name in TAXES and (parse_amount(value) or 0) < 0:
            return False
        if self.confirmed(name).keys() == {normalise(name, value)}:
            return True
        return any(evidence(name, value, p).score == OWN for p in self.pages) and self.against(name, value, alone=False)[0] is None

    def odd_amounts(self) -> bool:
        """When a sum fails: find the amount that was misread, so that only that one is held. True when there is exactly one way.

        Another reading of an amount comes from Read B or from the closer look. What only an OCR engine shows frees nothing: it is a reason to
        look again. A tax that nobody else shows may also be none at all. The words can point at a misread total, and the sum at misread words, but
        what Patram reads twice alike at its label is no misreading unless an engine shows the other version. An
        amount that stands on the page stays as it is: then the bill itself is printed wrong, and nothing is settled."""
        doubt = SUM_FIELDS & blocked(self.checks).keys()
        if not doubt:
            return False
        options: dict[str, dict] = {}
        for n in SUM_FIELDS:
            value = self.values[n]
            if self.stands(n, value):
                continue
            ways = {}
            for text in self.other_readings(n, value):
                ways.setdefault(_figure(n, text), text)
            agreed = value is not None and any(evidence(n, value, s.segs).score == OWN for s in self.sources if not s.ocr)      # read twice, so no misreading
            if value is not None and n in TAXES and not agreed:
                ways.setdefault(0, None)
            elif value is not None and n == "amount_in_words" and (not agreed or self.total_in_words):
                ways.setdefault("other words", None)
            elif n == "total" and (said := _figure("amount_in_words", self.values["amount_in_words"])) is not None and (
                    not agreed or any(in_print("total", f"{said}", p, self.first) for p in self.pages)):
                ways.setdefault(said, f"{said}")
            ways.pop(_figure(n, value), None)
            ways.pop(None, None)
            if value is not None and same(n, self.crops.get(n), value) and not (n in TAXES and abs(parse_amount(value) or 0) in self.round_offs):
                # Read alike on a closer look: only what every engine shows stands against that. (A tax that is printed as the round-off is that.)
                ways = {k: t for k, t in ways.items() if (n != "amount_in_words" and self.print_backs(n, None) if t is None else
                                                          bool(self.pages) and all(evidence(n, t, p).score == OWN for p in self.pages))}
            if ways:
                options[n] = list(ways.values())
        for size in (1, 2, 3):
            if size > 1:                                # Read A puts a whole tax into the wrong row, and then two or three amounts are wrong by one mistake.
                options = {n: kept for n, ways in options.items() if (kept := [t for t in ways if self.print_backs(n, t)])}      # But each has to be printed there
            fits = [dict(zip(names, pick)) for names in combinations(options, size) for pick in product(*(options[n] for n in names)) if self.closes(dict(zip(names, pick)))]
            if fits:
                self.odd = fits[0] if len(fits) == 1 else {}
                return bool(self.odd)
        return False

    def print_backs(self, name: str, text: str | None) -> bool:
        """The page shows this amount at the label of this field, or, for none at all, no source shows one there."""
        if text is None:
            return self.complete and not any(re.search(r"[1-9]", r.norm) for s in self.sources for r in s.at(name))
        return any(printed(name, text, p) and evidence(name, text, p).score == OWN for p in self.pages)

    def closes(self, change: dict[str, str | None]) -> bool:
        """With these amounts every rule about the sums holds, and Read B, if complete, has no amount line that does not fit."""
        values = {**self.values, **change}
        rules = self.check(values)
        if any(v is not None and n not in change and self.against(n, v)[0] for n in AMOUNT_FIELDS for v in [values[n]]):
            return False                                # an amount that is contradicted at its own label closes no sum
        rules = [r for r in rules if r.rule != "lines_sum"]        # it is about the taxable value alone, and holds that one
        return not SUM_FIELDS & blocked(rules).keys() and any(r.rule == "parts_sum" and r.outcome is RuleOutcome.PASS for r in rules) \
            and (self.context is None or reconcile(values, self.text_segs, self.context.reverse_charge) is None)

    def other_readings(self, name: str, value: str | None, engines: bool = False) -> list[str]:
        """What else is read at this field's label: by Read B, by the closer look and, if asked, by an OCR engine that is sure."""
        in_text = self.find(name, value)[0]
        out = [r.text for r in in_text.rivals] if in_text.score < OWN else []
        if not out and in_text.spot is None and in_text.near is not None and not in_text.partial and FIELD_TYPE[name] in ("gstin", "name"):
            out = [in_text.near.text]                   # Read B shows nearly the same characters, but no label settles whose they are
        if name in self.crops:
            out.append(self.crops[name])
        if engines:
            for p in self.pages:
                e = evidence(name, value, p)
                out += [r.text for r in (self.sure_others(name, value, e) if value else e.rivals) if r.conf >= self.cfg.witness_sure]
        return [t for t in out if not same(name, t, value)]

    def against(self, name: str, value: str, alone: bool = True) -> tuple[str | None, float]:
        """(why this value is contradicted, how many sources show another one at its label).

        One OCR engine that sees something else has often misread the place. Another value counts as a contradiction when an engine shows it
        and a second source does too: the other engine, Read B or the closer look. Or when no engine shows ours. With fewer than
        two engines there is nobody to outvote it, so there the word of one engine or of Read B is enough. `alone=False`: never the word of Read B alone."""
        in_text = self.find(name, value)[0]
        seen = [evidence(name, value, p, name in self.touched) for p in self.pages]
        said: dict[str, dict] = {}
        for i, e in enumerate(seen):
            for r in self.sure_others(name, value, e):
                if not garbled(name, value, r):
                    said.setdefault(r.norm, {})[i] = r.text
        if FIELD_TYPE[name] != "name" and not any(e.spot is not None and e.slip is None for e in seen):        # what every engine shows alike, and never ours, is no slip of one engine
            for norm in set.intersection(*({r.norm for r in e.rivals if not fragment(name, value, r.text)} for e in seen)) if len(seen) > 1 else ():
                for i, e in enumerate(seen):
                    said.setdefault(norm, {})[i] = next(r.text for r in e.rivals if r.norm == norm)
        for r in in_text.rivals:
            said.setdefault(r.norm, {})["b"] = r.text
        if (crop := self.crops.get(name)) and not same(name, crop, value):
            said.setdefault(normalise(name, crop), {})["crop"] = crop
        shown = any(e.spot is not None and e.score >= UNLABELLED for e in seen)
        why = None
        for who in said.values():
            engines = [w for w in who if isinstance(w, int)]
            text = next(iter(who.values()))
            if engines and (len(who) > 1 or not shown) or len(self.pages) < 2 and (engines or alone and "b" in who):
                why = why or (f"Two values stand at this label: '{value}' and '{text}'." if shown else f"The page seems to show '{text}' at this label." if engines
                              else f"Two readings disagree: '{value}' and '{text}'.")
        if FIELD_TYPE[name] == "gstin" and not any(e.score == OWN for e in (in_text, *seen)) and any(e.score == OTHER and e.spot for e in (in_text, *seen)):
            why = why or "This GSTIN stands under the other party's heading."
        return why, float(len({w for who in said.values() for w in who}))

    def denied(self, name: str, value: str) -> str | None:
        """What the page prints that this value leaves out or changes. Unlike text that is merely not understood, this speaks against the value:
        a minus, "Cr" or another currency at the figure, a page in another currency, unit or date order, a longer value of which this is a part,
        a place under another field's label in every source that shows it, or no place at all: Read B is complete and neither it nor any OCR
        engine has this value. On the fit pages 14 of 15 such values were wrong."""
        kind, in_text = FIELD_TYPE[name], self.find(name, value)[0]
        seen = [evidence(name, value, p, name in self.touched) for p in self.pages]
        if kind == "amount" or kind == "date" and not re.search(r"[^\W\d]", value):
            says = [page_says(kind, p) for p in self.pages]
            if rest := page_says(kind, self.text_segs) or (says[0] if says and all(says) else None):
                return f"The page says '{rest}'."
        if kind == "amount":
            signs = [marked(s, self.text_segs) for s in in_text.spots if s.score == OWN]
            there = [marked(e.spot, p) for e, p in zip(seen, self.pages) if e.spot is not None]      # OCR sees specks as dashes, so every engine that has the figure must show it
            if rest := next(filter(None, signs), None) or (there[0] if there and all(there) else None) or self.other_sign(name, value):
                return f"This amount is printed with '{rest}'."
        if in_text.partial and any(e.partial for e in seen):
            return f"The page shows more than this: '{in_text.near.text}'."
        shown = [e for e in (in_text, *seen) if e.spot is not None]
        if len(shown) > 1 and all(e.score == OTHER for e in shown):
            return f"This value is printed next to another label ({str(shown[0].spot.label).replace('_', ' ')})."
        return "Neither a second reading nor the OCR shows this value on the page." if self.complete and seen and not shown else None

    # ------------------------------------------------------------------------------------------ what the page prints, whatever Read A says
    def confirmed(self, name: str) -> dict[str, str]:
        """{parsed value: text}: what is printed at this label, by two independent sources."""
        if name not in self.prints:
            self.prints[name] = confirmed(name, self.sources, self.first)
        return self.prints[name]

    @cached_property
    def print_checks(self) -> dict[str, str]:
        """{field: reason} for every part of a contradiction that is printed on the page itself.

        The rules are applied to what the page prints: where two sources agree on what stands at a label, that takes the place of the first
        reading, also where the first reading left the field out. And the printed tax rate has to give the tax."""
        printed_values = dict(self.values)
        gstins = {"supplier_gstin": "buyer_gstin", "buyer_gstin": "supplier_gstin"}
        for n in GST_FIELDS:
            text = next(iter(shown.values())) if len(shown := self.confirmed(n)) == 1 else None
            if text and n in gstins and same(n, text, self.values[gstins[n]]):
                continue                                # the one GSTIN that is printed, of a party that no source could settle
            if n in gstins and gstin_ok(self.values[n]) and not gstin_ok(text):
                continue                                # a misread print of ours; when every engine shows it, `against` holds ours
            if text and self.values[n] and any(evidence(n, self.values[n], p).score == OWN for p in self.pages):
                continue                                # both stand at this label, so ours is printed too: that is a question for `against`
            if text and not same(n, text, self.values[n]) and not (self.values[n] and fragment(n, self.values[n], text) or lost_digits(self.values[n], text)):
                printed_values[n] = text
        out = {n: r[0] for n, r in blocked(self.check(printed_values)).items()} if printed_values != self.values else {}
        taxed = {n: v if v is not None else printed_values[n] for n, v in self.values.items()}
        for tax, line in rate_conflict(taxed, self.sources, self.paper.adjustments if self.paper else (), self.cfg.line_sure).items():
            for n in ("taxable_value", tax, "total"):
                out.setdefault(n, f"The printed rate does not give the tax: '{line.strip()[:60]}'.")
        return out

    def in_place(self, name: str, value: str) -> bool:
        """An OCR engine shows this value where it can belong to this field."""
        if (name, value) not in self.places:
            self.places[name, value] = any(placed(name, value, p, self.text_flat, self.first) for p in self.pages)
        return self.places[name, value]

    def well_read(self, name: str) -> bool:
        """The engines find most of the other values of this page."""
        others = [self.in_place(n, v) for n, v in self.first.items() if n != name and v is not None]
        return bool(self.pages) and len(others) > 1 and sum(others) >= WELL_READ * len(others)

    def nowhere(self, name: str, value: str) -> bool:
        """No engine shows this value where it could belong to this field, on a page that they read well."""
        return self.well_read(name) and not self.in_place(name, value)

    def speaks_against(self, name: str, value: str) -> str | None:
        """The checks that ask for no closer look: the page itself settles them."""
        if (name, value) not in self.said:
            self.said[name, value] = self._speaks_against(name, value)
        return self.said[name, value]

    def _speaks_against(self, name: str, value: str) -> str | None:
        if FIELD_TYPE[name] == "amount" and (rest := next((m for e, p in ((evidence(name, value, p), p) for p in self.pages) for s in e.spots if s.score == OWN
                                                           and (m := marked(s, p)) and re.search(r"[A-Za-z]{2}|[$€£¥]", m)), None)):
            return f"This amount is printed with '{rest}'."
        if FIELD_TYPE[name] == "amount" and (rest := next(filter(None, (glued(value, p) for p in self.pages)), None)):
            return f"This amount is printed with '{rest}'."
        for s in self.sources:
            if other := next((r for r in restated(name, s.segs) if r.conf >= self.cfg.line_sure and r.norm != normalise(name, value)), None):
                return f"The page corrects this value itself: '{other.seg.text.strip()[:60]}'."
        if name == "place_of_supply":
            if not any(evidence(name, value, s.segs).score == OWN for s in self.sources):
                return "Nothing on the page calls this the place of supply. A state in an address, or where the goods go, is not one."
            if self.well_read(name) and not any(evidence(name, value, p).score == OWN or names_the_supply(p) for p in self.pages):
                return "Only Patram sees a place of supply here. The OCR reads this page well and finds no such label."
        if FIELD_TYPE[name] in ("id", "date") and not any(evidence(name, value, s.segs).score == OWN for s in self.sources):
            return "Nothing on the page says that this is the " + ("invoice number." if name == "invoice_no" else "invoice date.")
        if FIELD_TYPE[name] == "id" and self.pages and all(evidence(name, value, p).spot is None for p in self.pages) and (whole := next(filter(None, (longer(value, p) for p in self.pages)), None)):
            return f"The page shows more than this: '{whole}'."
        if name == "supplier_name" and (seen := [x for p in self.pages if (x := not_the_supplier(value, self.values["supplier_gstin"], p)) is not None]) and all(seen):
            return "The page shows this name, but not as the supplier's."
        if FIELD_TYPE[name] == "gstin":
            seen = [evidence(name, value, p) for p in self.pages]
            if len(seen) > 1 and all(e.spot is None and e.near for e in seen) and len({normalise(name, e.near.text) for e in seen}) == 1:
                return f"Every OCR engine shows '{seen[0].near.text}' here."       # two engines do not misread it alike
            party = "buyer_gstin" if name == "supplier_gstin" else "supplier_gstin"
            if other := next(filter(None, (another_gstin(name, value, self.values[party], p, self.values["supplier_name"], self.cfg.line_sure) for p in self.pages)), None):
                return f"Another GSTIN stands in this party's block: '{other}'."
        if self.nowhere(name, value):
            return "The OCR finds the other values of this page, but not this one at a place where it could belong to this field."
        return None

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
            here = any(overlaps(r.value_box, s.value_box) for s in e.spots or (e.spot,))
            return r.conf >= self.cfg.witness_sure and (here or not any(overlaps(r.value_box, s.box) for s in pages[best]))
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
        if len(apart) != 1 or blocked(self.checks).keys() & set(AMOUNT_FIELDS) or not passes(self.checks, apart[0]):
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
            slip = n == self.slipped and (n not in self.crops or same(n, self.crops[n], self.values[n]))
            if (v := self.values[n]) is not None and (slip or not self.against(n, v)[0]) and not self.speaks_against(n, v):
                in_text, on_page = self.find(n, v)
                other = self.sure_others(n, v, on_page) if on_page else []
                if slip and on_page and on_page.spot and not other:      # the rest of the bill and the page itself say which digit is right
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
    def total_in_words(self) -> bool:
        """An OCR engine reads words that name the total as it was read."""
        total = parse_amount(self.values["total"])
        said = [parse_amount_words(s.text) for p in self.pages for s in find_spots("amount_in_words", p) if s.score == OWN]
        return total is not None and any(w is not None and abs(w - total) < 1 for w in said)

    @property
    def other_words(self) -> str | None:
        """Another amount in words that the OCR engine reads on the page."""
        total = parse_amount(self.values["total"])
        for s in (s for p in self.pages for s in find_spots("amount_in_words", p)):
            said = parse_amount_words(s.text)
            if s.score == OWN and s.conf >= self.cfg.line_sure and said is not None and total is not None and abs(said - total) >= 1 \
                    and not fragment("amount_in_words", self.values["amount_in_words"] or "", s.text):
                return s.text
        return None

    def view(self, name: str, value: str | None, tokens: dict | None = None) -> tuple[View, Evidence, Evidence | None]:
        span, kind = self.spans[name], FIELD_TYPE[name]
        in_text, on_page = self.find(name, value)
        tokens = tokens or (belief(self.a, span.start, span.end) if span else belief(self.a, 0, 0))
        where = next((self.on_paper(s.value_box) for s in (on_page and on_page.spot, on_page and on_page.near) if s), None)
        rival = bool(in_text.rivals) or bool(on_page and real_rivals(name, value, on_page))
        readable, checks, block = self.readable(name, in_text), self.checks, self.block
        if not readable and self.below is not None and name in SUM_FIELDS and (again := evidence(name, value, self.below)).score == OWN:
            in_text, readable, block = replace(again, rivals=in_text.rivals), True, reconcile(self.values, self.below)
        misread = name in self.odd and value == self.first[name]
        contradiction, against = self.against(name, value) if value is not None else (None, 0.0)
        contradiction = contradiction or (self.denied(name, value) if value is not None else None)
        engines = [evidence(name, value, p, name in self.touched) for p in self.pages]
        signals = dict(
            belief=log_odds(tokens["lp_min"]), agree=in_text.score if readable else 0.0,
            evidence=on_page.score if on_page else nan, both=min(e.score for e in engines) if len(engines) > 1 else nan,
            rivals=float(rival), against=against, rule_pass=float(passes(self.rules, name)), rule_fail=blame(self.rules).get(name, 0.0),
            check_pass=0.0 if misread else float(passes(checks, name)), check_fail=1.0 if misread else blame(checks).get(name, 0.0),
            crop_same=0.0, crop_diff=0.0, crop_changed=0.0, clarity=clarity(self.gray, where) if where else self.page_clarity,
            twins=look_alike(name, value), **tokens)
        view = View(value, signals, {}, {r.rule: r.outcome for r in checks if name in r.fields}, [])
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
        if hard := blocked(self.rules).get(name) or name in self.rules_odd and [_ODD]:
            blocks["rules"] = hard                      # this and "agreement" are what the baselines go by
        if apart := self.unlike(name, value, in_text, on_page):
            blocks["agreement"] = [apart]
        if hard := [_ODD] if misread else blocked(checks).get(name):
            blocks["checks"] = hard
        if contradiction:
            blocks["against"] = [contradiction]
        self.asked[name] = set(blocks)
        if name in self.print_checks:
            blocks.setdefault("checks", [self.print_checks[name]])
        if not contradiction and (contradiction := self.speaks_against(name, value)):
            blocks["against"] = [contradiction]
        if self.notice:
            blocks["document"] = [self.notice]
        if name in self.touched:
            hit = evidence(name, value, self.injected).spot is not None and in_text.spot is None
            blocks["injection"] = ["This value appears only in a line that gives instructions to software." if hit else
                                   "The page has a line that gives instructions to software about this field, so this needs a closer look."]
        if name not in self.aims:
            first = evidence(name, value, self.plain[0], name in self.touched) if self.plain else None      # a second engine moves no crop
            spot = first and (first.spot or first.near)
            label = label_box(name, self.plain[0]) if self.plain else None
            place = spot.box if spot else None
            if place and kind == "words" and value and fragment(name, value, spot.text):
                line = place[3] - place[1]              # one line of a wrapped amount in words: the others are above and below
                place = (place[0], place[1] - 2 * line, place[2], place[3] + 2 * line)
            self.aims[name] = crop_box(self.page.size, name, place, label)
        shown = self.closer(name, value, on_page) if readable and in_text.score == OWN and not in_text.rivals else on_page
        if name == "place_of_supply" and shown and shown.spot and shown.score < OWN and all(in_address(s, self.segs_of(name, shown.spots)) for s in shown.spots):
            shown = replace(shown, score=0.0, spot=None, spots=())
        sums = kind in ("amount", "words")
        facts = Facts(readable, in_text, shown, checks, self.left_out if kind == "amount" else (), self.around(name, value, in_text, shown), self.link(name, value, in_text),
                      self.words_shown, self.other_words if sums else None, block if sums else None, self.located if sums else frozenset(), notice=self.notice)
        proof = prove(name, facts)
        if proof.proven and not (on_page and on_page.slip) and (reason := next((blocks[k][0] for k in ("against", "checks") if k in blocks), None)):
            proof = Proof(False, reason)                # what is contradicted is not proven, whatever sum it fits
        if proof.proven and not self.printed(name, value, shown):       # the last question, because the answer may need a second look at the page
            proof = prove(name, replace(facts, printed=False))
        signals["proven"] = float(proof.proven)
        if not proof.proven:
            blocks["proof"] = [proof.missing]
        view.notes = [apart] * bool(apart and not contradiction) + _doubts(signals, in_text, on_page, checks, name)
        return view, in_text, on_page

    def unlike(self, name: str, value: str, in_text: Evidence, on_page: Evidence | None) -> str | None:
        """What in Read B does not go with this value."""
        kind = FIELD_TYPE[name]
        if in_text.conflict or in_text.partial:
            return f"Two readings disagree: '{value}' and '{(in_text.rivals[0] if in_text.conflict else in_text.near).text}'."
        if in_text.rivals:
            return f"Two values stand at this label: '{value}' and '{in_text.rivals[0].text}'."
        if kind == "name" and in_text.near is not None and in_text.score > 0.75 * OTHER:
            return f"Two readings disagree: '{value}' and '{in_text.near.text}'."
        if kind == "gstin" and in_text.score < OWN and (in_text.score == OTHER and in_text.spot or not on_page or on_page.score < OWN):
            return "We could not tell whether this GSTIN belongs to the supplier or the buyer."
        return None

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
        if shown is None or shown.spot is not None and FIELD_TYPE[name] != "amount":
            return shown is not None
        return self.in_place(name, value) or any(placed(name, value, p, self.text_flat, self.first) for p in self.second_sight(name))

    def second_sight(self, name: str) -> list[Page]:
        """What each OCR engine reads in the enlarged part of the page where this field stands."""
        if name not in self.looks:
            self.looks[name] = [Page(segments_from_words(look(self.crop(name)) or []) if look else []) for look in (getattr(w, "look", None) for w in self.engines)]
        return self.looks[name]

    def closer(self, name: str, value: str, on_page: Evidence | None) -> Evidence | None:
        """The OCR engine may look once more, at the enlarged part of the page, when it missed a number, date or place there.

        This can only complete a proof. It changes no signal and no veto, and so never decides which crops Patram reads again."""
        if on_page is None or on_page.spot or real_rivals(name, value, on_page) or FIELD_TYPE[name] not in ("id", "date", "state"):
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
            others = real_rivals(name, value, on_page)
        else:
            others = [r for r in on_page.rivals if r.conf >= self.cfg.witness_sure and not fragment(name, value, r.text)
                      and not (FIELD_TYPE[name] == "amount" and pulled_apart(r, value))]
        if FIELD_TYPE[name] == "amount":
            others = [r for r in others if not no_figure(r, value)]
        return ([on_page.slip] if on_page.slip else []) + others

    def first_look(self, name: str, doc_id: str, cluster: str | None) -> FieldRow:
        span, value = self.spans[name], self.first[name]
        view, in_text, on_page = self.view(name, value)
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
        row.box = tuple(int(v) for v in self.on_paper(spot.value_box)) if spot else None
        s, dispute = view.signals, self.witness_veto(name, value, in_text, on_page) if on_page else None      # it asks for a closer look and decides nothing
        row.doubtful = not self.error and (
            bool(self.asked[name] | view.blocks.keys() & {"injection"} or dispute) or s["agree"] < OWN or s["rule_fail"] > 0 or not s["evidence"] >= self.cfg.doubt_evidence
            or not s["belief"] >= log_odds(log(self.cfg.doubt_belief)))
        if "checks" in view.blocks:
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
    def read_below(self, g: Generation | None = None) -> None:
        """The lower part of a page whose transcript was cut off. It can only confirm: its first line may be cut through and Patram can invent
        text for an empty part, so what is missing or different there is no evidence. An answer that was cut off as well says nothing."""
        if g is not None and not g.truncated and (segs := segments_from_transcript(g.text)) and not (self.cfg.defend and instruction_like(segs)):
            self.below = Page(segs)
            self.sources += (Source("lower_part", self.below, False),)
            self.prints.clear()
            self.said.clear()
            self._forget()

    def corrected(self, name: str) -> str | None:
        """Another reading of Patram that may replace the first one: Read B at this label, or the closer look. None when there is not exactly one."""
        if self.spans[name] is None:                    # Patram did not even answer: that stays a failure of the model
            return None
        value = self.first[name]
        others = self.other_readings(name, value)
        if FIELD_TYPE[name] not in ("gstin", "amount", "words") and len({normalise(name, t) for t in others}) > 1:
            return None                                 # three different readings, and no check digit or sum to choose with
        good = {normalise(name, t): t for t in others if (t != self.crops.get(name) or self.seen(name, t)) and self.may_adopt(name, t)}
        return next(iter(good.values())) if len(good) == 1 else None

    def may_adopt(self, name: str, text: str) -> bool:
        """The page itself must show this reading at the right label and nothing else there, it may not show the first reading, and no rule may object.

        A broken rule of the first reading may be printed that way, so it forbids the change. Settled are: a GSTIN that cannot exist
        (`mended`), an amount without which the sums close (`odd_amounts`), a place of supply without a state, a city from an address, when both
        Read B and the page show the state at the label, and a value that the first reading left out, when both show it at the label."""
        if not self.pages or name in blocked(self.check({**self.values, name: text})):
            return False
        if FIELD_TYPE[name] in ("amount", "words") and (not passes(self.check({**self.values, name: text}), name) or (_figure(name, text) or 0) < 0):
            return False                                # nothing but a sum or the words confirms an amount
        first, (in_text, on_page) = self.first[name], self.find(name, text)
        if first is not None and (self.supported(name, first) or FIELD_TYPE[name] in ("id", "date", "name") and not same(name, self.crops.get(name), text)):
            return False                                # the first reading has support in print, or no check digit, sum or closer look can choose
        if FIELD_TYPE[name] == "gstin" and first and self.mended(name, text):
            return True
        if self.around(name, text, in_text, on_page) is not None:
            return False                                # something that nobody understands stands beside it
        exact = any(printed(name, text, p) and evidence(name, text, p).score == OWN for p in self.pages)
        both = self.complete and exact and in_text.score == OWN and not in_text.rivals and self.against(name, text)[0] is None
        if name in self.odd:
            return exact and _figure(name, text) == _figure(name, self.odd[name]) and self.odd[name] is not None
        if first is None or name == "place_of_supply" and parse_state(first) is None:
            return both
        broken = {r.rule for r in self.check(self.first) if name in r.fields and (r.unresolved or r.outcome is RuleOutcome.FAIL and r.hard)}
        if broken or not exact or in_text.spot is None or in_text.score < UNLABELLED or any(printed(name, first, p) for p in self.pages):
            return False
        return self.against(name, text)[0] is None

    def supported(self, name: str, first: str) -> bool:
        """An OCR engine shows the first reading where it could belong to this field. A place without a state is none, and a figure that stands
        at the label of another amount (the taxable value above the "Total 1,000") is that amount."""
        if name == "place_of_supply" and parse_state(first) is None:
            return False
        if FIELD_TYPE[name] == "amount" and any(n != name and same(n, v, first) and any(evidence(n, v, p).score == OWN for p in self.pages) for n in AMOUNT_FIELDS if (v := self.first[n])):
            return False
        return any((e := evidence(name, first, p)).spot is not None and e.score >= UNLABELLED or FIELD_TYPE[name] == "amount" and joined(first, p) for p in self.pages)

    def mended(self, name: str, crop: str) -> bool:
        """The first reading is no GSTIN at all: wrong pattern or wrong check digit. The crop gives one that is, and the OCR engine shows
        exactly these characters at this label and never the first ones. Only a misread can look like that: for a bill printed wrong the
        OCR engine would have to make the one mistake that satisfies the check digit. The exception is a doubled character, which every
        reader likes to drop, so there Read B or every OCR engine must show the crop's number too.

        Read B may show the same number misread. That stays as it was read, and speaks against the number in every later check."""
        first, (text, page) = self.first[name], self.find(name, crop)
        if gstin_ok(first) or not gstin_ok(crop) or not self.complete or page.score < UNLABELLED or self.against(name, crop, alone=False)[0]:
            return False
        exact = [printed(name, crop, p) for p in self.pages]
        if not any(exact) or any(printed(name, first, p) for p in self.pages):
            return False
        if text.score >= UNLABELLED and not text.rivals:
            return True
        def single(t): return re.sub(r"(.)\1+", r"\1", clean_gstin(t))
        if single(first) == single(crop) and len(clean_gstin(first)) != len(clean_gstin(crop)) and not (len(exact) > 1 and all(exact)):
            return False
        near = [s.text for s in text.rivals if gstin_ok(s.text) or edits(clean_gstin(s.text), clean_gstin(crop)) > 3]
        return not near and text.spot is None and bool(text.rivals)

    def seen(self, name: str, crop: str) -> bool:
        """The OCR engine finds this value inside the part of the page that was shown. On an empty crop Patram may invent one."""
        a, b, c, d = self.aims[name]
        for p in self.pages:
            if (e := evidence(name, crop, p)).spot and (FIELD_TYPE[name] != "amount" or e.score >= UNLABELLED):
                spot = e.spot
                x0, y0, x1, y1 = self.on_paper(spot.value_box)
                if a <= (x0 + x1) / 2 <= c and b <= (y0 + y1) / 2 <= d:
                    return True
        return False

    def helpful(self, name: str, crop: str | None) -> str | None:
        """The closer look as evidence about this field. A value that stands at a neighbouring label, or a piece of ours, says nothing for or against."""
        value = self.first[name]
        if crop is None or re.search(r"</?[a-z_]+>", crop):
            return None
        if same(name, crop, value):
            return crop
        kind = FIELD_TYPE[name]
        for n in GST_FIELDS:
            if n != name and FIELD_TYPE[n] == kind and (same(n, crop, self.first[n]) or evidence(n, crop, self.text_segs).score == OWN) \
                    and evidence(name, crop, self.text_segs).score < OWN:
                return None
        if value and kind == "amount":
            ours, theirs = (re.sub(r"\D", "", format(d, "f")) if (d := parse_amount(t)) is not None else "" for t in (value, crop))
            if 0 < len(theirs) < len(ours) and (ours.endswith(theirs) or ours.startswith(theirs)):
                return None
        return None if value and fragment(name, value, crop) else crop

    def second_look(self, rows: list[FieldRow], replies: dict[str, Generation]) -> None:
        """Fold the closer looks in, and let another reading replace the first one where it is confirmed. `before` stays as it was; `after` is a new view."""
        for r in rows:
            if (g := replies.get(r.name)) is None:
                continue
            r.read_crop = None if g.truncated else clean_reply(r.name, g.text)
            if r.read_crop and FIELD_TYPE[r.name] == "date":
                r.read_crop = without_time(r.read_crop)
            if r.read_crop and FIELD_TYPE[r.name] == "gstin" and gstin_ok(r.before.value) and not format_ok(r.read_crop):
                r.read_crop = None                      # no GSTIN at all: this look found nothing, for or against
            if crop := self.helpful(r.name, r.read_crop):
                self.crops[r.name] = crop
        self.work_out(self.first)
        new: dict[str, str] = {}
        if self.cfg.adopt_crop and not self.error:
            for name in GST_FIELDS:
                if name not in self.twice and (text := self.corrected(name)) is not None:
                    new[name] = text
        if new:
            self.work_out({**self.first, **new})
        for r in rows:
            value = new.get(r.name, self.first[r.name])
            if value is None:
                continue
            view, in_text, on_page = self.view(r.name, value, self.tokens(r.name, value, replies.get(r.name)) if r.name in new else None)
            r.after, changed, reply = view, r.name in new, replies.get(r.name)
            s, crop = view.signals, self.crops.get(r.name)
            confirmed = same(r.name, crop, value)
            s["crop_same"] = float(confirmed and not changed and self.seen(r.name, crop))
            s["crop_diff"], s["crop_changed"] = float(crop is not None and not confirmed), float(changed)
            if changed:
                spot = on_page and (on_page.spot or on_page.near)
                r.box = tuple(int(v) for v in self.on_paper(spot.value_box)) if spot else r.box
                r.competing = _competing(r.name, in_text, on_page)
                r.suggestion = None
                view.notes.insert(0, f"The first reading was '{r.read_a}'. Another reading gave '{value}', and that is what is printed at this label." if r.read_a else
                                  f"The first reading left this out. Another reading gave '{value}', and that is what is printed at this label.")
                continue
            if reply is not None and reply.truncated:
                view.notes.insert(0, "The answer from a closer look was cut off.")
            elif reply is not None and r.read_crop is None:
                view.notes.insert(0, "On a closer look, Patram could not read it.")
            elif crop and not confirmed:
                view.notes.insert(0, f"A closer look gave '{crop}' instead of '{value}'.")
            elif reply is not None and s["crop_same"]:
                self.settle(r.name, view, in_text, on_page, reply.text)
            if crop and not confirmed:                  # a value nobody else sees is not worth suggesting
                r.suggestion = crop if self.seen(r.name, crop) or evidence(r.name, crop, self.text_segs).spot else r.suggestion
            elif "checks" in view.blocks:
                r.suggestion = self.suggestion(r.name, r)

    def tokens(self, name: str, value: str, reply: Generation | None) -> dict:
        """The probabilities of the reading that supplied this value: the closer look or Read B."""
        if reply is not None and same(name, self.crops.get(name), value):
            at = reply.text.find(value)
            return belief(reply, at, at + len(value)) if at >= 0 else belief(reply, 0, 0)
        spot = evidence(name, value, self.text_segs).spot
        src = [i for i in spot.seg.src[spot.span[0]:spot.span[1]] if i >= 0] if spot else []
        return belief(self.b, min(src), max(src) + 1) if src and any(src) else belief(self.b, 0, 0)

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
        if slip and len(self.pages) > 1 and all(evidence(name, view.value, p).slip for p in self.pages):
            return                                      # every engine reads that digit
        if slip and all(r.text == slip.text for r in on_page.rivals) and not rupee(slip.seg.text, slip.text) \
                and (rupee(reply, view.value) or in_text.spot and rupee(in_text.spot.seg.text, view.value)):
            view.blocks.pop("against", None)


# ---------------------------------------------------------------------------------------------- helpers
def _too_small(doc_id: str, cluster: str | None) -> DocRows:
    """No question is asked about an image of a few pixels: every answer would be invented."""
    rows = []
    for name in GST_FIELDS:
        view = View(None, {}, {"output": [_SMALL]}, {}, [_SMALL])
        rows.append(FieldRow(doc_id, name, FIELD_TYPE[name], view, view, cluster=cluster))
    return DocRows(doc_id, rows, ["image_too_small"])


_SMALL = "The image is too small to read a bill from it."
_ODD = "The other amounts of the bill add up only without this value."


def _figure(name: str, text: str | None):
    """The number that this amount or amount in words stands for."""
    return parse_amount_words(text) if name == "amount_in_words" else parse_amount(text)


def _other_reading(e: Evidence) -> str | None:
    """What Read B shows for this field: our value if it is at the right label, else what is there instead."""
    if e.spot and (e.score == OWN or not e.rivals):
        return e.spot.text
    return e.rivals[0].text if e.rivals else e.near.text if e.near else None


_KIND_LABEL = {"seller": "supplier", "none": "no label", None: "no label", "other_no": "another number", "other_date": "another date",
               "lesser_total": "a total before the grand total"}


def _competing(name: str, in_text: Evidence, on_page: Evidence | None) -> list[str]:
    """Other values a reader could confuse with this one, with the label they sit next to."""
    spots = list(in_text.rivals) + ([s for s in on_page.rivals if not in_text.spot or not close(in_text.spot.text, s.norm)] if on_page else [])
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
    from .signals.witness_rapid import RapidWitness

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
    names = (policy.setup or {}).get("engines", ["TesseractWitness", "RapidWitness"])
    engines = [w(Path(args.cache) / "witness") for w in (TesseractWitness, RapidWitness) if w.__name__ in names]
    pipe = Pipeline(build_reader(args.model, args.cache, args.jobs, args.device), engines, policy, config_from(policy.setup, today=date.today()))
    try:
        doc = pipe.run(Images.open(args.image), args.image.stem)
    except MissingGeneration as e:
        print(f"No cached answer for this image: {e}\nGive --model to ask Patram directly.", file=sys.stderr)
        return 2
    out = asdict(doc) | {"policy": pipe.policy.note if doc.certified == pipe.policy.certified else pipe.policy.uncertified("an OCR engine did not run on this page").note}
    text = json.dumps(out, ensure_ascii=False, indent=2, default=str)
    print(re.sub(r"\bNaN\b", "null", text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
