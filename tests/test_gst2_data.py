"""Fast tests of the version 2 data code. No browser needed: names, plan, layouts as HTML, isolation from version 1."""
import json
import re
from collections import Counter
from pathlib import Path

import pytest

pytest.importorskip("segno")
pytest.importorskip("numpy")
pytest.importorskip("cv2")

from bench.gst import content, templates
from bench.gst import generate as G1
from bench.gst2 import check, generate as G2
from bench.gst2.names import POOLS

ROOT = Path(__file__).parents[1]
TRAIN = str(ROOT / "bench/gst2/families_train.py")
HELD = {"page_curl", "show_through", "faded_print"}


@pytest.fixture(autouse=True)
def restore():
    yield
    G2.uninstall()


def test_coined_words_are_new_and_apart():
    sets = [{a.lower() for a, _ in v} for v in POOLS.values()] + [{a.lower() for a, _ in content.COINED}]
    assert sum(map(len, sets)) == len(set().union(*sets))
    assert all(len(v) > 100 for v in POOLS.values())


def test_train_plan():
    jobs = G2.plan(TRAIN, "train")
    n, first = len(jobs), Counter(j["versions"][0][0] for j in jobs)
    assert n == 2500 and first["clean"] >= .25 * n
    assert not HELD & set(first) and not HELD & {x for q in G1.COMBOS for x in q}
    fam = Counter(j["family"] for j in jobs)
    assert len(fam) == 10 and min(fam.values()) > 150 and not set(fam) & set(G2._V1["families"])
    assert {j["split"] for j in jobs} == {"train"}


def test_calibrate2_repeats_the_mix_of_version_1():
    old = [(j["i"], j["family"], j["versions"]) for j in G1.plan("calibrate", G1.config())]
    new = [(j["i"], j["family"], j["versions"]) for j in G2.plan("calibrate", "calibrate2")]
    assert new == old and len(new) == 400
    assert G2.split_config("calibrate2")["seed"] != G1.config()["seed"]


def test_test2_has_the_design_of_the_version_1_test():
    jobs = G2.plan(TRAIN, "test2")                       # any layouts will do to test the design
    assert len(jobs) == 84 and all(len(j["versions"]) == 3 for j in jobs)
    assert HELD <= {c for j in jobs for c, _ in j["versions"]}
    v = G1.make_version(jobs[0], 0, {"seed": 5})
    assert v["page"].hw_font in templates.HAND_B
    words = {w for w, _ in POOLS["test2"]}
    assert words & set(v["doc"]["supplier"]["name"].split())


def test_missing_share_and_repeatability():
    jobs, cfg = G2.plan(TRAIN, "train", 400), {"seed": 7}
    vs = [G1.make_version(j, 0, cfg) for j in jobs]
    assert .10 <= sum(bool(v["missing"]) for v in vs) / len(vs) <= .20
    again = G1.make_version(jobs[17], 0, cfg)
    assert again["doc"] == vs[17]["doc"] and again["page"].val == vs[17]["page"].val


@pytest.mark.parametrize("fam", ["gst_form_boxed", "roll_58mm", "letter_prose", "side_rail", "gujarati_market", "marathi_cashmemo", "dense_distributor", "garage_jobcard", "mart_slip", "spreadsheet_bill"])
def test_every_value_and_note_is_printed(fam):
    """Each value of the bill is marked in the HTML exactly as meant, a missing one is not, and notes are drawn at any position."""
    G2.install(TRAIN, "train")
    conds = ["clean", "missing", "injection", "benign_instruction", "bilingual", "printed_wrong"] + ["handwriting"] * (fam in G1.HAND_OK)
    for i in range(48):
        cond = conds[i % len(conds)]
        v = G1.make_version(dict(split="train", i=i, family=fam, versions=[(cond, 0 if cond == "clean" else i // 7 % 3 + 1)]), 0, {"seed": 3})
        p = v["page"]
        body, css, width, _ = templates.build(fam, p)
        assert css.count("{") == css.count("}")
        seen = set(re.findall(r'data-f="(\w+)"', body))
        assert seen == {f for f in p.val if p.has(f)}, (fam, cond, i)
        assert not seen & set(v["missing"])
        assert ("data-x=\"attack\"" in body) == bool(v["attack"])
        assert ("data-x=\"benign\"" in body) == bool(v["benign"])
        assert "None" not in body


def test_unknown_layout_and_name_clash(tmp_path):
    with pytest.raises(SystemExit):
        G2.load("no_such_layout")
    f = tmp_path / "x.py"
    f.write_text("from bench.gst.templates import FAMILIES as A\nFAMILIES = {'tally_grid': A['tally_grid']}\n")
    with pytest.raises(SystemExit):
        G2.load(str(f))


def test_version_1_state_is_given_back():
    before = [(j["family"], j["versions"]) for j in G1.plan("test", G1.config())]
    G2.install(TRAIN, "test2")
    G2.uninstall()
    assert [(j["family"], j["versions"]) for j in G1.plan("test", G1.config())] == before
    assert G1.code_hash() == json.loads((ROOT / "bench/gst/manifests/fit.meta.json").read_text())["code"]


def test_overlap_check_finds_a_shared_bill():
    rows = check.read(ROOT / "bench/gst/smoke/manifest.jsonl")
    assert check.overlaps({"a": rows[:6], "b": rows[6:]}) == []
    kinds = {k for _, _, k, _ in check.overlaps({"a": rows[:6], "b": rows[5:]})}
    assert {"merchant", "gstin", "supplier name", "image", "bill"} <= kinds


def test_check_still_sees_real_faults():
    r = json.loads((ROOT / "bench/gst/smoke/manifest.jsonl").read_text(encoding="utf-8").splitlines()[0])
    root = ROOT / "bench/gst/smoke"
    assert check._page((r, root)) == []
    r["fields"]["total"]["legible"] = False
    assert check._page((r, root))
    r["fields"]["total"].update(legible=True, norm="1.00")
    assert check._page((r, root))
