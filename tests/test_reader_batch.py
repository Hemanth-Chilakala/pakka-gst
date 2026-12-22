import json

import pytest
from PIL import Image

from pakka.reader import Cache, JobQueue, MissingGeneration, ReplayReader, Request
from pakka.reader import batch, local, run
from pakka.reader.cache import dumps, encode
from pakka.reader.validate import compare
from pakka.types import Token


class FakeEngine:
    """Answers "<prompt>!" and can die after a number of answers."""
    die_after = None
    seen: list[str] = []

    def __init__(self, *args, **kwargs):
        self.stats = {}

    def run(self, requests, load=None, stop=lambda: False):
        for n, r in enumerate(requests):
            if stop():
                return
            if n == self.die_after:
                raise KeyboardInterrupt
            assert len(load(r)) == len(r.image_shas)
            self.seen.append(r.prompt)
            yield encode(r, [Token(r.prompt + "!", -0.5, [(r.prompt + "!", -0.5)], 1)], 9, 0.1, "transformers-cpu", "bf16")


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.setattr(local, "LocalEngine", FakeEngine)
    monkeypatch.setattr(FakeEngine, "seen", [])
    return FakeEngine


def queue(tmp_path, n=5):
    jobs = JobQueue(tmp_path / "jobs")
    for i in range(n):
        jobs.add(Request.of([Image.new("RGB", (8, 8), (i, 0, 0))], f"q{i}"))
    return ["batch", str(tmp_path / "jobs"), "--backend", "cpu", "--model", "m", "--cache", str(tmp_path / "cache")][1:]


def test_run_fills_the_cache_and_empties_the_queue(tmp_path, engine):
    args = queue(tmp_path)
    assert batch.main(args) == 0
    assert len(Cache(tmp_path / "cache")) == 5
    assert not list((tmp_path / "jobs").rglob("*.*"))
    assert [p.name for p in (tmp_path / "cache").iterdir()] == ["transformers-cpu-bf16.jsonl.gz"]
    reader = ReplayReader(tmp_path / "cache")
    assert reader.generate([Image.new("RGB", (8, 8), (3, 0, 0))], "q3").text == "q3!"


def test_interrupted_run_continues_where_it_stopped(tmp_path, engine, monkeypatch):
    args = queue(tmp_path)
    monkeypatch.setattr(engine, "die_after", 2)
    with pytest.raises(KeyboardInterrupt):
        batch.main(args)
    assert len(Cache(tmp_path / "cache")) == 2, "answers given before the interruption are kept and readable"
    monkeypatch.setattr(engine, "die_after", None)
    batch.main(args)
    assert sorted(engine.seen) == [f"q{i}" for i in range(5)], "nothing is asked twice"
    assert len(Cache(tmp_path / "cache")) == 5


def test_time_limit_leaves_the_rest_queued(tmp_path, engine):
    batch.main([*queue(tmp_path), "--hours", "-1"])
    assert len(JobQueue(tmp_path / "jobs").pending()) == 5


def test_portable_runner_resumes_and_splits_by_page(tmp_path, engine):
    queue(tmp_path)
    args = ["--jobs", str(tmp_path / "jobs"), "--model", "m", "--out", str(tmp_path / "out"), "--device", "cpu"]
    pytest.importorskip("torch")
    run.main([*args, "--limit", "2"])
    run.main(args)
    assert sorted(engine.seen) == [f"q{i}" for i in range(5)]
    reqs = JobQueue(tmp_path / "jobs").pending()
    parts = [run.shard(reqs, i, 2) for i in range(2)]
    assert sorted(r.key for p in parts for r in p) == sorted(r.key for r in reqs)


def test_rerun_until_nothing_is_missing(tmp_path, engine):
    """The loop everyone codes against: a second question that depends on the first answer."""
    page = Image.new("RGB", (8, 8))

    def pipeline():
        r = ReplayReader(tmp_path / "cache", tmp_path / "jobs")
        first = r.generate([page], "one").text
        return r.generate([page], first).text

    rounds = 0
    while True:
        try:
            answer = pipeline()
            break
        except MissingGeneration:
            rounds += 1
            batch.main([str(tmp_path / "jobs"), "--backend", "cpu", "--model", "m", "--cache", str(tmp_path / "cache")])
    assert (answer, rounds) == ("one!!", 2)


def test_compare_reports_the_first_difference(tmp_path):
    req = Request.of([], "p")
    tok = lambda t, lp: Token(t, lp, [(t, lp), ("z", lp - 0.25)])
    for name, last in (("a", "3"), ("b", "8")):
        (tmp_path / f"{name}.jsonl").write_text(
            dumps(encode(req, [tok("1", -0.1), tok(last, -0.2)], 1, 0, name, "bf16")) + "\n", encoding="utf-8")
    got = compare(Cache(tmp_path / "a.jsonl"), Cache(tmp_path / "b.jsonl"))
    assert (got["exact"], got["compared"], got["tokens_compared"]) == (0, 1, 1)
    assert got["differences"][0]["token"] == 1 and got["differences"][0]["reference_margin"] == 0.25
    json.dumps(got)


def test_compare_counts_fields_that_differ(tmp_path):
    req = Request.of([], "p")
    for name, text in (("a", '{"x": "1,000", "y": {"z": null}}'), ("b", '```json\n{"x": "1,008", "y": {"z": null}}\n```')):
        (tmp_path / f"{name}.jsonl").write_text(
            dumps(encode(req, [Token(text, -0.1, [(text, -0.1)])], 1, 0, name, "bf16")) + "\n", encoding="utf-8")
    got = compare(Cache(tmp_path / "a.jsonl"), Cache(tmp_path / "b.jsonl"))
    assert (got["fields"], got["fields_different"]) == (2, 1)
    assert got["field_differences"][0] | {"key": ""} == {"key": "", "field": "/x", "reference": "1,000", "other": "1,008"}


def test_unwritten_cache_memory_is_never_nan(monkeypatch):
    """Padding is masked, but NaN passes through a mask. On a GPU, new memory holds whatever was there before."""
    torch = pytest.importorskip("torch")
    empty = torch.empty
    monkeypatch.setattr(torch, "empty", lambda *a, **k: empty(*a, **k).fill_(float("nan")))
    cache = local.SlotCache(2, 8, 3, 2, 4, torch.float32, ["cpu"] * 3)
    engine = object.__new__(local.LocalEngine)
    engine.batch, engine.total = 4, 24
    engine._shape(cache, [], 0, 12)
    assert (cache.slots, cache.columns) == (2, 12)
    assert all(torch.isfinite(t).all() and t.shape == (2, 2, 12, 4) for t in (*cache.k, *cache.v))
