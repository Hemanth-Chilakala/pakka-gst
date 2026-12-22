"""Fast tests of the GST bench. They need no browser: bill logic, plan, damage geometry, legibility, committed smoke set."""
import json
import random
from collections import Counter
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

from bench.gst import check, content, gstin, text

SMOKE = Path(__file__).parents[1] / "bench/gst/smoke/manifest.jsonl"


def test_checksum_known_and_synthetic():
    assert gstin.check_char("27AAPFU0939F1Z") == "V"            # the widely published example number
    r = random.Random(1)
    for _ in range(200):
        g = gstin.make_gstin("29", gstin.make_pan(r))
        assert gstin.valid(g) and g[5] == "X"
        c = gstin.corrupt(g, r)
        assert not gstin.valid(c) and c[5] == "X" and len(c) == 15


def test_bills_add_up_and_each_mistake_breaks_one_rule():
    kinds = Counter()
    for s in range(1500):
        r = random.Random(s)
        d = content.make_doc(r, r.choice(list(content.GOODS)), content.POOLS["fit"], b2c=r.random() < .1, line_tax=r.random() < .3, tax_incl=r.random() < .2, bill_disc=r.random() < .2, repeat=r.random() < .2)
        assert content.violations(d) == []
        after = d["date"] >= date(2025, 9, 22)
        assert {i["gst"] for i in d["items"]} <= ({5, 18, 40} if after else {5, 12, 18, 28})
        k = r.choice(content.plants_for(d))
        content.plant(d, k, r, r.choice([1, 2, 3]))
        assert content.violations(d) == [k]
        kinds[k] += 1
    assert set(kinds) == set(content.PLANTS)


def test_words_round_trip():
    r = random.Random(3)
    for n in [1, 19, 20, 100, 101, 1000, 99999, 100000, 10**7, 12345678] + [r.randrange(1, 10**8) for _ in range(500)]:
        for style in range(6):
            assert check.words_to_int(text.norm_words(text.amount_words(D(n), style))) == n


def test_formats_normalise():
    assert text.lakh(D("12345678.5")) == "1,23,45,678.50" and text.norm_amount("Rs. 1,23,456/-") == "123456.00"
    for f in text.DATE_STYLES.values():
        assert text.norm_date(f(date(2026, 3, 4))) == "2026-03-04"
    assert text.norm_state("Karnataka (29)") == text.norm_state("कर्नाटक") == text.norm_state("29-Karnataka") == "29"


def test_merchant_words_do_not_cross_splits():
    pools = [set(a for a, _ in v) for v in content.POOLS.values()]
    assert sum(map(len, pools)) == len(set().union(*pools))


def test_plan_is_balanced_and_disjoint():
    pytest.importorskip("segno")
    from bench.gst import generate as g
    from bench.gst.templates import FAMILIES
    cfg = g.config()
    fam = {}
    for split in ("fit", "calibrate", "test"):
        p = g.plan(split, cfg)
        assert len(p) == cfg[split]["bills"]
        fam[split] = {j["family"] for j in p}
        assert fam[split] == {k for k, f in FAMILIES.items() if f["split"] == split}
        if split != "test":
            w = cfg[split]["mix"]
            for n in (50, 100, len(p)):                          # any prefix follows the mix
                c = Counter(j["versions"][0][0] for j in p[:n])
                assert all(abs(c[k] - n * v / sum(w.values())) <= 1.6 for k, v in w.items())
    assert not fam["fit"] & fam["test"] and not fam["calibrate"] & fam["test"] and not fam["fit"] & fam["calibrate"]
    held = {"page_curl", "show_through", "faded_print"}
    assert held <= {c for j in g.plan("test", cfg) for c, _ in j["versions"]}
    assert not held & {c for s in ("fit", "calibrate") for j in g.plan(s, cfg) for c, _ in j["versions"]}


def _page():
    a = np.full((900, 700, 3), 255, np.uint8)
    b = a.copy()
    cv2.putText(a, "58372", (200, 400), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 3, cv2.LINE_AA)
    chars = [[c, 200 + 20 * i, 374, 20, 30] for i, c in enumerate("58372")]
    return a, b, chars


@pytest.mark.parametrize("op", ["skew", "page_curl", "phone", "fold"])
def test_boxes_follow_the_ink(op):
    from bench.gst import degrade as G
    from bench.gst import legibility as L
    for seed in range(4):
        a, b, chars = _page()
        s = G.Scan(a, b, 28)
        rng = np.random.default_rng(seed)
        G.fold(s, rng, (260, 390), 2) if op == "fold" else getattr(G, op)(s, rng, 2)
        _, _, box = L.measure(s, "total", chars, 30, s.em / 28)
        ys, xs = np.nonzero(s.m > 100)
        assert box[0] - 3 <= xs.min() and xs.max() <= box[2] + 3 and box[1] - 3 <= ys.min() and ys.max() <= box[3] + 3


def test_legibility_rule_reacts_to_real_loss():
    from bench.gst import degrade as G
    from bench.gst import legibility as L

    def score(f):
        a, b, chars = _page()
        s = G.Scan(a, b, 28)
        f(s)
        return L.measure(s, "total", chars, 30, 1.0)[0]

    assert score(lambda s: None) > 1.3
    assert score(lambda s: s.each(lambda im: cv2.GaussianBlur(im, (0, 0), 8))) < 1
    assert score(lambda s: s.each(lambda im: cv2.blur(im, (1, 25)))) < 1                         # smear in one direction only
    assert score(lambda s: s.each(lambda im: (255 - (255 - im.astype(np.float32)) * .02).astype(np.uint8))) < 1

    def blot(s):
        for im in (s.a, s.b):
            cv2.rectangle(im, (238, 370), (262, 404), (60, 30, 30), -1)

    assert score(blot) < 1                                                                      # one digit hidden is enough


@pytest.mark.skipif(not SMOKE.exists(), reason="smoke set not present")
def test_smoke_set():
    rows = [json.loads(x) for x in SMOKE.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 12
    assert {"blur", "skew", "photocopy", "phone", "occlusion", "handwriting", "bilingual", "missing", "printed_wrong", "injection", "benign_instruction", "clean"} <= {c for r in rows for c in r["conditions"]}
    for r in rows:
        assert check.check_page(r, SMOKE.parent) == []
    assert check.check_sets(rows) == []
