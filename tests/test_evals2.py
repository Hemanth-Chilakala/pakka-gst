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
CONFIG = "cd" * 32
MINE = {"name": "x", "sha256": SHA, "config_sha256": CONFIG, "revision": f"{MODEL_REVISION}+x-{SHA[:12]}", "engine": "transformers-cuda+x/fp16", "steps": 5}
RUN = {k: MINE[k] for k in ("name", "steps", "sha256", "config_sha256")}
SECOND = {"name": "y", "steps": 7, "sha256": None, "config_sha256": None}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """`evals2.world` changes the settings of `evals` for the whole process. Here they are put back afterwards."""
    from bench.public import subsets

    mods = [asked, collect, config, evidence, ocr, photos, protocol, truth, subsets]
    before = [dict(vars(m)) for m in mods]
    monkeypatch.setenv("PAKKA_V2", "stock")
    from evals2 import world as w

    (tmp_path / "adapter.json").write_text(json.dumps(MINE))
    (tmp_path / "runs.json").write_text(json.dumps({"runs": [RUN, SECOND]}))
    (tmp_path / "listed.json").write_text(json.dumps({"x": {"adapter_model.safetensors": SHA, "adapter_config.json": CONFIG}}))
    for name, value in {"CACHE2": tmp_path / "cache2", "HERE": tmp_path, "ADAPTER": tmp_path / "adapter.json", "NO_ADAPTER": tmp_path / "no.json", "LISTED": tmp_path / "listed.json", "RUNS": tmp_path / "runs.json"}.items():
        monkeypatch.setattr(w, name, value)
    w.enter("stock")
    yield w
    for m, was in zip(mods, before):
        vars(m).update(was)


def rec(prompt, revision=MODEL_REVISION, be="transformers-cuda", images=("0" * 64,), ad=None):
    r = Request(list(images), prompt, 10, 5, revision)
    return encode(r, [], 1, .1, be, "fp16") | ({"ad": ad} if ad else {})


def session(folder, recs, **changed):
    """What a session brings home: its answers and the hashes of the adapter it loaded."""
    folder.mkdir(exist_ok=True)
    (folder / "answers.jsonl").write_text("".join(dumps(r) + "\n" for r in recs), encoding="utf-8")
    (folder / "adapters.json").write_text(json.dumps({MINE["revision"]: {k: MINE[k] for k in ("name", "sha256", "config_sha256")} | changed}))
    return folder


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

    a, b, own = rec(READ_A), rec(READ_B), rec(READ_A, MINE["revision"], "transformers-cuda+x", ad=[SHA, CONFIG])
    verify("stock", a, b), verify("adapted", own, b)
    for which, bad in (("adapted", a), ("stock", own), ("adapted", rec(READ_B, MINE["revision"], "transformers-cuda+x")), ("adapted", rec(READ_A, MINE["revision"])),
                       ("stock", rec(READ_A, be="vllm-cuda"))):
        with pytest.raises(IntegrityError, match="answered by"):
            verify(which, bad)
    for ad in (None, [SHA, "ef" * 32]):                      # the same weights with another configuration have the same key
        with pytest.raises(IntegrityError, match="both files"):
            verify("adapted", rec(READ_A, MINE["revision"], "transformers-cuda+x", ad=ad))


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
    steps.fold([session(tmp_path / "home", recs)], tmp_path / "jobs")
    assert [set(Cache(world.cache_folder(w)).lines) for w in ("stock", "adapted")] == [{recs[0]["k"]}, {recs[1]["k"]}]
    assert Cache(world.cache_folder("adapted")).record(recs[1]["k"]) == recs[1] | {"ad": [SHA, CONFIG]} and "ad" not in Cache(world.cache_folder("stock")).record(recs[0]["k"])
    world.enter("adapted")
    assert set(world.cache().lines) == {r["k"] for r in recs}
    with pytest.raises(IntegrityError):
        steps.fold([session(tmp_path / "other", [rec(READ_A, "other", "transformers-cuda+y")])], tmp_path / "jobs")


def test_the_configuration_belongs_to_the_adapter(world, tmp_path):
    """lora_alpha changes the answers and not the revision. The session, our list and adapter.json must agree on both files."""
    from evals2 import steps

    mine = [rec(READ_A, MINE["revision"], "transformers-cuda+x")]
    without = session(tmp_path / "a", mine)
    (without / "adapters.json").unlink()
    for home in (without, session(tmp_path / "b", mine, config_sha256="ef" * 32), session(tmp_path / "c", mine, sha256="ef" * 32)):
        with pytest.raises(IntegrityError, match="both files"):
            steps.fold([home], tmp_path / "jobs")
    assert not world.cache_folder("adapted").exists()
    world.ADAPTER.write_text(json.dumps(MINE | {"config_sha256": "ef" * 32}))
    with pytest.raises(IntegrityError, match="not one of the runs"):
        world.adapter()
    world.ADAPTER.write_text(json.dumps(MINE))
    world.LISTED.write_text(json.dumps({"x": {"adapter_model.safetensors": SHA, "adapter_config.json": "ef" * 32}}))
    with pytest.raises(IntegrityError, match="written down"):
        world.adapter()


def test_a_fold_of_nothing_is_no_success(world, tmp_path):
    from evals2 import steps

    empty = session(tmp_path / "empty", [])
    for inputs in ([tmp_path / "missing"], [empty], [], [session(tmp_path / "good", [rec(READ_B)]), tmp_path / "missing"]):
        with pytest.raises(IntegrityError, match="no answers"):
            steps.fold(inputs, tmp_path / "jobs")
    assert not world.cache_folder("stock").exists()


def test_original_patram_has_one_home(world):
    from pakka.reader.cache import write_shard

    a, b, own = rec(READ_A), rec(READ_B), rec(READ_A, MINE["revision"], "transformers-cuda+x")
    write = lambda which, *recs: write_shard(world.cache_folder(which) / "x.jsonl.gz", map(dumps, recs))
    write("stock", a, b), write("adapted", own, b)
    assert len(world.Joint()) == 3
    for bad in (b | {"s": 9.0}, rec(READ_B, images=("1" * 64,))):              # another answer, and one the stock cache does not have
        write("adapted", own, bad)
        with pytest.raises(IntegrityError, match="stock cache"):
            world.Joint()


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
    steps.fold([session(tmp_path / "home", [json.loads(line(mine, "transformers-cuda+x")), json.loads(line(stock, "transformers-cuda"))])], queue.root)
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


def ledger_world(world, monkeypatch, **was):
    """A part 1 that differs from now in the rules, in a scoring file and in 212 receipts, and the entry that accounts for it."""
    from evals2 import plan

    v2 = plan.fixed("stock")
    monkeypatch.setattr(protocol, "committed", lambda *a: None), monkeypatch.setitem(world._was, "check", lambda p, tier: p["splits"] == {"cord/calibrate": "212"} or 1 / 0)
    path = world.plan_path("stock")
    path.write_text(json.dumps({"code": {}, "splits": {"cord/calibrate": "220"}, "settings": {}, "version2": v2 | {"rules": "old", "scoring": v2["scoring"] | {"evals2/score.py": "old"}}}), encoding="utf-8")
    entry = {"plan": truth._file_hash(path), "at": "", "why": "", "pages": 1, "files": {}, "also": {
        "version2": {"rules": ["old", v2["rules"]]}, "scoring": {"evals2/score.py": ["old", v2["scoring"]["evals2/score.py"]]}, "splits": {"cord/calibrate": ["220", "212"]}}}

    def write(*entries, name="stock"):
        world.amendments_path(name).write_text(json.dumps(entries))
        if entries:
            monkeypatch.setattr(world, "RECEIPTS_AMENDED", world.entry_hash(entry))

    return path, entry, write


def test_part_1_changes_only_by_amendment(world, monkeypatch):
    """Rules, scoring code and the 212 receipts: a difference stops, unless the entry starts from the old value and gives the new one."""
    from evals2 import plan

    path, entry, write = ledger_world(world, monkeypatch)
    write(entry)
    plan.check(path, "stock")
    monkeypatch.setattr(world, "RULES", world.HERE / "rules.json")          # now the rules differ from what the entry says
    world.RULES.write_text("{}")
    with pytest.raises(IntegrityError, match="rules"):
        plan.check(path, "stock")


def test_a_ledger_is_checked_when_it_is_read(world, monkeypatch):
    from evals2 import plan

    path, entry, write = ledger_world(world, monkeypatch)
    more = lambda files=None, **also: {**entry, "files": files or {}, "also": also}
    for bad, words in ((more(splits={"cord/calibrate": ["212", "9"]}), "not amended"), (more(settings={"sizes": [None, 1]}), "not amended"), (more(version2={"sealed": [None, 1]}), "not amended"),
                       (more(files={"evals/judge.py": [None, "x"]}), "not amended"), (more(scoring={"evals2/score.py": ["another", "x"]}), "does not start")):
        write(entry, bad)
        with pytest.raises(IntegrityError, match=words):
            plan.check(path, "stock")
    changed = json.loads(json.dumps(entry))
    changed["also"]["splits"]["cord/calibrate"][1] = "211"                   # the known entry with another split
    world.amendments_path("stock").write_text(json.dumps([changed]))
    with pytest.raises(IntegrityError, match="not amended"):
        plan.check(path, "stock")


def test_the_last_decision_closes_the_ledger(world, monkeypatch):
    """Part 2 and no_adapter.json hold the hash of the amendments. A word changed in a reason is enough to stop."""
    from evals2 import plan

    path, entry, write = ledger_world(world, monkeypatch)
    write(entry)
    part2 = world.plan_path("adapted")
    world.enter("adapted")
    decision = {"why": "x", "part1": truth._file_hash(path), "scoring": plan.scoring(), "amendments": world.ledger()}
    final = {"code": {}, "splits": {"cord/calibrate": "212"}, "settings": {}, "version2": plan.fixed("adapted")}
    for file, body, expected in ((part2, final, ["stock", "adapted"]), (world.NO_ADAPTER, decision, ["stock"])):
        write(entry)
        file.write_text(json.dumps(body))
        assert plan.decided() == expected
        monkeypatch.setattr(world, "entry_hash", lambda a: world.RECEIPTS_AMENDED)      # even an entry that passes every other check
        write({**entry, "why": "another reason"})
        with pytest.raises(IntegrityError, match="amendments"):
            plan.decided()
        file.unlink()
    write(entry)
    part2.write_text(json.dumps(final)), world.NO_ADAPTER.write_text(json.dumps(decision))
    with pytest.raises(IntegrityError, match="both there"):
        plan.decided()
    world.NO_ADAPTER.unlink()
    write(name="adapted")
    with pytest.raises(IntegrityError, match="may not exist"):
        plan.decided()


def test_an_amendment_needs_a_reason_for_each_change_and_comes_in_time(world, monkeypatch, tmp_path):
    from evals2 import amend, plan

    monkeypatch.setattr(protocol, "committed", lambda *a: None), monkeypatch.setattr(world, "RESULTS2", tmp_path / "results")
    v2 = plan.fixed("stock")
    write = lambda **change: world.plan_path("stock").write_text(json.dumps({"code": protocol.code(), "splits": {}, "settings": protocol.settings(world.TIER), "version2": v2 | change}), encoding="utf-8")
    write(rules="old")
    for reasons in ({}, {"version2 rules": " "}, {"version2 rules": "a", "evals2/score.py": "b"}):
        with pytest.raises(IntegrityError, match="a reason is needed"):
            amend.amend("why", reasons)
    monkeypatch.setitem(world._was, "splits", lambda names: {"cord/calibrate": "new"})
    with pytest.raises(IntegrityError, match="another experiment"):          # splits and sizes are closed
        amend.amend("why", {"version2 rules": "a", "splits cord/calibrate": "b"})
    monkeypatch.setitem(world._was, "splits", lambda names: {})
    write(version1={})
    with pytest.raises(IntegrityError, match="another experiment"):
        amend.amend("why", {"version2 version1": "a"})
    world.plan_path("adapted").write_text("{}")
    with pytest.raises(IntegrityError, match="last decision"):
        amend.amend("why", {"version2 rules": "a"})


def test_test_bills_stay_closed_until_the_plan_is_complete(world, monkeypatch, tmp_path):
    from bench.public2 import seal
    from evals2 import plan, steps

    monkeypatch.setattr(plan, "decided", lambda: (_ for _ in ()).throw(IntegrityError("part 2 is missing")))
    monkeypatch.setattr(seal, "HERE", tmp_path)
    with pytest.raises(SystemExit, match="part 2 is missing"):
        seal.main(["test", str(tmp_path / "not even opened"), str(tmp_path / "mark")])
    touched = lambda *a, **k: pytest.fail("a page was touched")
    monkeypatch.setattr(steps, "fill", touched), monkeypatch.setattr(collect, "collect", touched), monkeypatch.setattr(collect, "check", touched)
    for step in ("ocr", "collect", "check"):
        for name in ("gst", "photo"):
            assert steps.main(["stock", step, "--only", name, "--roles", "test", "--jobs", str(tmp_path / "q")]) == 1


def test_a_test_set_counts_only_when_its_freeze_is_committed(world, monkeypatch):
    monkeypatch.setitem(world._was, "check_frozen", lambda name: "hash")
    asked_for = []
    monkeypatch.setattr(protocol, "committed", lambda path, why: asked_for.append(path))
    assert truth.check_frozen("cord") == "hash" and asked_for == [config.FROZEN]


def test_each_split_is_built_alone(world, monkeypatch):
    """A crop that replaces a value on a calibrate page leaves the fit data, and so the hash in the plan, as it was."""
    from evals import run
    from pakka.trust import FieldRow, View

    field = {"present": True, "legible": True, "valid": True, "norm": "1", "also": []}
    pages = [truth.Page(r, r, r, "clean", {"total": field}) for r in ("fit", "calibrate")]
    row = [FieldRow("d", "total", "text", View(), View()).to_json()]
    docs = {"fit": {"rows": row}, "calibrate": {"rows": row, "kept_rows": row}}
    monkeypatch.setattr(truth, "load", lambda name, tier, roles: [p for p in pages if p.role in roles]), monkeypatch.setattr(evidence, "read", lambda path: docs)
    monkeypatch.setattr(evidence, "verify", lambda *a: {}), monkeypatch.setattr(evidence, "check_replayed", lambda *a: None)
    monkeypatch.setattr("evals.frame.right", lambda *a: False)
    alone = protocol.fit_data(run.load("gst", world.TIER, None, ("fit",))["fit"])
    both = run.load("gst", world.TIER, None, ("fit", "calibrate"))
    assert protocol.fit_data(both["fit"]) == alone and both["fit"].kept is None and both["calibrate"].kept is not None


def test_which_training_run(world, monkeypatch):
    from evals2 import plan

    first = {"right": [1477, 1580], "invented": [4, 220], "clean_right": [166, 168]}
    ok = {"right": [1493, 1580], "invented": [8, 220], "clean_right": [165, 168]}          # +1.01 points, 8 invented, 0.6 points less on clean pages
    assert plan.better_run(first, ok)["second_replaces_first"]
    for k, v in (("right", 1492), ("invented", 9), ("clean_right", 164)):
        assert not plan.better_run(first, ok | {k: [v, first[k][1]]})["second_replaces_first"]


def test_the_candidates_come_from_the_list(world, monkeypatch, tmp_path):
    """Run 1, then run 2, both with both hashes and the planned number of steps. Never run 2 alone, never another order, and nothing is written on a refusal."""
    import hashlib

    import evaluate_v2 as cli
    from evals2 import plan

    def folder(name, steps, step=None):
        f = tmp_path / name
        f.mkdir(exist_ok=True)
        (f / "adapter_model.safetensors").write_bytes(name.encode()), (f / "adapter_config.json").write_text("{}")
        (f / "training.json").write_text(json.dumps({"step": step or steps, "of": steps}))
        return f

    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    x, y, z = folder("x", 5), folder("y", 7), folder("z", 7)
    world.RUNS.write_text(json.dumps({"runs": [cli.hashes(x), SECOND]}))
    listed = {f.name: {n: sha(f / n) for n in ("adapter_model.safetensors", "adapter_config.json")} for f in (x, y, z)}
    world.LISTED.write_text(json.dumps({"x": listed["x"]})), world.ADAPTER.unlink()
    for bad in (lambda: cli.adapter(y), lambda: cli.adapter(z), lambda: cli.register(y), lambda: cli.register(z), lambda: cli.register(folder("x", 5, 4))):
        with pytest.raises(IntegrityError):
            bad()
    assert not world.ADAPTER.exists() and json.loads(world.RUNS.read_text())["runs"][1] == SECOND
    folder("x", 5), world.LISTED.write_text(json.dumps(listed))
    assert [r["name"] for r in json.loads((config.ROOT / "evals2/runs.json").read_text(encoding="utf-8"))["runs"]] == list(plan.RUN_ORDER)
    monkeypatch.setattr(plan, "RUN_ORDER", ("x", "y"))
    monkeypatch.setattr(plan, "counted", lambda run: run | {"fit": {"right": [{"x": 90, "y": 92}[run["name"]], 100], "invented": [0, 9], "clean_right": [9, 9]}})
    with pytest.raises(IntegrityError, match="not registered"):
        cli.choose("")
    assert not world.ADAPTER.exists() and not (tmp_path / plan.CHOICE).exists()
    cli.choose("it did not end in time")
    assert world.adapter()["name"] == "x"
    cli.register(y), cli.register(y)
    with pytest.raises(IntegrityError, match="both"):
        cli.choose("I prefer the first one")
    cli.choose("")
    assert world.adapter()["name"] == "y" and [r["name"] for r in plan.choose()["runs"]] == ["x", "y"]
    first, second = json.loads(world.RUNS.read_text())["runs"]
    for order in ([second, first], [second], [first | {"sha256": None}, second], [first, second, second]):
        world.RUNS.write_text(json.dumps({"runs": order}))
        with pytest.raises(IntegrityError):
            cli.choose("" if len(order) > 1 else "why")
    world.RUNS.write_text(json.dumps({"runs": [first, second]})), (y / "adapter_model.safetensors").write_bytes(b"other")
    world.LISTED.write_text(json.dumps(listed | {"y": listed["y"] | {"adapter_model.safetensors": sha(y / "adapter_model.safetensors")}}))
    with pytest.raises(IntegrityError, match="registered with other files"):
        cli.register(y)


def test_first_reads_are_judged_as_in_the_evidence(world, monkeypatch, tmp_path):
    """A cut-off answer or one that is no whole JSON object is a failed page, even if a value could be rescued from it. An answer of another engine stops."""
    from evals2 import plan
    from pakka.pipeline import TOPK
    from pakka.prompts import READ_A_TOKENS
    from pakka.reader.cache import write_shard
    from pakka.types import Token

    field = {"present": True, "legible": True, "valid": True, "printed": "7", "norm": "7"}
    pages = [truth.Page(str(i), str(i), "fit", "clean", {"total": field, "cgst": field | {"present": False}}) for i in range(4)]
    monkeypatch.setattr(truth, "load", lambda *a: pages)
    evidence.write(world.cache_folder("stock") / "evidence/gst.jsonl.gz", [{"doc_id": p.doc_id, "images": [p.doc_id * 64]} for p in pages])
    good, cut_off = '{"total": "7", "cgst": "7"}', '{"total": "7", "cgst": "7"'

    def shard(texts, why=None, be="transformers-cuda+x"):
        def one(i, t):
            r = Request([str(i) * 64], READ_A, READ_A_TOKENS, TOPK, MINE["revision"])
            return dumps(encode(r, [Token(t, -.1, [(t, -.1)], 1)], 1, .1, be, "fp16", why if i == 3 else None) | {"ad": [SHA, CONFIG]})
        write_shard(world.cache_folder("adapted") / "x-fp16.jsonl.gz", [one(i, t) for i, t in enumerate(texts)])
        return plan.counted(MINE)["fit"]

    assert shard([good] * 4) == {"right": [4, 4], "invented": [4, 4], "clean_right": [4, 4]}
    three = {"right": [3, 4], "invented": [3, 4], "clean_right": [3, 4]}
    assert shard([good] * 3 + [cut_off]) == three and shard([good] * 4, why="loop") == three
    with pytest.raises(IntegrityError, match="another model or engine"):
        shard([good] * 4, be="bogus")


def test_receipts_no_version_has_opened(world):
    ids = lambda path: [json.loads(x)["doc_id"] for x in path.read_text(encoding="utf-8").splitlines()]
    new, old = {r: ids(world.PUBLIC2 / f"cord_{r}.jsonl") for r in V1}, {r: ids(p) for r, p in V1.items()}
    assert new["fit"] == old["fit"] and set(new["calibrate"]) < set(old["calibrate"][80:])
    assert not set(new["test"]) & {i for v in old.values() for i in v} and all(i.startswith("cord-train-") for i in new["test"])
    assert {r: len(set(v)) for r, v in new.items()} == world.SIZES["cord"] == {"fit": 200, "calibrate": 212, "test": 254}
    assert (world.PUBLIC2 / "gst/fit.jsonl").read_bytes() == (config.ROOT / "bench/gst/manifests/fit.jsonl").read_bytes()


def test_rules_name_every_system(world):
    from evals2 import plan, score

    r = plan.rules()
    assert set(r["bills"]["systems"]) == set(score.NAMES) and r["target"] == config.TARGET
    assert {k for pair in [r["bills"]["primary"], *r["bills"]["secondary"]] for k in pair} <= set(score.NAMES)


def test_the_second_target_uses_its_own_frozen_thresholds(world):
    """The recipe with 1% instead of 2%, from the entry that part 2 holds. Another entry stops."""
    from evals import synthetic
    from evals.frame import build, split
    from evals.systems import SYSTEMS, propose
    from evals2 import plan, score

    r = plan.rules()["bills"]["second_target"]
    assert r["target"] == .01 and set(r["systems"]) <= set(score.NAMES) and "descriptive" in r["added"] and "24 December" in r["added"]
    whole = build("synthetic", synthetic.K, *synthetic.make(docs=(60, 80, 60)))
    f = {x: split(whole, x) for x in config.ROLES}
    system = SYSTEMS["token_rules"]
    entry, first = propose(system, f["fit"], target=r["target"]), propose(system, f["fit"])
    assert entry["target"] == .01 and entry["weights"] == first["weights"]
    out = score.at_second_target(system, f["fit"], f["calibrate"], f["test"], entry)
    assert out.policy.target == .01 and (out.certified or "not certified" in out.note)
    for bad in (first | {"target": .01}, first):             # a complete entry of the 2% target is refused as well
        with pytest.raises(IntegrityError, match="the rules say 1%" if bad is first else "second target"):
            score.at_second_target(system, f["fit"], f["calibrate"], f["test"], bad)


def test_the_second_target_keeps_the_weights(world):
    from evals2 import score

    entry = lambda w: {"target": .01, "weights": [w]}
    world.plan_path("adapted").write_text(json.dumps({"version2": {"second_target": {"stock": {"ours": entry(1.5)}}}}))
    ready = {"version": {"gate": "signal", "other": "proof", "config": {}}, "systems": {"ours": entry(1.0)}}
    with pytest.raises(IntegrityError, match="other weights"):
        score.second_side("stock", {}, ready, None)


def test_the_report_names_the_readers_and_runs_that_ran(world, monkeypatch):
    from evals2 import score

    text = lambda e, r: f"Before. All model answers come from one engine, {e}, and one model revision, {r[:10]}. After."
    for which, engine, revision in (("stock", world.ENGINE, MODEL_REVISION), ("adapted", f"{world.ENGINE} and {MINE['engine']}", MINE["revision"])):
        out = score.checked(which, {"engine": engine, "model_revision": revision}, text(engine, revision))
        assert "one engine" not in out and "one model revision" not in out and ("adapter x" in out) == (which == "adapted") and "Read B): original Patram" in out
    with pytest.raises(IntegrityError):
        score.checked("stock", {"engine": "a", "model_revision": "b"}, "other words")
    run = lambda n: {"name": n, "fit": {"right": [9, 10], "invented": [0, 1]}}
    say = lambda **c: monkeypatch.setattr(score.protocol, "read", lambda p: {"version2": {"choice": c}}) or score.run_choice()
    assert "rule for the second" not in say(runs=[run("x")], chosen="x", only_run="it stopped") and "Second run: y" in say(runs=[run("x"), run("y")], chosen="y")


def test_the_report_states_two_facts_and_no_verdict(world):
    from evals.summary import Stat
    from evals2 import score

    up, down, flat, none = Stat(.05, .01, .09), Stat(-.05, -.09, -.01), Stat(.01, -.02, .04), Stat(None)
    side = lambda bad, n: {"coverage": Stat(.5, .4, .6), "wrong_rate": Stat(bad / n if n else None, 0, .1, bad, n)}
    words = {id(up): "is clearly higher", id(down): "is clearly lower", id(flat): "is not clearly different", id(none): "cannot be compared"}
    for cover in (up, down, flat, none):
        for wrong in (up, down, flat, none):
            text = score.headline("A", "B", side(3, 100), side(1, 100), {"coverage": cover, "wrong_rate": wrong})
            assert f"coverage {words[id(cover)]}" in text and f"among the accepted {words[id(wrong)]}" in text and "better" not in text
            assert "A NOT met, 3.0%" in text and "B met, 1.0%" in text
    assert "not clearly different" in score.fact(Stat(.04, 0.0, .08), "x") and "+5.0 [+1.0, +9.0] points" in score.fact(up, "x")
    assert score.target(side(0, 0)["wrong_rate"]) == "nothing was accepted"
    assert "better" not in json.dumps(json.loads(world.RULES.read_text(encoding="utf-8"))["wording"])


def test_stored_results_are_only_compared(world, tmp_path):
    """The first run gets the name in one step. After that nothing changes a stored file: not other inputs, not another word, not one file more or less."""
    from evals2 import score

    out = tmp_path / "results"

    def go(now, text="a", more=None, record="main_run.json", home=out):
        tmp = score.fresh(home)
        (tmp / "stock").mkdir(), (tmp / "stock/gst.md").write_text(text), (tmp / record).write_text(json.dumps({"inputs": now}))
        if more:
            (tmp / more).write_text("more")
        return score.publish(tmp, home, record, now)

    now, all_ = {"samples": 2000}, lambda: {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert "first time" in go(now)
    first = all_()
    assert "Stored results unchanged" in go(now)
    for args, words in (({"now": {"samples": 300}}, "samples"), ({"now": now, "text": "b"}, "gst.md"), ({"now": now, "more": "extra.md"}, "extra.md")):
        with pytest.raises(IntegrityError, match=words):
            go(**args)
        assert all_() == first
    photos = {"record": "photos_run.json", "home": out / "photos"}
    assert "first time" in go(now, **photos) and "unchanged" in go(now) and "unchanged" in go(now, **photos)
    with pytest.raises(IntegrityError, match="gst.md"):
        go(now, "b", **photos)
    (out / "main_run.json").unlink()
    with pytest.raises(IntegrityError, match="finished run"):
        go(now)


def test_a_judge_on_another_system_gets_the_stored_numbers(world, tmp_path, monkeypatch):
    """Line ends, order of keys, the last digits of a float, the bytes of a figure and what git knows of this copy are no difference. A number or a word is, and the
    message says where."""
    from evals import protocol
    from evals2 import score

    def go(home, md="| a | b |\n|---|---|\n| Pakka | 74.9% [72.0, 77.8] (4/1348) |\n", threshold=-1.786931, png=b"one", ends="\n", turn=False, record="main_run.json"):
        tmp = score.fresh(home)
        (tmp / "stock/policies").mkdir(parents=True)
        write = lambda name, text: (tmp / name).write_bytes(text.replace("\n", ends).encode())
        policy = {"threshold": threshold, "plan": {"bets": [1, 1.0]}, "note": "certified"}
        write("stock/gst.md", md), write("stock/policies/gst_ours.json", json.dumps(dict(reversed(policy.items())) if turn else policy, indent=1))
        (tmp / "stock/gst.png").write_bytes(png)
        write(record, json.dumps({"inputs": {"samples": 2000}, "files": {"stock/gst.png": str(png)}}))
        return score.publish(tmp, home, record, {"samples": 2000})

    main = tmp_path / "results"
    go(main)
    for home, record in ((main, "main_run.json"), (main / "photos", "photos_run.json")):
        if home != main:
            go(home, record=record)
        stored = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
        assert go(home, record=record) == "All 1 tables and 1 policies give the stored numbers again. Stored results unchanged."
        note = go(home, threshold=-1.786931 + 1e-9, png=b"two", ends="\r\n", turn=True, record=record)
        assert note.startswith("All 1 tables and 1 policies give the stored numbers again. Stored results unchanged.") and "1 of 1 figures" in note
        for change, place in (({"threshold": -1.7868}, "stock/policies/gst_ours.json, /threshold: -1.7868 instead of -1.786931"),
                              ({"md": "| a | b |\n|---|---|\n| Pakka | 74.9% [72.0, 77.8] (5/1348) |\n"}, "stock/gst.md, /line 3"),
                              ({"md": "| a | b |\n|---|---|\n| Pakkb | 74.9% [72.0, 77.8] (4/1348) |\n"}, "stock/gst.md, /line 3")):
            with pytest.raises(IntegrityError) as e:
                go(home, record=record, **change)
            assert place in str(e.value)
        assert {p: p.read_bytes() for p in home.rglob("*") if p.is_file()} == stored

    def in_a_copy(log, known=True, dirty=""):                # the real sentence of version 1, in every form it has
        git = {"rev-parse": "abc", "merge-base": "" if known else None, "log": log, "status": dirty}
        monkeypatch.setattr(protocol, "_git", lambda what, *_: None if log is None else git[what])
        return f"Order of events. {protocol.history({'commit': '60a78590ea00'}, tmp_path / 'plan.json')} 4 bills.\n"

    copies = [in_a_copy("cb2185d of 2026-12-23T10:36:51+05:30"), in_a_copy("1b2c3d4 of 2026-12-28T10:00:00Z", known=False), in_a_copy("", known=False), in_a_copy(None)]
    assert len(set(copies)) == 4
    go(tmp_path / "git", md=copies[0])
    assert "Remark" not in go(tmp_path / "git", md=copies[0])
    for text in copies[1:]:
        assert "unchanged. Remark: git says" in go(tmp_path / "git", md=text)
        with pytest.raises(IntegrityError, match="5 bills|line 1/numbers"):
            go(tmp_path / "git", md=text.replace("4 bills", "5 bills"))


def test_the_first_scoring_is_the_official_one(world, monkeypatch, tmp_path):
    from evals2 import plan, score

    official = tmp_path / "results_v2"
    monkeypatch.setattr(world, "RESULTS2", official), monkeypatch.setattr(plan, "decided", lambda: 1 / 0)
    with pytest.raises(ZeroDivisionError):                   # made-up data, with its plan elsewhere: any folder
        score.main_run(tmp_path / "x", 300, 1)
    monkeypatch.setattr(world, "HERE", config.ROOT / "evals2")
    for run in (score.main_run, score.photo_run):
        with pytest.raises(IntegrityError, match="first scoring"):
            run(tmp_path / "x", 2000, 1)
        with pytest.raises(ZeroDivisionError):
            run(official, 2000, 1)
    official.mkdir(), (official / "main_run.json").write_text("{}")
    with pytest.raises(ZeroDivisionError):
        score.main_run(tmp_path / "x", 300, 1)


def test_the_photos_come_after_the_main_results(world, monkeypatch, tmp_path):
    from evals2 import plan, score, seed

    monkeypatch.setattr("sys.argv", ["seed", "--cache", str(tmp_path / "cache"), "--photos"]), monkeypatch.setattr(world, "RESULTS2", tmp_path / "none")
    monkeypatch.setattr(seed, "Cache", lambda *a: pytest.fail("the answers of version 1 were opened"))
    with pytest.raises(IntegrityError):
        seed.main()                                          # no decision
    monkeypatch.setattr(plan, "decided", lambda: ["stock"]), monkeypatch.setattr(score, "last_plan", lambda worlds: {"sha256": "x"})
    with pytest.raises(IntegrityError, match="main results come first"):
        seed.main()


def test_a_run_that_fails_leaves_nothing(world, tmp_path, monkeypatch):
    from evals2 import plan, score

    def half(which, names, photos, pool, folder, samples, second):
        (folder / which).mkdir(parents=True), (folder / which / "gst.md").write_text("done")
        if which == "adapted":
            raise IntegrityError("something is missing")
        return {}, "", {}

    monkeypatch.setattr(plan, "decided", lambda: ["stock", "adapted"]), monkeypatch.setattr(score, "one_world", half)
    with pytest.raises(IntegrityError, match="something is missing"):
        score.main_run(tmp_path / "results", 2000, 1)
    assert not [p for p in tmp_path.iterdir() if "results" in p.name]


def test_the_official_folder_takes_2000_samples(world, monkeypatch, capsys):
    import evaluate_v2

    monkeypatch.setattr(evaluate_v2.score, "main_run", lambda *a: "scored")
    assert evaluate_v2.main(["--samples", "300"]) == 1 and evaluate_v2.main(["--samples", "300", "--out", "elsewhere"]) == 0 and evaluate_v2.main([]) == 0
    assert "--out" in capsys.readouterr().err


def test_captions_within_one_model(world):
    from types import SimpleNamespace

    from evals2 import score

    cost = {"p": {"page": {"calls": 1}, "second": {"calls": 1}, "crop": {"calls": 3}}}
    f = SimpleNamespace(cost=cost, pages=[SimpleNamespace(doc_id="p")])
    text = (config.ROOT / "results/gst.md").read_text(encoding="utf-8")
    world.enter("adapted")
    out = score.relabelled("adapted", "gst", text, f)
    assert "eadline" not in out and "Descriptive, within one model" in out and "| Patram + adapter, first read" in out
    top = out.split("\n")[2]
    assert "adapter x" in top and "original Patram 1.5" in top and "5.00, of these 1.00 first read, 1.00 Read B and 3.00 closer looks" in top
    with pytest.raises(IntegrityError, match="captions"):
        score.relabelled("adapted", "gst", "## another report\n", f)
    assert "eadline" not in score.relabelled("stock", "cord", (config.ROOT / "results/cord.md").read_text(encoding="utf-8"), f)


def test_a_policy_is_certified_for_its_two_readers_only(world, tmp_path):
    import hashlib

    from evals2 import policy

    name, plan_file, results = "adapted/policies/gst_ours.json", world.plan_path("adapted"), tmp_path / "results"
    (results / name).parent.mkdir(parents=True)
    (results / name).write_bytes((config.ROOT / "results/policies/gst_ours.json").read_bytes())
    plan_file.write_text(json.dumps({"version2": {"adapter": MINE}}))
    world.plan_path("stock").write_text(json.dumps({"model_revision": MODEL_REVISION, "engine": world.ENGINE}))
    record = lambda sha: (results / "main_run.json").write_text(json.dumps({"files": {name: sha}, "inputs": {"plans": {"adapted": truth._file_hash(plan_file)}}}))
    record(hashlib.sha256((results / name).read_bytes()).hexdigest())
    folder = tmp_path / "x"
    folder.mkdir()
    (folder / "adapter_model.safetensors").write_bytes(b"w"), (folder / "adapter_config.json").write_bytes(b"c")
    got = policy.readers(folder, "transformers-cuda/fp16")
    assert got["first"]["revision"].startswith(f"{MODEL_REVISION}+x-") and got["first"]["engine"] == MINE["engine"] and got["second"] == {"revision": MODEL_REVISION, "engine": world.ENGINE}
    right = {"first": {k: MINE[k] for k in ("revision", "engine", "sha256", "config_sha256")}, "second": got["second"]}
    assert policy.load("adapted", right, results=results).certified
    for bad in (got, right | {"first": right["second"]}, right | {"second": right["first"]}, right | {"first": right["first"] | {"config_sha256": "ef" * 32}}, {}):
        p = policy.load("adapted", bad, results=results)
        assert not p.certified and p.certificate is None and "another reader" in p.note and p.threshold == policy.load("adapted", right, results=results).threshold
    record("0" * 64)
    assert "scored run" in policy.load("adapted", right, results=results).note
