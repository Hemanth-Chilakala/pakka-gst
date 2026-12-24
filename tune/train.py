"""LoRA training of Patram 1.5 for Read A and the closer looks.

    python -m tune.train --model WEIGHTS --data ROOT --manifest FILE --out OUT [--epochs 2 --rank 32 --lr 1e-4 ...]
    python -m tune.train ... --overfit 20 --steps 60        # does it learn at all, how fast, how much memory

Every micro step is one row of tokens: a whole page, or some crops one behind the other. Crops in one row cannot see each other, nor can the
questions about one crop (block mask, positions start again). Image tokens see each other in both directions, as in the model's own code. The base model is frozen in bf16; the LoRA
matrices are float32 (PEFT's default), their products bf16 (autocast). Only answer tokens count (tune/data.py).
"""
from __future__ import annotations

import argparse
import json
import math
import random
import time
from pathlib import Path

import torch
from torch.nn import functional as F
from torch.utils.checkpoint import checkpoint

from . import data

LM = r"model\.language_model\.layers\.\d+\.(self_attn\.(qkv_proj|o_proj)|mlp\.(up_gate_proj|down_proj))"
CONNECTOR = r"model\.adapter\.(pool_attn\.(q_proj|k_proj|v_proj|o_proj)|projector\.(gate_proj|up_proj|down_proj))"
VISION = r"model\.vision_tower\.layers\.({})\.(self_attn\.(q_proj|k_proj|v_proj|o_proj)|mlp\.(fc1|fc2))"


def targets(connector: bool, vision_from: int | None, layers: int) -> str:
    out = [LM] + [CONNECTOR] * connector
    if vision_from is not None:
        out.append(VISION.format("|".join(str(i) for i in range(vision_from, layers))))
    return "|".join(f"(?:{p})" for p in out)


# ------------------------------------------------------------------------------------------------ model
def embed(model, x: dict, vision_from: int | None):
    """The model's build_inputs_embeds for one example, with gradients only where something is trained."""
    m = model.model
    dev = m.vision_tower.patch_embedding.weight.device
    ids = torch.tensor([x["ids"]])
    patches, pooling = m._group_images(ids, x["pixel_values"], x["image_token_pooling"], x["image_grids"], x["image_num_crops"])
    tower, (batch, views, n, _) = m.vision_tower, patches.shape
    with torch.no_grad():
        h = tower.patch_embedding(patches.view(batch * views, n, -1).to(dev, tower.patch_embedding.weight.dtype))
        h = h + tower._positions(tower.config.grid_size)[None].to(h.dtype)
    kept = {}
    for i, layer in enumerate(tower.layers):
        if vision_from is None or i < vision_from:
            with torch.no_grad():
                h = layer(h)
        else:
            if not h.requires_grad:
                h = h.detach().requires_grad_()
            h = checkpoint(layer, h, use_reentrant=False)
        kept[i] = h
    features = torch.cat([kept[i] for i in m.vision_layer_ids], -1).view(batch, views * n, -1)
    seen = m.adapter(features, pooling.to(dev))
    with torch.no_grad():
        e = m.language_model.embed_tokens(ids.to(dev))
    slot = ids.to(dev) == m.config.image_patch_token_id
    e = e.clone()
    e[slot] = e[slot] + seen.to(e.dtype)
    return e[0]


def losses(model, pack: list[dict], visual: torch.Tensor, vision_from: int | None):
    """Summed loss, answer tokens that count, and how many of them the model itself would choose; one entry per example."""
    dev = model.lm_head.weight.device
    embeds = torch.cat([embed(model, x, vision_from) for x in pack])[None]
    size = embeds.shape[1]
    mask, positions, at = torch.zeros(size, size, dtype=torch.bool), [], 0
    for x in pack:
        n, end = len(x["ids"]), x["image_end"]
        vis = torch.isin(torch.tensor(x["ids"][:end]), visual)
        part, where = mask[at:at + n, at:at + n], torch.arange(n)
        part[:end, :end] = torch.ones(end, end, dtype=torch.bool).tril() | (vis[:, None] & vis[None, :])
        for p, q in x["spans"]:
            part[p:q, :end] = True
            part[p:q, p:q] = torch.ones(q - p, q - p, dtype=torch.bool).tril()
            where[p:q] = end + torch.arange(q - p)
        positions.append(where)
        at += n
    with torch.autocast(dev.type, torch.bfloat16, enabled=model.lm_head.weight.dtype == torch.bfloat16):      # LoRA: parameters in float32, products in bf16
        h = model.model.language_model(inputs_embeds=embeds, attention_mask=mask[None, None].to(dev), position_ids=torch.cat(positions)[None].to(dev),
                                       use_cache=False).last_hidden_state[0].to(model.lm_head.weight.dtype)
    out, at = [], 0
    for x in pack:
        w, n = torch.tensor(x["weight"]), len(x["ids"])
        where = w[1:].nonzero()[:, 0]                       # position i predicts token i + 1
        logits = model.lm_head(h[at + where.to(dev)]).float()
        goal = torch.tensor(x["ids"])[where + 1].to(dev)
        out.append((F.cross_entropy(logits, goal, reduction="sum"), len(where), int((logits.argmax(-1) == goal).sum())))
        at += n
    return out


# ------------------------------------------------------------------------------------------------ data
class Pages(torch.utils.data.Dataset):
    """Item i: the page and its closer looks for this epoch, as tokens and pixels."""

    def __init__(self, processor, root, pages: list[dict], crops: int, asks: int, seed: int):
        self.processor, self.root, self.pages, self.crops, self.asks, self.seed = processor, root, pages, crops, asks, seed

    def __len__(self):
        return len(self.pages)

    def __getitem__(self, i):
        epoch, i = divmod(i, len(self.pages))
        if torch.utils.data.get_worker_info():
            torch.set_num_threads(1)
        row = self.pages[i]
        page = data.load(self.root, row)
        rng = random.Random(f"{self.seed}/{epoch}/{row['id']}")
        groups = [[data.read_a(page, row["fields"])], *data.looks(page, row["fields"], self.crops, self.asks, rng)]
        return [data.join([data.encode(self.processor, e) for e in g]) for g in groups]


def hold_back(pages: list[dict], n: int, seed: int) -> tuple[list[dict], list[dict]]:
    """Held back to watch the loss, and the rest. Whole bills are held back, not single versions of one. Same seed, same pages (tune/mix.py relies on it)."""
    pages = list(pages)
    random.Random(seed).shuffle(pages)
    bills = sorted({p["base_id"] for p in pages})
    random.Random(seed + 1).shuffle(bills)
    back = set(bills[:n])
    return [p for p in pages if p["base_id"] in back][:n], [p for p in pages if p["base_id"] not in back]


def packs(group: list[dict], limit: int = 3400) -> list[list[dict]]:
    """Pages alone, crops together up to `limit` tokens."""
    out, box, used = [[x] for x in group if x["kind"] == "read_a"], [], 0
    for x in sorted((x for x in group if x["kind"] != "read_a"), key=lambda x: len(x["ids"])):
        if box and used + len(x["ids"]) > limit:
            out.append(box)
            box, used = [], 0
        box.append(x)
        used += len(x["ids"])
    return out + [box] * bool(box)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--name", default="pakka-read-a")
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--steps", type=int, help="instead of epochs")
    ap.add_argument("--rank", type=int, default=32)
    ap.add_argument("--alpha", type=int, default=64)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--warmup", type=float, default=0.05)
    ap.add_argument("--batch", type=int, default=4, help="pages per optimizer step")
    ap.add_argument("--crops", type=int, default=1, help="crops per page and epoch")
    ap.add_argument("--asks", type=int, default=4, help="fields asked about in one crop, at most")
    ap.add_argument("--crop-weight", type=float, default=2.0, help="of a crop's answer token against a page's")
    ap.add_argument("--no-connector", action="store_true")
    ap.add_argument("--vision-from", type=int, help="also train the vision layers from this one on")
    ap.add_argument("--held-out", type=int, default=40, help="pages kept back to watch the loss")
    ap.add_argument("--watch", nargs="+", type=Path, help="manifests of pages to watch the loss on, instead of --held-out; none may be in --manifest")
    ap.add_argument("--init", help="go on from this adapter instead of a new one")
    ap.add_argument("--every", type=int, default=150, help="steps between checks and checkpoints")
    ap.add_argument("--overfit", type=int, help="use only this many pages, for training and for the check")
    ap.add_argument("--hours", type=float, default=2.8, help="save and stop after this long")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--seed", type=int, default=20261224)
    a = ap.parse_args(argv)

    from peft import LoraConfig, PeftModel, get_peft_model
    from transformers import AutoModelForImageTextToText, AutoProcessor

    began = time.time()
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.manual_seed(a.seed)
    a.out.mkdir(parents=True, exist_ok=True)
    processor = AutoProcessor.from_pretrained(a.model, trust_remote_code=True)
    model = AutoModelForImageTextToText.from_pretrained(a.model, trust_remote_code=True, dtype=torch.bfloat16, attn_implementation="sdpa", device_map=a.device)
    layers = len(model.model.vision_tower.layers)
    if a.init:                                                  # go on from this adapter, with its own modules and rank
        peft = PeftModel.from_pretrained(model, a.init, is_trainable=True)
    else:
        peft = get_peft_model(model, LoraConfig(r=a.rank, lora_alpha=a.alpha, lora_dropout=0.0, bias="none",
                                                target_modules=targets(not a.no_connector, a.vision_from, layers)))
    model.model.language_model.gradient_checkpointing_enable({"use_reentrant": False})
    model.train()
    trained = [p for p in model.parameters() if p.requires_grad]
    visual = torch.tensor(processor.visual_token_ids)

    pages = data.rows(a.manifest)
    if a.watch:
        held = {f.stem: data.rows(f) for f in a.watch}
        assert not {p["id"] for v in held.values() for p in v} & {p["id"] for p in pages}
    elif a.overfit:
        random.Random(a.seed).shuffle(pages)
        pages = pages[:a.overfit]
        held = {"": pages}
    else:
        back, pages = hold_back(pages, a.held_out, a.seed)
        held = {"": back}
    total = a.steps or round(a.epochs * len(pages) / a.batch)
    order = [e * len(pages) + i for e in range(math.ceil(total * a.batch / len(pages)))
             for i in random.Random(f"{a.seed}/{e}").sample(range(len(pages)), len(pages))][:total * a.batch]
    keep = lambda b: b
    train = torch.utils.data.DataLoader(Pages(processor, a.data, pages, a.crops, a.asks, a.seed), a.batch, sampler=order, num_workers=a.workers, collate_fn=keep,
                                        prefetch_factor=3 if a.workers else None)
    watch = {k: [Pages(processor, a.data, v, 1, a.asks, 7)[i] for i in range(len(v))] for k, v in held.items()}       # by index: Pages has no end
    opt = torch.optim.AdamW(trained, lr=a.lr, betas=(0.9, 0.95), weight_decay=0.0)
    warm = max(1, round(a.warmup * total))
    plan = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / warm) * (0.05 + 0.95 * 0.5 * (1 + math.cos(math.pi * min(1, s / total)))))
    log = open(a.out / "log.jsonl", "a")

    def note(**d) -> None:
        line = json.dumps({"minutes": round((time.time() - began) / 60, 2), **d})
        log.write(line + "\n")
        log.flush()
        print(line, flush=True)

    @torch.no_grad()
    def check(step: int) -> None:
        got = {(k + " " + kind).strip(): [0.0, 0, 0] for k in watch for kind in ("read_a", "crop")}
        for k, group in ((k, g) for k, v in watch.items() for g in v):
            for pack in packs(group):
                for x, (l, n, r) in zip(pack, losses(model, pack, visual, a.vision_from)):
                    g = got[(k + " " + x["kind"]).strip()]
                    g[0], g[1], g[2] = g[0] + float(l), g[1] + n, g[2] + r
        note(step=step, held_out={k: {"loss": round(v[0] / max(1, v[1]), 4), "tokens_right": round(v[2] / max(1, v[1]), 4)} for k, v in got.items()})

    def save(step: int) -> None:
        folder = a.out / f"{a.name}-s{step}"
        peft.save_pretrained(folder)
        (folder / "training.json").write_text(json.dumps({**{k: str(v) for k, v in vars(a).items()}, "step": step, "of": total, "pages": len(pages)}, indent=1))
        (folder / "COMPLETE").touch()

    note(pages=len(pages), held_out=sum(map(len, held.values())), steps=total, trained_parameters=sum(p.numel() for p in trained), start_seconds=round(time.time() - began, 1))
    check(0)
    t0, tokens, sums, feed, waited = time.time(), 0, [0.0, 0, 0], iter(train), 0.0
    for step in range(1, total + 1):
        t1 = time.time()
        batch = next(feed)
        waited += time.time() - t1
        group = [x for page in batch for x in page]
        weight = lambda x: a.crop_weight if x["kind"] == "crop" else 1.0
        whole = sum(weight(x) * sum(x["weight"]) for x in group)
        for pack in packs(group):
            got = losses(model, pack, visual, a.vision_from)
            loss = sum(weight(x) * l for x, (l, _, _) in zip(pack, got)) / whole
            if not torch.isfinite(loss):
                raise FloatingPointError(f"step {step}: the loss is {loss}")
            loss.backward()
            tokens += sum(len(x["ids"]) for x in pack)
            sums = [sums[0] + sum(float(l) for l, _, _ in got), sums[1] + sum(n for _, n, _ in got), sums[2] + sum(r for _, _, r in got)]
        norm = float(torch.nn.utils.clip_grad_norm_(trained, 1.0))
        opt.step()
        opt.zero_grad(set_to_none=True)
        plan.step()
        if step % 10 == 0 or step == 1 or a.steps and step <= 5:
            dt = time.time() - t0
            note(step=step, loss=round(sums[0] / sums[1], 4), tokens_right=round(sums[2] / sums[1], 4), norm=round(norm, 3), lr=plan.get_last_lr()[0],
                 seconds_per_step=round(dt / step, 2), waited_for_data=round(waited / step, 2), tokens_per_second=round(tokens / dt), gb=round(torch.cuda.max_memory_allocated() / 1e9, 2) if a.device != "cpu" else None)
            sums = [0.0, 0, 0]
        late = (time.time() - began) / 3600 > a.hours
        if step % a.every == 0 or step == total or late:
            save(step)
            check(step)
            if late:
                note(stopped="time")
                break
    note(done=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
