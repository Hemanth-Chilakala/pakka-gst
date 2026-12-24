"""Patram 1.5 with and without our LoRA adapter in one process. The original weights are never changed.

Which model a request means is part of the request: its `revision`, and so its cache key. `MODEL_REVISION` is the original model; the adapter is
`<MODEL_REVISION>+<name>-<first 12 digits of the file's sha256>`. Records have the same form as those of version 1, token log-probabilities included.

    engine = AdapterEngine(WEIGHTS, [ADAPTER_FOLDER], device="cuda", dtype="fp16")      # answers a queue with both kinds of request
    reader = SplitReader("cache2", revision_of(ADAPTER_FOLDER), jobs="jobs")              # Read A and closer looks: adapter; the rest: original
    python -m tune.engine --jobs JOBS --model WEIGHTS --adapter FOLDER --out DIR [--device cuda --dtype fp16 --hours 1]

With the adapter off, no number is touched (the hook returns nothing), so Read B is the original model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Sequence

import torch
from PIL.Image import Image

from pakka.prompts import FIELD_WORDS, READ_A, crop_question
from pakka.reader.cache import Appender, Cache, decode, dumps
from pakka.reader.jobs import JobQueue
from pakka.reader.keys import MODEL_REVISION, Request
from pakka.reader.local import LocalEngine
from pakka.reader.run import drive, todo
from pakka.types import Generation, MissingGeneration

LISTED = Path(__file__).with_name("adapters.json")
ADAPTED = frozenset({READ_A, *(crop_question(f) for f in FIELD_WORDS)})


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 22):
            h.update(block)
    return h.hexdigest()


def revision_of(folder: str | Path) -> str:
    folder = Path(folder)
    return f"{MODEL_REVISION}+{folder.name}-{sha256(folder / 'adapter_model.safetensors')[:12]}"


def verified(folder: str | Path) -> dict[str, str]:
    """Hashes of both files that decide what an adapter does. The revision names the weights only; a changed rank or alpha in the config would give other
    answers under the same name. So an adapter that is listed in tune/adapters.json (all that count) must have exactly the files written there."""
    folder = Path(folder)
    got = {f: sha256(folder / f) for f in ("adapter_model.safetensors", "adapter_config.json")}
    listed = json.loads(LISTED.read_text(encoding="utf-8")).get(folder.name)
    if listed is not None and listed != got:
        raise ValueError(f"{folder.name} is not the adapter written down in tune/adapters.json: {got}")
    return {"adapter": folder.name, "revision": revision_of(folder), "listed": listed is not None, **got}


class Lora:
    """The adapter's matrices as forward hooks on the frozen linear layers, in float32 as in training."""

    def __init__(self, model: torch.nn.Module, folder: str | Path, scale: float | None = None):
        from safetensors.torch import load_file

        folder = Path(folder)
        cfg = json.loads((folder / "adapter_config.json").read_text())
        if cfg.get("use_dora") or cfg.get("rank_pattern") or cfg.get("alpha_pattern") or cfg.get("bias", "none") != "none" or cfg.get("modules_to_save"):
            raise ValueError("only plain LoRA is supported")
        self.scale = scale if scale is not None else cfg["lora_alpha"] / (cfg["r"] ** 0.5 if cfg.get("use_rslora") else cfg["r"])
        self.on, self.bytes, self.handles, parts = False, 0, [], {}
        for key, t in load_file(folder / "adapter_model.safetensors").items():
            m = re.fullmatch(r"(?:base_model\.model\.)?(.+)\.lora_([AB])(?:\.default)?\.weight", key)
            if not m:
                raise ValueError(f"unknown tensor {key}")
            parts.setdefault(m[1], {})[m[2]] = t
        for name, ab in parts.items():
            layer = model.get_submodule(name)
            if ab["A"].shape[1] != layer.in_features or ab["B"].shape[0] != layer.out_features:
                raise ValueError(f"{name}: the adapter was made for another layer")
            a, b = (ab[k].to(layer.weight.device, torch.float32) for k in "AB")
            self.bytes += 4 * (a.numel() + b.numel())
            self.handles.append(layer.register_forward_hook(self._hook(a, b)))

    def _hook(self, a: torch.Tensor, b: torch.Tensor):
        def hook(_, given, out):
            if self.on:
                x = given[0].to(a.device).float()
                return (out.float() + (x @ a.T @ b.T).to(out.device) * self.scale).to(out.dtype)
        return hook


class AdapterEngine(LocalEngine):
    def __init__(self, model_dir: str | Path, adapters: Sequence[str | Path], **engine_args):
        super().__init__(model_dir, **engine_args)
        self.plain, self.adapters, self.files = self.name, {}, []
        for folder in adapters:
            self.files.append(verified(folder))
            lora = Lora(self.model, folder)
            self.adapters[revision_of(folder)] = (Path(folder).name, lora)
            if self.first.type == "cuda":
                self.kv_bytes = max(1e9, self.kv_bytes - lora.bytes * 1.1)

    def use(self, revision: str) -> None:
        if revision != MODEL_REVISION and revision not in self.adapters:
            raise ValueError(f"no adapter loaded for {revision}")
        for r, (_, lora) in self.adapters.items():
            lora.on = r == revision
        self.name = self.plain if revision == MODEL_REVISION else f"{self.plain}+{self.adapters[revision][0]}"

    def run(self, requests, load=None, stop=lambda: False):
        """One model after the other: a page's stored state belongs to the model that read it."""
        requests = list(requests)
        for revision in sorted({r.revision for r in requests}):
            self.use(revision)
            yield from super().run([r for r in requests if r.revision == revision], load, stop)


class SplitReader:
    """The `Reader` contract: Read A and the closer looks from the adapted model, everything else from the original one.

    `base`: caches with the original model's answers (version 1); `engine`: ask it for what is missing, otherwise missing answers are queued."""

    def __init__(self, cache: str | Path, revision: str, jobs: str | Path | None = None, base: Sequence[str | Path] = (), engine: AdapterEngine | None = None):
        self.caches, self.revision, self.engine = [Cache(cache), *(Cache(b) for b in base)], revision, engine
        self.jobs, self.out = JobQueue(jobs) if jobs else None, Appender(Path(cache) / "live.jsonl") if engine else None

    def request(self, images: Sequence[Image], prompt: str, max_new_tokens: int, topk: int) -> Request:
        req = Request.of(images, prompt, max_new_tokens, topk)
        if prompt in ADAPTED:
            req.revision = self.revision
        return req

    def generate(self, images: Sequence[Image], prompt: str, *, max_new_tokens: int = 512, topk: int = 5) -> Generation:
        req = self.request(images, prompt, max_new_tokens, topk)
        for c in self.caches:
            if (hit := c.get(req.key)) is not None:
                return hit
        if self.engine:
            rec = next(iter(self.engine.run([req])))
            self.out.add(rec)
            self.caches[0].lines[req.key] = dumps(rec)
            return decode(rec)
        if self.jobs:
            self.jobs.add(req)
        raise MissingGeneration(f"{req.key[:12]} not cached: {prompt[:80]!r}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", required=True, type=Path)
    ap.add_argument("--model", required=True, type=Path)
    ap.add_argument("--adapter", action="append", default=[], type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--dtype", default="fp16", choices=["bf16", "fp16", "fp32"])
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--hours", type=float)
    a = ap.parse_args(argv)
    jobs = JobQueue(a.jobs)
    requests = todo(jobs, a.out)
    print(f"{len(requests)} requests to answer", flush=True)
    if requests:
        a.out.mkdir(parents=True, exist_ok=True)
        engine = AdapterEngine(a.model, a.adapter, device=a.device, dtype=a.dtype, batch=a.batch)
        with open(a.out / "runs.jsonl", "a", encoding="utf-8") as f:                  # which files answered
            f.write(json.dumps({"requests": len(requests), "adapters": engine.files}) + "\n")
        print(json.dumps(drive(engine, jobs, requests, a.out / "answers.jsonl", a.hours)), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
