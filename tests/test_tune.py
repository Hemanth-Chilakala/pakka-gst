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


def test_going_on_from_an_adapter(processor, examples, tmp_path):
    """`--init`: the first loss is the saved adapter's, the same parts are trained, and they are float32."""
    x, visual = examples[1:2], torch.tensor(processor.visual_token_ids)
    first = tiny()
    wrapped = peft.get_peft_model(first, peft.LoraConfig(r=4, lora_alpha=8, target_modules=train.targets(True, None, 10)))
    with torch.no_grad():
        for n, p in first.named_parameters():
            if "lora_B" in n:
                p.normal_(0, 0.05)
        want = float(train.losses(first, x, visual, None)[0][0])
        plain = float(train.losses(tiny(), x, visual, None)[0][0])
    wrapped.save_pretrained(tmp_path / "ad")
    again = tiny()
    peft.PeftModel.from_pretrained(again, tmp_path / "ad", is_trainable=True)
    loss = train.losses(again, x, visual, None)[0][0]
    assert float(loss) == pytest.approx(want, rel=1e-5) and abs(want - plain) > 1e-3
    loss.backward()
    names = lambda m: {n for n, p in m.named_parameters() if p.requires_grad}
    assert names(again) == names(first) and all(p.dtype == torch.float32 for p in again.parameters() if p.requires_grad)
    assert any(p.grad is not None and p.grad.abs().sum() for n, p in again.named_parameters() if "lora_A" in n)


def test_the_mix_keeps_watched_pages_out(tmp_path):
    from tune import mix
    for name in ("old", "new"):
        (tmp_path / name / "images").mkdir(parents=True)
        rows = [{"id": f"{name}{i}", "base_id": f"{name}-{i // 2}", "image": f"images/{name}{i}.jpg", "tags": ["swapped_parties"] * (i % 10 == 9)} for i in range(60)]
        for r in rows:
            (tmp_path / name / r["image"]).write_bytes(r["id"].encode())
        (tmp_path / name / "m.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    mix.main(["--old", str(tmp_path / "old"), "m.jsonl", "--new", str(tmp_path / "new"), "m.jsonl", "--old-pages", "20", "--held-out", "5", "--out", str(tmp_path / "out")])
    got = {f: data.rows(tmp_path / "out/manifests" / f"{f}.jsonl") for f in ("train", "old", "new")}
    was, _ = train.hold_back(data.rows(tmp_path / "old/m.jsonl"), 5, 20261224)
    assert [r["id"] for r in got["old"]] == [r["id"] for r in was] and len(got["new"]) == 5
    watched = {r["base_id"] for k in ("old", "new") for r in got[k]}
    assert not watched & {r["base_id"] for r in got["train"]} and sum(r["id"].startswith("old") for r in got["train"]) == 20
    assert {r["id"] for r in got["train"] if r["id"].startswith("old") and r["tags"]} == {f"old{i}" for i in range(9, 60, 10)} - {r["id"] for r in got["old"]}
    for rows in got.values():
        for r in rows:
            assert (tmp_path / "out" / r["image"]).read_bytes() == r["id"].encode()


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


def test_a_changed_config_is_noticed(tmp_path, monkeypatch):
    folder = tmp_path / "x"
    folder.mkdir()
    (folder / "adapter_model.safetensors").write_bytes(b"weights")
    (folder / "adapter_config.json").write_text('{"r": 4, "lora_alpha": 8}')
    monkeypatch.setattr(engine, "LISTED", tmp_path / "adapters.json")
    engine.LISTED.write_text("{}")
    got = engine.verified(folder)
    assert not got["listed"] and got["revision"] == engine.revision_of(folder)
    engine.LISTED.write_text(json.dumps({"x": {k: v for k, v in got.items() if k.startswith("adapter_")}}))
    assert engine.verified(folder)["listed"]
    (folder / "adapter_config.json").write_text('{"r": 4, "lora_alpha": 16}')
    assert engine.revision_of(folder) == got["revision"]
    with pytest.raises(ValueError, match="not the adapter"):
        engine.verified(folder)


def test_answered_requests_are_not_uploaded_again(tmp_path, monkeypatch):
    import zipfile

    from pakka.reader.cache import Cache
    from pakka.reader.jobs import JobQueue
    from pakka.reader.keys import Request
    from tune import kaggle_run
    jobs, sent = JobQueue(tmp_path / "jobs"), {}
    asks = [Request.of([Image.new("RGB", (40, 40 + i))], "q", 8, 5) for i in range(5)]
    for r in asks:
        jobs.add(r)
    for i, keys in enumerate((asks[:2], asks[2:3])):
        (tmp_path / f"c{i}").mkdir()
        (tmp_path / f"c{i}/answers.jsonl").write_text("".join(json.dumps({"k": r.key}) + "\n" for r in keys))
    assert asks[0].key in Cache(tmp_path / "c0")
    (tmp_path / "shas.json").write_text("{}")
    folder = tmp_path / "some-adapter"
    folder.mkdir()
    (folder / "adapter_model.safetensors").write_bytes(b"weights")
    (folder / "adapter_config.json").write_text("{}")

    def upload(slug, box):
        with zipfile.ZipFile(box / "box.zip") as z, zipfile.ZipFile(box / "images.zip") as y:
            sent.update(requests={Path(n).stem for n in z.namelist() if n.startswith("requests/") and n.endswith(".json")}, images=y.namelist())
            z.extractall(tmp_path / "input/box")
    monkeypatch.setattr(kaggle_run, "upload", upload)
    monkeypatch.setattr(kaggle_run, "username", lambda: "u")
    monkeypatch.setattr(kaggle_run, "quota", lambda: "")
    monkeypatch.setattr(kaggle_run, "cli", lambda *a, **k: "ok")
    monkeypatch.setattr(kaggle_run, "STATE", tmp_path / "state.json")
    real = kaggle_run.tempfile.TemporaryDirectory
    monkeypatch.setattr(kaggle_run.tempfile, "TemporaryDirectory", lambda dir=None: real(dir=tmp_path))
    args = ["kaggle_run", "start", "--jobs", str(tmp_path / "jobs"), "--shas", str(tmp_path / "shas.json"), "--have", str(tmp_path / "c0"), str(tmp_path / "c1"),
            "--adapter", str(folder)]
    monkeypatch.setattr("sys.argv", args)
    kaggle_run.main()
    assert sent["requests"] == {r.key for r in asks[3:]} and len(sent["images"]) == 2

    # The part of the kernel that compares the files it loads with those that were sent.
    text = (Path(kaggle_run.__file__).parent / "kaggle_kernel.py").read_text(encoding="utf-8")
    text = text[text.index("adapters = [p.parent"):text.index("wheels = ")]
    run = lambda: exec("import hashlib, json, sys\n" + text, {"code": tmp_path / "input/box", "OUT": tmp_path / "out"})
    run()
    assert json.loads((tmp_path / "out/adapters.json").read_text()) == {engine.revision_of(folder): {
        "name": "some-adapter", "sha256": engine.sha256(folder / "adapter_model.safetensors"), "config_sha256": engine.sha256(folder / "adapter_config.json")}}
    (tmp_path / "input/box/adapters/some-adapter/adapter_config.json").write_text('{"lora_alpha": 1}')
    with pytest.raises(SystemExit):
        run()


def test_the_whole_program(processor, tmp_path, monkeypatch, capsys):
    """Two runs as on the Pod, on the CPU with the tiny model: a first one, and a second one that goes on from it with pages to watch."""
    import transformers
    monkeypatch.setattr(transformers.AutoModelForImageTextToText, "from_pretrained", lambda *a, **k: tiny().to(k["dtype"]))
    monkeypatch.setattr(transformers.AutoProcessor, "from_pretrained", lambda *a, **k: processor)
    rows = data.rows(SMOKE / "manifest.jsonl")[:6]
    for name, part in (("train", rows[:4]), ("old", rows[4:5]), ("new", rows[5:])):
        (tmp_path / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in part))
    common = ["--model", "W", "--data", str(SMOKE), "--device", "cpu", "--workers", "0", "--batch", "2", "--epochs", "1", "--every", "1", "--rank", "4", "--alpha", "8", "--lr", "0.01"]
    train.main([*common, "--manifest", str(tmp_path / "train.jsonl"), "--held-out", "1", "--out", str(tmp_path / "one"), "--name", "a"])
    notes = lambda f: [json.loads(x) for x in (tmp_path / f / "log.jsonl").read_text().splitlines()]
    one = notes("one")
    last = tmp_path / "one" / f"a-s{one[0]['steps']}"
    assert one[-1] == {**one[-1], "done": True} and (last / "COMPLETE").exists()
    train.main([*common, "--manifest", str(tmp_path / "train.jsonl"), "--watch", str(tmp_path / "old.jsonl"), str(tmp_path / "new.jsonl"), "--init", str(last),
                "--out", str(tmp_path / "two"), "--name", "b"])
    two = notes("two")
    held = [n["held_out"] for n in two if "held_out" in n and isinstance(n["held_out"], dict)]
    assert two[0]["steps"] == 2 and two[0]["held_out"] == 2 and len(held) == 3 and set(held[0]) == {"old read_a", "old crop", "new read_a", "new crop"}
    assert held[0] != held[-1] and (tmp_path / "two/b-s2/COMPLETE").exists()
    a, b = (json.loads((f / "adapter_config.json").read_text()) for f in (last, tmp_path / "two/b-s2"))
    assert {k: a[k] for k in ("r", "lora_alpha", "target_modules")} == {k: b[k] for k in ("r", "lora_alpha", "target_modules")}


def test_a_label_in_doubt_does_not_count(processor):
    row = data.rows(SMOKE / "manifest.jsonl")[0]
    f = json.loads(json.dumps(row["fields"]))
    f["taxable_value"].update(present=False, printed=None, box=None, boxes=[], unsure=True)
    f["buyer_gstin"].update(present=True, printed="27ABCDE1234F1Z5", legible=True, unsure=True)
    page = data.load(SMOKE, row)
    e = data.read_a(page, f)
    assert '"taxable_value": null' in e.answer and [c for t, c in e.parts if "27ABCDE" in t] == [False]
    assert e.parts[2 * data.FIELDS.index("taxable_value") + 2] == ("null", False)
    names = {x.name for s in range(30) for g in data.looks(page, f, 6, 4, random.Random(s)) for x in g}
    assert names and not names & {"taxable_value", "buyer_gstin"}


def test_the_cache_key_names_the_adapter(tmp_path):
    from pakka.prompts import READ_A, READ_B
    from pakka.reader.keys import MODEL_REVISION
    reader = engine.SplitReader(tmp_path, MODEL_REVISION + "+x-1")
    page = Image.new("RGB", (80, 80))
    a, b = reader.request([page], READ_A, 8, 5), reader.request([page], READ_B, 8, 5)
    assert a.revision.endswith("+x-1") and b.revision == MODEL_REVISION
    assert a.key != type(a).of([page], READ_A, 8, 5).key and b.key == type(b).of([page], READ_B, 8, 5).key
