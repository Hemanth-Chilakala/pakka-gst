"""Check a backend against the CPU bf16 reference.

    python -m pakka.reader.validate queue JOBS --model WEIGHTS     queue the validation calls
    python -m pakka.reader.validate compare REFERENCE OTHER        exact-match rate and log-prob differences

The set is the model's own example questions (examples/hf_examples.py, single images only) and rendered bill pages.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import statistics
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from pakka.types import GST_FIELDS

from .cache import Cache
from .jobs import JobQueue
from .keys import Request

EXAMPLES = [  # (asset, prompt), as in examples/hf_examples.py
    ("electricity-bill", "give me ocr for this page"),
    ("lab-report", "Parse this document to Markdown."),
    ("lab-report", "Parse this document to JSON."),
    ("electricity-bill", "Extract the consumer name, consumer number, tariff category, sanctioned load, bill period, "
                         "units consumed and amount payable as JSON."),
    ("lab-report", "Is the haemoglobin normal?"),
    ("electricity-bill", "Only the previous and present meter readings, as JSON."),
    ("electricity-bill", "Give me the energy charges table as Markdown."),
    ("electricity-bill", "How much do I pay, by when, and for how many units? JSON, dates as YYYY-MM-DD."),
    ("uidai-form", "What is the applicant's date of birth?"),
]
FIELDS_PROMPT = ("Extract these fields as one JSON object with exactly these keys: " + ", ".join(GST_FIELDS)
                 + ". Copy each value as printed. Use null for a field that is not on the page.")


def in_words(n: int) -> str:
    """Whole rupees in the Indian system, below one crore."""
    ones = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
            "seventeen eighteen nineteen").split()
    tens = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()
    for size, name in ((100_000, "lakh"), (1000, "thousand"), (100, "hundred")):
        if n >= size:
            rest = f" {in_words(n % size)}" if n % size else ""
            return f"{in_words(n // size)} {name}{rest}"
    return ones[n] if n < 20 else tens[n // 10] + (f" {ones[n % 10]}" if n % 10 else "")


def bill_page(seed: int, omit: tuple[str, ...] = ()) -> tuple[Image.Image, dict[str, str | None]]:
    """A plain printed bill and what it says. GSTINs use the unassigned holder letter X, so none can be real."""
    rng = random.Random(seed)
    w, h = rng.choice([(1240, 1754), (1000, 1414), (827, 1169)])
    s = w / 1240
    inter = seed % 3 == 0
    pan = lambda: "".join(rng.choices("ABCDEFGHJKLMNPQRSTUVWXYZ", k=3)) + "X" + rng.choice("ABCDEFGHJK") + \
        f"{rng.randrange(10000):04d}" + rng.choice("ABCDEFGHJK")
    state = rng.choice([("27", "Maharashtra"), ("29", "Karnataka"), ("33", "Tamil Nadu"), ("07", "Delhi")])
    items = [(rng.choice(["Steel bolts M8", "Copper wire 2.5mm", "Paint 4L", "LED tube 20W", "PVC pipe 1in", "Cement bag"]),
              rng.randrange(1, 40), rng.randrange(500, 90000) / 100) for _ in range(rng.randrange(2, 7))]
    taxable = round(sum(q * r for _, q, r in items), 2)
    tax = round(taxable * 0.18, 2)
    half = round(tax / 2, 2)
    money = lambda x: f"{x:,.2f}"
    truth: dict[str, str | None] = {
        "supplier_name": rng.choice(["Vindhya Traders", "Lotus Hardware Mart", "Kaveri Electricals", "Sample Steel Works"]),
        "supplier_gstin": state[0] + pan() + "1Z" + rng.choice("0123456789ABCDEF"),
        "buyer_gstin": "27" + pan() + "1Z" + rng.choice("0123456789ABCDEF"),
        "invoice_no": f"{rng.choice(['INV', 'GST', 'A'])}/{rng.randrange(24, 27)}-{rng.randrange(1, 9999):04d}",
        "invoice_date": f"{rng.randrange(1, 29):02d}/{rng.randrange(1, 13):02d}/2026",
        "place_of_supply": "Maharashtra (27)",
        "taxable_value": money(taxable), "cgst": None if inter else money(half), "sgst": None if inter else money(half),
        "igst": money(tax) if inter else None, "total": money(taxable + (tax if inter else 2 * half)),
        "amount_in_words": None,
    }
    if seed % 2:
        whole, paise = divmod(round(taxable * 100) + round((tax if inter else 2 * half) * 100), 100)
        truth["amount_in_words"] = f"Rupees {in_words(whole)} and {in_words(paise)} paise only".title()
    truth.update(dict.fromkeys(omit))
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)

    def text(x, y, t, size=22, bold=False):
        d.text((x * s, y * s), t, fill="black", font=ImageFont.load_default(max(9, round(size * s))),
               stroke_width=int(bold))

    def labelled(x, y, label, name):
        if truth[name]:
            text(x, y, f"{label}: {truth[name]}")

    text(480, 50, "TAX INVOICE", 34, True)
    if truth["supplier_name"]:
        text(80, 130, truth["supplier_name"], 30, True)
    labelled(80, 180, "GSTIN", "supplier_gstin")
    labelled(760, 130, "Invoice No", "invoice_no")
    labelled(760, 170, "Date", "invoice_date")
    text(80, 270, "Bill to: Meridian Stores", 24, True)
    labelled(80, 310, "GSTIN", "buyer_gstin")
    labelled(80, 350, "Place of supply", "place_of_supply")
    y = 440
    for x, head in ((90, "Description"), (560, "Qty"), (720, "Rate"), (960, "Amount")):
        text(x, y, head, 22, True)
    for name, q, r in items:
        y += 46
        d.line((80 * s, (y - 8) * s, 1160 * s, (y - 8) * s), fill="gray")
        for x, cell in ((90, name), (560, str(q)), (720, money(r)), (960, money(q * r))):
            text(x, y, cell)
    y += 90
    for label, name in (("Taxable value", "taxable_value"), ("CGST 9%", "cgst"), ("SGST 9%", "sgst"),
                        ("IGST 18%", "igst"), ("Total", "total")):
        if truth[name]:
            text(700, y, label, 24, name == "total")
            text(960, y, truth[name], 24, name == "total")
            y += 44
    if truth["amount_in_words"]:
        text(80, y + 40, f"Amount in words: {truth['amount_in_words']}")
    return im, truth


def requests(model: Path, pages: int = 15) -> list[Request]:
    out = []
    for name, prompt in EXAMPLES:
        with Image.open(model / "examples/assets" / f"{name}.png") as im:
            out.append(Request.of([im], prompt, 3000))
    return out + [Request.of([bill_page(seed)[0]], FIELDS_PROMPT, 512) for seed in range(pages)]


def parse_json(text: str):
    """The outermost JSON object in an answer, or None."""
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m[0]) if m else None
    except json.JSONDecodeError:
        return None


def leaves(value, path: str = "") -> dict[str, str]:
    """Every value in nested JSON, by path."""
    if isinstance(value, dict):
        return {k: v for name, x in value.items() for k, v in leaves(x, f"{path}/{name}").items()}
    if isinstance(value, list):
        return {k: v for i, x in enumerate(value) for k, v in leaves(x, f"{path}/{i}").items()}
    return {path: str(value)}


def compare(ref: Cache, other: Cache) -> dict:
    same, diffs, first, rows = 0, [], [], []
    fields, field_diffs, prompt_diffs = 0, [], 0
    keys = sorted(ref.lines.keys() & other.lines.keys())
    for key in keys:
        a, b = ref.get(key), other.get(key)
        prompt_diffs += a.prompt_tokens != b.prompt_tokens
        x, y = parse_json(a.text), parse_json(b.text)
        if isinstance(x, dict):  # short plain answers are one field each; longer plain text is left to "exact"
            x, y = leaves(x), leaves(y) if isinstance(y, dict) else {}
        elif len(a.tokens) <= 40:
            x, y = {"answer": a.text.strip()}, {"answer": b.text.strip()}
        else:
            x = y = {}
        fields += len(x.keys() | y.keys())
        field_diffs += [{"key": key[:12], "field": f, "reference": x.get(f), "other": y.get(f)}
                        for f in sorted(x.keys() | y.keys()) if x.get(f) != y.get(f)]
        if a.text == b.text:
            same += 1
        else:
            at = next((i for i, (x, y) in enumerate(zip(a.tokens, b.tokens)) if x.text != y.text),
                      min(len(a.tokens), len(b.tokens)))
            gap = a.tokens[at].topk if at < len(a.tokens) else []
            first.append(gap[0][1] - gap[1][1] if len(gap) > 1 else None)
            rows.append({"key": key[:12], "prompt": ref.record(key)["p"][:60], "token": at,
                         "reference": "".join(t.text for t in a.tokens[at:at + 6]),
                         "other": "".join(t.text for t in b.tokens[at:at + 6]), "reference_margin": first[-1]})
        for x, y in zip(a.tokens, b.tokens):
            if x.text != y.text:
                break
            diffs.append(abs(x.logprob - y.logprob))
    diffs.sort()
    q = lambda p: round(diffs[min(len(diffs) - 1, int(p * len(diffs)))], 4) if diffs else None
    return {"compared": len(keys), "exact": same, "exact_rate": round(same / len(keys), 4) if keys else None,
            "fields": fields, "fields_different": len(field_diffs),
            "field_difference_rate": round(len(field_diffs) / fields, 4) if fields else None,
            "prompt_length_differs": prompt_diffs, "tokens_compared": len(diffs),
            "abs_logprob_diff": {"mean": round(statistics.fmean(diffs), 4) if diffs else None, "p50": q(.5),
                                 "p95": q(.95), "p99": q(.99), "max": q(1)},
            "reference": ref.sources(), "other": other.sources(), "field_differences": field_diffs, "differences": rows}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("queue")
    q.add_argument("jobs", type=Path)
    q.add_argument("--model", type=Path, required=True)
    q.add_argument("--pages", type=int, default=15)
    c = sub.add_parser("compare")
    c.add_argument("reference", type=Path)
    c.add_argument("other", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "queue":
        jobs = JobQueue(a.jobs)
        for r in requests(a.model, a.pages):
            jobs.add(r)
        print(f"{len(jobs.pending())} requests in {a.jobs}")
    else:
        print(json.dumps(compare(Cache(a.reference), Cache(a.other)), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
