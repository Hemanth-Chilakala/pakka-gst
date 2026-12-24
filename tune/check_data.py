"""Do training examples look exactly like what the reader sends? Compares with stored answers of the original model on the FIT pages.

    python -m tune.check_data prompts --model W --fit-root ~/data/gst --stored fit_pages.jsonl --shas fit_shas.json
    python -m tune.check_data examples --model W --data ROOT --manifest FILE [--show DIR]
"""
import argparse
import json
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from . import data

P = None


def init(model):
    global P
    import torch
    from transformers import AutoProcessor
    torch.set_num_threads(1)
    P = AutoProcessor.from_pretrained(model, trust_remote_code=True)


def prompt(root, stored, row):
    """(prompt tokens as we make them, as stored; answer tokens of the same text, as generated)"""
    rec = stored[row["id"]]
    text = "".join(rec["t"])
    e = data.Example(data.load(root, row), data.READ_A, [(text, True)], "read_a")
    x = data.encode(P, e)
    return x["prompt"], rec["pt"], x["ids"][x["prompt"]:-1] == rec["i"]


def example(root, show, row):
    page, rng = data.load(root, row), random.Random(row["id"])
    out = []
    for i, e in enumerate([data.read_a(page, row["fields"]), *(e for g in data.looks(page, row["fields"], 1, 4, rng) for e in g)]):
        x = data.encode(P, e)
        on = [t for t, w in zip(x["ids"], x["weight"]) if w]
        assert x["ids"][-1] == data.END and not any(x["weight"][:x["prompt"]]) and P.tokenizer.decode(x["ids"][x["prompt"]:-1]) == e.answer
        if e.kind == "read_a":
            assert list(json.loads(e.answer)) == list(data.FIELDS)
        out.append((e.kind, e.name, len(x["ids"]), x["prompt"], len(on), e.answer if e.kind == "crop" else "", P.tokenizer.decode(on)))
        if show and e.kind == "crop":
            e.image.save(Path(show) / f"{row['id']}_{e.name}.png")
    return row["id"], out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["prompts", "examples"])
    ap.add_argument("--model")
    ap.add_argument("--fit-root", type=Path)
    ap.add_argument("--stored", type=Path)
    ap.add_argument("--shas", type=Path)
    ap.add_argument("--data", type=Path)
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--show", type=Path)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    with ProcessPoolExecutor(8, initializer=init, initargs=(a.model,)) as pool:
        if a.what == "prompts":
            page = {v: k for k, v in json.loads(a.shas.read_text()).items()}
            stored = {page[r["im"][0]]: r for r in map(json.loads, a.stored.read_text(encoding="utf-8").splitlines()) if r["p"] == data.READ_A}
            got = list(pool.map(partial(prompt, a.fit_root, stored), data.rows(a.manifest)))
            print(len(got), "pages; prompt tokens equal:", sum(x == y for x, y, _ in got), "; answer text gives the generated tokens:", sum(z for *_, z in got))
        else:
            if a.show:
                a.show.mkdir(parents=True, exist_ok=True)
            got = list(pool.map(partial(example, a.data, a.show), data.rows(a.manifest)[:a.limit], chunksize=4))
            flat = [x for _, xs in got for x in xs]
            for kind in ("read_a", "crop"):
                s = [x for x in flat if x[0] == kind]
                print(kind, len(s), "tokens", sum(x[2] for x in s), "longest", max(x[2] for x in s), "answer tokens that count", sum(x[4] for x in s))
            print("crop answers", Counter("no value" if x[5] in ("null", data.UNKNOWN) else "value" for x in flat if x[0] == "crop"), Counter(x[1] for x in flat if x[0] == "crop"))
            for pid, xs in got[:3]:
                print(pid, *[x[-1] for x in xs], sep="\n   ")


if __name__ == "__main__":
    main()
