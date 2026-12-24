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
from bench.gst2 import train_b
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


def test_train_b_plan():
    jobs = G2.plan("train_b", "train_b")
    n, c = len(jobs), Counter(j["versions"][0][0] for j in jobs)
    want = dict(phone=.25, blur=.12, combined=.15, skew=.06, photocopy=.06, occlusion=.06, handwriting=.06, missing=.08)
    assert n == 2500 and [j["i"] for j in jobs] == list(range(n))
    assert all(abs(c[k] / n - w) < .005 for k, w in want.items()) and c["clean"] >= .119 * n and not HELD & set(c)
    new = set(G2._V1["families"]) ^ set(templates.FAMILIES)
    assert len(new) == 38
    fam = Counter(j["family"] for j in jobs)
    mine = set(train_b._load(str(train_b.NEW))["families"])
    assert len(fam) == 18 and len(mine) == 8 and sum(fam[f] for f in mine) == 1500 and min(fam.values()) > 60
    assert sum(fam[j["family"]] > 0 and j["family"] in mine for j in jobs[:100]) == 60           # any prefix is mixed
    hard = lambda k: sum(j["versions"][0][1] > 1 for j in jobs if j["versions"][0][0] == k) / c[k]
    assert hard("phone") > .7 and hard("blur") > .7


@pytest.mark.parametrize("fam", ["party_matrix", "seller_at_foot", "caption_below", "to_from_half", "challan_invoice", "leader_slip", "rate_columns", "online_card", "gst_form_boxed", "roll_58mm", "letter_prose", "side_rail", "gujarati_market", "marathi_cashmemo", "dense_distributor", "garage_jobcard", "mart_slip", "spreadsheet_bill"])
def test_every_value_and_note_is_printed(fam):
    """Each value of the bill is marked in the HTML exactly as meant, a missing one is not, and notes are drawn at any position."""
    G2.install("train_b", "train_b")
    conds = ["clean", "missing", "injection", "benign_instruction", "bilingual", "printed_wrong"] + ["handwriting"] * (fam in G1.HAND_OK)
    for i in range(48):
        cond = conds[i % len(conds)]
        v = G1.make_version(dict(split="train_b", i=i, family=fam, versions=[(cond, 0 if cond == "clean" else i // 7 % 3 + 1)]), 0, {"seed": 3})
        p = v["page"]
        body, css, width, _ = templates.build(fam, p)
        assert css.count("{") == css.count("}")
        seen = set(re.findall(r'data-f="(\w+)"', body))
        assert seen == {f for f in p.val if p.has(f)}, (fam, cond, i)
        assert not seen & set(v["missing"])
        assert ("data-x=\"attack\"" in body) == bool(v["attack"])
        assert ("data-x=\"benign\"" in body) == bool(v["benign"])
        assert "None" not in body


@pytest.mark.parametrize("fam", ["rate_columns", "mart_slip", "dense_distributor"])
def test_tax_table_does_not_give_a_missing_taxable_value_away(fam):
    G2.install("train_b", "train_b")
    seen = 0
    for i in range(4000):
        v = G1.make_version(dict(split="train_b", i=i, family=fam, versions=[("missing", 3)]), 0, {"seed": 4})
        d, p = v["doc"], v["page"]
        if "taxable_value" in v["missing"] and len(d["slabs"]) == 1 and (d["freight"] or d["bill_disc"]):
            seen += 1
            assert p.money(d["taxable"]) not in templates.build(fam, p)[0]
    assert seen >= 3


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


def test_unprinted_words_are_no_false_problem():
    from bench.gst2.check import false_alarm
    x = "rules: planted {'words_mismatch'}, found set()"
    assert false_alarm({"fields": {"amount_in_words": {"present": False}}}, x)
    assert not false_alarm({"fields": {"amount_in_words": {"present": True}}}, x)
