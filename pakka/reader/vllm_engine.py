"""Patram 1.5 through vLLM 0.30.0, in process. Needs the patch that ships with the weights (see `install_patch`).

Meant for GPUs: requests are scheduled continuously, all GPUs work on every layer, and prompts on one page share its
key/value cache. GPUs without native bf16 (T4) can only run it in fp16.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Iterable, Iterator, Sequence

from PIL.Image import Image

from .cache import encode
from .keys import Request
from .tokens import EOS_IDS, TokenDecoder

VERSION = "0.30.0"
LARGEST_IMAGE = 3680  # tokens, for a 1 x 24 tile grid; an upright page has about 2,840
NAMES = {"bf16": "bfloat16", "fp16": "float16"}


def install_patch(model_dir: str | Path) -> None:
    """Teach the installed vLLM the patram15 architecture, with the model authors' own two files."""
    site = Path(importlib.util.find_spec("vllm").origin).parent
    patch = Path(model_dir) / "vllm_patch"
    subprocess.run([sys.executable, str(patch / "register_arch.py")], check=True, env={**os.environ, "VLLM_SITE": str(site)})
    shutil.copy(patch / f"patram15_vllm{VERSION}_patched.py", site / "model_executor/models/patram15.py")


class VllmEngine:
    def __init__(self, model_dir: str | Path, dtype: str = "bf16", gpus: int = 1, context: int = 6400,
                 images: int = 1, rows: int = 32, memory: float = 0.90):
        install_patch(model_dir)
        from vllm import LLM
        # The spare 10% is needed. vLLM measures its image encoder on one image of 25 tiles, but it limits a batch of
        # images by tokens, and up to 30 tiles fit. With 0.97 a page and a crop encoded together (28 tiles) ran out of
        # memory in the middle of a run. All tiles of a batch are held for every encoder layer, about 43 MiB a tile.
        self.llm = LLM(model=str(model_dir), dtype=NAMES[dtype], trust_remote_code=True,
                       # Never split by layers (pipeline_parallel_size). In vLLM 0.30 only the first GPU then knows which
                       # tokens are image tokens, and the other layers use causal attention for them without an error.
                       tensor_parallel_size=gpus,
                       # The smallest batch vLLM accepts: one image of the most tokens the processor can make. A larger
                       # one only takes memory away from key/values.
                       max_num_batched_tokens=LARGEST_IMAGE + 32,
                       max_model_len=context, max_num_seqs=rows, max_logprobs=20, gpu_memory_utilization=memory,
                       limit_mm_per_prompt={"image": images, "video": 0}, enforce_eager=True, seed=0)
        self.tokenizer = self.llm.get_tokenizer()
        self.decoder = TokenDecoder(Path(model_dir) / "tokenizer.json")
        self.name, self.dtype_name, self.window = "vllm-cuda", dtype, 2 * rows
        self.stats = {"requests": 0, "prompt_tokens": 0, "decode_tokens": 0, "failed": 0}

    def _add(self, req: Request, images: Sequence[Image]) -> str:
        from vllm import SamplingParams
        content = [{"type": "image"} for _ in images] + [{"type": "text", "text": req.prompt}]
        text = self.tokenizer.apply_chat_template([{"role": "user", "content": content}], tokenize=False,
                                                  add_generation_prompt=True)
        prompt: dict = {"prompt": text}
        if images:
            prompt["multi_modal_data"] = {"image": list(images)}
        params = SamplingParams(temperature=0.0, max_tokens=req.max_new_tokens, logprobs=req.topk,
                                stop_token_ids=sorted(EOS_IDS), detokenize=False)
        return self.llm.enqueue([prompt], params, use_tqdm=False)[0]

    def _record(self, req: Request, out, seconds: float) -> dict:
        answer = out.outputs[0]
        steps = []
        for i, table in zip(answer.token_ids, answer.logprobs):
            best = sorted(table.items(), key=lambda kv: -kv[1].logprob)[: req.topk]
            steps.append((table[i].logprob, [k for k, _ in best], [v.logprob for _, v in best]))
        n = len(out.prompt_token_ids)
        self.stats["requests"] += 1
        self.stats["prompt_tokens"] += n
        self.stats["decode_tokens"] += len(steps)
        return encode(req, self.decoder.tokens(list(answer.token_ids), steps), n, seconds, self.name, self.dtype_name)

    def run(self, requests: Iterable[Request], load: Callable[[Request], Sequence[Image]] | None = None,
            stop: Callable[[], bool] = lambda: False) -> Iterator[dict]:
        queue, open_ = list(requests)[::-1], {}
        engine = self.llm.llm_engine
        while open_ or (queue and not stop()):
            while queue and len(open_) < self.window and not stop():
                req = queue.pop()
                images = req.images or (load(req) if load else [])
                req.images = []
                try:
                    # vLLM may add a suffix to the id it works with; answers come back under the plain one
                    open_[self._add(req, images).split("-")[0]] = (req, time.perf_counter())
                except ValueError as e:  # for example a prompt longer than the context
                    self.stats["failed"] += 1
                    print(f"skipped {req.key[:12]}: {str(e)[:200]}", flush=True)
            for out in engine.step():
                if out.finished:
                    req, since = open_.pop(str(out.request_id).split("-")[0])
                    yield self._record(req, out, time.perf_counter() - since)
