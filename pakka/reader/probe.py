"""Which prompts work? Asks several wordings about bills with known content and scores the answers.

    python -m pakka.reader.probe queue JOBS [smoke]       queue the calls
    python -m pakka.reader.probe report CACHE [smoke]     markdown: scores per prompt, then every raw answer

Without `smoke`: six plain rendered bills. With it: the 12 bills of bench/gst/smoke, compared with the prompts the
pipeline uses. No bill of the calibrate or test split is ever read here.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageFilter

from pakka import prompts as pipeline
from pakka.signals.crop import crop_box, cut
from pakka.types import GST_FIELDS, MissingGeneration

from .jobs import JobQueue
from .keys import Request
from .replay import ReplayReader
from .validate import FIELDS_PROMPT, bill_page, parse_json
from .views import letterbox

# Read B as it was when the engines were validated. `gate` compares answers to this wording, so it must not follow the pipeline.
FIRST_READ_B = ("Extract all text from this page in reading order. Write tables as HTML. Copy every character exactly as it is "
                "printed. Write [unclear] for text that cannot be read.")
SKELETON = json.dumps(dict.fromkeys(GST_FIELDS))
READ_A = {
    "A1 key list + null rule": FIELDS_PROMPT,
    "A2 model's own template": "Extract the " + ", ".join(GST_FIELDS) + " as JSON.",
    "A3 fill this skeleton": "Fill in this JSON from the document. Keep the keys. Copy each value exactly as printed. "
                             "Leave null if the document does not show it.\n" + SKELETON,
}
READ_B = {
    "B1 OCR of the page": "give me ocr for this page",
    "B2 labels and values as printed": "Transcribe every label and its value outside the item table, exactly as printed, "
                                       "one per line as label: value.",
    "B3 totals block as HTML": "Give me only the tax and totals part of this bill as an HTML table.",
    "B4 GSTINs by position": "Only the GSTINs on this page, as JSON, with whose each one is.",
}
CROP = {
    "C1 ask for the field": "What is the {label} in this image? Reply with the value only, or null if it is not shown.",
    "C2 plain OCR": "Extract all text from this page.",
    "C3 short transcription": "Transcribe the text in this image exactly.",
}
ABSENT = {
    "D1 plain question": "What is the {label}?",
    "D2 with a null rule": "What is the {label}? Reply with the value only, or null if it is not printed on the page.",
}
LABEL = {"supplier_gstin": "supplier's GSTIN", "buyer_gstin": "buyer's GSTIN", "invoice_no": "invoice number",
         "invoice_date": "invoice date", "total": "total amount", "igst": "IGST amount", "cgst": "CGST amount"}
BOXES = {"supplier_gstin": (60, 170, 620, 225), "invoice_no": (740, 118, 1180, 165), "invoice_date": (740, 160, 1180, 205)}


def pages():
    """name -> (image, what is printed)"""
    out = {"clean": bill_page(101), "interstate": bill_page(102), "no buyer GSTIN": bill_page(103, ("buyer_gstin",)),
           "no date": bill_page(104, ("invoice_date",))}
    im, truth = bill_page(105)
    out["blurred"] = (im.filter(ImageFilter.GaussianBlur(im.width / 1240 * 2.2)), truth)
    im, truth = bill_page(106, ("supplier_gstin", "total"))
    out["low resolution, no total"] = (im.resize((620, 877), Image.BILINEAR), truth)
    return out


def calls():
    """(group, prompt name, page, field, what is right, request)"""
    for name, (im, truth) in pages().items():
        for group, prompts in (("read A", READ_A), ("read B", READ_B)):
            for label, prompt in prompts.items():
                yield group, label, name, None, truth, Request.of([im], prompt, 1200)
        for field in ("buyer_gstin", "invoice_date", "supplier_gstin", "total", "igst", "cgst"):
            if truth[field] is None:
                for label, prompt in ABSENT.items():
                    yield "absent", label, name, field, truth, Request.of([im], prompt.format(label=LABEL[field]), 96)
        for field, box in BOXES.items():
            s = im.width / 1240
            crop = im.crop(tuple(round(v * s) for v in box))
            for how, view in (("crop as is", crop), ("letterboxed", letterbox(crop, 1.4 / s))):
                for label, prompt in CROP.items():
                    yield "crop", f"{label}, {how}", name, field, truth, \
                        Request.of([view], prompt.format(label=LABEL[field]), 96)


def smoke_calls():
    """Same shape as `calls`, on the smoke bills. Text that is not legible is not counted as printed."""
    root = Path(__file__).resolve().parents[2] / "bench/gst/smoke"
    reads = {"read A": {"A0 pipeline": (pipeline.READ_A, pipeline.READ_A_TOKENS), **{k: (v, 768) for k, v in READ_A.items()}},
             "read B": {"B0 pipeline": (FIRST_READ_B, 3072), "B1 OCR of the page": (READ_B["B1 OCR of the page"], 3072),
                        "B2 labels and values as printed": (READ_B["B2 labels and values as printed"], 1024),
                        "B3 totals block as HTML": (READ_B["B3 totals block as HTML"], 1024)}}
    for line in (root / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        with Image.open(root / d["image"]) as im:
            im = im.convert("RGB")
        page = f"{d['condition']} {d['id']}"
        fields = d["fields"]
        truth = {k: f["printed"] if f["present"] else None for k, f in fields.items() if not f["present"] or f["legible"]}
        for group, variants in reads.items():
            for label, (prompt, limit) in variants.items():
                yield group, label, page, None, truth, Request.of([im], prompt, limit)
        for field, f in fields.items():
            if not f["present"]:
                for label, prompt in ABSENT.items():
                    yield "absent", label, page, field, truth, Request.of([im], prompt.format(label=pipeline.FIELD_WORDS[field]), 96)
            if field not in truth:
                continue
            # where the value is, or, for an absent field, the band of the page the pipeline would look at
            crop = cut(im, crop_box(im.size, field, tuple(f["box"]) if f["present"] else None, None))
            for how, view in (("crop as is", crop), ("letterboxed", letterbox(crop, 1.0, 6))):
                yield "crop", f"C0 pipeline, {how}", page, field, truth, \
                    Request.of([view], pipeline.crop_question(field), pipeline.CROP_TOKENS)
                yield "crop", f"C1 null rule, {how}", page, field, truth, \
                    Request.of([view], CROP["C1 ask for the field"].format(label=pipeline.FIELD_WORDS[field]), 96)


def norm(v) -> str:
    return re.sub(r"[\s,]|₹|Rs\.?|INR", "", str(v)).casefold()


def refuses(text: str) -> bool:
    return bool(re.search(r"\bnull\b|don.t know|not (contain|shown|show|printed|present|provided|mention|visible|specif|"
                          r"available|include)|no (buyer|supplier|invoice|date|total|igst|cgst|gstin)|"
                          r"cannot|can't|unable|n/a|does not|doesn.t|isn.t", text, re.I))


def grade(group, field, truth, text) -> dict[str, tuple[int, int]]:
    """metric -> (hits, cases)"""
    if group == "read A":
        got = parse_json(text)
        if not isinstance(got, dict):
            return {"valid JSON": (0, 1), "present right": (0, sum(v is not None for v in truth.values()))}
        right = sum(norm(got.get(k)) == norm(v) for k, v in truth.items() if v is not None)
        absent = [k for k, v in truth.items() if v is None]
        return {"valid JSON": (1, 1), "exact keys": (int(list(got) == list(GST_FIELDS)), 1),
                "present right": (right, len(truth) - len(absent)),
                "absent left empty": (sum(got.get(k) in (None, "", "null") for k in absent), len(absent))}
    if group == "read B":
        want = [v for v in truth.values() if v is not None]
        return {"printed values found in the text": (sum(norm(v) in norm(text) for v in want), len(want))}
    if group == "absent":
        return {"declines": (int(refuses(text)), 1)}
    if truth[field] is None:
        return {"absent: declines": (int(refuses(text) or not text.strip()), 1)}
    return {"value found": (int(norm(truth[field]) in norm(text)), 1),
            "value only": (int(norm(text).strip(".") == norm(truth[field])), 1)}


def report(cache: str, source=calls) -> str:
    reader = ReplayReader(cache)
    scores: dict = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    cost: dict = defaultdict(list)
    raw, missing = [], 0
    for group, label, page, field, truth, req in source():
        try:
            g = reader.generate(req.images, req.prompt, max_new_tokens=req.max_new_tokens)
        except MissingGeneration:
            missing += 1
            continue
        marks = grade(group, field, truth, g.text)
        for metric, (hit, of) in marks.items():
            scores[group, label][metric][0] += hit
            scores[group, label][metric][1] += of
        cost[group, label].append((g.prompt_tokens, len(g.tokens)))
        head = f"#### {label} | {page}" + (f" | {field}, printed: {truth[field]}" if field else "")
        raw.append(f"{head}\n\n{', '.join(f'{m} {h}/{n}' for m, (h, n) in marks.items())}\n\n```\n{g.text}\n```\n")
    out = [f"Missing from the cache: {missing}\n" if missing else "", "| Group | Prompt | Score | Prompt tokens | Answer tokens |",
           "|---|---|---|---|---|"]
    for (group, label), metrics in scores.items():
        n = cost[group, label]
        mean = [round(sum(c[i] for c in n) / len(n)) for i in (0, 1)]
        out.append(f"| {group} | {label} | {'; '.join(f'{m} {h}/{t}' for m, (h, t) in metrics.items())} | {mean[0]} | {mean[1]} |")
    return "\n".join([*out, "\n### Raw answers\n", *raw])


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("queue", "report"):
        sys.exit(__doc__)
    chosen = smoke_calls if sys.argv[3:] == ["smoke"] else calls
    if sys.argv[1] == "queue":
        queue = JobQueue(sys.argv[2])
        for *_, request in chosen():
            queue.add(request)
        print(len(queue.pending()), "requests queued")
    else:
        print(report(sys.argv[2], chosen))
