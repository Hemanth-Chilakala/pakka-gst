import itertools
import json
from math import log
from pathlib import Path

import numpy as np
import pytest

from evals import metrics as M

OFFICIAL = json.loads((Path(__file__).parent / "test_eval_official.json").read_text(encoding="utf-8"))


def slow_aurc(score, loss):
    """Definition, by brute force: every order that respects the scores, averaged."""
    n, areas = len(score), []
    for p in itertools.permutations(range(n)):
        if all(score[a] >= score[b] for a, b in zip(p, p[1:])):
            areas.append(np.mean([np.mean([loss[i] for i in p[:k]]) for k in range(1, n + 1)]))
    return np.mean(areas)


def test_aurc_by_hand():
    # risks at k = 1..4: 0, 0, 1/3, 2/4
    assert M.aurc([.9, .8, .7, .6], [0, 0, 1, 1]) == pytest.approx((0 + 0 + 1 / 3 + 1 / 2) / 4)
    assert M.aurc([.9, .8, .7, .6], [1, 1, 0, 0]) == pytest.approx((1 + 1 + 2 / 3 + 1 / 2) / 4)
    assert M.aurc([.5] * 4, [1, 0, 0, 0]) == pytest.approx(0.25)  # all tied: the error rate


@pytest.mark.parametrize("seed", range(8))
def test_aurc_matches_brute_force_with_ties(seed):
    rng = np.random.default_rng(seed)
    score, loss = rng.integers(0, 3, 7) / 3, rng.integers(0, 2, 7)
    assert M.aurc(score, loss) == pytest.approx(slow_aurc(score, loss))


def test_weights_are_repeats():
    rng = np.random.default_rng(1)
    score, loss, w = rng.integers(0, 5, 12) / 5, rng.integers(0, 2, 12), rng.integers(0, 4, 12)
    rep = np.repeat(np.arange(12), w)
    use = np.ones(12, bool)
    assert M.aurc(score, loss, w[None].astype(float))[0] == pytest.approx(M.aurc(score[rep], loss[rep]))
    for t in (.1, .3, .5):
        assert M.coverage_at_risk(score, loss, use, t, w[None].astype(float))[0] == \
            pytest.approx(M.coverage_at_risk(score[rep], loss[rep], use[rep], t))


def test_coverage_at_risk_by_hand():
    score, loss = [.9, .8, .7, .6, .5], [0, 0, 1, 0, 0]
    use = [True] * 5
    assert M.coverage_at_risk(score, loss, use, 0.0) == pytest.approx(2 / 5)
    assert M.coverage_at_risk(score, loss, use, 0.2) == pytest.approx(1.0)       # 1 of 5
    assert M.coverage_at_risk(score, loss, use, 0.25) == pytest.approx(1.0)
    assert M.coverage_at_risk(score, [1, 0, 0, 0, 0], use, 0.1) == 0             # the most trusted one is wrong
    assert M.coverage_at_risk([.5] * 5, loss, use, 0.1) == 0                     # a tie cannot be cut
    assert M.coverage_at_risk(score, loss, [True, True, False, False, False], 0.0) == pytest.approx(2 / 5)


def test_good_ranking_beats_random_beats_reversed():
    rng = np.random.default_rng(0)
    loss = (rng.random(400) < .2).astype(float)
    good, noise = -loss + rng.normal(0, .3, 400), rng.random(400)
    a, b, c = (M.aurc(s, loss) for s in (good, noise, -good))
    assert a < .5 * b < b < c and b == pytest.approx(loss.mean(), abs=.08)
    use = np.ones(400, bool)
    assert M.coverage_at_risk(good, loss, use, .02) > .6 > .1 > M.coverage_at_risk(-good, loss, use, .02)


def test_curve():
    cov, risk, thr = M.curve([.9, .8, .8, .1], [0, 1, 0, 1], [True, True, True, False])
    assert cov.tolist() == [.25, .75] and risk.tolist() == pytest.approx([0, 1 / 3]) and thr.tolist() == [.9, .8]


# ---------------------------------------------------------------------------------------------- calibration
def test_ece_by_hand():
    conf, right = [.2, .2, .8, .8], [0, 0, 1, 1]
    assert M.ece(conf, right, bins=2) == pytest.approx(.2)
    assert M.ece([.75] * 4, [1, 1, 1, 0]) == pytest.approx(0)
    assert M.ece([1.0] * 10, [0] * 10) == pytest.approx(1)  # sure and always wrong
    w = np.array([[3., 1., 1., 1.]])
    assert M.ece(conf, [0, 1, 1, 1], w, bins=2)[0] == pytest.approx(M.ece([.2] * 4 + [.8] * 2, [0, 0, 0, 1, 1, 1], bins=2))


@pytest.mark.parametrize("case", OFFICIAL["ece"])
def test_ece_equals_official_dude_code(case):
    assert M.ece_dude(case["conf"], case["right"]) == pytest.approx(case["ece"], abs=1e-6)


# ---------------------------------------------------------------------------------------------- certification
def test_certification_by_hand():
    # one fully accepted clean bill gives 1 + r/(1-r) = 1/(1-r), so 149 bills are needed at 2%
    assert log(20) / -log(.98) == pytest.approx(148.28, abs=.01)
    assert not M.certified([12] * 148, [0] * 148, .02, 12)
    assert M.certified([12] * 149, [0] * 149, .02, 12)
    assert M.log_evidence([12], [1], .02, 12) == pytest.approx(log(1 + (.24 - 1) / (.98 * 12)))
    # a bill where nothing was accepted neither helps nor hurts
    assert M.log_evidence([12, 0], [0, 0], .02, 12) == pytest.approx(M.log_evidence([12], [0], .02, 12))
    with pytest.raises(ValueError):
        M.log_evidence([3], [4], .02, 12)


def test_upper_bound():
    assert M.upper_bound([1] * 100, [0] * 100, 1) == pytest.approx(1 - .05 ** .01, abs=1e-6)  # exact binomial bound
    assert M.upper_bound([0] * 9, [0] * 9, 12) == 1.0  # nothing accepted: no claim
    a, few, many = np.full(80, 10), np.zeros(80), np.ones(80)
    assert 0 < M.upper_bound(a, few, 12) < .06 and M.upper_bound(a, many, 12) > .1


def test_one_wholly_wrong_document_leaves_no_bound():
    """Its factor is exactly 0 at every target with a bet of 1; rounding used to turn that into a bound of 0.4999995."""
    for k in (1, 3, 8, 12):
        a = np.full(5000, k)
        w = np.zeros(5000)
        w[0] = k
        assert M.upper_bound(a, w, k) == 1.0 and M.log_evidence(a, w, .5, k) == -np.inf
        assert M.upper_bound(a, w, k, bet=.5) < .01            # a smaller bet survives it
        assert M.upper_bound(a, w / k * (k - .5), k) < .01     # and so does a document that is not wholly wrong


def test_certification_rarely_accepts_a_bad_policy():
    """True unsafe rate exactly at the target, errors clustered inside bills: at most 5% may pass."""
    rng = np.random.default_rng(0)
    bad = rng.random((3000, 300)) < .02
    passed = np.mean([M.certified(np.full(300, 12), 12 * b, .02, 12) for b in bad])
    assert passed <= .05


# ---------------------------------------------------------------------------------------------- bootstrap
def test_bootstrap_resamples_documents_not_items():
    ids = np.repeat(np.arange(60), 10)
    g, n = M.groups(ids)
    y = np.repeat(np.random.default_rng(3).random(60) < .3, 10).astype(float)  # items in a document all agree
    w = M.doc_weights(n, 4000, 0)[:, g]
    lo, hi = M.interval(M.ratio(y, np.ones(600), w))
    p = y.mean()
    assert hi - lo == pytest.approx(2 * 1.96 * np.sqrt(p * (1 - p) / 60), rel=.1)  # not / 600
    assert w.sum(1) == pytest.approx(600)


def test_undefined_is_not_zero():
    r = M.ratio([0, 0], [0, 0], np.ones((3, 2)))
    assert np.isnan(r).all() and M.interval(r) is None
