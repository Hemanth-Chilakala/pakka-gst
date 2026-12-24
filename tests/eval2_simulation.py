"""Version 2 end to end with stand-ins for both models: every command of evaluate_v2.py in order, and the refusals in between.

    python tests/eval2_simulation.py DIR [WITNESS]     needs the page images and a git copy; WITNESS: OCR words of the fit pages, to save time

This tests the plumbing. Its numbers mean nothing and are never reported. Every page and label in it comes from the fit split (`eval_fake.made_up_splits`).
"""
import hashlib
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
WORKERS = os.environ.get("WORKERS", "3")


def main(root: Path, words: Path | None) -> int:
    if root.exists() and any(root.iterdir()) and not (root / "SIMULATION").exists():
        sys.exit(f"{root} holds something else. Made-up answers never go into a folder with real ones.")
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    (root / "SIMULATION").write_text("Made-up model answers. Nothing here is a result.\n")
    os.environ["PAKKA_CACHE2"] = str(root / "cache2")

    import eval_fake
    import evaluate_v2
    from evals import collect
    from evals2 import amend, plan, steps, world
    from pakka.reader import JobQueue
    from pakka.reader.batch import settle
    from pakka.reader.cache import dumps
    from pakka.reader.keys import image_sha

    eval_fake.SHARES = {"gst": {"gst": (60, 40, 30), "photo": (0, 0, 10)}, "cord": {"cord": (20, 20, 20)}}
    made = eval_fake.made_up_splits()
    world.SIZES = {n: {r: sum(p.role == r for p in made[n]) for r in ("fit", "calibrate", "test")} for n in ("gst", "cord")}
    bills = root / "bills"
    shutil.copytree(world.BILLS, bills)
    for r in ("calibrate", "test"):                          # stand-ins: the pages come from `made`, these files are only hashed
        shutil.copy(bills / "fit.jsonl", bills / f"{r}.jsonl")
    import json

    sha = world.truth._file_hash(bills / "fit.jsonl")
    (bills / "sealed.json").write_text(json.dumps({r: {"sha256": sha} for r in ("fit", "calibrate", "test")}))
    shutil.copy(world.RULES, root / "rules.json")
    world.RULES, world.LISTED, world.RUNS = root / "rules.json", root / "listed.json", root / "runs.json"
    world.BILLS, world.SEALED, world.HERE, world.ADAPTER, world.NO_ADAPTER = bills, bills / "sealed.json", root, root / "adapter.json", root / "no_adapter.json"
    (root / "crops").mkdir()
    if words:
        shutil.copytree(words, root / "cache2/stock/witness")
    world.enter("stock")

    class Recorder(collect.Recorder):
        """Also notes which page a crop was cut from: the stand-in has to know."""

        def generate(self, images, prompt, **kw):
            if (crop := image_sha(images[0])) != self.sha:
                (root / "crops" / crop).write_text("=" * self._whole(images[0]) + self.sha)
            return super().generate(images, prompt, **kw)

    collect.Recorder = Recorder
    answered = set()
    start, queue, out = time.time(), JobQueue(root / "jobs"), ["--out", str(root / "results")]
    with ProcessPoolExecutor(int(WORKERS)) as pool:
        todo = [(n, p) for n in made for p in made[n]]
        pages = dict(zip(pool.map(_sha, todo, chunksize=4), (p for _, p in todo)))
    ask = lambda *args: evaluate_v2.main([*args, "--workers", WORKERS, "--samples", "300"])
    say = lambda what: print(f"{time.time() - start:4.0f} s  {what}", flush=True)

    def answer(which: str, roles: str, *sets: str, only_once: bool = False) -> None:
        args = [which, "collect", "--only", *sets, "--roles", *roles.split(), "--jobs", str(queue.root), "--workers", WORKERS]
        for turn in range(7):
            code, waiting = steps.main(args), queue.pending()
            if code == 0:
                assert not waiting and steps.main([which, "check", *args[2:-4], "--workers", WORKERS]) == 0
                return say(f"{which}, {'+'.join(sets)}, {roles}: complete and made again")
            assert code == 3 and waiting, f"{which} {roles}: exit code {code}"
            assert not answered & {r.key for r in waiting}, "an answered request was queued or sent again"
            answered.update(r.key for r in waiting)
            seen = {p.name: p.read_text() for p in (root / "crops").iterdir()}
            known = pages | {k: pages[v[1:]] for k, v in seen.items() if v[0] == "="}, {k: v for k, v in seen.items() if v[0] != "="}
            stock, adapted = eval_fake.FitOnlyModel(*known, slip=6), eval_fake.FitOnlyModel(*known, slip=60 if which == "adapted" and world.adapter()["name"] == "sim-b" else 12)
            with open(root / "answers.jsonl", "w", encoding="utf-8") as f:
                for r in waiting:
                    mine = r.revision != world.MODEL_REVISION
                    assert not mine or which == "adapted" and r.prompt in world.ADAPTED
                    engine = (world.adapter()["engine"] if mine else world.ENGINE).split("/")
                    f.write(dumps((adapted if mine else stock)(r) | {"be": engine[0], "dt": engine[1]}) + "\n")
            if which == "adapted":
                assert all(r.revision == world.MODEL_REVISION for r in waiting) or steps.main(["adapted", "fold", str(root / "answers.jsonl"), "--jobs", str(queue.root)]) == 1, "answers were taken without a word on the adapter's files"
                mine, home = world.adapter(), root / "home"
                home.mkdir(exist_ok=True)
                (home / "adapters.json").write_text(json.dumps({mine["revision"]: {k: mine[k] for k in ("name", "sha256", "config_sha256")}}))
                (root / "answers.jsonl").rename(home / "answers.jsonl")
                assert steps.main(["adapted", "fold", str(home), "--jobs", str(queue.root)]) == 0
            else:                                                       # as pakka.reader.batch does it
                settle(world.cache_folder("stock"), "transformers-cuda-fp16", queue, [root / "answers.jsonl"])
            (root / "answers.jsonl").unlink(missing_ok=True)
            assert not queue.pending(), "answered requests stay in the queue"
            if only_once:
                return say(f"{which}, {'+'.join(sets)}, {roles}: one round")
        raise SystemExit("answers are still missing after 7 passes")

    refused = lambda *args: steps.main([*args, "--jobs", str(queue.root), "--workers", WORKERS]) == 1 and not queue.pending()
    assert refused("stock", "collect", "--only", "cord", "--roles", "calibrate"), "calibrate was opened without a plan"
    answer("stock", "fit", "gst", "cord")
    assert ask("--freeze-plan", "adapted") == 1 and ask("--freeze", "cord") == 1
    assert ask("--freeze-plan", "stock") == 0 and ask("--freeze-plan", "stock") == 1
    assert refused("stock", "collect", "--only", "cord", "--roles", "test"), "the receipt test was read before it was frozen"
    assert ask("--freeze", "cord") == 0
    answer("stock", "calibrate test", "cord")
    answer("stock", "calibrate", "gst")
    assert ask(*out) == 1, "something was scored before part 2"
    assert ask("--freeze", "gst") == 1 and refused("stock", "collect", "--roles", "test"), "the test bills were opened before part 2"

    text = world.RULES.read_text(encoding="utf-8")           # an amendment
    world.RULES.write_text(text + "\n", encoding="utf-8")
    assert refused("stock", "collect", "--only", "cord", "--roles", "calibrate"), "other rules than the frozen ones went through"
    reasons = lambda *items: (root / "reasons.json").write_text(json.dumps({"why": "a simulation", "reasons": {k: "a simulation" for k in items}}))
    reasons("version2 rules", "evals2/score.py")
    assert amend.main([str(root / "reasons.json"), "--workers", WORKERS]) == 1, "an amendment gave a reason for something that did not change"
    reasons("version2 rules")
    assert amend.main([str(root / "reasons.json"), "--workers", WORKERS]) == 0
    say("amended")

    runs = [root / "sim-a", root / "sim-b"]                  # two training runs of an "adapter"
    for f in runs:
        f.mkdir()
        (f / "adapter_model.safetensors").write_bytes(f.name.encode()), (f / "adapter_config.json").write_text("{}"), (f / "training.json").write_text('{"step": 9, "of": 9}')
    sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
    world.LISTED.write_text(json.dumps({f.name: {n: sha(f / n) for n in ("adapter_model.safetensors", "adapter_config.json")} for f in runs}))
    plan.RUN_ORDER = ("sim-a", "sim-b")
    planned = lambda f: {"name": f.name, "steps": 9, "sha256": None, "config_sha256": None}
    world.RUNS.write_text(json.dumps({"runs": [evaluate_v2.hashes(runs[0]), planned(runs[1])]}))
    assert ask("--adapter", str(runs[1])) == 1, "a run that is not registered was taken"
    assert ask("--adapter", str(runs[0])) == 0
    assert refused("adapted", "collect", "--roles", "calibrate"), "the adapter read calibrate before part 2"
    answer("adapted", "fit", "gst")
    assert ask("--freeze-plan", "adapted") == 1, "part 2 without the choice between the runs"
    assert ask("--choose") == 1, "the first run alone needs a reason"
    assert ask("--register", str(runs[1])) == 0 and ask("--adapter", str(runs[1])) == 0
    answer("adapted", "fit", "gst", only_once=True)          # the first read is enough to count the second run
    assert ask("--choose") == 0 and world.adapter()["name"] == "sim-b"
    assert ask("--freeze-plan", "adapted") == 1, "part 2 on the evidence of the other run"
    answer("adapted", "fit", "gst")                          # the winner still needs its closer looks
    assert ask("--freeze-plan", "adapted") == 0 and ask("--adapter", str(runs[0])) == 1 and ask("--no-adapter", "x") == 1
    assert ask("--freeze", "gst") == 0
    answer("stock", "test", "gst")
    answer("adapted", "calibrate test", "gst")
    assert ask("--photos", *out) == 1, "photos before the main results"
    assert ask(*out) == 0
    say("scored")
    text = (root / "results/results.md").read_text(encoding="utf-8")
    assert "When only 1% may be wrong" in text and "Changes to the plan" in text and "a simulation" in text and "better" not in text and "one model revision" not in text
    files = lambda: {p.relative_to(root): p.read_bytes() for p in (root / "results").rglob("*") if p.is_file()}
    first = files()
    assert ask(*out) == 0 and files() == first, "a second run gives other results"
    assert evaluate_v2.main([*out, "--workers", WORKERS, "--samples", "299"]) == 1 and files() == first, "results were replaced by those of other inputs"
    answer("stock", "test", "photo")
    answer("adapted", "test", "photo")
    assert ask("--photos", *out) == 0 and {k: v for k, v in files().items() if k.parts[1] != "photos"} == first
    say("photos scored")
    ledger = world.amendments_path("stock")                  # after part 2 the amendments are closed
    kept = ledger.read_text(encoding="utf-8")
    ledger.write_text(kept.replace("a simulation", "another reason"), encoding="utf-8")
    assert ask(*out) == 1, "an amendment changed after part 2"
    ledger.write_text(kept, encoding="utf-8")
    world.plan_path("adapted").rename(root / "part2")        # the other end: no adapter
    assert ask("--no-adapter", "a simulation") == 0 and ask("--out", str(root / "without")) == 0
    text = (root / "without/results.md").read_text(encoding="utf-8")
    assert "did not get an adapter" in text and "When only 1%" not in text and "Pakka version 2" not in text
    print(f"SIMULATION COMPLETE in {time.time() - start:.0f} s")
    return 0


def _sha(job) -> str:
    from evals import collect
    from pakka.reader.keys import image_sha

    return image_sha(collect.image_of(*job).convert("RGB"))


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None))
