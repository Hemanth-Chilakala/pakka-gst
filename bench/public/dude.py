"""DUDE questions on single-page documents.

Only two filters are applied, both on the documents or the dataset's own question type, never on model output:
one page, and no list-type questions (a list can be partly right, which accept/review cannot express).
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from typing import Iterator

from PIL import Image

from .download import dude_annotations, fetch
from .sources import DUDE, ROOT

LONG_SIDE = 1600  # pixels of the rendered page. At or above this size Patram already uses its maximum of 24 crops.
NON_FREE = ("by-nc", "-nd")  # source documents whose own licence forbids our use


def render(pdf: Path, long_side: int = LONG_SIDE) -> Image.Image:
    import pypdfium2 as pdfium  # pinned in docs/DATA.md: another version may give other pixels

    doc = pdfium.PdfDocument(pdf)
    try:
        page = doc[0]
        return page.render(scale=long_side / max(page.get_size())).to_pil().convert("RGB")
    finally:
        doc.close()


def page_count(pdf: Path) -> int:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(pdf)
    try:
        return len(doc)
    finally:
        doc.close()


def pdf_path(doc_id: str, split: str, root: Path = ROOT) -> Path:
    return root / "dude" / "pdf" / split / f"{doc_id}.pdf"


def source_licences(root: Path = ROOT) -> dict[str, str]:
    """Licence stated for each source document, as recorded by the DUDE authors ('' when they give none)."""
    path = fetch(DUDE["source_licences"], root / "dude" / "source_licences.csv", DUDE["source_licences_sha256"])
    with open(path, encoding="utf-8", newline="") as f:
        return {r["url_md5 (filename)"]: (r["licenseurl"] or r["license"] or "").strip() for r in csv.DictReader(f)}


def questions(split: str, root: Path = ROOT) -> dict[str, list[dict]]:
    """Non-list questions per document. Unanswerable questions have no gold value."""
    out = defaultdict(list)
    for a in dude_annotations(root):
        if a["data_split"] == split and a["docId"] not in DUDE["skip_docs"] and "list" not in a["answer_type"]:
            absent = a["answer_type"] == "not-answerable"
            out[a["docId"]].append({
                "item_id": a["questionId"], "question": " ".join(a["question"].split()), "type": a["answer_type"],
                "gold": [] if absent else a["answers"],
                "variants": [] if absent else [v for v in a["answers_variants"] if v]})
    return dict(out)


def load(split: str, root: Path = ROOT) -> Iterator[dict]:
    licences = source_licences(root)
    for doc_id, qs in sorted(questions(split, root).items()):
        path, licence = pdf_path(doc_id, split, root), licences.get(doc_id, "")
        if any(x in licence.lower() for x in NON_FREE) or page_count(path) != 1:
            continue
        yield {"doc_id": doc_id, "image": lambda p=path: render(p), "questions": qs, "source_licence": licence}


def images(doc_ids: set[str], root: Path = ROOT) -> Iterator[tuple[str, list[Image.Image]]]:
    for split in ("train", "val"):
        for doc_id in sorted(doc_ids):
            if (path := pdf_path(doc_id, split, root)).exists():
                yield doc_id, [render(path)]
