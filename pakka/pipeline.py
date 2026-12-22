"""Pakka for GST bills: read twice, check, look again where in doubt, decide.

    pipe = Pipeline(reader, witness=TesseractWitness("cache/witness"), policy=Policy.load("policy.json"))
    doc  = pipe.run(image, "bill-1")            # DocResult: accept / review / abstain per field
    raw  = pipe.examine(image, "bill-1")        # raw readings and signals (FieldRow), no decision: for fitting

Patram does all the reading. Nothing here changes a reading except one measured step: a crop re-read replaces a
value when the second full read already showed the same other value at the right label (`Config.adopt_crop`).
`read_a`, `read_b`, `read_crop` and `status_before_crop` keep every step visible.

Command line:  python -m pakka.pipeline bill.png --model ~/models/Patram1.5-7B
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from math import exp, isnan, log, nan
from typing import Sequence

from PIL.Image import Image

from .prompts import CROP_TOKENS, READ_A, READ_A_TOKENS, READ_B, READ_B_TOKENS, crop_question
from .rules import blame, blocked, parse_amount, passes, run_rules
from .signals.beliefs import JsonValue, belief, field_value, is_abstention, json_values
from .signals.context import rule_context
from .signals.crop import crop_box, cut
from .signals.evidence import OTHER, OWN, UNLABELLED, Evidence, evidence, find_spots, label_box
from .signals.injection import instruction_like
from .signals.layout import Seg, segments_from_transcript, segments_from_words
from .signals.normalise import FIELD_TYPE, normalise, same
from .signals.quality import clarity
from .signals.suggest import suggest
from .signals.witness import Witness
from .trust import FieldRow, Policy, View, default_policy
from .types import GST_FIELDS, DocResult, Generation, MissingGeneration, Reader, RuleOutcome

TOPK = 5


@dataclass(frozen=True)
class Config:
    """Fixed choices. `doubt_*` decide which fields get a crop re-read, so changing them changes which calls are made."""
    crop: bool = True               # look again at doubtful fields
    adopt_crop: bool = True         # let a crop re-read that matches Read B replace Read A
    defend: bool = True             # act on instruction-like text (switch off only to measure the defence)
    doubt_belief: float = 0.95      # weakest token below this probability
    doubt_evidence: float = UNLABELLED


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


def log_odds(lp: float) -> float:
    """Log-probability to log-odds, which keeps 0.99 and 0.9999 apart."""
    if isnan(lp):
        return nan
    lp = min(lp, -1e-9)
    return lp - log(1 - exp(lp))


def clean_reply(name: str, text: str) -> str | None:
    """The value in a short free-text reply, or None when Patram says it cannot tell."""
    text = text.strip().strip("`\"' \n")
    if is_abstention(text):
        return None
    kind = FIELD_TYPE[name]
    if kind in ("gstin", "date", "amount"):             # "The GSTIN is 27..." -> the one value of that kind in it
        found = {s.norm: s.text for s in find_spots(name, [Seg(text, (0, 0, 1, 1), list(range(len(text))))])}
        if len(found) == 1:
            return next(iter(found.values()))
    return re.sub(r"^[A-Za-z .]{0,30}:\s*", "", text.split("\n")[0]).strip() or None


class Pipeline:
    def __init__(self, reader: Reader, witness: Witness | None = None, policy: Policy | None = None, config: Config = Config()):
        self.reader, self.witness, self.policy, self.config = reader, witness, policy or default_policy(), config

    def run(self, image: Image, doc_id: str = "document") -> DocResult:
        raw = self.examine(image, doc_id)
        return DocResult(doc_id, [self.policy.decide(r) for r in raw.rows], raw.flags, raw.calls, raw.tokens, raw.seconds)

    def examine(self, image: Image, doc_id: str = "document", cluster: str | None = None) -> DocRows:
        """All readings and raw signals. Decides nothing and knows no truth."""
        page = image.convert("RGB")
        a, b = ask_all(self.reader, [([page], READ_A, READ_A_TOKENS), ([page], READ_B, READ_B_TOKENS)])
        sheet = _Sheet(self, page, a, b)
        rows = [sheet.first_look(name, doc_id, cluster) for name in GST_FIELDS]
        replies = {}
        if self.config.crop:
            todo = [r for r in rows if r.doubtful]
            crops = ask_all(self.reader, [([sheet.crop(r.name)], crop_question(r.name), CROP_TOKENS) for r in todo])
            replies = {r.name: g for r, g in zip(todo, crops)}
        sheet.second_look(rows, replies)
        used = [a, b, *replies.values()]
        return DocRows(doc_id, rows, sheet.flags, len(used), sum(g.prompt_tokens + len(g.tokens) for g in used),
                       sum(g.seconds for g in used))


class _Sheet:
    """Everything known about one page while it is examined."""

    def __init__(self, pipe: Pipeline, page: Image, a: Generation, b: Generation):
        self.cfg, self.page, self.a, self.b = pipe.config, page, a, b
        words = pipe.witness.words(page) if pipe.witness else None
        self.flags: list[str] = []
        self.hide = []
        text_segs = segments_from_transcript(b.text)
        page_segs = segments_from_words(words) if words is not None else None
        self.injected: list[Seg] = []
        if self.cfg.defend:
            bad_b, bad_w = instruction_like(text_segs), instruction_like(page_segs or [])
            self.injected = [text_segs[i] for i in bad_b] + [page_segs[i] for i in bad_w]
            self.hide = [page_segs[i].box for i in bad_w]
            text_segs = [s for i, s in enumerate(text_segs) if i not in bad_b]
            page_segs = [s for i, s in enumerate(page_segs) if i not in bad_w] if page_segs is not None else None
        if self.injected:
            self.flags.append("instruction_like_text")
        self.text_segs, self.page_segs = text_segs, page_segs
        if page_segs is None:
            self.flags.append("no_witness")
        self.context = None if b.truncated else rule_context(text_segs)
        if b.truncated:
            self.flags.append("second_read_truncated")

        found, broken = json_values(a.text)
        self.error = "truncated" if a.truncated else broken
        if self.error:
            self.flags.append(f"first_read_{self.error}")
        self.spans: dict[str, JsonValue | None] = {n: field_value(found, n) for n in GST_FIELDS}
        self.values = {n: v.value if v and not is_abstention(v.value) else None for n, v in self.spans.items()}
        self.rules = run_rules(self.values, self.context)
        self.aims: dict[str, tuple[int, int, int, int]] = {}      # where to look again, per field

    # ------------------------------------------------------------------------------------------ first look
    def view(self, name: str, value: str | None, rules, crop: dict | None = None) -> tuple[View, Evidence, Evidence | None]:
        span = self.spans[name]
        in_text = evidence(name, value, self.text_segs)
        on_page = evidence(name, value, self.page_segs) if self.page_segs is not None else None
        tokens = belief(self.a, span.start, span.end) if span else belief(self.a, 0, 0)
        where = next((s.value_box for s in (on_page and on_page.spot, on_page and on_page.near) if s), None)
        rival = bool(in_text.rivals) or bool(on_page and any(not _close(value, r.norm) for r in on_page.rivals))
        signals = dict(
            belief=log_odds(tokens["lp_min"]), agree=in_text.score, evidence=on_page.score if on_page else nan,
            rivals=float(rival), rule_pass=float(passes(rules, name)), rule_fail=blame(rules).get(name, 0.0),
            crop_same=0.0, crop_diff=0.0, crop_changed=0.0, clarity=clarity(self.page, where), **tokens)
        view = View(value, signals, {}, {r.rule: r.outcome for r in rules if name in r.fields}, [])
        if value is None:
            return view, in_text, on_page
        if self.error:
            view.blocks["output"] = ["Patram's answer was cut off." if self.error == "truncated" else "Patram's answer was not well formed."]
        elif re.search(r"\bunclear\b|\billegible\b|\[\?+\]|\ufffd", value, re.I):
            view.blocks["output"] = ["Patram marked part of this value as unclear."]
        if hard := blocked(rules).get(name):
            view.blocks["rules"] = hard
        if in_text.conflict:
            view.blocks["agreement"] = [f"Two readings disagree: '{value}' and '{in_text.rivals[0].text}'."]
        elif FIELD_TYPE[name] == "name" and in_text.near is not None and in_text.score > 0.75 * OTHER:
            view.blocks["agreement"] = [f"Two readings disagree: '{value}' and '{in_text.near.text}'."]
        if self.injected:
            hit = evidence(name, value, self.injected).spot is not None and in_text.spot is None
            view.blocks["injection"] = ["This value appears only in a line that gives instructions to software." if hit else
                                        "The page has a line that gives instructions to software, so this needs a closer look."]
        view.notes = _doubts(signals, in_text, on_page, rules, name)
        return view, in_text, on_page

    def first_look(self, name: str, doc_id: str, cluster: str | None) -> FieldRow:
        span, value = self.spans[name], self.values[name]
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
        label = label_box(name, self.page_segs) if self.page_segs is not None else None
        row.box = tuple(int(v) for v in spot.value_box) if spot else None
        self.aims[name] = crop_box(self.page.size, name, spot.box if spot else None, label)
        s = view.signals
        row.doubtful = not self.error and (
            bool(view.blocks) or s["agree"] < OWN or s["rule_fail"] > 0 or not s["evidence"] >= self.cfg.doubt_evidence
            or not s["belief"] >= log_odds(log(self.cfg.doubt_belief)))
        if "rules" in view.blocks:
            row.suggestion = self.suggestion(name, row)
        return row

    def crop(self, name: str) -> Image:
        return cut(self.page, self.aims[name], self.hide)

    def suggestion(self, name: str, row: FieldRow) -> str | None:
        """A value that would satisfy the rules this one breaks. For the reviewer's eyes only."""
        def fits(text: str) -> bool:
            if FIELD_TYPE[name] == "amount" and parse_amount(text) is None:
                return False
            rules = run_rules({**self.values, name: text}, self.context)
            return name not in blocked(rules) and passes(rules, name) > 0

        for other in (row.read_crop, row.read_b):
            if other and not same(name, other, row.read_a) and fits(other):
                return other
        span = self.spans[name]
        return suggest(self.a, span.start, span.end, fits)

    # ------------------------------------------------------------------------------------------ second look
    def second_look(self, rows: list[FieldRow], replies: dict[str, Generation]) -> None:
        """Fold the crop re-reads in. `before` stays as it was; `after` is a new view."""
        final = dict(self.values)
        for r in rows:
            if (g := replies.get(r.name)) is None:
                continue
            r.read_crop = None if g.truncated else clean_reply(r.name, g.text)
            if (self.cfg.adopt_crop and r.read_crop and not same(r.name, r.read_crop, r.before.value)
                    and evidence(r.name, r.read_crop, self.text_segs).score == OWN):
                final[r.name] = r.read_crop
        rules = self.rules if final == self.values else run_rules(final, self.context)
        for r in rows:
            if r.name not in replies and rules is self.rules:
                continue
            if r.before.value is None:
                continue
            changed = final[r.name] is not self.values[r.name]
            view, in_text, on_page = self.view(r.name, final[r.name], rules)
            r.after = view
            if r.name not in replies:
                continue
            s, crop = view.signals, r.read_crop
            confirmed = same(r.name, crop, view.value)
            s["crop_same"], s["crop_diff"], s["crop_changed"] = float(confirmed and not changed), float(not confirmed), float(changed)
            if changed:
                spot = on_page and (on_page.spot or on_page.near)
                r.box = tuple(int(v) for v in spot.value_box) if spot else r.box
                r.competing = _competing(r.name, in_text, on_page)
                # The tokens belong to the value that was replaced.
                s.update(belief=nan, lp_min=nan, lp_mean=nan, lp_margin=nan)
                view.notes.insert(0, f"The first reading was '{r.read_a}'. A second reading and a closer look both gave '{crop}'.")
            elif crop is None:
                view.notes.insert(0, "On a closer look, Patram could not read it.")
            elif not confirmed:
                view.blocks["crop"] = [f"A closer look gave '{crop}' instead of '{view.value}'."]
            if confirmed:
                # The crop settles which characters are printed. It cannot settle whose value it is: it was aimed at
                # this one. So a conflict stays when the value is printed elsewhere under another label.
                if in_text.score <= OTHER and in_text.spot is None:
                    view.blocks.pop("agreement", None)
                if "injection" in view.blocks and "only in" not in view.blocks["injection"][0]:
                    view.blocks.pop("injection")
            if "rules" in view.blocks:
                r.suggestion = self.suggestion(r.name, r)
            elif changed:
                r.suggestion = None


# ---------------------------------------------------------------------------------------------- helpers
def _close(value: str | None, norm: str) -> bool:
    """Nearly the same characters: more likely OCR noise than another value."""
    a = re.sub(r"\W", "", str(value or "")).upper()
    b = re.sub(r"\W", "", norm).upper()
    return SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.8


def _other_reading(e: Evidence) -> str | None:
    """What Read B shows for this field: our value if it is at the right label, else what is there instead."""
    if e.spot and (e.score == OWN or not e.rivals):
        return e.spot.text
    return e.rivals[0].text if e.rivals else e.near.text if e.near else None


_KIND_LABEL = {"seller": "supplier", "none": "no label", None: "no label", "other_no": "another number", "other_date": "another date"}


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
    policy = Policy.load(args.policy) if args.policy else Policy.load(shipped) if shipped.exists() else default_policy()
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
