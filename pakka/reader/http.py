"""Patram behind a vLLM server (OpenAI-style HTTP), started with the model's own `vllm_patch/launch_vllm.sh`.

    reader = HttpReader("http://localhost:8000", tokenizer="WEIGHTS/tokenizer.json", dtype="bf16")
"""
from __future__ import annotations

import base64
import io
import json
import time
import urllib.request
from pathlib import Path
from typing import Sequence

from PIL.Image import Image

from pakka.types import Generation

from .cache import decode, encode
from .keys import Request
from .tokens import TokenDecoder


def _data_url(image: Image) -> str:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


class HttpReader:
    name = "vllm-http"

    def __init__(self, url: str, tokenizer: str | Path, dtype: str, model: str = "patram", timeout: float = 600):
        self.url, self.model, self.dtype_name, self.timeout = url.rstrip("/"), model, dtype, timeout
        self.decoder = TokenDecoder(tokenizer)

    def generate(self, images: Sequence[Image], prompt: str, *, max_new_tokens: int = 512,
                 topk: int = 5) -> Generation:
        req = Request.of(images, prompt, max_new_tokens, topk)
        content = [{"type": "image_url", "image_url": {"url": _data_url(im)}} for im in req.images]
        body = {"model": self.model, "messages": [{"role": "user", "content": [*content, {"type": "text", "text": prompt}]}],
                "max_tokens": max_new_tokens, "temperature": 0, "logprobs": True, "top_logprobs": topk,
                "return_tokens_as_token_ids": True}
        t0 = time.perf_counter()
        call = urllib.request.Request(self.url + "/v1/chat/completions", json.dumps(body).encode(),
                                      {"Content-Type": "application/json"})
        with urllib.request.urlopen(call, timeout=self.timeout) as r:
            answer = json.load(r)
        number = lambda t: int(t["token"].removeprefix("token_id:"))
        ids, steps = [], []
        for t in answer["choices"][0]["logprobs"]["content"]:
            best = sorted(t["top_logprobs"], key=lambda x: -x["logprob"])[:topk]
            ids.append(number(t))
            steps.append((t["logprob"], [number(x) for x in best], [x["logprob"] for x in best]))
        return decode(encode(req, self.decoder.tokens(ids, steps), answer["usage"]["prompt_tokens"],
                             time.perf_counter() - t0, self.name, self.dtype_name))
