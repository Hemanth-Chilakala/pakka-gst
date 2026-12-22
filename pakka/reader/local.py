"""Patram 1.5 in this process, on CPU or CUDA, from the original transformers weights.

Two things make it faster than calling `generate` once per question, and neither changes the maths:

* The page is run through the model once. Image tokens come first in the prompt and never see the text after them, so
  their key/value cache is shared by every prompt on that page.
* Rows are decoded together, and a finished row is replaced straight away (continuous batching).

Decoding is greedy. An answer that only repeats itself is stopped early (`tokens.looping`). Every generated token keeps its log-prob and the five best alternatives.
"""
from __future__ import annotations

import gc
import time
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Callable, Iterable, Iterator, Sequence

import torch
from PIL.Image import Image

from pakka.types import Generation

from .cache import decode, encode
from .keys import Request
from .tokens import EOS_IDS, TokenDecoder, looping

PAGE_COLUMNS = 3200  # a full page is about 2,800 tokens at 24 crops, plus the question
ANSWER_COLUMNS = 800  # room for an answer at first; a longer one makes the rows longer, and fewer of them fit
GROW = 256
DTYPES = {"bf16": torch.bfloat16, "fp16": torch.float16, "fp32": torch.float32}


class SlotCache:
    """Key/value memory: `slots` rows that all end at the same column, the cursor.

    Implements the one method the attention layers call (`update`). Rows are right-aligned, so one decode step writes
    one column for every row and nothing is copied.
    """

    is_compileable = False

    def __init__(self, slots: int, columns: int, layers: int, heads: int, dim: int, dtype, devices: Sequence):
        # Zeros, not torch.empty: the padding of a shorter row is masked out, but a NaN left there by whatever used the
        # memory before survives the mask (NaN - inf is NaN) and reaches the answer.
        shape = (slots, heads, columns, dim)
        self.k = [torch.zeros(shape, dtype=dtype, device=d) for d in devices]
        self.v = [torch.zeros(shape, dtype=dtype, device=d) for d in devices]
        self.columns, self.slots, self.lo, self.cursor, self.layers = columns, slots, 0, 0, layers

    def update(self, k, v, layer_idx, cache_kwargs=None):
        n, end = k.shape[0], self.cursor + k.shape[2]
        K, V = self.k[layer_idx], self.v[layer_idx]
        K[:n, :, self.cursor:end] = k
        V[:n, :, self.cursor:end] = v
        return K[:n, :, self.lo:end], V[:n, :, self.lo:end]

    def get_seq_length(self, layer_idx: int = 0) -> int:
        return self.cursor - self.lo

    @property
    def is_initialized(self) -> bool:
        return True


@dataclass
class _Row:
    req: Request
    length: int                       # tokens held in the cache
    prompt_tokens: int
    prefill_seconds: float
    ids: list[int] = field(default_factory=list)
    steps: list[tuple[float, list[int], list[float]]] = field(default_factory=list)
    decode_seconds: float = 0.0
    loop: bool = False


@dataclass
class _Prefix:
    shas: tuple[str, ...]
    ids: torch.Tensor
    kv: list[tuple[torch.Tensor, torch.Tensor]]
    seconds: float


class _Record:
    """Cache for one prefill. Keeps only what is new; the page it builds on is joined for one layer at a time, so there
    is never a second copy of a whole page."""

    def __init__(self, layers: int, prefix: list | None = None):
        self.prefix, self.kv = prefix, [None] * layers

    def update(self, k, v, layer_idx, cache_kwargs=None):
        self.kv[layer_idx] = (k, v)
        if self.prefix is None:
            return k, v
        old = self.prefix[layer_idx]
        return torch.cat([old[0], k], 2), torch.cat([old[1], v], 2)

    def get_seq_length(self, layer_idx: int = 0) -> int:
        return 0 if self.prefix is None else self.prefix[layer_idx][0].shape[2]


class LocalEngine:
    """`run(requests)` yields one cache record per request, in the order they finish."""

    def __init__(self, model_dir: str | Path, device: str = "cpu", dtype: str = "bf16", batch: int = 16,
                 kv_gb: float | None = None, threads: int | None = None, log: Callable[[str], None] = partial(print, flush=True)):
        from transformers import AutoModelForImageTextToText, AutoProcessor

        if threads:
            torch.set_num_threads(threads)
        self.dtype, self.batch, self.log = DTYPES[dtype], batch, log
        self.processor = AutoProcessor.from_pretrained(model_dir, trust_remote_code=True)
        self.model = AutoModelForImageTextToText.from_pretrained(
            model_dir, trust_remote_code=True, dtype=self.dtype, attn_implementation="sdpa",
            device_map=_device_map(device)).eval()
        self.decoder = TokenDecoder(Path(model_dir) / "tokenizer.json")
        self.lm = self.model.model.language_model
        cfg = self.model.config.text_config
        self.heads, self.dim, self.n_layers = cfg.num_key_value_heads, cfg.head_dim, cfg.num_hidden_layers
        self.devices = [layer.mlp.down_proj.weight.device for layer in self.lm.layers]
        self.first = self.lm.embed_tokens.weight.device
        self.visual = torch.tensor(self.processor.visual_token_ids)
        self.column_bytes = 2 * self.n_layers * self.heads * self.dim * self.dtype.itemsize
        self.kv_bytes = (kv_gb if kv_gb is not None else _free_gb(set(self.devices))) * 1e9
        self.name = f"transformers-{device.split(':')[0]}"
        self.dtype_name = dtype
        self.stats = {"prefill_tokens": 0, "prefill_seconds": 0.0, "vision_seconds": 0.0, "decode_tokens": 0,
                      "decode_seconds": 0.0, "pages": 0, "requests": 0}

    # ---------------------------------------------------------------- prompt side
    def _inputs(self, images: Sequence[Image], prompt: str):
        content = [{"type": "image"} for _ in images] + [{"type": "text", "text": prompt}]
        text = self.processor.tokenizer.apply_chat_template([{"role": "user", "content": content}], tokenize=False,
                                                            add_generation_prompt=True)
        return self.processor(text=text, return_tensors="pt", **({"images": list(images)} if images else {}))

    def _forward(self, embeds, mask, positions, cache):
        out = self.lm(inputs_embeds=embeds, attention_mask=mask, position_ids=positions, past_key_values=cache,
                      use_cache=True, cache_position=torch.arange(embeds.shape[1], device=embeds.device))
        return out.last_hidden_state

    def _prefix(self, req: Request, inputs) -> _Prefix:
        """Everything up to the last image token (or just the first token when there is no image)."""
        t0 = time.perf_counter()
        ids = inputs["input_ids"]
        vis = torch.isin(ids[0], self.visual)
        cut = int(vis.nonzero().max()) + 1 if vis.any() else 1
        ids, vis = ids[:, :cut], vis[:cut]
        patches = pooling = None
        if req.images:
            m = self.model.model
            patches, pooling = m._group_images(ids, inputs["pixel_values"], inputs["image_token_pooling"],
                                               inputs["image_grids"], inputs["image_num_crops"])
            pooling = pooling.to(self.model.model.vision_tower.patch_embedding.weight.device)
        embeds, _ = self.model.model.build_inputs_embeds(ids.to(self.first), patches, pooling)
        t1 = time.perf_counter()
        mask = torch.ones(cut, cut, dtype=torch.bool).tril() | (vis[:, None] & vis[None, :])
        rec = _Record(self.n_layers)
        self._forward(embeds, mask[None, None].to(self.first), torch.arange(cut, device=self.first)[None], rec)
        self._sync()
        t2 = time.perf_counter()
        self.stats["vision_seconds"] += t1 - t0
        self.stats["prefill_seconds"] += t2 - t1
        self.stats["prefill_tokens"] += cut
        self.stats["pages"] += 1
        return _Prefix(tuple(req.image_shas), ids, rec.kv, t2 - t0)

    def _text(self, prefix: _Prefix, ids: torch.Tensor):
        """Run the text after the page. Returns its key/values (without the page) and the logits for the first answer token."""
        t0 = time.perf_counter()
        start, tail = prefix.ids.shape[1], ids[:, prefix.ids.shape[1]:]
        n = tail.shape[1]
        rec = _Record(self.n_layers, prefix.kv)
        mask = torch.cat([torch.ones(n, start, dtype=torch.bool), torch.ones(n, n, dtype=torch.bool).tril()], 1)
        hidden = self._forward(self.lm.embed_tokens(tail.to(self.first)), mask[None, None].to(self.first),
                               torch.arange(start, start + n, device=self.first)[None], rec)
        logits = self.model.lm_head(hidden[:, -1])
        self._sync()
        dt = time.perf_counter() - t0
        self.stats["prefill_seconds"] += dt
        self.stats["prefill_tokens"] += n
        return rec.kv, logits, dt

    # ---------------------------------------------------------------- decoding side
    def _pick(self, rows: list[_Row], logits: torch.Tensor) -> None:
        logp = torch.log_softmax(logits.float(), -1)
        if not torch.isfinite(logp).all():
            raise FloatingPointError(f"non-finite logits in {self.dtype_name}: an overflow, or unwritten memory in the cache")
        top = logp.topk(max(r.req.topk for r in rows), -1)
        for row, ids, lps in zip(rows, top.indices.tolist(), top.values.tolist()):
            row.ids.append(ids[0])
            row.steps.append((lps[0], ids, lps))

    @staticmethod
    def _done(row: _Row) -> bool:
        if row.ids[-1] in EOS_IDS or len(row.ids) >= row.req.max_new_tokens:
            return True
        row.loop = looping(row.ids)
        return row.loop

    def _record(self, row: _Row) -> dict:
        self.stats["requests"] += 1
        steps = [(lp, i[:row.req.topk], p[:row.req.topk]) for lp, i, p in row.steps]
        return encode(row.req, self.decoder.tokens(row.ids, steps), row.prompt_tokens,
                      row.prefill_seconds + row.decode_seconds, self.name, self.dtype_name, "loop" if row.loop else None)

    def _sync(self) -> None:
        if self.first.type == "cuda":
            torch.cuda.synchronize()

    @torch.inference_mode()
    def run(self, requests: Iterable[Request], load: Callable[[Request], Sequence[Image]] | None = None,
            stop: Callable[[], bool] = lambda: False) -> Iterator[dict]:
        """`load` fetches images only when a request is reached. `stop` is checked before a page is started:
        rows in flight are finished, nothing new is begun. If a GPU runs out of memory, the rows in flight start again
        with one row less."""
        queue = list(requests)[::-1]
        self.total = int(self.kv_bytes / self.column_bytes)  # columns that fit in memory, over all rows
        self.short = PAGE_COLUMNS + min(ANSWER_COLUMNS, max((r.max_new_tokens for r in queue), default=0))
        while queue:
            rows: list[_Row] = []
            self._reading = None
            try:
                yield from self._answer(queue, rows, load, stop)
                return
            except torch.OutOfMemoryError:
                slots = self._slots(self.short)
                if slots == 1:
                    raise
                self.total = self.total * (slots - 1) // slots
                queue += [r.req for r in rows] + ([self._reading] if self._reading else [])
                self.stats["out_of_memory"] = self.stats.get("out_of_memory", 0) + 1
            gc.collect()
            torch.cuda.empty_cache()
            self.log(f"out of GPU memory with {slots} rows; going on with fewer")

    def _answer(self, queue: list[Request], rows: list[_Row], load, stop) -> Iterator[dict]:
        slots = self._slots(self.short)
        self.log(f"{slots} rows of {self.short} columns, {slots * self.short * self.column_bytes / 1e9:.1f} GB of key/values")
        cache = SlotCache(slots, self.short, self.n_layers, self.heads, self.dim, self.dtype, self.devices)
        prefix: _Prefix | None = None
        while queue or rows:
            while queue and len(rows) < cache.slots and not stop():
                req = self._reading = queue.pop()
                if load and not req.images:
                    req.images = list(load(req))
                inputs = self._inputs(req.images, req.prompt)
                ids, extra = inputs["input_ids"], 0.0
                if prefix is None or prefix.shas != tuple(req.image_shas):
                    prefix = None  # free the old page first
                    prefix = self._prefix(req, inputs)
                    extra = prefix.seconds
                kv, logits, dt = self._text(prefix, ids)
                row = _Row(req, ids.shape[1], ids.shape[1], extra + dt)
                if load:
                    req.images = []
                self._pick([row], logits)
                if self._done(row):
                    self._reading = None
                    yield self._record(row)
                    continue
                need = max(r.length for r in (*rows, row)) + 1
                if need > cache.columns and len(rows) + 1 > self._slots(need + GROW):
                    self._reading = None
                    queue.append(req)  # it does not fit next to the rows in flight; its turn comes when one is done
                    break
                self._make_room(cache, rows, row)
                _place(cache, len(rows), prefix.kv, cache.cursor - row.length)
                _place(cache, len(rows), kv, cache.cursor - row.length + prefix.ids.shape[1])
                rows.append(row)
                self._reading = kv = None
            if not rows:
                break
            if cache.cursor >= cache.columns:
                longest = max(r.length for r in rows)
                while longest >= cache.columns and len(rows) > self._slots(longest + GROW):
                    # no memory for all of them at this length: the one with the least work done starts again later
                    i = min(range(len(rows)), key=lambda i: len(rows[i].ids))
                    queue.append(rows[i].req)
                    self.stats["restarted"] = self.stats.get("restarted", 0) + 1
                    self._drop(cache, rows, i)
                    longest = max(r.length for r in rows)
                self._make_room(cache, rows, None)
            self._step(cache, rows)
            for i in range(len(rows) - 1, -1, -1):
                if self._done(rows[i]):
                    yield self._record(rows[i])
                    self._drop(cache, rows, i)
            if rows and cache.columns > self.short:  # the long answers may be done: back to more, shorter rows
                longest = max(r.length for r in rows)
                if self._slots(max(self.short, longest + GROW)) > cache.slots:
                    self._shape(cache, rows, longest, max(self.short, longest + GROW))
            elif not rows and cache.columns > self.short:
                self._shape(cache, rows, 0, self.short)

    def _slots(self, columns: int) -> int:
        return max(1, min(self.batch, self.total // columns))

    @staticmethod
    def _drop(cache: SlotCache, rows: list[_Row], i: int) -> None:
        last = len(rows) - 1
        if i != last:  # keep the active rows packed at the front
            a = cache.cursor - rows[last].length
            for K in (*cache.k, *cache.v):
                K[i, :, a:cache.cursor] = K[last, :, a:cache.cursor]
            rows[i] = rows[last]
        rows.pop()

    def _make_room(self, cache: SlotCache, rows: list[_Row], new: _Row | None) -> None:
        """Move the cursor so that the longest row fits to its left and there is space to its right."""
        longest = max(r.length for r in (*rows, *([new] if new else [])))
        if not rows:
            cache.cursor = longest
        if cache.cursor >= longest and cache.cursor < cache.columns:
            return
        self._shape(cache, rows, longest, cache.columns if longest < cache.columns else longest + GROW)

    def _shape(self, cache: SlotCache, rows: list[_Row], cursor: int, columns: int) -> None:
        """Give the cache rows of `columns`, as many as fit, with the cursor at `cursor`."""
        slots = cache.slots if columns == cache.columns else self._slots(columns)
        for tensors in (cache.k, cache.v):
            for layer, old in enumerate(tensors):  # one layer at a time, so there are never two whole caches
                dst = old if columns == cache.columns else torch.zeros(
                    (slots, old.shape[1], columns, old.shape[3]), dtype=old.dtype, device=old.device)
                for i, r in enumerate(rows):
                    dst[i, :, cursor - r.length:cursor] = old[i, :, cache.cursor - r.length:cache.cursor].clone()
                tensors[layer] = dst
        cache.cursor, cache.columns, cache.slots = cursor, columns, slots

    def _step(self, cache: SlotCache, rows: list[_Row]) -> None:
        t0 = time.perf_counter()
        n, longest = len(rows), max(r.length for r in rows)
        cache.lo = cache.cursor - longest
        lengths = torch.tensor([r.length for r in rows])
        mask = torch.arange(longest + 1)[None] >= (longest - lengths)[:, None]
        last = torch.tensor([[r.ids[-1]] for r in rows], device=self.first)
        hidden = self._forward(self.lm.embed_tokens(last), mask[:, None, None].to(self.first),
                               lengths[:, None].to(self.first), cache)
        self._pick(rows, self.model.lm_head(hidden[:, -1]))
        cache.cursor += 1
        dt = time.perf_counter() - t0
        for r in rows:
            r.length += 1
            r.decode_seconds += dt / n
        self.stats["decode_seconds"] += dt
        self.stats["decode_tokens"] += n


def _place(cache: SlotCache, slot: int, kv: list, column: int) -> None:
    for layer, (k, v) in enumerate(kv):
        cache.k[layer][slot, :, column:column + k.shape[2]] = k[0]
        cache.v[layer][slot, :, column:column + v.shape[2]] = v[0]


def _device_map(device: str):
    if device != "cuda":
        return device
    gpus = torch.cuda.device_count()
    if gpus <= 1 or torch.cuda.mem_get_info(0)[0] > 22e9:
        return "cuda:0"
    split = {"model.vision_tower": 0, "model.adapter": 0, "model.language_model.embed_tokens": 0,
             "model.language_model.rotary_embs": 0, "model.language_model.norm": gpus - 1, "lm_head": gpus - 1}
    return split | {f"model.language_model.layers.{i}": min(i * gpus // 32, gpus - 1) for i in range(32)}


def _free_gb(devices: set[torch.device]) -> float:
    """Memory left for key/values once the model is loaded."""
    if all(d.type == "cuda" for d in devices):
        # the fullest GPU decides; reading a page needs up to about 1.5 GB more on it (first the vision states, then the
        # page's own key/values and the attention over it)
        return max(1.0, min(torch.cuda.mem_get_info(d)[0] for d in devices) / 1e9 - 2.2) * len(devices) * 0.95
    try:  # the weights are mapped from disk, so the system still counts them as available
        fields = dict(line.split(":") for line in Path("/proc/meminfo").read_text().splitlines())
        return max(2.0, (int(fields["MemAvailable"].split()[0]) / 1e6 - 17) * 0.5)
    except (OSError, KeyError):
        return 8.0


class LocalReader:
    """The `Reader` contract on top of LocalEngine, one call at a time."""

    def __init__(self, model_dir: str | Path, **engine_args):
        self.engine = LocalEngine(model_dir, **({"batch": 1} | engine_args))
        self.name, self.dtype_name = self.engine.name, self.engine.dtype_name

    def generate(self, images: Sequence[Image], prompt: str, *, max_new_tokens: int = 512,
                 topk: int = 5) -> Generation:
        return decode(next(iter(self.engine.run([Request.of(images, prompt, max_new_tokens, topk)]))))
