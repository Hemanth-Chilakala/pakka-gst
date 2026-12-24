"""Version 2's evaluation: the switch between the two worlds, the rules of the plan, and that version 1 stays as it is."""
import json

import pytest

from evals import asked, collect, config, evidence, ocr, photos, protocol, truth
from evals.truth import IntegrityError
from pakka.prompts import READ_A, READ_B, crop_question
from pakka.reader.cache import dumps, encode
from pakka.reader.keys import MODEL_REVISION, Request, cache_key

V1 = {r: config.ROOT / "bench/public/manifests" / f"cord_{r}.jsonl" for r in ("fit", "calibrate", "test")}
SHA = "ab" * 32
MINE = {"name": "x", "sha256": SHA, "revision": f"{MODEL_REVISION}+x-{SHA[:12]}", "engine": "transformers-cuda+x/fp16"}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """`evals2.world` changes the settings of `evals` for the whole process. Here they are put back afterwards."""
    from bench.public import subsets

    mods = [asked, collect, config, evidence, ocr, photos, protocol, truth, subsets]
    before = [dict(vars(m)) for m in mods]
    monkeypatch.setenv("PAKKA_V2", "stock")
    from evals2 import world as w

    (tmp_path / "adapter.json").write_text(json.dumps(MINE))
    for name, value in {"CACHE2": tmp_path / "cache2", "HERE": tmp_path, "ADAPTER": tmp_path / "adapter.json", "NO_ADAPTER": tmp_path / "no.json"}.items():
        monkeypatch.setattr(w, name, value)
    w.enter("stock")
    yield w
    for m, was in zip(mods, before):
        vars(m).update(was)


def rec(prompt, revision=MODEL_REVISION, be="transformers-cuda", images=("0" * 64,)):
    r = Request(list(images), prompt, 10, 5, revision)
    return encode(r, [], 1, .1, be, "fp16")


def test_version_1_is_as_it_was(world):
    assert "evals2/world.py" in protocol.code() and "tune/engine.py" not in protocol.code()
    world.enter("adapted")
    assert "tune/engine.py" in protocol.code() and config.PLAN.name == "frozen_plan_adapted.json"
    now = world._was["code"]()
    was = json.loads(world._was["plan"].read_text(encoding="utf-8"))["code"]
    assert {k: v for k, v in now.items() if k not in protocol.DISPLAY} == {k: v for k, v in was.items() if k not in protocol.DISPLAY}


def test_after_version_2_the_settings_are_version_1s():
    assert "evals2/world.py" not in protocol.code() and config.PLAN.parent.name == "evals"
    assert not protocol._changed("code", json.loads(config.PLAN.read_text(encoding="utf-8"))["code"], protocol.code())


def test_each_question_goes_to_its_model(world, tmp_path):
    from PIL import Image

    from pakka.reader import JobQueue, MissingGeneration

    page, close = Image.new("RGB", (30, 20)), crop_question("total")
    for which, own in (("stock", MODEL_REVISION), ("adapted", MINE["revision"])):
        world.enter(which)
        reader = collect.ReplayReader("ignored", jobs=tmp_path / which)
        for prompt in (READ_A, READ_B, close):
            with pytest.raises(MissingGeneration):
                reader.generate([page], prompt, max_new_tokens=9)
        assert {r.prompt: r.revision for r in JobQueue(tmp_path / which).pending()} == {READ_A: own, close: own, READ_B: MODEL_REVISION}
        assert asked.cache_key(["1"], READ_A, 9, 5) == cache_key(["1"], READ_A, 9, 5, own)
    assert world.cache_folder("adapted") != world.cache_folder("stock")


def test_the_set_of_adapted_questions_is_the_engines(world):
    pytest.importorskip("torch")
    from tune.engine import ADAPTED

    assert ADAPTED == world.ADAPTED


def test_an_answer_of_the_wrong_model_stops(world, monkeypatch):
    monkeypatch.setitem(world._was, "verify", lambda *a: {})
    page = truth.Page("p", "p", "fit", "clean", {})

    def verify(which, *recs):
        world.enter(which)
        store = {r["k"]: r for r in recs}
        cache = type("C", (), {"record": lambda self, k: store[k]})()
        return evidence.verify("gst", [page], {"p": {"calls": [{"key": k, "stage": "page"} for k in store]}}, cache)

    a, b, own = rec(READ_A), rec(READ_B), rec(READ_A, MINE["revision"], "transformers-cuda+x")
    verify("stock", a, b), verify("adapted", own, b)
    for which, bad in (("adapted", a), ("stock", own), ("adapted", rec(READ_B, MINE["revision"], "transformers-cuda+x")), ("adapted", rec(READ_A, MINE["revision"])),
                       ("stock", rec(READ_A, be="vllm-cuda"))):
        with pytest.raises(IntegrityError, match="answered by"):
            verify(which, bad)


def test_exactly_two_engines_in_the_adapted_world(world):
    cost = lambda e, r: {"gst": {"_engines": {x: {"fit": 1} for x in e}, "_revisions": r}}
    good = cost([world.ENGINE, MINE["engine"]], [MODEL_REVISION, MINE["revision"]])
    with pytest.raises(IntegrityError):
        protocol.one_engine(good)
    world.enter("adapted")
    assert protocol.one_engine(good)[1] == MINE["revision"]
    for bad in (cost([world.ENGINE], [MODEL_REVISION]), cost([world.ENGINE, MINE["engine"], "vllm-cuda/fp16"], [MODEL_REVISION, MINE["revision"]])):
        with pytest.raises(IntegrityError):
            protocol.one_engine(bad)


def test_answers_go_into_the_cache_of_their_model(world, tmp_path):
    from evals2 import steps
    from pakka.reader.cache import Cache

    recs = [rec(READ_B), rec(READ_A, MINE["revision"], "transformers-cuda+x")]
    (tmp_path / "home.jsonl").write_text("".join(dumps(r) + "\n" for r in recs), encoding="utf-8")
    steps.fold([tmp_path / "home.jsonl"], tmp_path / "jobs")
    assert [set(Cache(world.cache_folder(w)).lines) for w in ("stock", "adapted")] == [{recs[0]["k"]}, {recs[1]["k"]}]
    world.enter("adapted")
    assert set(world.cache().lines) == {r["k"] for r in recs}
    (tmp_path / "other.jsonl").write_text(dumps(rec(READ_A, "other", "transformers-cuda+y")) + "\n", encoding="utf-8")
    with pytest.raises(IntegrityError):
        steps.fold([tmp_path / "other.jsonl"], tmp_path / "jobs")


def test_an_answered_request_is_never_sent_again(world, tmp_path):
    """Folding empties the queue of what is answered, by either model, in this session or before; so does collecting. The rest stays, with its images."""
    from evals2 import steps
    from pakka.reader import JobQueue
    from pakka.reader.cache import write_shard

    from PIL import Image

    page, queue = Image.new("RGB", (30, 20)), JobQueue(tmp_path / "jobs")
    old, mine, stock, left = (Request.of([page], p, 9, 5) for p in (READ_B, READ_A, READ_A, "never asked"))
    mine.revision = MINE["revision"]
    for r in (old, mine, stock, left):
        queue.add(r)
    line = lambda r, be: dumps(encode(r, [], 1, .1, be, "fp16"))
    write_shard(world.cache_folder("stock") / "transformers-cuda-fp16.jsonl.gz", [line(old, "transformers-cuda")])
    (tmp_path / "home.jsonl").write_text(line(mine, "transformers-cuda+x") + "\n" + line(stock, "transformers-cuda") + "\n", encoding="utf-8")
    steps.fold([tmp_path / "home.jsonl"], queue.root)
    assert [r.key for r in queue.pending()] == [left.key] and len(list(queue.images.glob("*.png"))) == 1
    queue.add(mine)
    assert steps.prune(queue.root) == 1 and [r.key for r in queue.pending()] == [left.key]


def test_go_or_no_go(world):
    from evals2.plan import go

    stock = {"right": [874, 1000], "invented": [159, 1000], "clean_right": [964, 1000]}
    ok = {"right": [914, 1000], "invented": [159, 1000], "clean_right": [954, 1000]}
    assert go(stock, ok)["go"]
    for k, v in (("right", 913), ("invented", 160), ("clean_right", 953)):
        assert not go(stock, ok | {k: [v, 1000]})["go"]
    with pytest.raises(IntegrityError):
        go(stock, ok | {"right": [914, 999]})


def test_the_bills_are_the_sealed_ones(world, tmp_path, monkeypatch):
    bills = tmp_path / "bills"
    bills.mkdir()
    monkeypatch.setattr(world, "BILLS", bills), monkeypatch.setattr(world, "SEALED", bills / "sealed.json")
    row = lambda split: json.dumps({"id": split, "split": split, "image": "images/a.jpg", "order": 0}) + "\n"
    for role, split in (("fit", "fit"), ("calibrate", "calibrate2"), ("test", "test2")):
        (bills / f"{role}.jsonl").write_text(row(split), encoding="utf-8")
    known = {r: {"sha256": truth._file_hash(bills / f"{r}.jsonl")} for r in ("fit", "calibrate", "test")}
    (bills / "sealed.json").write_text(json.dumps(known))
    assert [(r["split"], r["image"]) for r in truth._rows(truth.gst_manifest("gst", "test"))] == [("test", "gst2_test/images/a.jpg")]
    assert protocol.splits(["gst"])["gst/test"] == known["test"]["sha256"]
    (bills / "test.jsonl").rename(tmp_path / "away")
    assert protocol.splits(["gst"])["gst/test"] == known["test"]["sha256"]          # before the plan only its hash is here
    with pytest.raises(IntegrityError):
        truth.check_final("gst", "test")
    for role in ("test", "calibrate"):
        (bills / f"{role}.jsonl").write_text(row("another"), encoding="utf-8")
        with pytest.raises(IntegrityError):
            protocol.splits(["gst"])


def test_scoring_code_can_be_repaired_until_the_last_decision(world, monkeypatch):
    from evals2 import plan

    v2 = plan.fixed("stock")
    monkeypatch.setattr(protocol, "check", lambda *a: []), monkeypatch.setattr(protocol, "committed", lambda *a: None)
    for which in ("stock", "adapted"):
        world.plan_path(which).write_text(json.dumps({"version2": v2}), encoding="utf-8")
    world.plan_path("adapted").write_text(json.dumps({"version2": plan.fixed("adapted")}), encoding="utf-8")
    assert plan.decided() == ["stock", "adapted"] and not plan.repaired()
    monkeypatch.setattr(plan, "scoring", lambda: v2["scoring"] | {"evals2/score.py": "new"})
    plan.check(world.plan_path("stock"), "stock")
    assert plan.repaired() == ["evals2/score.py"]
    with pytest.raises(IntegrityError, match="scoring"):
        plan.decided()
    monkeypatch.setattr(world, "sealed", lambda: {})
    with pytest.raises(IntegrityError, match="sealed"):
        plan.check(world.plan_path("stock"), "stock")


def test_receipts_no_version_has_opened(world):
    ids = lambda path: [json.loads(x)["doc_id"] for x in path.read_text(encoding="utf-8").splitlines()]
    new, old = {r: ids(world.PUBLIC2 / f"cord_{r}.jsonl") for r in V1}, {r: ids(p) for r, p in V1.items()}
    assert new["fit"] == old["fit"] and new["calibrate"] == old["calibrate"][80:]
    assert not set(new["test"]) & {i for v in old.values() for i in v} and all(i.startswith("cord-train-") for i in new["test"])
    assert {r: len(set(v)) for r, v in new.items()} == world.SIZES["cord"] == {"fit": 200, "calibrate": 220, "test": 254}
    assert (world.PUBLIC2 / "gst/fit.jsonl").read_bytes() == (config.ROOT / "bench/gst/manifests/fit.jsonl").read_bytes()


def test_rules_name_every_system(world):
    from evals2 import plan, score

    r = plan.rules()
    assert set(r["bills"]["systems"]) == set(score.NAMES) and r["target"] == config.TARGET
    assert {k for pair in [r["bills"]["primary"], *r["bills"]["secondary"]] for k in pair} <= set(score.NAMES)


def test_when_the_report_may_say_better(world):
    from evals.summary import Stat
    from evals2 import plan, score

    up, down, flat, none = Stat(.05, .01, .09), Stat(-.05, -.09, -.01), Stat(.01, -.02, .04), Stat(None)
    cases = [(up, flat, "better"), (up, down, "better"), (up, up, "accepts more, and lets more wrong values through"), (up, none, "accepts more; wrong accepts cannot be compared"),
             (down, down, "accepts less"), (flat, down, "not clearly different"), (none, none, "not clearly different"), (Stat(.04, 0.0, .08), flat, "not clearly different")]
    for cover, wrong, words in cases:
        assert score.said({"coverage": cover, "wrong_rate": wrong}) == words and words in plan.rules()["wording"]
    side = lambda bad, n: {"coverage": Stat(.5, .4, .6), "wrong_rate": Stat(bad / n if n else None, 0, .1, bad, n)}
    text = score.headline("A", "B", side(2, 100), side(3, 100), {"coverage": up, "wrong_rate": flat})
    assert text.startswith("**A is better than B.**") and "A met, 2.0%" in text and "B NOT met, 3.0%" in text
    assert score.target(side(0, 0)["wrong_rate"]) == "nothing was accepted"
    text = score.headline("A", "B", side(9, 100), side(3, 100), {"coverage": up, "wrong_rate": up})
    assert "better" not in text and "lets more wrong values through" in text
