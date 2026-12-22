"""All four sets end to end with a stand-in for the model: collect, freeze a plan, collect the rest, evaluate, compare a second engine.

    python tests/eval_simulation.py DIR        needs the page images; DIR is new or from an earlier simulation

This tests the plumbing. Its numbers mean nothing and are never reported. Every page and label in it comes from the fit split
(`eval_fake.made_up_splits`): it loads no calibrate, test or challenge page.
"""
import hashlib
import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
SETS = ("gst", "challenge", "photo", "dude", "cord")


def main(root: Path) -> int:
    mark = root / "SIMULATION"
    if root.exists() and any(root.iterdir()) and not mark.exists():
        sys.exit(f"{root} holds something else. Made-up answers never go into a folder with real ones.")
    workers = int(os.environ.get("WORKERS", 3))
    root.mkdir(parents=True, exist_ok=True)
    mark.write_text("Made-up model answers. Nothing here is a result.\n")
    os.environ["PAKKA_CACHE"] = str(root / "cache")          # before evals is loaded

    import evaluate
    from eval_fake import FitOnlyModel, made_up_splits
    from evals import collect, config, truth, tune
    from pakka.reader import JobQueue
    from pakka.reader.cache import dumps
    from pakka.reader.keys import image_sha

    config.PLAN = root / "frozen_plan.json"
    config.PLAN.unlink(missing_ok=True)
    for old in ("cache/evidence", "second/evidence", "results", "jobs", "crops"):
        shutil.rmtree(root / old, ignore_errors=True)
    (root / "crops").mkdir()
    config.PHOTO, config.FROZEN = root / "photo", Path(shutil.copy(config.FROZEN, root / "frozen.json"))        # an empty stand-in: the photos may not exist yet
    config.PHOTO.mkdir(exist_ok=True)
    (config.PHOTO / "manifest.jsonl").write_text("")
    (config.PHOTO / "FROZEN").write_text(truth.test_hash("photo") + "\n")
    config.FROZEN.write_text(json.dumps({k: v for k, v in json.loads(config.FROZEN.read_text()).items() if k != "photo"}))
    truth.freeze("photo")
    made = made_up_splits()

    class Recorder(collect.Recorder):
        """Also notes which page a crop was cut from: the stand-in has to know."""

        def generate(self, images, prompt, **kw):
            sha = image_sha(images[0])
            if sha != self.sha:                          # "=": the whole page, turned upright
                (root / "crops" / sha).write_text("=" * self._whole(images[0]) + self.sha)
            return super().generate(images, prompt, **kw)

    collect.Recorder = Recorder
    start, queue = time.time(), JobQueue(root / "jobs")
    with ProcessPoolExecutor(workers) as pool:
        todo = [(n, p) for n in SETS for p in made[n]]
        pages = dict(zip(pool.map(_sha, todo, chunksize=4), (p for _, p in todo)))

    def answers(roles, cache: Path, change=lambda model, r: model(r)) -> None:
        for turn in range(6):
            state = collect.collect(list(SETS), "S", roles, cache, queue.root, workers)
            waiting = queue.pending()
            print(f"{time.time() - start:4.0f} s  {'+'.join(roles)}, pass {turn + 1}: {state}, {len(waiting)} answers to give", flush=True)
            if not waiting:
                assert not any(w for _, w in state.values())
                return
            seen = {p.name: p.read_text() for p in (root / "crops").iterdir()}
            upright = {k: pages[v[1:]] for k, v in seen.items() if v[0] == "="}
            model = FitOnlyModel(pages | upright, {k: v for k, v in seen.items() if v[0] != "="})
            with open(cache / "fake.jsonl", "a", encoding="utf-8") as f:
                f.writelines(dumps(change(model, r)) + "\n" for r in waiting)
            queue.discard({r.key for r in waiting})
        raise SystemExit("answers are still missing after 6 passes")

    answers(("fit",), config.CACHE)
    assert tune.main(["--tier", "S", "--cache", str(config.CACHE), "--jobs", str(queue.root)]) == 0 and not config.PLAN.exists()
    assert evaluate.main(["--freeze-plan", "--tier", "S"]) == 1 and not config.PLAN.exists(), "a plan was frozen before the evidence was made again"
    assert collect.check(list(SETS), "S", ("fit",), workers=workers) == 0, "a replay of the stored answers gives other evidence"
    assert evaluate.main(["--freeze-plan", "--tier", "S"]) == 0
    answers(("calibrate", "test"), config.CACHE)
    ask = ["--tier", "S", "--out", str(root / "results"), "--only", *SETS]
    assert evaluate.main(ask) == 1, "a result was made before the evidence was made again"
    assert collect.check(list(SETS), "S", workers=workers) == 0, "a replay of the stored answers gives other evidence"
    assert evaluate.main(ask) == 0

    second = root / "second"                                 # the same test pages from "another engine": every tenth answer is drawn again
    if not (second / "witness").exists():
        shutil.copytree(config.CACHE / "witness", second / "witness")

    def other(model, r):
        drawn = SimpleNamespace(**vars(r) | {"key": "other" + r.key}) if int(r.key[:4], 16) % 10 == 0 else r
        return model(drawn) | {"k": r.key, "be": "other-engine"}

    answers(("test",), second, other)
    before = {p.name: p.read_bytes() for p in (root / "results").iterdir() if p.is_file()}
    assert evaluate.main([*ask, "--other-engine", str(second)]) == 0
    assert all((root / "results" / n).read_bytes() == b for n, b in before.items()), "the second engine changed a result"
    plan = json.loads(config.PLAN.read_text(encoding="utf-8"))
    print("versions chosen on the made-up fit split:", {n: s["version"]["chosen"] for n, s in plan["sets"].items()})
    print(f"SIMULATION COMPLETE in {time.time() - start:.0f} s, plan {hashlib.sha256(config.PLAN.read_bytes()).hexdigest()[:12]}")
    return 0


def _sha(job) -> str:
    from evals import collect
    from pakka.reader.keys import image_sha

    return image_sha(collect.image_of(*job).convert("RGB"))


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
