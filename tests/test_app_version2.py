"""The app with version 2: Patram with our adapter for Read A and the closer looks, original Patram for Read B.

There is no result of version 2 here. Policies, figures and "adapter" answers are stand-ins that exist only in the temporary folder of a test: the policy is made
from the frozen plan, the answers are version 1's released ones under the adapter's name, and the figures are ones that nobody could take for real."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app.runner as runner_mod
from app import build_real_demo as build, version2
from app.export_static import export_static
from app.policy_adapter import load_plan
from app.server import DEFAULT_DEMO_DIR, create_app
from pakka.reader.cache import Cache, dumps, source, write_shard
from pakka.reader.jobs import JobQueue
from pakka.reader.keys import MODEL_REVISION, cache_key

REPO = Path(__file__).resolve().parent.parent
READERS = version2.Readers.of()
BILL, IMAGE = "gd7eec4f73a8", DEFAULT_DEMO_DIR / "images" / "gd7eec4f73a8.jpg"
ACCEPTED, WRONG = "11.1", "22.2"                   # stand-in figures


def _policy(system: str = "ours", certified: bool = True):
    from evals.systems import setup
    from pakka.trust.model import Certificate, Plan, System, Trial, TrustModel, freeze

    gst = load_plan(version2.PLAN)["sets"]["gst"]
    e = gst["systems"][system]
    model = TrustModel(System(system, tuple(e["signals"]), tuple(e["vetoes"]), e["stage"]), e["weights"], e["ridge"], frozenset({"STAND-IN"}), "gst")
    plan = Plan(**{k: tuple(v) if isinstance(v, list) else v for k, v in e.items() if k in Plan.__dataclass_fields__})
    t = plan.thresholds[0]
    out = freeze(model, plan, Certificate(plan.target, plan.alpha, 400, [Trial(t, 1.0, 100.0, 0.0, 4.0, 3.0, True, 0.01)], t), [], setup=setup("gst", gst["version"]))
    return out if certified else replace(out, certified=False, note="STAND-IN, not certified", certificate=replace(out.certificate, threshold=None))


def _as_adapter(rec: dict) -> dict:
    """STAND-IN: an answer of original Patram under the adapter's name."""
    backend, number = READERS.engine.split("/")
    return rec | {"rev": READERS.revision, "k": cache_key(rec["im"], rec["p"], rec["n"], rec["tk"], READERS.revision), "be": backend, "dt": number, "ad": list(READERS.files)}


@pytest.fixture(scope="session")
def released() -> Cache:
    return Cache(REPO / "cache")


@pytest.fixture(scope="session")
def adapter_answers(tmp_path_factory, released) -> Path:
    """cache2 with stand-in answers for the pages of the demo."""
    asked = {}
    for line in released.lines.values():
        rec = json.loads(line)
        if rec["p"] in version2.ADAPTED and rec["rev"] == MODEL_REVISION:
            rec = _as_adapter(rec)
            asked[rec["k"]] = dumps(rec)
    folder = tmp_path_factory.mktemp("standin") / "cache2"
    write_shard(folder / "adapted" / "standin.jsonl.gz", (asked[k] for k in sorted(asked)))
    write_shard(folder / "stock" / "standin.jsonl.gz", (x for _, x in sorted(released.lines.items()) if json.loads(x)["p"] not in version2.ADAPTED))
    return folder


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A stand-in of results_v2/ and the other places of version 2. `write(certified)` fills it as the scored run would."""
    folder = tmp_path / "results_v2"
    policies = folder / "adapted" / "policies"
    policies.mkdir(parents=True)
    monkeypatch.setattr(version2, "RESULTS", folder)
    monkeypatch.setattr(version2, "POLICY", policies / "gst_ours.json")
    monkeypatch.setattr(version2, "DEMO", tmp_path / "demo_v2")
    monkeypatch.setattr(runner_mod, "_tesseract_problem", lambda: "")
    monkeypatch.setattr(runner_mod, "_rapid_problem", lambda _dir: "")

    def write(certified: bool = True) -> Path:
        reported = {}
        for name in ("ours", "ours_gate"):
            p = _policy(name, certified)
            p.save(policies / f"gst_{name}.json")
            (policies / f"gst_{name}.json").write_bytes((policies / f"gst_{name}.json").read_bytes().replace(b"\r\n", b"\n"))      # as in git
            reported[name] = {"threshold": p.threshold, "certified": certified}
        figures = {"coverage": {"value": .111}, "wrong_rate": {"value": .222}}
        (folder / "adapted" / "gst.json").write_text(json.dumps({"dataset": "gst", "STAND-IN": True, "policies": reported, "sizes": {"test_groups": 7},
                                                                 "stats": {"ours": figures, "ours_gate": figures}}), encoding="utf-8")
        files = {p.relative_to(folder).as_posix(): version2.file_hash(p) for p in (folder / "adapted").rglob("*.json")}
        (folder / "main_run.json").write_text(json.dumps({"files": files, "inputs": {"plans": {"adapted": version2.file_hash(version2.PLAN)}}}), encoding="utf-8")
        return policies / "gst_ours.json"

    return write


def _cache_only(folder: Path, **more):
    return runner_mod.PipelineRunner(release=2, cache_only=True, cache_dir=folder, **more)


# ---- who reads what ------------------------------------------------------------------------------------------------------------------
ASK = """
import json, sys
from pathlib import Path
from PIL import Image
from app import version2
from evals2 import policy, world
from pakka.types import MissingGeneration
from pakka.prompts import READ_A, READ_B, crop_question
world.enter("adapted")
import pakka.reader.cache as c
empty = c.Cache(Path(sys.argv[1]) / "none")
world.cache = lambda: empty
r = version2.Readers.of()
theirs, mine = world.Reader(jobs=Path(sys.argv[1]) / "theirs"), version2.TwoReaders([empty], r, jobs=Path(sys.argv[1]) / "mine")
page = Image.open(sys.argv[2])
for reader in (theirs, mine):
    for prompt, n in ((READ_A, 768), (READ_B, 3072), *((crop_question(f), 96) for f in ("total", "buyer_gstin")), (READ_B, 1536)):
        try:
            reader.generate([page], prompt, max_new_tokens=n)
        except MissingGeneration:
            pass
a, want = world.adapter(), policy.measured_with("adapted")
print(json.dumps({"adapted": version2.ADAPTED == world.ADAPTED, "engine": [r.engine == a["engine"], r.base_engine == world.ENGINE], "revision": r.revision == a["revision"],
                  "files": list(r.files) == world.files_of(a), "readers": [want["first"]["revision"] == r.revision, want["second"]["engine"] == r.base_engine]}))
"""


def test_the_app_asks_the_same_questions_as_the_evaluation(tmp_path):
    """In a process of its own: importing evals2 changes the settings of version 1's evaluation."""
    out = subprocess.run([sys.executable, "-c", ASK, str(tmp_path), str(IMAGE)], capture_output=True, text=True, cwd=REPO, timeout=110)
    assert out.returncode == 0, out.stderr
    said = json.loads(out.stdout.splitlines()[-1])
    assert said["adapted"] and said["revision"] and said["files"] and all(said["engine"] + said["readers"])
    theirs, mine = (sorted(r.key for r in JobQueue(tmp_path / n).pending()) for n in ("theirs", "mine"))
    assert theirs == mine and len(mine) == 5
    assert "evals2" not in sys.modules                 # the app itself never loads it


POLICY = """
import json, sys
from pathlib import Path
from evals2 import policy
folder = Path(sys.argv[1])
now = policy.measured_with("adapted")
out = [policy.load("adapted", now, results=folder)]
with open(folder / "adapted/policies/gst_ours.json", "ab") as f:
    f.write(b" ")
out.append(policy.load("adapted", now, results=folder))
print(json.dumps([[p.certified, p.note] for p in out]))
"""


def test_certified_means_the_same_as_in_the_evaluation(world):
    path = world()
    here = [runner_mod.load_version2(path, version2.PLAN, load_plan(version2.PLAN))]
    out = subprocess.run([sys.executable, "-c", POLICY, str(version2.RESULTS)], capture_output=True, text=True, cwd=REPO, timeout=110)
    assert out.returncode == 0, out.stderr
    here.append(runner_mod.load_version2(path, version2.PLAN, load_plan(version2.PLAN)))      # the file was touched in between
    assert [[p.certified, p.note] for p, _, _ in here] == json.loads(out.stdout.splitlines()[-1])
    assert [p.certified for p, _, _ in here] == [True, False] and here[0][2] and here[1][2] is None


def test_only_the_adapter_of_the_plan(tmp_path):
    with pytest.raises(ValueError, match="--adapter"):
        version2.check_adapter(None, READERS)
    folder = tmp_path / READERS.name
    with pytest.raises(FileNotFoundError, match="Adapter not found"):
        version2.check_adapter(folder, READERS)
    folder.mkdir()
    for f in version2.FILES:
        (folder / f).write_bytes(b"other")
    with pytest.raises(ValueError, match="other hashes"):
        version2.check_adapter(folder, READERS)
    mine = replace(READERS, files=(hashlib.sha256(b"other").hexdigest(),) * 2)
    assert version2.check_adapter(folder, mine) == folder
    (folder / "adapter_config.json").write_bytes(b"another rank")           # the weights alone are not enough
    with pytest.raises(ValueError, match="other hashes"):
        version2.check_adapter(folder, mine)
    with pytest.raises(ValueError, match="must be called"):
        version2.check_adapter(folder.rename(tmp_path / "copy"), mine)
    if (real := REPO / "local" / "adapter" / READERS.name).is_dir():
        assert version2.check_adapter(real, READERS) == real


def test_answers_of_the_two_versions_are_never_mixed(tmp_path, world, released):
    world()
    first = next(r for x in released.lines.values() if (r := json.loads(x))["p"] in version2.ADAPTED)

    def folder(name, *recs):
        write_shard(tmp_path / name / "a.jsonl.gz", map(dumps, recs))
        return tmp_path / name

    good = _as_adapter(first)
    other = MODEL_REVISION + "+another-000000000000"
    with pytest.raises(ValueError, match="belong to version 2"):
        runner_mod.PipelineRunner(cache_only=True, cache_dir=folder("v2", good))
    with pytest.raises(ValueError, match="another model.*another-0000"):
        _cache_only(folder("other", good, good | {"rev": other, "k": "1"}))
    for i, ad in enumerate((None, ["1", "2"], [READERS.files[0], "2"])):
        with pytest.raises(ValueError, match="both files"):
            _cache_only(folder(f"ad{i}", good | {"ad": ad}))
    with pytest.raises(ValueError, match="no answers of Patram with the adapter"):
        _cache_only(folder("v1", first))
    with pytest.raises(ValueError, match="answers of version 1"):
        version2.check_answers(Cache(tmp_path / "v1"), READERS, own=True)
    for held in ("cache", "cache2"):
        with pytest.raises(ValueError, match=f"{held}/ holds the released answers"):
            runner_mod.PipelineRunner(server_url="http://127.0.0.1:9", cache_dir=REPO / held)
    assert not (REPO / "cache2" / "live.jsonl").exists()


def test_policies_of_the_two_versions_are_never_mixed(tmp_path, world, adapter_answers):
    with pytest.raises(FileNotFoundError, match="no policy yet"):
        _cache_only(adapter_answers)
    path = world()
    with pytest.raises(ValueError, match="not a policy of version 2"):
        _cache_only(adapter_answers, policy_path=REPO / "results" / "policies" / "gst_ours.json")
    with pytest.raises(ValueError, match="--version 2"):
        runner_mod.PipelineRunner(cache_only=True, cache_dir=tmp_path / "c", policy_path=path)
    with pytest.raises(ValueError, match="belongs to version 2"):
        runner_mod.PipelineRunner(cache_only=True, cache_dir=tmp_path / "c", adapter=tmp_path)
    with pytest.raises(ValueError, match="model server cannot"):
        runner_mod.PipelineRunner(release=2, server_url="http://127.0.0.1:9", cache_dir=tmp_path / "c")


# ---- figures -------------------------------------------------------------------------------------------------------------------------
def test_figures_only_for_the_policy_of_the_scored_run(world, adapter_answers, tmp_path):
    path = world()
    r = _cache_only(adapter_answers)
    assert (r.version.release, r.version.kind, r.version.state) == (2, "main", "certified")
    assert (r.version.measured["accepted"], r.version.measured["wrong"], r.version.measured["bills"]) == (ACCEPTED, WRONG, 7)
    assert r.app_state()["policy_note"].startswith("Version 2 (Patram with our adapter). Main version")
    r.set_only_proven(True)
    assert (r.version.kind, r.version.release, r.version.measured["accepted"]) == ("strict", 2, ACCEPTED)

    def nothing(state: str):
        r = _cache_only(adapter_answers, policy_path=path)
        assert (r.version.measured, r.version.state) == (None, state)

    # tested and not certified: the figures are true, and the page says that the limit was not confirmed
    world(certified=False)
    r = _cache_only(adapter_answers)
    assert (r.version.state, r.version.measured["wrong"], r.version.as_state()["calibrated"]) == ("not_confirmed", WRONG, False)

    world()
    report = version2.RESULTS / "adapted" / "gst.json"
    report.write_text(report.read_text().replace("0.111", "0.999"))             # a report that the scored run did not write
    assert _cache_only(adapter_answers).version.measured is None
    world()
    path.write_text(path.read_text() + " ")                                     # another file than the scored one
    nothing("fit_only")
    world()
    run = version2.RESULTS / "main_run.json"
    run.write_text(run.read_text().replace(version2.file_hash(version2.PLAN), "0" * 64))     # a rehearsal under another plan
    nothing("fit_only")
    run.unlink()                                                                # no scored run at all
    nothing("fit_only")
    world()
    copy = tmp_path / "elsewhere" / "gst_ours.json"
    copy.parent.mkdir()
    copy.write_bytes(path.read_bytes())
    assert _cache_only(adapter_answers, policy_path=copy).version.measured is None


# ---- live ----------------------------------------------------------------------------------------------------------------------------
class FakeEngine:
    """tune.engine.AdapterEngine without a model: gives the released answers under the name that was asked for."""
    name, dtype_name = READERS.base_engine.split("/")

    def __init__(self, released: Cache):
        self.released, self.asked = released, []

    def run(self, requests):
        for r in requests:
            self.asked.append(r)
            rec = self.released.record(cache_key(r.image_shas, r.prompt, r.max_new_tokens, r.topk))
            assert rec, r.prompt
            if r.revision != MODEL_REVISION:
                rec = {k: v for k, v in _as_adapter(rec).items() if k != "ad"}      # the engine does not know this field; the app adds it
            yield rec | {"be": self.name if r.revision == MODEL_REVISION else f"{self.name}+{READERS.name}", "dt": self.dtype_name}


def test_live_reads_with_one_model_and_stores_who_read(tmp_path, world, released, adapter_answers, monkeypatch):
    world()
    engine, made = FakeEngine(released), []
    monkeypatch.setattr(version2, "check_adapter", lambda folder, _: Path(folder))
    monkeypatch.setattr(version2, "live_engine", lambda *a: made.append(a) or engine)
    (tmp_path / "weights").mkdir()
    live = lambda: runner_mod.PipelineRunner(release=2, model=tmp_path / "weights", adapter=tmp_path / "ad", device="cpu", cache_dir=tmp_path / "own")
    r = live()
    from pakka.signals.witness import TesseractWitness
    from pakka.signals.witness_rapid import RapidWitness

    words = lambda: [w(REPO / "cache" / "witness", live=False) for w in (TesseractWitness, RapidWitness)]
    r._witnesses = words()
    with Image.open(DEFAULT_DEMO_DIR / "images" / "ge941a83be20.jpg") as im:
        page = im.convert("RGB")
    doc = r.run_bill(page, "one")
    assert len(made) == 1 and r.last_version.state == "certified" and r.last_version.measured
    by_model = {rev: {q.prompt for q in engine.asked if q.revision == rev} for rev in {q.revision for q in engine.asked}}
    assert set(by_model) == {MODEL_REVISION, READERS.revision}
    assert by_model[READERS.revision] <= version2.ADAPTED and not by_model[MODEL_REVISION] & version2.ADAPTED
    assert len(by_model[READERS.revision]) > 1                                  # closer looks too

    stored = Cache(tmp_path / "own")
    recs = [stored.record(k) for k in stored.lines]
    assert len(recs) == len(engine.asked) == doc.calls
    for rec in recs:
        assert (source(rec), rec.get("ad")) == ((READERS.engine, list(READERS.files)) if rec["p"] in version2.ADAPTED else (READERS.base_engine, None))
    n = len(engine.asked)
    again = live()                                                              # its own answers are accepted again and nothing is asked twice
    again._witnesses = words()
    assert [(f.value, f.status) for f in again.run_bill(page, "one").fields] == [(f.value, f.status) for f in doc.fields] and len(engine.asked) == n

    replay = _cache_only(adapter_answers)
    replay._witnesses = words()
    assert [(f.value, f.status, f.trust) for f in replay.run_bill(page, "one").fields] == [(f.value, f.status, f.trust) for f in doc.fields]

    engine.dtype_name = "bf16"                                                  # another number type than the tested one: no figures
    r = runner_mod.PipelineRunner(release=2, model=tmp_path / "weights", adapter=tmp_path / "ad", device="cpu", cache_dir=tmp_path / "own2")
    assert (r.version.state, r.version.measured) == ("changed", None)


# ---- demo ----------------------------------------------------------------------------------------------------------------------------
def test_queue_holds_exactly_the_missing_reads(tmp_path, adapter_answers, capsys, released):
    jobs = tmp_path / "jobs"
    args = ["--version", "2", "--queue", str(jobs), "--cache"]
    assert build.main([*args, str(tmp_path / "empty")]) == 3
    reqs = JobQueue(jobs).pending()
    assert len(reqs) == 12 and {(r.prompt, r.revision) for r in reqs} == {(build.READ_A, READERS.revision)}
    assert all(JobQueue(jobs).load_images(r) for r in reqs[:2])

    some = tmp_path / "round1" / "adapted"                                      # the first reads are there: now the closer looks are known
    stored = Cache(adapter_answers / "adapted")
    write_shard(some / "a.jsonl.gz", (stored.lines[r.key] for r in reqs))
    assert build.main([*args, str(some.parent)]) == 3
    second = JobQueue(jobs).pending()
    assert second and not {r.key for r in reqs} & {r.key for r in second} and all(r.prompt in version2.ADAPTED - {build.READ_A} for r in second)
    assert f"0 first reads, {len(second)} closer looks, 0 of original" in capsys.readouterr().out
    assert build.main([*args, str(adapter_answers)]) == 0 and not JobQueue(jobs).pending()
    assert build.main(["--version", "2", "--cache", str(tmp_path / "round1"), "--out", str(tmp_path / "no")]) == 2 and not (tmp_path / "no").exists()


def test_the_demo_of_version_2_and_what_each_model_read(tmp_path, world, adapter_answers, capsys):
    before = {p: p.read_bytes() for p in DEFAULT_DEMO_DIR.rglob("*.json")}
    world()
    assert build.main(["--version", "2", "--cache", str(adapter_answers)]) == 0
    assert "WARNING" not in capsys.readouterr().out
    assert before == {p: p.read_bytes() for p in DEFAULT_DEMO_DIR.rglob("*.json")}          # version 1's demo stays
    state = export_static(tmp_path / "site", version2.DEMO)
    with TestClient(create_app(mode="demo", demo_dir=version2.DEMO)) as client:
        live = client.get("/api/state").json()
    for st in (live, state):
        assert (len(st["bills"]), st["policy_release"], st["stored_release"], st["policy_kind"], st["measured"]["accepted"]) == (12, 2, 2, "main", ACCEPTED)
    assert live["bills"][0]["policy_label"].startswith("Version 2")
    assert not any("original_reads" in b["meta"] for b in live["bills"])                    # the stand-in reads the same as original Patram

    doc = json.loads((version2.DEMO / "results" / f"{BILL}.json").read_text(encoding="utf-8"))
    fields = {f["name"]: f for f in doc["fields"]}
    was = fields["invoice_no"]["read_a"]
    fields["invoice_no"]["read_a"], fields["total"]["read_a"] = "OTHER-1", None
    assert set(got := build._original_reads(doc)) == {"invoice_no", "total"} and got["invoice_no"] == was
    assert build._original_reads(doc | {"doc_id": "unknown"}) == {}

    (version2.RESULTS / "main_run.json").unlink()                               # not the scored policy: no figures, and a warning
    assert build.main(["--version", "2", "--cache", str(adapter_answers), "--out", str(tmp_path / "x")]) == 0
    assert "Do not publish" in capsys.readouterr().out
    assert "policy_measured" not in (tmp_path / "x" / "results" / f"{BILL}.json").read_text(encoding="utf-8")


def test_command_line_says_plainly_what_is_missing(world, capsys, monkeypatch, tmp_path):
    from app import __main__ as cli

    monkeypatch.setattr(cli, "DEFAULT_DEMO_DIR", tmp_path / "demo")
    for args, text in ((["--demo"], "are not in"), (["--cache-only"], "no policy yet"), (["--model", "w"], "Name its folder with --adapter"),
                       (["--model", "w", "--adapter", "none"], "Adapter not found"), (["--server", "http://127.0.0.1:9"], "model server cannot")):
        assert cli.main(["--version", "2", *args]) == 2
        said = capsys.readouterr().err
        assert text in said and "Traceback" not in said
    assert cli.build_parser().parse_args(["--demo"]).version == 2


def test_browser_shows_version_2_and_both_first_reads(tmp_path, world, adapter_answers):
    from playwright.sync_api import sync_playwright

    from tests.test_app_browser import _LiveServer, _StaticFileServer

    world()
    assert build.main(["--version", "2", "--cache", str(adapter_answers)]) == 0
    path = version2.DEMO / "results" / f"{BILL}.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["meta"]["original_reads"] = {"invoice_no": "<b>STAND-IN</b>", "igst": None}
    path.write_text(json.dumps(doc), encoding="utf-8")
    export_static(tmp_path / "site", version2.DEMO)
    with _LiveServer(create_app(mode="demo", demo_dir=version2.DEMO)) as live, _StaticFileServer(tmp_path / "site") as static, sync_playwright() as pw:
        browser = pw.chromium.launch()
        for url in (live, static + "/index.html"):
            page, errors = browser.new_page(viewport={"width": 1280, "height": 800}), []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url, wait_until="networkidle")
            assert page.locator("#policy-note-text").inner_text() == "Version 2 (Patram with our adapter). Main version, weights set on development bills"
            assert f"On 7 synthetic test bills with new layouts, {ACCEPTED}% accepted and {WRONG}% wrong among accepted (main count)." in page.locator("#version-measured").inner_text()
            page.locator("#bill-list-body tr", has_text=BILL).click()
            page.locator("#toggle-accept").click()
            line = page.locator('[data-first-reads="invoice_no"]')
            assert "original Patram “<b>STAND-IN</b>”, with our adapter “" in line.inner_text()
            assert "original Patram nothing" in page.locator('[data-first-reads="igst"]').inner_text()
            assert page.locator("[data-first-reads]").count() == 2
            page.locator("#lang-hi").click()
            assert "संस्करण 2" in page.locator("#policy-note-text").inner_text() and "पहली रीडिंग" in line.inner_text()
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1") and not errors
        browser.close()


def test_a_port_that_is_taken_is_replaced_by_a_free_one():
    import socket

    from app.__main__ import usable_port

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        taken = s.getsockname()[1]
        other = usable_port("127.0.0.1", taken)
    assert other not in (0, taken)
    assert usable_port("127.0.0.1", other) == other
