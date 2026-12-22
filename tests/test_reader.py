import gzip
import json

import pytest
from PIL import Image

from pakka.reader import Cache, CachingReader, JobQueue, MissingGeneration, ReplayReader, Request
from pakka.reader.cache import Appender, decode, dumps, encode, write_shard
from pakka.reader.merge import main as merge_main
from pakka.reader.merge import merge
from pakka.types import Generation, Reader, Token


def page(color=(250, 250, 250), size=(40, 30)):
    return Image.new("RGB", size, color)


def tokens(*texts):
    return [Token(t, -0.1 * i, [(t, -0.1 * i), ("x", -3.0), ("<|im_end|>", -4.5)], 7 + i) for i, t in enumerate(texts)]


def record(req, *texts, backend="transformers-cpu", dtype="bf16"):
    return encode(req, tokens(*texts), 100, 1.5, backend, dtype)


# ------------------------------------------------------------------ keys
def test_key_is_pinned():
    """A change here silently orphans every cached answer. Raise KEY_VERSION on purpose instead."""
    assert Request(["ab"], "hi").key == "eebe4837e089fe98e2fdd0d7ccfe0d79bde28899dd92d7a2dd6044805c97806b"


def test_key_depends_on_every_part():
    base = Request.of([page()], "p")
    others = [Request.of([page((250, 250, 249))], "p"), Request.of([page(size=(30, 40))], "p"),
              Request.of([page(), page()], "p"), Request.of([], "p"), Request.of([page()], "p "),
              Request.of([page()], "p", max_new_tokens=511), Request.of([page()], "p", topk=4),
              Request(base.image_shas, "p", revision="other")]
    assert len({r.key for r in [base, *others]}) == len(others) + 1


def test_key_ignores_file_format_and_metadata(tmp_path):
    im = Image.effect_noise((64, 48), 80).convert("RGB")
    exif = Image.Exif()
    exif[0x0112] = 6  # "rotate me": the pixels are what counts
    im.save(tmp_path / "a.png", exif=exif)
    im.save(tmp_path / "b.bmp")
    loaded = [Image.open(tmp_path / n) for n in ("a.png", "b.bmp")]
    assert {Request.of([x], "p").key for x in loaded} == {Request.of([im], "p").key}
    assert not Request.of([loaded[0]], "p").images[0].getexif()


# ------------------------------------------------------------------ records
def test_record_round_trip():
    req = Request.of([page()], "p", topk=3)
    got = decode(json.loads(dumps(record(req, "₹", " 1,", "00"))))
    assert (got.text, got.prompt_tokens, got.cache_key) == ("₹ 1,00", 100, req.key)
    assert got.tokens == tokens("₹", " 1,", "00")
    assert (got.truncated, got.backend, got.dtype) == (False, "transformers-cpu", "bf16")


def test_truncated_when_the_token_limit_was_reached():
    assert decode(record(Request.of([], "p", max_new_tokens=2), "a", "b")).truncated


def test_record_keeps_a_choice_that_is_not_the_best_alternative():
    req = Request.of([], "p")
    odd = [Token("a", -0.7, [("b", -0.69), ("a", -0.7)]), Token("c", 0.0, [])]
    got = decode(encode(req, odd, 1, 0, "x", "y")).tokens
    assert got[0] == odd[0]


# ------------------------------------------------------------------ replay and queue
def test_miss_queues_then_hit(tmp_path):
    r = ReplayReader(tmp_path / "cache", tmp_path / "jobs")
    assert isinstance(r, Reader)
    im = Image.effect_noise((64, 48), 80)
    for _ in range(2):
        with pytest.raises(MissingGeneration):
            r.generate([im], "read", max_new_tokens=64)
    queue = JobQueue(tmp_path / "jobs")
    (req,) = queue.pending()
    assert (req.prompt, req.max_new_tokens) == ("read", 64)
    assert Request.of(queue.load_images(req), "read", 64).key == req.key

    write_shard(tmp_path / "cache/a.jsonl.gz", [dumps(record(req, "ok"))])
    assert ReplayReader(tmp_path / "cache").generate([im], "read", max_new_tokens=64).text == "ok"


def test_prefetch_queues_only_what_is_missing(tmp_path):
    write_shard(tmp_path / "cache/a.jsonl.gz", [dumps(record(Request.of([page()], "one"), "1"))])
    r = ReplayReader(tmp_path / "cache", tmp_path / "jobs")
    assert r.prefetch([page()], ["one", "two", "three"]) == 2
    queue = JobQueue(tmp_path / "jobs")
    assert {q.prompt for q in queue.pending()} == {"two", "three"}
    assert len(list(queue.images.glob("*.png"))) == 1


def test_discard_keeps_images_still_in_use(tmp_path):
    q = JobQueue(tmp_path)
    a, b, c = Request.of([page()], "a"), Request.of([page()], "b"), Request.of([page((0, 0, 0))], "c")
    for r in (a, b, c):
        q.add(r)
    q.discard({a.key, c.key})
    assert [r.key for r in q.pending()] == [b.key]
    assert [p.stem for p in q.images.glob("*.png")] == b.image_shas


def test_damaged_image_is_refused(tmp_path):
    q = JobQueue(tmp_path)
    req = Request.of([page()], "a")
    q.add(req)
    page((1, 2, 3)).save(q.images / f"{req.image_shas[0]}.png")
    with pytest.raises(ValueError, match="damaged"):
        q.load_images(req)


# ------------------------------------------------------------------ resume and merge
def test_interrupted_run_keeps_whole_lines_and_can_go_on(tmp_path):
    a, b = Request.of([], "a"), Request.of([], "b")
    part = tmp_path / "run.jsonl"
    part.write_text(dumps(record(a, "A")) + "\n" + dumps(record(b, "B"))[:40], encoding="utf-8")
    assert list(Cache(tmp_path).lines) == [a.key]
    out = Appender(part)
    out.add(record(b, "B"))
    out.close()
    assert Cache(tmp_path).get(b.key).text == "B"


def test_merge(tmp_path):
    a, b = Request.of([], "a"), Request.of([], "b")
    write_shard(tmp_path / "1.jsonl.gz", [dumps(record(a, "A"))])
    write_shard(tmp_path / "2.jsonl.gz", [dumps(record(b, "B")), dumps(record(a, "other"))])
    out = tmp_path / "all.jsonl.gz"
    stats = merge(out, [tmp_path / "1.jsonl.gz", tmp_path / "2.jsonl.gz"])
    assert (stats["written"], stats["duplicate"], stats["conflict"]) == (2, 1, 1)
    assert Cache(out).get(a.key).text == "A"
    first = out.read_bytes()
    merge(out, [tmp_path / "2.jsonl.gz", tmp_path / "1.jsonl.gz"])
    assert Cache(out).get(a.key).text == "other"
    merge(out, [tmp_path / "1.jsonl.gz", tmp_path / "2.jsonl.gz"])
    assert out.read_bytes() == first


def test_merge_does_not_mix_backends_silently(tmp_path):
    a, b = Request.of([], "a"), Request.of([], "b")
    write_shard(tmp_path / "1.jsonl.gz", [dumps(record(a, "A"))])
    write_shard(tmp_path / "2.jsonl.gz", [dumps(record(b, "B", backend="vllm", dtype="fp16"))])
    inputs = [tmp_path / "1.jsonl.gz", tmp_path / "2.jsonl.gz"]
    with pytest.raises(ValueError, match="different backends"):
        merge(tmp_path / "all.jsonl.gz", inputs)
    merge(tmp_path / "all.jsonl.gz", inputs, mixed=True)
    assert Cache(tmp_path / "all.jsonl.gz").sources() == {"transformers-cpu/bf16": 1, "vllm/fp16": 1}


def test_check_finds_a_record_that_does_not_match_its_key(tmp_path):
    rec = record(Request.of([], "a"), "A")
    with gzip.open(tmp_path / "x.jsonl.gz", "wt") as f:
        f.write(dumps(rec) + "\n")
    assert merge_main(["--check", str(tmp_path)]) == 0
    with gzip.open(tmp_path / "x.jsonl.gz", "wt") as f:
        f.write(dumps(rec | {"p": "edited"}) + "\n")
    assert merge_main(["--check", str(tmp_path)]) == 1


def test_caching_reader_asks_once(tmp_path):
    class Live:
        name, dtype_name, calls = "fake", "bf16", 0

        def generate(self, images, prompt, *, max_new_tokens=512, topk=5):
            self.calls += 1
            return Generation("hi", tokens("hi"), 3, 0.1, "")

    live = Live()
    r = CachingReader(live, tmp_path)
    assert [r.generate([page()], "p").text for _ in range(2)] == ["hi", "hi"]
    assert live.calls == 1
    assert ReplayReader(tmp_path).generate([page()], "p").text == "hi"


@pytest.mark.parametrize("size", [(440, 47), (300, 300), (900, 60), (60, 900), (3000, 200)])
def test_letterbox_gives_a_size_the_model_does_not_stretch(size):
    from pakka.reader.views import MARGIN, TILE, letterbox
    out = letterbox(Image.new("RGB", size, "black"))
    cols, rows = ((v - MARGIN) / TILE for v in out.size)
    assert cols == int(cols) and rows == int(rows) and cols * rows <= 4
    left, top, right, bottom = out.convert("L").point(lambda v: 255 * (v < 128)).getbbox()
    assert (right - left) / (bottom - top) == pytest.approx(size[0] / size[1], rel=0.05)


def test_the_lower_part_is_cut_between_two_lines_of_text():
    from PIL import ImageDraw

    from pakka.reader.views import lower_cut, lower_part
    page = Image.new("RGB", (600, 1000), "white")
    draw = ImageDraw.Draw(page)
    for y in range(10, 990, 40):                                    # lines 24 px high with 16 px between them, inside a ruled box
        for x in range(30, 560, 12):
            draw.rectangle((x, y, x + 5, y + 24), fill="black")
    draw.line((5, 0, 5, 999), fill="black", width=3)
    for share in (.35, .5):
        top = lower_cut(page, share)
        assert abs(top - 1000 * (1 - share)) <= 40 and (top - 10) % 40 > 24
    assert lower_part(page, .5).size == lower_part(page.copy(), .5).size
