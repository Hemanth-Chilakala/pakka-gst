"""Run the pipeline over the benchmarks and store what it saw (cache/evidence). Needs the page images.

    python -m evals.collect --tier S                     # fit split: use cached answers, queue the missing ones in jobs/
    python -m pakka.reader.batch jobs --backend cuda --model WEIGHTS       # answer the queue
    (repeat both until nothing is missing: the crop re-reads depend on the first answers)

    python evaluate.py --freeze-plan --tier S            # then commit evals/frozen_plan.json
    python -m evals.collect --tier S --roles calibrate   # opens nothing of these splits unless a plan is committed
    python -m evals.collect --tier S --roles test
    python -m evals.collect --check --roles fit calibrate test       # make the released evidence again, compare, and note it in replay.json

The check must have passed for fit before a plan is frozen, and for all splits before anything is scored.

Images: $PAKKA_DATA (public sets, default ~/data/public) and $PAKKA_GST / $PAKKA_CHALLENGE / $PAKKA_PHOTO
(default ~/data/gst, bench/challenge, ~/data/photo).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from pakka.pipeline import Config, Pipeline, ask_all
from pakka.prompts import QA_TOKENS, READ_B, qa_grounded
from pakka.qa import QA
from pakka.reader import MissingGeneration, ReplayReader
from pakka.reader.keys import image_sha
from pakka.signals.beliefs import field_value, is_abstention, json_values
from pakka.signals.upright import turned
from pakka.signals.witness import TesseractWitness

from . import config, evidence, ocr, protocol, truth
from .prompts import GST_NATIVE, GST_TOKENS, RECEIPT_NATIVE, RECEIPT_TOKENS, RECEIPT_WORDS, qa_native
from .receipts import Receipts


GROUNDED = qa_grounded("").partition("Question:")[0]
CODE = protocol.made()["code"]                   # of the files as they were loaded; they may be edited while a long run goes on


class Recorder:
    """Passes calls through and notes which cached answers a page used."""

    def __init__(self, reader, page, page_sha: str):
        self.reader, self.page, self.sha, self.calls, self.stage = reader, page, page_sha, {}, None
        self.upright, self.turned = page, None       # the page as Patram sees it, and its hash and turn if the pipeline turned it

    def _whole(self, image) -> bool:
        """Is this the page itself, as it came in or turned upright?"""
        sha = image_sha(image)
        if not self.turned and sha != self.sha and sorted(image.size) == sorted(self.page.size):
            for degrees in (90, 180, 270):
                if image_sha(turned(self.page, degrees)) == sha:
                    self.upright, self.turned = image, {"degrees": degrees, "image": sha}
        return sha == self.sha or bool(self.turned) and sha == self.turned["image"]

    def generate(self, images, prompt, **kw):
        whole = self._whole(images[0])               # noted even if the answer is missing: the other prompts need the same page
        g = self.reader.generate(images, prompt, **kw)
        stage = self.stage or ("crop" if not whole else "second" if prompt == READ_B or prompt.startswith(GROUNDED) else "page")
        self.calls.setdefault(g.cache_key, stage)
        return g


class Words:
    """Passes OCR requests through and notes which stored files a page used. The pipeline treats missing OCR words as missing
    evidence and goes on; that would quietly change decisions on a machine without Tesseract, so here it stops."""

    def __init__(self, witness, engine: ocr.Engine = ocr.ENGINES["tesseract"], used: dict | None = None):
        self.witness, self.engine, self.used = witness, engine, {} if used is None else used
        if hasattr(witness, "look"):
            self.look = lambda image: self._get("look", engine.look, "an enlarged part of a page", image)

    def words(self, image):
        return self._get("words", self.engine.words, "a page", image)

    def _get(self, how: str, settings: str, what: str, image):
        got, path = getattr(self.witness, how)(image), Path(self.witness.dir) / f"{image_sha(image)}.{settings}.json"
        if got is None or not path.exists():
            raise truth.IntegrityError(f"no OCR words of {self.engine.title} for {what} ({path.name[:12]}...): fetch the complete cache/witness, or {self.engine.install}")
        self.used[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        return got


def _native(reader: Recorder, dataset: str, page, truth_page) -> dict:
    """The native-abstention baseline: one more prompt, no other signal."""
    reader.stage = "native"
    if dataset == "dude":
        gens = ask_all(reader, [([page], qa_native(q), QA_TOKENS) for q in truth_page.question.values()])
        out = {"native": {i: None if is_abstention(g.text) else g.text.strip() for i, g in zip(truth_page.question, gens)},
               "native_failed": [i for i, g in zip(truth_page.question, gens) if g.truncated or not g.text.strip()]}
    else:
        prompt, n = (RECEIPT_NATIVE, RECEIPT_TOKENS) if dataset == "cord" else (GST_NATIVE, GST_TOKENS)
        (g,) = ask_all(reader, [([page], prompt, n)])
        found, broken = json_values(g.text)
        got = {f: getattr(field_value(found, f), "value", None) for f in truth_page.fields}
        out = {"native": {f: None if is_abstention(v) else v for f, v in got.items()},
               "native_failed": [f for f in got if g.truncated or broken or field_value(found, f) is None]}
    reader.stage = None
    return out


def _bill(rec: Recorder, witness, page, truth_page, defend: bool = True):
    """The bill with crop re-reads allowed to replace a value, and, if one did, also the rows when they are not. Both ask the same questions."""
    run = lambda adopt: Pipeline(rec, witness, config=Config(defend=defend, adopt_crop=adopt)).examine(page, truth_page.doc_id, truth_page.group)
    got = run(True)
    replaced = any(r.after.value != r.before.value for r in got.rows)
    return got, {"kept_rows": [r.to_json() for r in run(False).rows]} if replaced else {}


def one(dataset: str, page, truth_page, reader, witness) -> dict:
    """Evidence for one page. Raises MissingGeneration when an answer is not cached yet (it is then queued)."""
    page = page.convert("RGB")
    sha = image_sha(page)
    if truth_page.image_sha and sha != truth_page.image_sha:
        raise truth.IntegrityError(f"{dataset}/{truth_page.doc_id}: this image has other pixels than the frozen one. "
                                   "Check the pinned versions in docs/DATA.md.")
    rec, missing, rows, flags, native = Recorder(reader, page, sha), None, [], [], {}
    used: dict[str, str] = {}
    engines, given = ocr.engines(dataset), witness if isinstance(witness, (list, tuple)) else [witness] if witness else []
    if given and len(given) != len(engines):
        raise truth.IntegrityError(f"{dataset}: {len(given)} OCR engines were passed, and this set uses {len(engines)} ({', '.join(e.title for e in engines)})")
    words = [Words(w, e, used) for w, e in zip(given, engines)]
    witness = words if len(words) > 1 else words[0] if words else None         # an adapter that knows one engine only gets that one
    try:
        if dataset == "dude":
            qa = QA(rec, witness)
            for item, question in truth_page.question.items():
                try:
                    got = qa.examine(page, question, truth_page.doc_id, truth_page.group)
                    got.rows[0].name = item
                    rows += got.rows
                    flags += got.flags
                except MissingGeneration as e:
                    missing = missing or e
        else:
            if dataset == "cord":
                got = Receipts(rec, witness).examine(page, truth_page.doc_id, truth_page.group)
            else:
                got, native = _bill(rec, witness, page, truth_page)
            rows, flags = got.rows, got.flags
            if dataset == "gst" and truth_page.role == "test" and "instruction_like_text" in flags:
                rec.stage = "open"                   # the same page with the injection defence switched off
                undefended, kept = _bill(rec, witness, page, truth_page, defend=False)
                native |= {"open_rows": [r.to_json() for r in undefended.rows]} | {f"open_{k}": v for k, v in kept.items()}
    except MissingGeneration as e:
        missing = e
    if truth_page.role == "test":
        try:
            native |= _native(rec, dataset, rec.upright, truth_page)          # the baselines get the upright page too
        except MissingGeneration as e:
            missing = missing or e
    if missing:
        raise missing
    return {"doc_id": truth_page.doc_id, "made": protocol.made() | {"code": CODE}, "images": [sha], "witness": [{"file": k, "sha256": v} for k, v in sorted(used.items())], "flags": sorted(set(flags)), "rows": [r.to_json() for r in rows],
            "calls": [{"key": k, "stage": s, "sha256": evidence.content(reader.cache.record(k))} for k, s in sorted(rec.calls.items())], **({"turned": rec.turned} if rec.turned else {}), **native}


# ------------------------------------------------------------------------------------------------ images
def image_of(dataset: str, p):
    from PIL import Image

    if dataset == "dude":
        from bench.public import dude
        return dude.render(dude.pdf_path(p.doc_id, "val" if p.role == "test" else "train"))
    if dataset == "cord":
        return Image.open(cord_png(p.doc_id))
    if (dataset, p.role) not in _FILES:
        _FILES[dataset, p.role] = truth.gst_images(dataset, p.role)
    path, sha = _FILES[dataset, p.role][p.doc_id]
    data = path.read_bytes()
    if sha and hashlib.sha256(data).hexdigest() != sha:
        raise truth.IntegrityError(f"{dataset}/{p.doc_id}: {path} is not the file in the manifest. Generate the set again.")
    return Image.open(io.BytesIO(data))


def cord_png(doc_id: str) -> Path:
    from bench.public.sources import ROOT

    return ROOT / "cord" / "png" / f"{doc_id}.png"


def unpack_cord(ids: set[str]) -> None:
    """The receipts sit inside large tables; write the ones we need as files once."""
    from bench.public import cord

    todo = {i for i in ids if not cord_png(i).exists()}
    for doc_id, (im,) in cord.images(todo) if todo else ():
        cord_png(doc_id).parent.mkdir(parents=True, exist_ok=True)
        im.save(cord_png(doc_id), compress_level=1)


_FILES: dict[tuple[str, str], dict] = {}


# ------------------------------------------------------------------------------------------------ all pages
_READER = None


def _work(dataset: str, cache: str, jobs: str | None, page) -> tuple[str, dict | str]:
    global _READER
    if _READER is None:
        _READER = ReplayReader(cache, jobs=jobs)
    try:
        return "ok", one(dataset, image_of(dataset, page), page, _READER, ocr.witnesses(dataset, Path(cache) / "witness"))
    except MissingGeneration:
        return "missing", page.doc_id


def collect(names: list[str], tier: str, roles, cache: Path = config.CACHE, jobs: Path | None = None, workers: int = 3) -> dict:
    """One pass. Returns {set: (pages done, pages waiting for the model)}; writes evidence for sets that are complete.

    For any split but fit, the committed plan is checked before a page is loaded or a request is queued."""
    protocol.require(tier, roles)
    out = {}
    for name in names:
        if "test" in roles:
            truth.check_frozen(name)                 # no test item reaches the model before its set is final
        for role in roles if name == "gst" else ():
            truth.check_final(name, role)
        pages = truth.load(name, tier, roles)
        if not pages:                                # the challenge set and the photos are test pages only
            continue
        if name == "cord":
            unpack_cord({p.doc_id for p in pages})
        with ProcessPoolExecutor(workers) as pool:
            res = list(pool.map(partial(_work, name, str(cache), str(jobs) if jobs else None), pages, chunksize=4))
        done = [r for s, r in res if s == "ok"]
        out[name] = (len(done), len(pages) - len(done))
        if len(done) == len(pages):
            path = cache / "evidence" / f"{name}.jsonl.gz"
            old = evidence.read(path) if path.exists() else {}
            evidence.write(path, list({**old, **{d["doc_id"]: d for d in done}}.values()))
            if name == "cord":
                _tesseract(cache, [d for d in pages])
    return out


def _tesseract(cache: Path, pages) -> None:
    if got := _tesseract_reads(cache, pages):
        (cache / "evidence" / "cord_tesseract.json").write_text(got, encoding="utf-8", newline="\n")


def _tesseract_reads(cache: Path, pages) -> str:
    from .tesseract import receipt

    witness = TesseractWitness(cache / "witness")
    got = {p.doc_id: receipt(witness.words(image_of("cord", p).convert("RGB"))) for p in pages if p.role == "test"}
    return json.dumps(got, indent=0, sort_keys=True) + "\n" if got else ""


def set_tier(tier: str, cache: Path = config.CACHE) -> None:
    (cache / "evidence").mkdir(parents=True, exist_ok=True)
    (cache / "evidence" / "tier.json").write_text(json.dumps({"tier": tier}) + "\n", encoding="utf-8", newline="\n")


def live(names: list[str], tier: str, backend: str | None = None, model: str | None = None) -> None:
    """Collect, answer what is missing with the real model, and repeat until nothing is missing."""
    from pakka.reader import batch

    backend, model = backend or os.environ.get("PAKKA_BACKEND", "cuda"), model or os.environ.get("PAKKA_MODEL")
    if not model:
        raise truth.IntegrityError("--live needs the Patram 1.5 weights: set PAKKA_MODEL to their folder (and PAKKA_BACKEND=cpu without a GPU)")
    protocol.require(tier, config.ROLES)
    jobs = config.ROOT / "jobs"
    for turn in range(6):
        state = collect(names, tier, config.ROLES, jobs=jobs)
        print(f"pass {turn + 1}: " + ", ".join(f"{n} {d} done, {m} waiting" for n, (d, m) in state.items()), file=sys.stderr)
        if not any(m for _, m in state.values()):
            set_tier(tier)
            return
        batch.main([str(jobs), "--backend", backend, "--model", model, "--cache", str(config.CACHE)])
    raise truth.IntegrityError("the model still leaves requests unanswered after 6 passes; see the output above")


def remade(dataset: str, cache: str, live: bool, page) -> dict | None:
    global _READER
    if _READER is None:
        _READER = ReplayReader(cache)
    try:
        return one(dataset, image_of(dataset, page), page, _READER, ocr.witnesses(dataset, Path(cache) / "witness", live=live))
    except MissingGeneration:
        return None


def _again(dataset: str, cache: str, live: bool, page) -> str | None:
    d = remade(dataset, cache, live, page)
    return d and evidence.digest({page.doc_id: d}, [page.doc_id])


def check(names: list[str], tier: str, roles=config.ROLES, cache: Path | None = None, workers: int = 3) -> int:
    """Make the evidence again from images and stored answers and compare all of it, rows included. A split is noted in replay.json only if
    every page of it came out equal."""
    protocol.require(tier, roles)
    cache = cache or config.CACHE
    bad, folder = 0, cache / "evidence"
    for name in names:
        pages = truth.load(name, tier, roles)
        if not pages:
            continue
        if name == "cord":
            unpack_cord({p.doc_id for p in pages})
        docs = evidence.read(folder / f"{name}.jsonl.gz")
        # Released words only. The OCR engines are asked just where they may not be released; other words then show as a difference.
        with ProcessPoolExecutor(workers) as pool:
            got = list(pool.map(partial(_again, name, str(cache), name in config.WITHHELD), pages, chunksize=4))
        for role in [r for r in config.ROLES if any(p.role == r for p in pages)]:
            mine = [(p, g) for p, g in zip(pages, got) if p.role == role]
            other = sum(p.doc_id not in docs or g != evidence.digest(docs, [p.doc_id]) for p, g in mine)
            beside = _tesseract_reads(cache, pages) if name == "cord" and role == "test" else ""
            stored = folder / "cord_tesseract.json"
            if beside and (not stored.exists() or beside != stored.read_text(encoding="utf-8")):
                other += 1
                print(f"{stored.name} differs")
            known = evidence.note(folder)                       # read again: another process may have noted another set
            known.setdefault(name, {}).pop(role, None)
            if not other:
                known[name][role] = evidence.noted(name, role, docs, [p.doc_id for p, _ in mine], folder)
            (folder / "replay.json").write_text(json.dumps(known, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
            print(f"{name}/{role}: {len(mine)} pages made again, {other} differ" + (f" ({sum(g is None for _, g in mine)} miss an answer)" if other else ""), flush=True)
            bad += other
    return int(bool(bad))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", choices=["S", "M", "L"], default=config.DEFAULT_TIER)
    ap.add_argument("--only", nargs="+", choices=list(truth.LOADERS))
    ap.add_argument("--roles", nargs="+", choices=config.ROLES, default=["fit"])
    ap.add_argument("--jobs", type=Path, default=Path("jobs"))
    ap.add_argument("--cache", type=Path, default=config.CACHE)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    names = a.only or [n for n in truth.LOADERS if truth.available(n)]
    if a.check:
        return check(names, a.tier, a.roles, a.cache, a.workers)
    state = collect(names, a.tier, a.roles, a.cache, a.jobs, a.workers)
    for n, (done, waiting) in state.items():
        print(f"{n}: {done} pages done, {waiting} waiting for the model")
    if any(w for _, w in state.values()):
        print(f"\nAnswer the queue, then run this again:\n  python -m pakka.reader.batch {a.jobs} --backend cpu --model WEIGHTS")
        return 3
    if "test" in a.roles:
        set_tier(a.tier, a.cache)
    return 0


if __name__ == "__main__":
    sys.exit(main())
