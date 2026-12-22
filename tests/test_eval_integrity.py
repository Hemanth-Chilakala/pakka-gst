"""evaluate.py must stop, loudly, whenever the released files do not support the numbers."""
import gzip
import json
import shutil

import pytest
from PIL import Image, ImageDraw

import evaluate
from eval_fake import FakeModel, schema_answer
from evals import collect, config, evidence, truth
from evals.receipts import Receipts, look, rules
from evals.truth import IntegrityError, Page
from pakka.reader import JobQueue, ReplayReader
from pakka.reader.cache import Cache, dumps
from pakka.signals.layout import Word, segments_from_transcript

LINES = [("SUBTOTAL", "50,000"), ("PB1 10%", "5,000"), ("TOTAL", "55,000"), ("CASH", "60,000"), ("CHANGE", "5,000")]
GOLD = {"subtotal": ["50,000"], "discount": [], "service_charge": [], "tax": ["5,000"], "total": ["55,000"], "cash_paid": ["60,000"],
        "change": ["5,000"], "card_paid": []}


class Witness:
    def __init__(self, folder):
        self.dir = folder

    def words(self, image):
        self.dir.mkdir(exist_ok=True)
        (self.dir / f"{collect.image_sha(image)}.{collect.WITNESS}.json").write_text("[]")
        return [Word(w, (10 + 150 * j, 10 + 30 * i, 100 + 150 * j, 30 + 30 * i), 95.0, 10 * i + j)
                for i, row in enumerate(LINES) for j, w in enumerate(row)]


def receipt(n):
    im = Image.new("RGB", (400, 200), "white")
    ImageDraw.Draw(im).text((10, 10), f"receipt {n}\n" + "\n".join(" ".join(x) for x in LINES), fill="black")
    return im


def answer(prompt, shas, rng):
    if prompt.startswith("Extract these fields"):
        return schema_answer(prompt, {k: (v or [None])[0] for k, v in GOLD.items()}, rng, slip=6)
    if prompt.startswith("Extract all text"):
        return "<table>" + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in LINES) + "</table>"
    for key, words in (("subtotal", "subtotal"), ("cash_paid", "in cash"), ("change", "change"), ("total", "total amount to pay"), ("tax", "tax amount")):
        if words in prompt:
            return GOLD[key][0]
    return "I don't know"


@pytest.fixture(scope="module")
def released(tmp_path_factory):
    """A complete small release: 30 receipts, cached answers, evidence and a frozen test set."""
    root = tmp_path_factory.mktemp("release")
    pages, images = [], {}
    for role, n in (("fit", 10), ("calibrate", 10), ("test", 10)):
        for i in range(n):
            d = f"{role}-{i}"
            images[d] = receipt(d)
            fields = {k: {"present": bool(v), "legible": True, "valid": True, "gold": v} for k, v in GOLD.items()}
            sha = collect.image_sha(images[d])
            pages.append(Page(d, d, role, "receipt", fields, sha, apart=(d, sha)))
    model, jobs, cache = FakeModel(answer), JobQueue(root / "jobs"), root / "cache"
    cache.mkdir()
    for turn in range(5):
        reader, docs = ReplayReader(cache, jobs=root / "jobs"), []
        for p in pages:
            try:
                docs.append(collect.one("cord", images[p.doc_id], p, reader, Witness(cache / "witness")))
            except collect.MissingGeneration:
                pass
        if len(docs) == len(pages):
            break
        with open(cache / "fake.jsonl", "a", encoding="utf-8") as f:
            for req in jobs.pending():
                f.write(dumps(model(req)) + "\n")
        jobs.discard({r.key for r in jobs.pending()})
    assert turn == 2 and len(docs) == 30      # two reads at once, then the crops, then nothing is missing
    evidence.write(cache / "evidence" / "cord.jsonl.gz", docs)
    return root, pages


@pytest.fixture
def site(released, tmp_path, monkeypatch):
    root, pages = released
    shutil.copytree(root / "cache", tmp_path / "cache")
    monkeypatch.setattr(config, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(config, "EVIDENCE", tmp_path / "cache" / "evidence")
    monkeypatch.setattr(config, "FROZEN", tmp_path / "frozen.json")
    monkeypatch.setitem(truth.LOADERS, "cord", lambda tier: pages)
    monkeypatch.setattr(truth, "test_hash", lambda d: "abc")
    truth.freeze("cord")
    return tmp_path, pages


def run(site):
    return evaluate.main(["--only", "cord", "--tier", "S", "--out", str(site[0] / "out"), "--samples", "100", "--workers", "2"])


def edit_evidence(site, change):
    path = config.EVIDENCE / "cord.jsonl.gz"
    docs = evidence.read(path)
    change(docs)
    evidence.write(path, list(docs.values()))


def test_a_complete_release_evaluates(site, capsys, monkeypatch):
    from evals import run as run_mod

    frames = run_mod.load("cord", "S", Cache(config.CACHE))
    assert len(frames["test"]) == 80 and frames["test"].native_ran
    cost = frames["test"].cost["test-0"]
    assert cost["page"]["calls"] == 2 and cost["native"]["calls"] == 1 and cost["page"]["tokens_in"] == 200


def test_missing_model_answer_stops(site, capsys):
    lines = (config.CACHE / "fake.jsonl").read_text(encoding="utf-8").splitlines(True)
    (config.CACHE / "fake.jsonl").write_text("".join(lines[1:]), encoding="utf-8")
    assert run(site) == 1 and "is not in the cache" in capsys.readouterr().err


def test_edited_answer_stops(site, capsys):
    path = config.CACHE / "fake.jsonl"
    rec = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    text = path.read_text(encoding="utf-8").replace(json.dumps(rec["p"])[1:40], "Another prompt, same key, and so on....")
    path.write_text(text, encoding="utf-8")
    assert run(site) == 1 and "does not match its own key" in capsys.readouterr().err


def test_missing_or_changed_ocr_words_stop(site, capsys, monkeypatch):
    path = sorted((config.CACHE / "witness").iterdir())[0]
    path.write_text("[1]")
    assert run(site) == 1 and "not the ones the evidence was made from" in capsys.readouterr().err
    path.unlink()
    assert run(site) == 1 and "missing in cache/witness" in capsys.readouterr().err
    monkeypatch.setattr(config, "WITHHELD", ("cord",))       # as for DUDE: the hash is released, the words are not
    evidence.verify("cord", site[1], evidence.read(config.EVIDENCE / "cord.jsonl.gz"), Cache(config.CACHE))


def test_long_page_text_is_not_released_for_a_withheld_set(site, monkeypatch):
    docs = evidence.read(config.EVIDENCE / "cord.jsonl.gz")
    docs["test-1"]["rows"][0]["read_b"] = "word " * 300
    evidence.verify("cord", site[1], docs, Cache(config.CACHE))
    monkeypatch.setattr(config, "WITHHELD", ("cord",))
    with pytest.raises(IntegrityError, match="long text"):
        evidence.verify("cord", site[1], docs, Cache(config.CACHE))


def test_a_gst_split_is_used_only_when_its_author_marked_it_final(tmp_path, monkeypatch):
    from bench.gst.generate import set_hash

    row = {"id": "a", "sha256": "x", "fields": {}, "planted": [], "attack": None}
    (tmp_path / "fit.jsonl").write_text(json.dumps(row) + "\n")
    monkeypatch.setattr(truth, "gst_folder", lambda d="gst": tmp_path)
    monkeypatch.setenv("PAKKA_GST", str(tmp_path))
    with pytest.raises(IntegrityError, match="not final yet"):
        truth.check_final("fit")
    (tmp_path / "fit.FROZEN").write_text(set_hash([row]) + "  2026-12-22\n")
    truth.check_final("fit")
    (tmp_path / "fit.jsonl").write_text(json.dumps(row | {"sha256": "y"}) + "\n")
    with pytest.raises(IntegrityError, match="not the split marked"):
        truth.check_final("fit")


def test_nothing_from_an_unfrozen_test_set_is_queued(site):
    config.FROZEN.unlink()
    with pytest.raises(IntegrityError, match="not frozen"):
        collect.collect(["cord"], "S", ("test",), config.CACHE, site[0] / "jobs")
    assert not (site[0] / "jobs").exists()


def test_changed_test_set_stops(site, capsys, monkeypatch):
    monkeypatch.setattr(truth, "test_hash", lambda d: "abd")
    assert run(site) == 1 and "test set changed" in capsys.readouterr().err
    with pytest.raises(IntegrityError, match="already frozen"):
        truth.freeze("cord")


def test_unfrozen_test_set_stops(site, capsys):
    config.FROZEN.unlink()
    assert run(site) == 1 and "not frozen" in capsys.readouterr().err


def test_overlap_between_splits_stops(site, capsys, monkeypatch):
    pages = list(site[1])
    twin = Page("copy", "copy", "test", "receipt", pages[0].fields, pages[0].image_sha, apart=("copy", pages[0].image_sha))
    monkeypatch.setitem(truth.LOADERS, "cord", lambda tier: [*pages, twin])
    assert run(site) == 1 and "is in both fit and test" in capsys.readouterr().err


def test_dropped_page_and_other_image_stop(site, capsys):
    edit_evidence(site, lambda d: d.pop("test-3"))
    assert run(site) == 1 and "no evidence for 1 of 30" in capsys.readouterr().err
    edit_evidence(site, lambda d: d.__setitem__("test-3", {**d["test-2"], "doc_id": "test-3"}))
    assert run(site) == 1 and "another image" in capsys.readouterr().err


def test_collect_refuses_other_pixels(released):
    _, pages = released
    with pytest.raises(IntegrityError, match="other pixels"):
        collect.one("cord", receipt("someone else"), pages[0], None, None)


def test_public_test_sets_are_the_frozen_ones():
    for name in ("cord", "dude"):
        truth.check_frozen(name)
        for tier in ("S", "M", "L"):
            truth.load(name, tier)


def test_tiers_are_nested():
    for name in ("cord", "dude"):
        small, mid, large = ({(p.role, p.doc_id, f) for p in truth.load(name, t) for f in p.fields} for t in "SML")
        assert small < mid < large


# ---------------------------------------------------------------------------------------------- receipt adapter
def test_receipt_label_and_rules():
    segs = segments_from_transcript(answer("Extract all text", None, None))
    D = lambda x: next(iter(collect.truth.judge.cord_amounts(x)))
    assert look("total", D("55,000"), segs)[0] == 1.0 and look("subtotal", D("55,000"), segs)[0] == 0.3
    assert look("subtotal", D("51,000"), segs)[:2] == (0.0, [D("50,000")])
    v = {k: (D(x[0]) if x else None) for k, x in GOLD.items()}
    assert [ok for _, ok in rules(v)] == [True, True]
    assert [ok for _, ok in rules(v | {"total": D("56,000")})] == [False, False]
    assert [ok for _, ok in rules(v | {"subtotal": D("55,000")})][1]      # tax inside the prices


def test_challenge_set_reads_the_other_authors_format(monkeypatch, tmp_path):
    field = lambda v, **kw: {"printed": v, "canonical": v, "present": v is not None, "readable": True, "planted_mistake": False} | kw
    bill = {"doc_id": "CH-1", "image": "a.jpg", "category": "planted_mistake", "fields": {
        "total": field("1,180.00", planted_mistake=True), "igst": field(None), "invoice_no": field("A/1", readable=False), "cgst": field("90.00")}}
    (tmp_path / "manifest.json").write_text(json.dumps({"bills": [bill]}))
    (tmp_path / "a.jpg").write_bytes(b"one")
    monkeypatch.setattr(config, "CHALLENGE", tmp_path)
    monkeypatch.delenv("PAKKA_CHALLENGE", raising=False)
    (page,) = truth.load("challenge", "S")
    assert {n: (f["present"], f["legible"], f["valid"]) for n, f in page.fields.items()} == {
        "total": (True, True, False), "igst": (False, True, True), "invoice_no": (True, False, True), "cgst": (True, True, True)}
    assert truth.right("challenge", "total", page.fields["total"], "1180") and not truth.right("challenge", "igst", page.fields["igst"], "0")
    before = truth.test_hash("challenge")
    (tmp_path / "a.jpg").write_bytes(b"two")
    assert truth.test_hash("challenge") != before
