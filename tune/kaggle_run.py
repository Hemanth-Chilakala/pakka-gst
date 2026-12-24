"""Answers requests about the fit pages on the free Kaggle GPUs, with the original model and any number of adapters.

    python -m tune.kaggle_run images --jobs QUEUE [QUEUE ...]                once: the page and crop images as a private dataset
    python -m tune.kaggle_run start --adapter FOLDER ... [--crops fit_aims.jsonl --base CACHE] [--check 8] [--hours 1.2]
    python -m tune.kaggle_run start --adapter FOLDER --jobs QUEUE --have CACHE ... --hours 4    any queue: what no CACHE has, both models mixed
    python -m tune.kaggle_run fetch --home FOLDER                              waits and brings the answers home
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from pakka.prompts import READ_A, READ_A_TOKENS
from pakka.reader.cache import Cache
from pakka.reader.jobs import JobQueue
from pakka.reader.kaggle import ASSETS, FINISHED, ROOT, cli, quota, username, wait_for
from pakka.reader.keys import MODEL_REVISION, Request

from .engine import revision_of, verified

IMAGES, KERNEL, STATE = "pakka-tune-images", "pakka-tune", Path("~/work/T/kaggle.json").expanduser()


def upload(slug: str, box: Path) -> None:
    user = username()
    (box / "dataset-metadata.json").write_text(json.dumps({"title": slug, "id": f"{user}/{slug}", "licenses": [{"name": "other"}]}))
    print(cli("datasets", "create", "-p", str(box), "-q", check=False).strip()[-300:], flush=True)
    wait_for(lambda: cli("datasets", "status", f"{user}/{slug}", check=False), lambda s: "ready" in s.lower(), 10, 1200)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["images", "start", "fetch"])
    ap.add_argument("--jobs", nargs="+", type=Path)
    ap.add_argument("--adapter", nargs="*", default=[], type=Path)
    ap.add_argument("--shas", type=Path, default=Path("~/work/T/fit_shas.json").expanduser())
    ap.add_argument("--crops", type=Path)
    ap.add_argument("--base", type=Path)
    ap.add_argument("--have", "--done", dest="done", nargs="+", default=[], type=Path, help="caches with answers: what is in one of them is not asked again")
    ap.add_argument("--check", type=int, default=0, help="also this many Read A of the original model, to compare with the stored ones")
    ap.add_argument("--hours", type=float, default=1.2)
    ap.add_argument("--home", type=Path)
    a = ap.parse_args()
    if a.what == "images":
        with tempfile.TemporaryDirectory(dir=Path("~/work/T").expanduser()) as tmp:
            with zipfile.ZipFile(Path(tmp) / "images.zip", "w") as z:
                for p in {p.name: p for j in a.jobs for p in (j / "images").glob("*.png")}.values():
                    z.write(p, p.name)
            upload(IMAGES, Path(tmp))
    elif a.what == "start":
        user, pages = username(), [] if a.jobs else sorted(json.loads(a.shas.read_text()).values())
        print("quota before:", quota(), flush=True)
        run = f"{int(time.time())}"
        with tempfile.TemporaryDirectory(dir=Path("~/work/T").expanduser()) as tmp:
            box, up, kernel = Path(tmp) / "box", Path(tmp) / "up", Path(tmp) / "kernel"
            for p in (box / "requests", up, kernel):
                p.mkdir(parents=True)
            jobs = JobQueue(a.jobs[0]) if a.jobs else None      # somebody else's queue: nothing about the fit pages is added
            known = {MODEL_REVISION, *map(revision_of, a.adapter)}
            requests = jobs.pending() if jobs else [Request([s], READ_A, READ_A_TOKENS) for s in pages[:: max(1, len(pages) // a.check)][:a.check]] if a.check else []
            if foreign := {r.revision for r in requests} - known:
                raise SystemExit(f"requests for models that are not attached: {foreign}")
            base = Cache(a.base) if a.crops else None
            files = [verified(folder) for folder in a.adapter]
            for folder in a.adapter:
                shutil.copytree(folder, box / "adapters" / folder.name)
                if jobs:
                    continue
                rev = revision_of(folder)
                requests += [Request([s], READ_A, READ_A_TOKENS, revision=rev) for s in pages]
                if a.crops:
                    for rec in (base.record(json.loads(x)["key"]) for x in a.crops.read_text().splitlines()):
                        requests.append(Request(rec["im"], rec["p"], rec["n"], rec["tk"], rev))
            have = [Cache(d) for d in a.done]                  # a queue keeps its answered requests
            asked, requests = len(requests), [r for r in requests if not any(r.key in c for c in have)]
            print(f"{asked} requests, {asked - len(requests)} of them answered already", flush=True)
            if not requests:
                raise SystemExit("nothing to ask")
            for r in requests:
                (box / "requests" / f"{r.key}.json").write_text(json.dumps(r.to_json(), ensure_ascii=False), encoding="utf-8")
            (box / "adapters.json").write_text(json.dumps({f["revision"]: {"name": f["adapter"], "sha256": f["adapter_model.safetensors"],
                                                                           "config_sha256": f["adapter_config.json"]} for f in files}, indent=1))
            for part in ("pakka", "tune"):
                shutil.copytree(ROOT / part, box / part, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.make_archive(str(up / "box"), "zip", box)
            if jobs:
                with zipfile.ZipFile(up / "images.zip", "w") as z:
                    for sha in {s for r in requests for s in r.image_shas}:
                        z.write(jobs.images / f"{sha}.png", f"{sha}.png")
            slug = f"pakka-tune-{run}"
            upload(slug, up)
            (kernel / "run.py").write_text((ROOT / "tune/kaggle_kernel.py").read_text(encoding="utf-8").replace("__HOURS__", str(a.hours)), encoding="utf-8")
            (kernel / "kernel-metadata.json").write_text(json.dumps({
                "id": f"{user}/{KERNEL}", "title": KERNEL, "code_file": "run.py", "language": "python", "kernel_type": "script", "is_private": True, "enable_gpu": True,
                "enable_internet": False, "machine_shape": "NvidiaTeslaT4", "dataset_sources": [f"{user}/{s}" for s in (*ASSETS[:2], *([] if jobs else [IMAGES]), slug)],
                "competition_sources": [], "kernel_sources": [], "model_sources": []}))
            out = wait_for(lambda: cli("kernels", "push", "-p", str(kernel), "--accelerator", "NvidiaTeslaT4", "-t", str(int(a.hours * 3600 + 1200)), check=False),
                           lambda s: "session count" not in s, 60, 3 * 3600)               # the account may run two sessions at a time
            print(out.strip()[-300:], flush=True)
            if "error" in out.lower():
                raise SystemExit(1)
        STATE.write_text(json.dumps({"run": run, "requests": len(requests), "hours": a.hours, "adapters": files}))
        print("started", run, len(requests), "requests", flush=True)
    else:
        user = username()
        print(wait_for(lambda: cli("kernels", "status", f"{user}/{KERNEL}", check=False), lambda s: any(w in s.lower() for w in FINISHED), 30, 6 * 3600).strip()[-200:])
        a.home.mkdir(parents=True, exist_ok=True)
        cli("kernels", "output", f"{user}/{KERNEL}", "-p", str(a.home), "-o")
        log = "".join(p.read_text(encoding="utf-8", errors="replace") for p in a.home.glob("*.log"))
        print("\n".join(re.findall(r"PAKKA_\w+[^\n]*?(?=\\n|\n|$)", log)))
        print("quota after:", quota())


if __name__ == "__main__":
    main()
