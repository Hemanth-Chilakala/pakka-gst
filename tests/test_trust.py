import json
from dataclasses import replace
from math import exp, inf, log, nan

import numpy as np
import pytest

from pakka.pipeline import Pipeline
from pakka.qa import QA
from pakka.trust import (FEATURES, SYSTEMS, FieldRow, Policy, View, certify, default_policy, fit, freeze, log_evidence,
                         plan_thresholds, task_of, to_table, upper_bound, without)
from pakka.types import RuleOutcome, Status

KIND = ("gstin", "amount", "date", "name", "id", "state")


def make(seed, bills, error=0.12, versions=1, tag=""):
    """Bills with a shared difficulty, so errors come in bunches. Signals are informative but noisy."""
    rng, rows = np.random.default_rng(seed), []
    for b in range(bills):
        hard = rng.beta(0.4, 0.4 * (1 - error) / error)
        for v in range(versions):
            for i in range(8):
                ok = bool(rng.random() > hard)
                def hit(p_ok, p_bad): return float(rng.random() < (p_ok if ok else p_bad))
                s = dict(belief=float(rng.normal(7 if ok else 2, 2)), agree=hit(.95, .15), evidence=hit(.85, .1), rivals=hit(.03, .3),
                         rule_pass=hit(.6, .1), rule_fail=0.0, crop_same=0.0, crop_diff=0.0, crop_changed=0.0, clarity=float(rng.uniform(.3, 1)))
                blocks = {"rules": ["Broken."]} if not ok and rng.random() < .3 else {}
                view = View(str(i), s, blocks)
                rows.append(FieldRow(f"{tag}{b}-{v}", f"f{i}", KIND[i % 6], view, view, cluster=f"{tag}{b}", safe=ok, safe_before=ok))
    return rows


@pytest.fixture(scope="module")
def trained():
    data = make(1, 250, tag="fit")
    model = fit(data)
    return data, model, plan_thresholds(model, data)


def test_test_is_valid_under_strong_within_bill_correlation():
    """True unsafe rate exactly at the target, all 12 fields wrong together: at most 5% may pass."""
    rng, n, k, r = np.random.default_rng(0), 400, 12, 0.02
    for block in (1, 4, 12):                                     # errors in bunches of this size
        passed = 0
        for _ in range(4000):
            accepted = np.full(n, 12.0)
            unsafe = block * rng.binomial(k // block, r, size=n)
            passed += log_evidence(accepted, unsafe.astype(float), r, k) >= log(20)
        assert passed / 4000 <= 0.05 + 3 * (0.05 * 0.95 / 4000) ** 0.5, block


def test_test_is_valid_when_easy_and_hard_bills_differ_in_how_much_is_accepted():
    rng, n, k, r, passed = np.random.default_rng(1), 400, 12, 0.02, 0
    for _ in range(4000):
        hard = rng.random(n) < 0.08                              # E[W]/E[A] = .08*2*.5 / (.08*2 + .92*4.174) = 2%
        a = np.where(hard, 2.0, 4.0)
        q = r * (0.08 * 2 + 0.92 * 4) / (0.08 * 2)
        passed += log_evidence(a, np.where(hard & (rng.random(n) < q), 2.0, 0.0), r, k) >= log(20)
    assert passed / 4000 <= 0.05 + 3 * (0.05 * 0.95 / 4000) ** 0.5


def test_whole_sequence_rarely_certifies_a_bad_threshold():
    """Steps 2 and 3 together: how often is the certified threshold's true rate above the target?"""
    fit_rows = make(2, 120, error=.15, tag="fit")
    model = fit(fit_rows, ridges=(1,))
    plan = plan_thresholds(model, fit_rows, target=.05, steps=6)
    big = make(3, 4000, error=.15, tag="pop")
    s = model.score(big)
    from pakka.trust.model import _Counter
    count = _Counter(big, s, model.system)
    table = {t: count(t) for t in plan.thresholds}
    true_rate = {t: w.sum() / a.sum() for t, (a, w) in table.items()}
    rng, bad, runs = np.random.default_rng(4), 0, 1500
    for _ in range(runs):
        pick, best = rng.integers(0, 4000, 150), None
        for t, bet in zip(plan.thresholds, plan.bets):
            a, w = table[t]
            if log_evidence(a[pick], w[pick], .05, 12, bet) < log(20):
                break
            best = t
        bad += best is not None and true_rate[best] >= .05
    assert bad / runs <= 0.05 + 3 * (0.05 * 0.95 / runs) ** 0.5


def test_power_is_what_the_formula_says():
    assert log_evidence(np.full(222, 8.0), np.zeros(222), .02, 12) >= log(20) > log_evidence(np.full(218, 8.0), np.zeros(218), .02, 12)
    b = upper_bound(np.full(222, 8.0), np.zeros(222), 12)
    assert .015 < b <= .02 and upper_bound(np.zeros(5), np.zeros(5), 12) == 1.0
    with pytest.raises(ValueError):
        log_evidence(np.array([13.0]), np.array([0.0]), .02, 12)


def test_evidence_is_the_formula_of_the_spec():
    """Product over bills of 1 + b(rA - W) / ((1-r)K)."""
    rng = np.random.default_rng(0)
    for _ in range(200):
        n, k, r, b = int(rng.integers(1, 40)), 12, float(rng.uniform(.005, .5)), float(rng.uniform(.05, .95))
        a = rng.integers(0, k + 1, n).astype(float)
        w = np.floor(a * rng.random(n) ** 4)
        want = float(np.prod(1 + b * (r * a - w) / ((1 - r) * k)))
        assert exp(log_evidence(a, w, r, k, b)) == pytest.approx(want, rel=1e-9)


def test_fully_wrong_bills():
    """With a full bet one such bill rules a certificate out for ever, at every target. With a smaller bet it only costs bills."""
    a, w = np.full(400, 12.0), np.r_[12.0, np.zeros(399)]
    assert all(log_evidence(a, w, r, 12) == -inf for r in (.02, .4999995, .5, .9)) and upper_bound(a, w, 12) == 1.0
    assert -inf < log_evidence(a, w, .02, 12, .5) and .01 < upper_bound(a, w, 12, bet=.5) < .05
    for bet in (.25, .5, 1.0):
        everything = np.full(50, 12.0)
        assert upper_bound(everything, everything, 12, bet=bet) == 1.0
    assert upper_bound(a, np.zeros(400), 12) < upper_bound(a, w, 12, bet=.5)


def test_the_bound_holds_the_true_rate():
    """Whole bills wrong at 3%: the 95% bound may be below 3% in at most 5% of the draws."""
    rng, below, runs = np.random.default_rng(2), 0, 600
    for _ in range(runs):
        below += upper_bound(np.full(300, 12.0), 12.0 * (rng.random(300) < .03), 12, bet=.5) < .03
    assert below / runs <= 0.05 + 3 * (0.05 * 0.95 / runs) ** 0.5


def test_fit_plan_certify_freeze(trained):
    data, model, plan = trained
    assert list(plan.thresholds) == sorted(plan.thresholds, reverse=True) and 1 <= len(plan.thresholds) <= 6
    assert len(plan.bets) == len(plan.thresholds) and all(0 < b <= 1 for b in plan.bets)
    cal = make(5, 600, tag="cal")
    cert = certify(model, plan, cal)
    assert cert.passed and all(t.passed for t in cert.trials[:-1]) and cert.trials[0].upper_bound <= .02
    policy = freeze(model, plan, cert, cal)
    test = make(6, 1500, tag="test")
    out = [policy.decide(r) for r in test]
    acc = [r.safe for r, o in zip(test, out) if o.status is Status.ACCEPT]
    assert len(acc) > .4 * len(test) and 1 - np.mean(acc) < .02
    p = policy.trust(test)
    y = np.array([r.safe for r in test])
    assert abs(p.mean() - y.mean()) < .03                        # the displayed probability is calibrated


def test_ours_beats_the_baseline_on_informative_signals():
    data, cal = make(1, 250, tag="fit"), make(5, 600, tag="cal")
    got = {}
    for name in ("token_rules_min", "token_rules", "ours"):
        m = fit(data, SYSTEMS[name])
        plan = plan_thresholds(m, data)
        c = certify(m, plan, cal)
        got[name] = c.trials[-2 if len(c.trials) > 1 and not c.trials[-1].passed else -1].accepted if c.passed else 0
    assert got["ours"] > max(got["token_rules"], got["token_rules_min"])


def test_the_baseline_gets_every_token_signal():
    strong, weak = SYSTEMS["token_rules"], SYSTEMS["token_rules_min"]
    assert set(strong.features) == {"belief", "lp_mean", "lp_margin", "rule_pass", "rule_fail"}
    assert set(weak.features) == {"belief", "rule_pass", "rule_fail"}
    assert strong.blocks == weak.blocks and {"output", "rules", "belief"} <= set(strong.blocks) and strong.stage == "before"
    rng, rows = np.random.default_rng(0), make(1, 80)
    for r in rows:                                                # here only these two tell right from wrong
        good = 1.0 if r.safe else 0.0
        r.before.signals = dict(belief=5.0, rule_pass=0.0, rule_fail=0.0, lp_mean=-0.4 + .3 * good + rng.normal(0, .02), lp_margin=1 + 3 * good + rng.normal())
    model, row = fit(rows, strong, ridges=(1,)), rows[0]
    row.before.signals = dict(belief=5.0, rule_pass=0.0, rule_fail=0.0, lp_mean=-0.01, lp_margin=6.0)
    best = model.score([row])[0]
    for change in (dict(lp_mean=-1.0), dict(lp_margin=0.1)):
        row.before.signals = dict(belief=5.0, rule_pass=0.0, rule_fail=0.0, lp_mean=-0.01, lp_margin=6.0) | change
        assert model.score([row])[0] < best, change


def test_leaks_are_refused(trained):
    data, model, plan = trained
    with pytest.raises(ValueError, match="also used for fitting"):
        certify(model, plan, data[:80])
    unlabelled = make(9, 2, tag="x")
    unlabelled[0].safe = None
    with pytest.raises(ValueError, match="safe"):
        fit(unlabelled)


def test_versions_of_one_bill_count_once(trained):
    _, model, plan = trained
    once, thrice = make(7, 100, tag="c"), []
    for v in range(3):
        for r in make(7, 100, tag="c"):
            r.doc_id += f"-copy{v}"
            thrice.append(r)
    a, b = certify(model, plan, once), certify(model, plan, thrice)
    assert a.bills == b.bills == 100 and a.trials[0].log_evidence == pytest.approx(b.trials[0].log_evidence)


@pytest.mark.parametrize("name", list(FEATURES))
def test_a_missing_or_worse_signal_never_raises_trust(trained, name):
    _, model, _ = trained
    rows = make(8, 20, tag="m")
    full = model.score(rows)
    for change in ("nan", "gone", "worse"):
        for r in rows:
            r.after.signals = dict(r.after.signals)
            if change == "gone":
                r.after.signals.pop(name, None)
            else:
                f = FEATURES[name]
                r.after.signals[name] = nan if change == "nan" else (f.low if f.sign > 0 else f.high)
        assert (model.score(rows) <= full + 1e-12).all()


def test_vetoes_and_abstentions_are_never_accepted():
    policy = default_policy()
    policy.threshold = -1e9
    row = make(1, 1)[0]
    row.after = View("x", dict(row.after.signals), {})
    assert policy.decide(row).status is Status.ACCEPT
    for group in SYSTEMS["ours"].blocks:
        row.after.blocks = {group: ["Because."]}
        assert policy.decide(row).status is Status.REVIEW and policy.decide(row).reasons[0] == "Because."
    row.after.blocks = {}
    row.after.value = None                                       # malformed output: no value, no abstention
    assert policy.decide(row).status is Status.REVIEW
    row.abstained = True
    assert policy.decide(row).status is Status.ABSTAIN
    for bad in (None,):
        policy.threshold = bad
        row.abstained, row.after.value = False, "x"
        assert policy.decide(row).status is Status.REVIEW


def test_ablations_and_round_trips(trained, tmp_path):
    data, model, plan = trained
    s = without("evidence")
    assert "evidence" not in s.features and "rivals" not in s.features and s.stage == "after"
    assert "crop" not in without("crop").blocks and without("crop").stage == "before"
    assert "output" in without("rules").blocks
    with pytest.raises(ValueError):
        without("vibes")
    few = make(5, 50, tag="cal")
    cert = certify(model, plan, few)
    assert not cert.passed and freeze(model, plan, cert, few, uncertified="nothing").threshold is None
    policy = freeze(model, plan, cert, few)
    assert not policy.certified and policy.note == "empirical, not certified"
    acc = [r.safe for r in few if policy.decide(r).status is Status.ACCEPT]
    assert len(acc) > 100 and np.mean(acc) >= .98
    policy.save(tmp_path / "p.json")
    again = Policy.load(tmp_path / "p.json")
    assert again == policy and again.plan == plan and again.certificate == cert       # bets and evidence are kept for the audit
    assert again.certificate.trials[0].bet == plan.bets[0]
    worst = replace(cert, trials=[replace(cert.trials[0], log_evidence=-inf)])         # one fully wrong bill, full bet
    replace(policy, certificate=worst).save(tmp_path / "q.json")
    assert "Infinity" not in (tmp_path / "q.json").read_text() and Policy.load(tmp_path / "q.json").certificate == worst
    assert (again.model.score(data) == model.score(data)).all() and again.model.clusters == model.clusters
    data[0].after.rules = {"r": RuleOutcome.PASS}
    back = FieldRow.from_json(json.loads(json.dumps(data[0].to_json())))
    assert back == data[0] and to_table([back])[0]["s_agree"] == data[0].after.signals["agree"]


def test_default_policy_needs_all_three_main_signals():
    policy, row = default_policy(), make(1, 1)[0]
    best = dict(belief=9.0, agree=1.0, evidence=1.0, rivals=0.0, against=0.0, check_pass=0.0, check_fail=0.0, crop_same=0.0, crop_diff=0.0, crop_changed=0.0, clarity=.8, proven=1.0)
    def status(**change):
        row.after = row.before = View("x", best | change, {})
        return policy.status(row)
    assert status() is Status.ACCEPT
    helped = dict(check_pass=2.0, crop_same=1.0)
    for worse in (dict(belief=0.0), dict(agree=0.3), dict(evidence=0.3), dict(agree=0.0), dict(evidence=nan), dict(rivals=1.0, evidence=.6)):
        assert status(**worse) is Status.REVIEW, worse
        assert status(**(helped | worse)) is Status.REVIEW or min(worse.get("agree", 1), worse.get("evidence", 1)) >= .6, worse


# ------------------------------------------------------------------------------- a policy belongs to one task and one gate; broken rows
def one_row(blocks, name="total", **signals):
    view = View("1180", dict(belief=9.0, agree=1.0, evidence=1.0, **signals), blocks)
    return FieldRow("b1", name, "amount", view, view, safe=True, safe_before=True)


def test_a_veto_without_a_reason_is_an_error_and_never_an_accept():
    policy = replace(default_policy(), threshold=-1e9)
    assert policy.status(one_row({}, proven=1.0)) is Status.ACCEPT
    assert policy.status(one_row({"proof": ["no sum"]}, proven=0.0)) is Status.REVIEW
    for blocks in ({"proof": []}, {}, {"rules": []}):
        for call in (policy.status, policy.decide):
            with pytest.raises(ValueError):
                call(one_row(blocks, proven=0.0))


def test_a_saved_policy_is_bound_to_its_task_and_gate(tmp_path):
    path = tmp_path / "p.json"
    gst = replace(default_policy(), task="gst")
    gst.save(path)
    assert Policy.load(path).task == Policy.load(path, "gst").task == "gst"
    for task in ("qa", "receipts"):
        with pytest.raises(ValueError, match="fitted for"):
            Policy.load(path, task)
    d = json.loads(path.read_text(encoding="utf-8"))
    for change in (dict(gate=d["gate"] - 1), dict(gate=d["gate"] + 1)):
        path.write_text(json.dumps(d | change), encoding="utf-8")
        with pytest.raises(ValueError, match="proof gate"):
            Policy.load(path)
    del d["gate"]
    path.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(ValueError, match="positive proof"):
        Policy.load(path)


def test_bills_need_the_strict_gate_and_questions_may_use_either(tmp_path):
    ours = SYSTEMS["ours"]
    loose = replace(ours, blocks=tuple("proof_loose" if b == "proof" else b for b in ours.blocks))
    none = replace(ours, blocks=tuple(b for b in ours.blocks if b != "proof"))
    default_policy(loose).check("qa")
    default_policy(without("proof")).check("gst")         # an ablation says so in its name
    blind = replace(none, features=tuple(f for f in none.features if f != "proven"))                            # neither a veto nor a signal
    for system, task in ((loose, "gst"), (blind, "gst"), (blind, "receipts"), (none, "qa")):
        with pytest.raises(ValueError, match="positive proof"):
            default_policy(system).check(task)
    with pytest.raises(ValueError):
        Pipeline(None, policy=replace(default_policy(), task="qa"))
    with pytest.raises(ValueError):
        QA(None, policy=replace(default_policy(), task="gst"))


def test_signal_and_gate_on_one_policy(tmp_path):
    """SIGNAL: a missing proof lowers the score. What speaks against a value stays a veto. The app can go back to proven values only."""
    ours = SYSTEMS["ours"]
    signal = replace(default_policy(replace(ours, blocks=tuple(b for b in ours.blocks if b != "proof"))), task="gst")
    signal.save(tmp_path / "p.json")
    signal = replace(Policy.load(tmp_path / "p.json", "gst"), threshold=-1e9, certified=True)
    unproven = one_row({"proof": ["no sum"]}, proven=0.0)
    assert signal.status(unproven) is Status.ACCEPT and signal.trust([unproven])[0] < signal.trust([one_row({}, proven=1.0)])[0]
    for block in ("checks", "against", "document", "injection"):
        assert signal.status(one_row({"proof": ["no sum"], block: ["because"]}, proven=0.0)) is Status.REVIEW
    gate = signal.with_mode("GATE")
    assert gate.status(unproven) is Status.REVIEW and gate.status(one_row({}, proven=1.0)) is Status.ACCEPT
    assert not gate.certified and "proven values only" in gate.note and gate.check("gst").with_mode("SIGNAL") is gate and signal.with_mode("SIGNAL") is signal
    with pytest.raises(ValueError):
        signal.with_mode("OPEN")


def test_the_task_comes_from_the_rows():
    assert task_of([one_row({}), one_row({}, "cgst")]) == "gst" and task_of([one_row({}, "answer")]) == "qa"
    assert task_of([one_row({}), one_row({}, "subtotal")]) == "receipts" and task_of([]) is None
    with pytest.raises(ValueError):
        task_of([one_row({}), one_row({}, "answer")])


def test_a_faint_value_ranks_below_a_legible_one_whatever_the_fit(trained):
    """Clarity has no say in `safe` here, so the fit alone would ignore it. A person cannot check a faint value, so it ranks lower all the same."""
    data, model, _ = trained
    assert dict(zip(model.system.features, model.weights))["clarity"] >= FEATURES["clarity"].least > 0
    legible = data[0]
    def seen(c): return replace(legible, after=replace(legible.after, signals={**legible.after.signals, "clarity": c}))
    faint, just, sharp, unknown = model.score([seen(.05), seen(.25), seen(.9), seen(nan)])
    assert unknown <= faint < just == pytest.approx(sharp)
    assert not any(FEATURES[f].least for f in SYSTEMS["token_rules"].features)
