"""The training code on a tiny random model made from Patram's own code. Needs the weights folder (for code and tokenizer), torch and peft."""
import json
import os
import random
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
peft = pytest.importorskip("peft")
W = Path(os.environ.get("PATRAM", "~/models/Patram1.5-7B")).expanduser()
if not (W / "config.json").exists():
    pytest.skip("no weights folder", allow_module_level=True)

from PIL import Image, ImageDraw

from tune import data, engine, train

SMOKE = Path(__file__).resolve().parents[1] / "bench/gst/smoke"


@pytest.fixture(scope="module")
def processor():
    from transformers import AutoProcessor
    return AutoProcessor.from_pretrained(W, trust_remote_code=True)


def tiny():
    from transformers import AutoConfig, AutoModelForImageTextToText
    c = AutoConfig.from_pretrained(W, trust_remote_code=True)
    t, v, a = c.text_config, c.vision_config, c.adapter_config
    t.hidden_size, t.intermediate_size, t.num_attention_heads, t.num_key_value_heads, t.head_dim, t.num_hidden_layers = 32, 64, 2, 2, 16, 3
    t.rope_scaling_layers = [0, 1]
    v.hidden_size, v.intermediate_size, v.num_attention_heads, v.head_dim, v.num_hidden_layers = 16, 32, 2, 8, 10
    a.hidden_size, a.intermediate_size, a.num_attention_heads, a.head_dim, a.text_hidden_size = 16, 32, 2, 8, 32
    torch.manual_seed(0)
    return AutoModelForImageTextToText.from_config(c, trust_remote_code=True, dtype=torch.float32, attn_implementation="sdpa").eval()


@pytest.fixture(scope="module")
def examples(processor):
    row = data.rows(SMOKE / "manifest.jsonl")[0]
    page, rng = data.load(SMOKE, row), random.Random(1)
    looks = [g[0] for g in data.looks(page, row["fields"], 3, 1, rng)]
    return [data.encode(processor, e) for e in (data.read_a(page, row["fields"]), *looks)]


def own_loss(model, x):
    """The same with the model's own forward."""
    out = model(input_ids=torch.tensor([x["ids"]]), token_type_ids=torch.tensor([[int(t in VIS) for t in x["ids"]]]), use_cache=False,
                attention_mask=torch.ones(1, len(x["ids"]), dtype=torch.long),
                **{k: x[k] for k in ("pixel_values", "image_token_pooling", "image_grids", "image_num_crops")})
    where = torch.tensor(x["weight"])[1:].nonzero()[:, 0]
    return torch.nn.functional.cross_entropy(out.logits[0, where].float(), torch.tensor(x["ids"])[where + 1], reduction="sum")


VIS = set()


def test_loss_is_the_models_own_and_packing_changes_nothing(processor, examples):
    VIS.update(processor.visual_token_ids)
    model, visual = tiny(), torch.tensor(processor.visual_token_ids)
    with torch.no_grad():
        crops = examples[1:]
        packed = [float(l) for l, *_ in train.losses(model, crops, visual, None)]
        alone = [float(train.losses(model, [x], visual, None)[0][0]) for x in crops]
        own = [float(own_loss(model, x)) for x in crops]
    assert packed == pytest.approx(alone, rel=1e-4) and alone == pytest.approx(own, rel=1e-4)


def test_questions_about_one_crop_do_not_see_each_other(processor):
    row, visual = data.rows(SMOKE / "manifest.jsonl")[0], torch.tensor(processor.visual_token_ids)
    page = data.load(SMOKE, row)
    group = max((g for seed in range(20) for g in data.looks(page, row["fields"], 6, 4, random.Random(seed))), key=len)
    assert len(group) == 4 and len({e.name for e in group}) == 4
    one, model = [data.encode(processor, e) for e in group], tiny()
    with torch.no_grad():
        alone = sum(float(train.losses(model, [x], visual, None)[0][0]) for x in one)
        (joined, n, _), = train.losses(model, [data.join(one)], visual, None)
    assert float(joined) == pytest.approx(alone, rel=1e-4) and n == sum(sum(x["weight"]) for x in one)


@pytest.mark.parametrize("vision_from", [None, 5])
def test_gradients_and_saved_adapter(processor, examples, tmp_path, vision_from):
    base, visual = tiny(), torch.tensor(processor.visual_token_ids)
    x = examples[1:2]
    with torch.no_grad():
        before = float(train.losses(base, x, visual, None)[0][0])
    model = tiny()
    wrapped = peft.get_peft_model(model, peft.LoraConfig(r=4, lora_alpha=8, target_modules=train.targets(True, vision_from, len(model.model.vision_tower.layers))))
    model.model.language_model.gradient_checkpointing_enable({"use_reentrant": False})
    model.train()
    names = {n for n, p in model.named_parameters() if p.requires_grad}
    assert all("lora_" in n for n in names) and any("adapter.projector" in n for n in names) and any("vision_tower" in n for n in names) == (vision_from is not None)
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=0.02)
    for i in range(4):
        loss = train.losses(model, x, visual, vision_from)[0][0]
        loss.backward()
        if i:       # B starts at zero, so A gets its first gradient one step later
            dead = [n for n, p in model.named_parameters() if p.requires_grad and (p.grad is None or not p.grad.abs().sum())]
            assert not [n for n in dead if "vision_tower.layers.9" not in n and "vision_tower.layers.8" not in n], dead[:5]
        opt.step(), opt.zero_grad()
    model.eval()
    with torch.no_grad():
        after = float(train.losses(model, x, visual, vision_from)[0][0])
    assert after < before
    wrapped.save_pretrained(tmp_path / "ad")
    lora = engine.Lora(base, tmp_path / "ad")
    with torch.no_grad():
        assert float(train.losses(base, x, visual, None)[0][0]) == before            # off: not one bit is different
        lora.on = True
        assert float(train.losses(base, x, visual, None)[0][0]) == pytest.approx(after, rel=1e-4)
        lora.scale = 0.0
        assert float(train.losses(base, x, visual, None)[0][0]) == before            # on, with scale 0


def test_only_the_answer_counts(processor, examples):
    for x in examples:
        assert not any(x["weight"][: x["prompt"]]) and x["ids"][-1] == data.END and x["weight"][-1] == 1
    row = data.rows(SMOKE / "manifest.jsonl")[0]
    f = json.loads(json.dumps(row["fields"]))
    f["buyer_gstin"].update(legible=False, present=True, printed="27ABCDE1234F1Z5", legibility={"ink_kept": 1.0})
    f["total"].update(legible=False, legibility={"ink_kept": 0.1})
    page = Image.new("RGB", (400, 600), "white")
    ImageDraw.Draw(page).text((20, 20), "x")
    x = data.encode(processor, data.read_a(page, f))
    on = processor.tokenizer.decode([t for t, w in zip(x["ids"], x["weight"]) if w])
    assert "27ABCDE" not in on and '"buyer_gstin":' in on and '"total": null' in on
    assert "27ABCDE1234F1Z5" in processor.tokenizer.decode(x["ids"])


def test_the_cache_key_names_the_adapter(tmp_path):
    from pakka.prompts import READ_A, READ_B
    from pakka.reader.keys import MODEL_REVISION
    reader = engine.SplitReader(tmp_path, MODEL_REVISION + "+x-1")
    page = Image.new("RGB", (80, 80))
    a, b = reader.request([page], READ_A, 8, 5), reader.request([page], READ_B, 8, 5)
    assert a.revision.endswith("+x-1") and b.revision == MODEL_REVISION
    assert a.key != type(a).of([page], READ_A, 8, 5).key and b.key == type(b).of([page], READ_B, 8, 5).key
