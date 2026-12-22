"""The pass rule for GPU engines, and a whole Kaggle session with a fake engine: judge, choose, crash, go on, fetch."""
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from pakka.reader import Cache, JobQueue, Request, batch, kaggle
from pakka.reader.cache import Appender, encode
from pakka.reader.gate import READS, cases, gate
from pakka.types import GST_FIELDS, Token


def reads():
    return [(label, truth, req) for _, _, label, _, _, truth, req in cases() if label in READS]


def right_answer(label, truth):
    if label.startswith("A0"):
        return json.dumps({k: truth.get(k) for k in GST_FIELDS}, ensure_ascii=False)
    return "\n".join(v for v in truth.values() if v)


def record(req, text, backend, dtype, margin=0.1, length=9):
    toks = [Token(text, -0.5, [(text, -0.5), ("other", -0.5 - margin)], hash(text) % 1000), Token("", 0.0, [("", 0.0)], 100257)]
    return encode(req, toks, length, 0.1, backend, dtype)


def shard(path, make):
    out = Appender(path)
    for i, (label, truth, req) in enumerate(reads()):
        rec = make(i, label, truth, req)
        if rec:
            out.add(rec)
    out.close()
    return Cache(path)


@pytest.fixture
def ref(tmp_path):
    return shard(tmp_path / "ref.jsonl", lambda i, l, t, r: record(r, right_answer(l, t), "transformers-cpu", "bf16"))


def judged(tmp_path, ref, change):
    def make(i, label, truth, req):
        kw = change(i, label, truth)
        return None if kw is None else record(req, kw.pop("text", right_answer(label, truth)), "vllm-cuda", "fp16", **kw)
    return gate(ref, shard(tmp_path / "gpu.jsonl", make))


def test_same_answers_pass_on_all_12_bills(tmp_path, ref):
    g = judged(tmp_path, ref, lambda i, l, t: {})
    assert g["pass"] and g["bills_covered"] == {r: 12 for r in READS} and g["calls"] == 24


def test_another_text_with_the_same_values_passes(tmp_path, ref):
    g = judged(tmp_path, ref, lambda i, l, t: {"text": right_answer(l, t) + " "})
    assert g["pass"] and g["texts_that_differ"] == 24


def test_each_condition_can_fail_alone(tmp_path, ref):
    assert not judged(tmp_path, ref, lambda i, l, t: {"length": 10} if i == 3 else {})["a_prompt_lengths"]
    os.unlink(tmp_path / "gpu.jsonl")
    g = judged(tmp_path, ref, lambda i, l, t: {"text": "{}"} if l.startswith("A0") and i < 4 else {})
    assert g["b_near_ties"] and g["c_accuracy"] is False and not g["pass"]
    os.unlink(tmp_path / "gpu.jsonl")
    g = judged(tmp_path, ref, lambda i, l, t: None if i == 0 else {})
    assert g["c_accuracy"] is None and not g["pass"], "11 of 12 bills is not enough"


def test_a_sure_answer_that_differs_fails(tmp_path):
    ref = shard(tmp_path / "ref.jsonl", lambda i, l, t, r: record(r, right_answer(l, t), "transformers-cpu", "bf16", margin=0.6))
    g = judged(tmp_path, ref, lambda i, l, t: {"text": right_answer(l, t) + " "} if i == 0 else {})
    assert not g["b_near_ties"] and not g["pass"]


FAKE = '''
import os, sys
from .cache import Cache, encode
from pakka.types import Token
class LocalEngine:
    """fp16 repeats the reference and dies after 3 answers to the main queue; bf16 has other prompt lengths."""
    def __init__(self, model, device, dtype, *rest):
        self.dtype, self.stats = dtype, {}
        self.ref = Cache(os.environ["FAKE_REF"])
    def run(self, requests, load=None, stop=lambda: False):
        for n, r in enumerate(requests):
            load(r)
            old = self.ref.get(r.key)
            if old is None and n == 3:
                print("Error: out of memory", flush=True); os._exit(9)
            toks = old.tokens if old else [Token("yes", -0.1, [("yes", -0.1)], 5)]
            yield encode(r, toks, 9 if self.dtype == "fp16" else 10, 0.1, "transformers-cuda", self.dtype)
'''


@pytest.mark.skipif(sys.platform == "win32", reason="the session script runs on Linux")
@pytest.mark.parametrize("engines, chosen", [(["bf16", "fp16"], "local-fp16"), (["bf16"], None)])
def test_session_judges_chooses_survives_crashes_and_comes_home(tmp_path, ref, monkeypatch, engines, chosen):
    pytest.importorskip("torch")
    jobs = JobQueue(tmp_path / "q/jobs")
    for i in range(8):
        jobs.add(Request.of([Image.new("RGB", (8, 8), (i, 0, 0))], f"q{i}"))
    world, status = tmp_path / "kaggle", {"now": "complete"}

    def cli(*args, check=True):
        if args[:2] == ("datasets", "create"):
            box = args[args.index("-p") + 1]
            for name in os.listdir(box):
                for gz in Path(box, name).rglob("*.gz"):  # Kaggle unpacks these itself
                    gz.with_suffix("").write_bytes(gzip.decompress(gz.read_bytes()))
                    gz.unlink()
                if os.path.isdir(f"{box}/{name}"):  # as `-r zip` does
                    shutil.make_archive(str(world / "input/jobs" / name), "zip", f"{box}/{name}")
        if args[:2] == ("datasets", "status"):
            return "ready"
        if args[:2] == ("kernels", "push"):
            session(args[args.index("-p") + 1] + "/run_kernel.py")
        if args[:2] == ("kernels", "status"):
            return status["now"]
        if args[:2] == ("kernels", "output"):
            shutil.copytree(world / "working", args[args.index("-p") + 1], dirs_exist_ok=True)
        return ""

    def session(script):
        text = open(script).read().replace("/tmp/", f"{tmp_path}/tmp/").replace("/kaggle/", f"{world}/")
        text = text.replace("used = subprocess.run", "break\n        used = subprocess.run")  # no GPU memory to wait for
        fake = f"(WORK / 'code/pakka/reader/local.py').write_text({FAKE!r})\n"
        text = text.replace("def find(pattern", fake + "\n\ndef find(pattern", 1)
        (tmp_path / "kernel.py").write_text(text)
        env = {**os.environ, "PATH": f"{tmp_path}/bin:{os.environ['PATH']}", "FAKE_REF": str(tmp_path / "ref.jsonl")}
        r = subprocess.run([sys.executable, str(tmp_path / "kernel.py")], env=env, capture_output=True, text=True, timeout=280)
        (world / "working").mkdir(exist_ok=True)
        (world / "working/run.log").write_text(r.stdout + r.stderr)
        assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]

    (world / "input/jobs").mkdir(parents=True)
    (world / "input/weights").mkdir()
    (world / "input/weights/model.safetensors.index.json").write_text("{}")
    with zipfile.ZipFile(world / "input/transformers-4.57.6-py3-none-any.whl", "w") as z:
        z.writestr("nothing.py", "")
        z.writestr("transformers-4.57.6.dist-info/METADATA", "Metadata-Version: 2.1\nName: transformers\nVersion: 4.57.6\n")
        z.writestr("transformers-4.57.6.dist-info/WHEEL", "Wheel-Version: 1.0\nGenerator: x\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        z.writestr("transformers-4.57.6.dist-info/RECORD", "")
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/nvidia-smi").write_text("#!/bin/sh\necho Fake 1\necho Fake 2\n")
    (tmp_path / "bin/pkill").write_text("#!/bin/sh\n")
    for f in (tmp_path / "bin").iterdir():
        f.chmod(0o755)
    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr(kaggle, "cli", cli)
    monkeypatch.setattr(kaggle, "username", lambda: "someone")
    monkeypatch.setattr(kaggle, "ENGINES", {d: {"engine": "local", "dtype": d} for d in engines})
    cache = tmp_path / "release"
    code = batch.main([str(jobs.root), "--backend", "kaggle", "--cache", str(cache), "--check", str(tmp_path / "ref.jsonl"),
                       "--hours", "2"])
    log = (world / "working/run.log").read_text()
    assert re.search(r"PAKKA_CHOICE (\S+)", log)[1] == (chosen or "none"), log[-3000:]
    if not chosen:
        assert code == 1 and len(jobs.pending()) == 8 and not cache.exists()
        return
    assert code == 0 and not jobs.pending()
    got = Cache(cache)
    assert len(got) == 8 and got.sources() == {"transformers-cuda/fp16": 8}, "the smoke bills stay out of the release"
    assert log.count("Error: out of memory") >= 2, "it was started again after each crash"
    done = json.loads(re.search(r"PAKKA_DONE (.*)", log)[1])
    assert [s["answers"] for s in done["steps"] if s["step"].endswith("-main")] == [3, 6, 8]


def test_no_mixing_and_no_guessing(tmp_path, monkeypatch, ref):
    monkeypatch.setattr(kaggle, "username", lambda: "someone")
    jobs = JobQueue(tmp_path / "jobs")
    jobs.add(Request.of([Image.new("RGB", (8, 8))], "q"))
    with pytest.raises(SystemExit):
        batch.main([str(jobs.root), "--backend", "kaggle", "--cache", str(tmp_path / "c")])
