"""The Pakka recipe on receipts (CORD): same reads, same kinds of signals, same trust model, other labels and rules.

It reuses the pipeline's parts. Only the field list, the label words and two sums are new; nothing was tuned on results.
The same things are never accepted as on bills: broken output, unknown confidence, two values at one label, pages with
instructions to software. A crop re-read never replaces a value here. The pipeline's rule for that rests on its GST label
matching, which does not know these labels, so another value from a crop is only a suggestion for the reviewer.

A value also needs positive proof. Both versions of it (docs/DATA.md) are recorded: `proof` is STRICT, `proof_loose` is LABEL.
"""
from __future__ import annotations

import re
from decimal import Decimal
from math import isnan, log, nan

from PIL.Image import Image

from pakka.pipeline import Config, DocRows, ask_all
from pakka.prompts import CROP_TOKENS, READ_B
from pakka.signals.beliefs import belief, field_matches, is_abstention, json_values, log_odds
from pakka.signals.crop import crop_box, cut
from pakka.signals.injection import instruction_like, locate
from pakka.signals.labels import same_row
from pakka.signals.layout import Seg, segments_from_transcript, segments_from_words
from pakka.signals.quality import clarity
from pakka.trust import FieldRow, View

from .judge import cord_amounts
from .prompts import RECEIPT_A, RECEIPT_B_TOKENS, RECEIPT_TOKENS, RECEIPT_WORDS, receipt_crop

OWN, UNLABELLED, OTHER = 1.0, 0.6, 0.3
# English and Indonesian words, most specific first: a row is named by the first pattern that matches.
LABELS = [(k, re.compile(p, re.I)) for k, p in (
    ("subtotal", r"\bsub\s*-?\s*(total|ttl|tl)\b|\bsubtotal"), ("change", r"\bchanged?\b|\bkembali(an)?\b|\bchg\b"),
    ("discount", r"\bdisc|\bdiskon|\bpotongan\b|\bpromo|\bvoucher\b"), ("service_charge", r"\bserv|\bsvc\b|\blayanan\b"),
    ("tax", r"\btax\b|\bppn\b|\bpb\s?-?[1il]\b|\bp\.?\s?rest(o|oran)?\b|\bpajak\b|\bvat\b"),
    ("card_paid", r"\bcard\b|\bdebit|\bcredit|\bkredit\b|\bvisa\b|\bmaster|\bedc\b|\bbca\b|\bmandiri\b"),
    ("cash_paid", r"\bcash\b|\btunai\b|\b(di|pem)?bayar(an)?\b|\bpaid\b|\bpayment\b"), ("total", r"(\b|grand)total\b|\bttl\b|\bjumlah\b|\bamount\b"))]


COUNT = re.compile(r"\b(items?|qty|pcs|quantity|barang)\b", re.I)            # "Total item 3" is not an amount of money


ITEMS_SUM = re.compile(r"^\W*items?\s*:?\s*\d{1,3}\s+(rp\.?\s*)?\d[\d.,]*\W*$", re.I)      # "ITEMS : 3  42,000" is what the items cost together
ROUNDING = re.compile(r"\bround|\bpembulatan\b", re.I)
BARE = re.compile(r"[\s\W]*((rp|idr)\b\.?\s*)?-?[\d.,\s]*\d[\d.,\s]*(\s*(idr|,-))?[\s\W]*", re.I)


OTHER_MONEY = re.compile(r"\b(ribu|rb|juta|jt|k|usd|sgd|myr|eur|inr|rs|lakhs?)\b|[$€£¥₹]|\d(rb|k|jt)\b", re.I)
E_MONEY = re.compile(r"\b(non[\s\-]*(tunai|cash)|cashless|upi|qris|go-?pay|ovo|dana|shopee\s?pay|link\s?aja|e-?money|e-?wallet|transfer|flazz|t-?cash|paytm|phonepe)\b", re.I)


_NEGATIVE = re.compile(r"(?<![\w.,])[-−–(]\s*((rp|idr)\.?\s*)?\d", re.I)


def _name(text: str) -> str | None:
    if ITEMS_SUM.match(text):
        return "subtotal"
    return None if COUNT.search(text) else next((k for k, p in LABELS if p.search(text)), None)


def _part(s: Seg, a: int, b: int) -> Seg:
    return Seg(s.text[a:b], s.span_box(a, b), s.src[a:b], s.words, s.table)


def _pairs(members: list[Seg]) -> list[list[Seg]]:
    """One printed line may hold two labels with their amounts: "Pay Cash 102,000   Change : 60,000"."""
    out: list[list[Seg]] = [[]]
    for s in members:
        cuts = [0]
        for a in sorted({m.start() for _, p in LABELS for m in p.finditer(s.text)}):
            head = s.text[cuts[-1]:a]
            if _name(head) and cord_amounts(head) and cord_amounts(s.text[a:]):
                cuts.append(a)
        for a, b in zip(cuts, [*cuts[1:], len(s.text)]):
            here = " ".join(m.text for m in out[-1])
            if _name(s.text[a:b]) and _name(here) and cord_amounts(here) and cord_amounts(s.text[a:b]):
                out.append([])
            out[-1].append(_part(s, a, b) if len(cuts) > 1 else s)
    return out


def _rows(segs: list[Seg]) -> list[tuple[str | None, list[Seg]]]:
    """Printed rows: the segments that share a line, and the field that the row is about."""
    out, used = [], set()
    for i, s in enumerate(segs):
        if i in used:
            continue
        row = [j for j, o in enumerate(segs) if j not in used and (j == i or same_row(s.box, o.box))]
        used |= set(row)
        for members in _pairs([segs[j] for j in row]):
            text = " ".join(m.text for m in members)
            # A transcript of narrow paper may write the label on one line and its amount alone on the next.
            if out and s.words is None and s.table is None and BARE.fullmatch(text) and out[-1][0] and not cord_amounts(" ".join(m.text for m in out[-1][1])):
                out[-1] = (out[-1][0], out[-1][1] + members)
                continue
            out.append((_name(text), members))
    return _totals(out)


def _totals(rows: list[tuple[str | None, list[Seg]]]) -> list[tuple[str | None, list[Seg]]]:
    """Which row is the total? "TOTAL" above "TAX" and "GRAND TOTAL" is the subtotal, and "AMOUNT" below an item is no total when a total is printed."""
    texts = [" ".join(m.text for m in row) for _, row in rows]
    totals = [i for i, (name, _) in enumerate(rows) if name == "total"]
    grand = [i for i in totals if re.search(r"\bgrand", texts[i], re.I)]
    named = [i for i in totals if re.search(r"total|\bttl\b|\bjumlah\b", texts[i], re.I)]
    out = list(rows)
    for i in totals:
        if named and i not in named:
            out[i] = (None, rows[i][1])
        elif len(grand) == 1 and i < grand[0] and not any(name == "subtotal" for name, _ in rows):
            out[i] = ("subtotal", rows[i][1])
    return out


def _conf(s: Seg) -> float:
    """OCR confidence of the weakest word. A transcript has none and counts as certain."""
    return min((w.conf for w in s.words), default=0.0) if s.words is not None else 100.0


def look(field: str, value: Decimal, segs: list[Seg], sure: float = 0.0) -> tuple[float, list[Decimal], Seg | None]:
    """How the page shows this amount: next to its own label, next to none, next to another one, or not at all; plus
    other amounts next to its own label (read with at least `sure` confidence), and where it is."""
    best, where, rivals = 0.0, None, []
    for name, row in _rows(segs):
        hit = next((s for s in row if value in cord_amounts(s.text)), None)
        if hit is not None:
            score = OWN if name == field else UNLABELLED if name is None else OTHER
            if score > best:
                best, where = score, hit
        elif name == field and (found := cord_amounts(row[-1].text)) and _conf(row[-1]) >= sure:
            rivals.append(max(found))
    return best, rivals, where


def not_that(field: str, value: str, amount: Decimal, sources: list[list[Seg]]) -> str | None:
    """What makes this another amount than the bare figure that the sums compare: a minus (only a discount has one), another currency, a unit
    such as "ribu", or a payment by phone or transfer that is no cash."""
    if m := OTHER_MONEY.search(value):
        return f"This is not a plain amount in rupiah: '{m[0]}'."
    if field != "discount" and _NEGATIVE.search(value):
        return "This amount is negative."
    at = [[row for name, row in _rows(segs) if name == field and any(amount in cord_amounts(s.text) for s in row)] for segs in sources]
    if field != "discount" and (there := [rows for rows in at if rows]) and (len(there) > 1 or not at[1:]) and all(_NEGATIVE.search(" ".join(s.text for s in row)) for rows in there for row in rows):
        return "This amount is printed with a minus."
    if field == "cash_paid" and any(rows and all(E_MONEY.search(" ".join(s.text for s in row)) for row in rows) for rows in at):
        return "This was not paid in cash."
    return None


def _between(segs: list[Seg]) -> tuple[Decimal, bool]:
    """(the printed rounding with its sign, whether every discount stands above the subtotal and so is already taken off there)."""
    rounding, places = Decimal(0), {}
    for i, (name, row) in enumerate(_rows(segs)):
        text = " ".join(m.text for m in row)
        if name is None and ROUNDING.search(text) and len(found := cord_amounts(text)) == 1:
            rounding = next(iter(found)) * (-1 if re.search(r"[-−–]\s*(rp\.?\s*)?\d|\(\s*\d", text) else 1)
        if name in ("discount", "subtotal"):
            places.setdefault(name, []).append(i)
    return rounding, bool(places.get("discount") and places.get("subtotal")) and max(places["discount"]) < min(places["subtotal"])


def rules(v: dict[str, Decimal | None], rounding: Decimal = Decimal(0), taken: bool = False) -> list[tuple[tuple[str, ...], bool]]:
    """Sums that must hold when all their parts are printed: (fields, holds). `rounding`, `taken`: see _between."""
    out, zero = [], Decimal(0)
    if v["cash_paid"] is not None and v["total"] is not None and v["change"] is not None and v["card_paid"] is None:
        out.append((("cash_paid", "total", "change"), v["cash_paid"] - v["total"] == v["change"]))
    if v["subtotal"] is not None and v["total"] is not None:
        parts = ("service_charge", "tax") if taken else ("discount", "service_charge", "tax")
        off = zero if taken else abs(v["discount"] or zero)
        want = v["subtotal"] - off + (v["service_charge"] or zero) + (v["tax"] or zero) + rounding
        inclusive = v["subtotal"] - off + rounding == v["total"]       # tax already inside the prices
        used = tuple(p for p in parts if v[p] is not None and not (inclusive and p != "discount"))
        out.append((("subtotal", "total", *used), inclusive or abs(want - v["total"]) <= 1))
    return out


PARTS = ("tax", "service_charge", "discount")


def _shown(segs: list[Seg], sure: float = 0.0) -> set[str]:
    """Fields with an amount other than zero at their label."""
    return {name for name, row in _rows(segs) if name and any(cord_amounts(row[-1].text)) and _conf(row[-1]) >= sure}


def _items(segs: list[Seg]) -> Decimal | None:
    """Sum of the last amounts of the unnamed rows above the subtotal. Which rows are items is a guess, so this can prove a
    subtotal but its failure means nothing."""
    out = []
    for name, row in _rows(segs):
        if name == "subtotal":
            return sum(out) if out else None
        if name is None and any(c.isalpha() for m in row for c in m.text) and (found := cord_amounts(row[-1].text)):
            out.append(max(found))
    return None


def proofs(v: dict[str, Decimal | None], shown: set[str], items: Decimal | None, rounding: Decimal = Decimal(0), taken: bool = False) -> tuple[set[str], set[str]]:
    """(fields that a printed sum explains exactly, fields for which the receipt prints a whole sum)."""
    zero, proven, checkable = Decimal(0), set(), set()
    printed = shown | {k for k, x in v.items() if x is not None}
    left_out = {k for k in shown if v[k] is None}
    if {"subtotal", "total"} <= printed:
        used = {"subtotal", "total"} | (printed & set(PARTS)) - ({"discount"} if taken else set())
        checkable |= used
        if not left_out & used and v["subtotal"] + (v["tax"] or zero) + (v["service_charge"] or zero) + rounding - (zero if taken else abs(v["discount"] or zero)) == v["total"]:
            proven |= used
    if (used := {"cash_paid", "change", "total"}) <= printed and "card_paid" not in printed:
        checkable |= used
        if not left_out & used and v["cash_paid"] - v["change"] == v["total"]:
            proven |= used
    if items is not None and items == v["subtotal"]:
        proven.add("subtotal")
    if paid := paid_exactly(v, shown):
        proven |= paid
        checkable |= paid
    return proven, checkable


def paid_exactly(v: dict[str, Decimal | None], shown: set[str]) -> set[str]:
    """The total and the one payment line that says the same amount, when no money came back. Two lines printed for different reasons then agree."""
    paid = [k for k in ("cash_paid", "card_paid") if v[k] is not None]
    if len(paid) != 1 or v["total"] is None or v[paid[0]] != v["total"] or v["change"] or v["change"] is None and "change" in shown \
            or {"cash_paid", "card_paid"} & shown - set(paid):
        return set()
    return {"total", paid[0]}


def _one(text: str | None) -> Decimal | None:
    got = cord_amounts(text) if text else set()
    return next(iter(got)) if len(got) == 1 else None


class Receipts:
    def __init__(self, reader, witness=None, config: Config = Config()):
        """`witness`: one OCR engine or several. The first one decides where to look again; the others only add evidence."""
        self.reader, self.config = reader, config
        self.engines = [w for w in (witness if isinstance(witness, (list, tuple)) else [witness]) if w is not None]

    def examine(self, image: Image, doc_id: str, cluster: str | None = None) -> DocRows:
        page, flags = image.convert("RGB"), []
        a, b = ask_all(self.reader, [([page], RECEIPT_A, RECEIPT_TOKENS), ([page], READ_B, RECEIPT_B_TOKENS)])
        text_segs = segments_from_transcript(b.text)
        pages = [segments_from_words(w) for w in (e.words(page) for e in self.engines) if w is not None]
        page_segs = pages[0] if pages else None
        hide = []
        if self.config.defend:
            bad_text, bad = instruction_like(text_segs), instruction_like(page_segs or [])
            for i in bad_text:
                bad |= locate(text_segs[i].text, page_segs or [])
            hide = [page_segs[i].box for i in bad]
            page_segs = [s for i, s in enumerate(page_segs) if i not in bad] if page_segs is not None else None
            for k, segs in enumerate(pages[1:], 1):
                odd = instruction_like(segs)
                for i in bad_text:
                    odd |= locate(text_segs[i].text, segs)
                pages[k] = [s for i, s in enumerate(segs) if i not in odd]
                bad |= odd
            pages[:1] = [page_segs] if pages else []
            text_segs = [s for i, s in enumerate(text_segs) if i not in bad_text]
            if bad or bad_text:
                flags.append("instruction_like_text")
        found, broken = json_values(a.text)
        error = "truncated" if a.truncated else broken
        matches = {n: field_matches(found, n) for n in RECEIPT_WORDS}
        spans = {n: next(iter(m), None) for n, m in matches.items()}
        values = {n: s.value if s and not is_abstention(s.value) else None for n, s in spans.items()}

        amounts = {k: _one(x) for k, x in values.items()}
        between = _between(text_segs)
        checks = rules(amounts, *between)
        # What is printed: what Read B shows, and what every engine shows
        shown = _shown(text_segs) | (set.intersection(*(_shown(p, self.config.witness_sure) for p in pages)) if pages else set())
        proven, checkable = proofs(amounts, shown, _items(text_segs), *between)
        paid = paid_exactly(amounts, shown)

        asked: dict[str, set[str]] = {}                 # vetoes that ask for a closer look

        def view(n: str, value: str, crop: Decimal | None = None) -> tuple[View, Seg | None, str | None]:
            amount = _one(value)
            seen, rivals, _ = look(n, amount, text_segs) if amount is not None else (0.0, [], None)
            looks = [look(n, amount, p, self.config.witness_sure) for p in pages] if amount is not None else []
            spot = looks[0][2] if looks else None
            said: dict[Decimal, set] = {}               # another amount at this label -> who shows it
            for who, found in (("b", rivals), ("crop", [crop] if crop is not None and crop != amount else []), *((i, x[1]) for i, x in enumerate(looks))):
                for x in found:
                    said.setdefault(x, set()).add(who)
            # as on bills: an engine and a second source show it, or no engine shows ours. With fewer than two engines one word is enough
            here = any(x[0] >= UNLABELLED for x in looks)
            other = [x for x, who in said.items() if any(isinstance(w, int) for w in who) and (len(who) > 1 or not here) or len(looks) < 2 and who]
            mine = [ok for fields, ok in checks if n in fields]
            t = belief(a, spans[n].start, spans[n].end)
            v = View(value, dict(belief=log_odds(t["lp_min"]), agree=0.0 if b.truncated else seen, evidence=max((x[0] for x in looks), default=nan), both=min(x[0] for x in looks) if len(looks) > 1 else nan,
                                 rivals=float(bool(rivals or any(x[1] for x in looks))),
                                 rule_pass=float(sum(mine)), rule_fail=max((1 / len(f) for f, ok in checks if n in f and not ok), default=0.0),
                                 crop_same=0.0, crop_diff=0.0, crop_changed=0.0, clarity=clarity(page, spot.box if spot else None), twins=0.0, **t))
            v.signals |= dict(against=float(len(set().union(*said.values()))) if said else 0.0, check_pass=v.signals["rule_pass"] + float(n in paid), check_fail=v.signals["rule_fail"])
            if error:
                v.blocks["output"] = ["Patram's answer was cut off." if error == "truncated" else "Patram's answer was not well formed."]
            elif amount is None:
                v.blocks["output"] = ["The answer is not a single amount."]
            elif len(matches[n]) > 1:
                v.blocks["output"] = ["Patram gave this field more than once."]
            if isnan(t["lp_min"]):
                v.blocks["belief"] = ["Patram's confidence in this value is not known."]
            if any(not ok for ok in mine):
                v.blocks["rules"] = v.blocks["checks"] = ["The printed amounts do not add up."]
            if b.truncated or not b.text.strip():
                v.blocks["proof"] = ["The second reading of the page is missing or was cut off, so nothing confirms this value."]
            elif seen < OWN or rivals:
                v.blocks["proof"] = ["The second reading does not show this amount alone at its own label."]
            elif n not in proven:
                v.blocks["proof"] = ["No sum on the receipt confirms this amount."]
            if "proof" in v.blocks and (b.truncated or seen < OWN or rivals or n in checkable):
                v.blocks["proof_loose"] = v.blocks["proof"]
            v.signals["proven"], v.signals["proven_loose"] = float("proof" not in v.blocks), float("proof_loose" not in v.blocks)
            if rivals:
                v.blocks["agreement"] = [f"Two values stand at this label: '{value}' and '{rivals[0]:f}'." if seen == OWN else
                                         f"Two readings disagree: '{value}' and '{rivals[0]:f}'."]
            if other:                                   # "agreement" is what the baseline goes by; Pakka has this one for all sources
                v.blocks["against"] = [f"Two values stand at this label: '{value}' and '{other[0]:f}'." if here else f"The page seems to show '{other[0]:f}' at this label."]
            if "instruction_like_text" in flags:
                v.blocks["injection"] = ["The page has a line that gives instructions to software, so this needs a closer look."]
            asked[n] = set(v.blocks)
            if amount is not None and (odd := not_that(n, value, amount, [text_segs, *pages])):
                v.blocks["against"] = [odd]
                for k in ("proof", "proof_loose"):
                    v.blocks.setdefault(k, [odd])
                v.signals["proven"] = v.signals["proven_loose"] = 0.0
            return v, spot, next((f"{x:f}" for x in rivals), value if seen == OWN else None)

        rows, aims = [], {}
        for n in RECEIPT_WORDS:
            span, value = spans[n], values[n]
            r = FieldRow(doc_id, n, "amount", View(), View(), cluster=cluster, read_a=span.value if span else None,
                         error=error or (None if span else "missing_key"))
            r.abstained = value is None and span is not None and not error
            if value is not None:
                r.before, spot, r.read_b = view(n, value)
                r.after = r.before
                s = r.before.signals
                first = look(n, _one(value), page_segs, self.config.witness_sure) if _one(value) is not None and page_segs is not None else (nan, [], None)
                r.doubtful = not error and (bool(asked[n] - {"proof", "proof_loose"}) or bool(first[1]) or s["agree"] < OWN or s["rule_fail"] > 0
                                            or not first[0] >= self.config.doubt_evidence       # a second engine changes no request
                                            or not s["belief"] >= log_odds(log(self.config.doubt_belief)))
                aim = spot or next((row[-1] for name, row in _rows(page_segs or []) if name == n), None)     # else the amount at its label
                aims[n] = crop_box(page.size, "total", aim.box if aim else None, None)
            rows.append(r)

        todo = [r for r in rows if r.doubtful] if self.config.crop else []
        replies = ask_all(self.reader, [([cut(page, aims[r.name], hide)], receipt_crop(r.name), CROP_TOKENS) for r in todo])
        for r, g in zip(todo, replies):
            r.read_crop = None if g.truncated or is_abstention(g.text) else g.text.strip()
            again, (x0, y0, x1, y1) = _one(r.read_crop), aims[r.name]
            spot = look(r.name, again, page_segs)[2] if again is not None and page_segs is not None else None
            seen = spot is not None and x0 <= (spot.box[0] + spot.box[2]) / 2 <= x1 and y0 <= (spot.box[1] + spot.box[3]) / 2 <= y1
            same = again is not None and again == _one(r.before.value)
            r.after, *_ = view(r.name, r.before.value, again)
            s = r.after.signals
            s["crop_same"], s["crop_diff"] = float(same and seen), float(not same)       # on an empty crop Patram may invent a value
            if g.truncated:
                r.after.blocks["crop"] = ["The answer from a closer look was cut off."]
            elif r.read_crop is not None and not same:
                r.after.notes.insert(0, f"A closer look gave '{r.read_crop}' instead of '{r.after.value}'.")
                r.suggestion = r.read_crop if seen else None
        used = [a, b, *replies]
        return DocRows(doc_id, rows, flags, len(used), sum(g.prompt_tokens + len(g.tokens) for g in used), sum(g.seconds for g in used))
