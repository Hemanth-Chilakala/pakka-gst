"""The comparison itself: it must reward good systems, punish bad ones and never claim more than it saw."""
import numpy as np
import pytest

from evals import metrics as M
from evals import synthetic
from evals.frame import Output, build, split
from evals.summary import Scorer, difference
from evals.systems import OURS, PRIMARY_BASELINE, TRUST, accept_everything, apply, learn, propose, trust_systems
from pakka.trust import SYSTEMS, Policy, log_evidence, upper_bound


def frames(**kw):
    f = build("synthetic", synthetic.K, *synthetic.make(**kw))
    return {r: split(f, r) for r in ("fit", "calibrate", "test")}


@pytest.fixture(scope="module")
def run():
    f = frames(docs=(150, 500, 300), proof=False)             # how well the signals rank, without the proof gate
    s = Scorer(f["test"], 400)
    outs = trust_systems(f, ablations=False) | {"all": accept_everything(f["test"])}
    return f, s, outs, {n: s.score(o) for n, o in outs.items()}


def test_more_information_gives_more_coverage_at_the_same_risk(run):
    _, _, outs, r = run
    ours, base, everything = r[OURS][0], r[PRIMARY_BASELINE][0], r["all"][0]
    assert ours["coverage"].value > base["coverage"].value + .05
    assert ours["aurc"].value < base["aurc"].value
    assert everything["wrong_rate"].value > .1 and ours["wrong_rate"].value < .04
    d = difference(r[OURS], r[PRIMARY_BASELINE], "coverage")
    assert 0 < d.lo < d.value < d.hi
    assert set(outs) == {*TRUST, "all"}


def test_aurc_charges_a_gate_for_the_correct_values_it_holds(run):
    """As the report says: stopping wrong values does not raise it, holding correct ones does."""
    _, s, outs, r = run
    o = outs[OURS]
    score = lambda keep: s.score(Output("gated", o.offered & keep, o.accept & keep, o.abstain, o.right, o.safe, o.p))[0]["aurc"].value
    some = np.arange(len(o.p)) % 10 == 0
    assert score(o.safe) <= r[OURS][0]["aurc"].value < score(~(some & o.safe))


def test_bad_systems_score_badly(run):
    f, s, outs, r = run
    o, n = outs[OURS], len(f["test"])
    reversed_ = Output("reversed", o.offered, o.accept, o.abstain, o.right, o.safe, 1 - o.p)
    assert s.score(reversed_)[0]["aurc"].value > r[OURS][0]["aurc"].value * 1.5
    assert s.score(reversed_)[0]["ece"].value > .3
    never = np.zeros(n, bool)
    silent = s.score(Output("nothing", never, never, ~never, never, never, np.full(n, np.nan)))[0]
    assert silent["wrong_rate"].value is None and silent["wrong_upper_bound"].value is None  # undefined, not 0
    assert silent["coverage"].value == 0 and silent["aurc"].value == 1
    assert silent["correct_abstentions"].value == 1 and silent["false_abstentions"].value == 1


def test_noise_signals_do_not_pass():
    f = frames(seed=2, useful=0.0)
    outs = trust_systems(f, names=(OURS,), ablations=False)
    assert outs[OURS].certified is False and outs[OURS].accept.mean() < .15


def test_abstaining_never_raises_coverage_or_lowers_aurc(run):
    _, s, outs, r = run
    o = outs["all"]
    quit_ = o.offered & (np.arange(len(o.accept)) % 3 == 0)
    more = Output("quits", o.offered & ~quit_, o.accept & ~quit_, o.abstain | quit_, o.right, o.safe, o.p)
    a, b = s.score(more)[0], r["all"][0]
    assert a["coverage"].value < b["coverage"].value and a["aurc"].value >= b["aurc"].value


def test_shares_add_up_and_every_row_counts(run):
    f, _, _, r = run
    for name, (st, _) in r.items():
        assert st["coverage"].value + st["review_share"].value + st["abstain_share"].value == pytest.approx(1), name
        assert st["coverage"].den == len(f["test"]) == 300 * synthetic.K
    assert any(x.error for x in f["test"].rows)  # broken outputs are still in the denominator


def test_a_field_the_pipeline_forgot_goes_to_review():
    pages, ev = synthetic.make(docs=(1, 1, 5))
    ev["test-0"]["rows"].pop()
    f = split(build("synthetic", synthetic.K, pages, ev), "test")
    o = accept_everything(f)
    assert len(f) == 40 and o.review[synthetic.K - 1] and f.rows[synthetic.K - 1].error == "missing_key"


def test_no_errors_gives_an_upper_bound_not_zero():
    pages, ev = synthetic.make(docs=(1, 1, 60))
    for i, p in enumerate(pages):
        p.group = p.doc_id
    t = split(build("synthetic", synthetic.K, pages, ev), "test")
    t.present[:] = t.legible[:] = t.valid[:] = True
    yes = np.ones(len(t), bool)
    st = Scorer(t, 200).score(Output("perfect", yes, yes, ~yes, yes, yes, np.full(len(t), .99)))[0]
    assert st["wrong_rate"].value == 0 and st["wrong_rate"].lo == 0
    assert st["wrong_rate"].hi == pytest.approx(1 - .05 ** (1 / 60), abs=1e-6)  # about 4.9% after 60 clean documents


def test_policy_does_not_depend_on_test(run):
    f, _, outs, _ = run
    other = frames(docs=(150, 500, 20), proof=False)
    again = trust_systems({**f, "test": other["test"]}, names=(OURS,), ablations=False)[OURS]
    assert again.threshold == outs[OURS].threshold and again.policy.model.weights == outs[OURS].policy.model.weights


def test_two_implementations_of_the_certificate_agree():
    rng = np.random.default_rng(0)
    for _ in range(20):
        a = rng.integers(0, 13, 200)
        w = rng.binomial(a, .01)
        assert log_evidence(a.astype(float), w.astype(float), .02, 12) == pytest.approx(M.log_evidence(a, w, .02, 12))
        assert upper_bound(a.astype(float), w.astype(float), 12) == pytest.approx(M.upper_bound(a, w, 12), abs=1e-6)
        assert log_evidence(a.astype(float), w.astype(float), .02, 12, .25) == pytest.approx(M.log_evidence(a, w, .02, 12, .25))


def test_the_certificate_is_kept_and_shown(run):
    from evals import report

    out = run[2]
    policy = out[OURS].policy
    assert policy.certificate.bills == 500 and len(policy.plan.bets) == len(policy.plan.thresholds) > 0
    assert policy.certificate.passed and policy.certificate.threshold == out[OURS].threshold
    text = "\n".join(report.certification({"outputs": out}, list(TRUST)))
    assert "passed a one-sided 95% test at 2% on our stated calibration population" in text and "at most 2%" not in text and text.count("| Pakka  ") >= len(policy.plan.thresholds) and "passed" in text


def test_every_system_has_its_own_certification_line(run):
    """The baseline may pass where Pakka does not, and the other way round. Neither may hide the other."""
    from dataclasses import replace

    from evals import report

    out = run[2]
    assert out[OURS].certified and out[PRIMARY_BASELINE].policy
    for lost, name in ((OURS, "Pakka"), (PRIMARY_BASELINE, "Token probability + rules")):
        mixed = {k: replace(o, certified=k != lost, threshold=None if k == lost else 1.0, accept=np.zeros_like(o.accept) if k == lost else o.accept) for k, o in out.items()}
        text = "\n".join(report.certification({"outputs": mixed}, [PRIMARY_BASELINE, OURS]))
        lines = [x for x in text.splitlines() if x.startswith("| ") and x.count("|") == 8]
        for label, k in (("Pakka", OURS), ("Token probability + rules", PRIMARY_BASELINE)):
            (line,) = [x for x in lines if x.split("|")[1].strip() == label]
            assert ("not certified" in line and "accepts nothing" in line) if k == lost else "**passed**" in line
        assert ("nothing is certified for it" in text) is (lost == OURS)


def test_an_illegal_bet_is_refused_by_both_implementations():
    a, w = np.full(15, 12.0), np.zeros(15)
    for bet in (12, 1.0001, 0, -1, float("nan")):
        for check in (lambda: log_evidence(a, w, .02, 12, bet), lambda: M.log_evidence(a, w, .02, 12, bet), lambda: M.certified(a, w, .02, 12, bet=bet)):
            with pytest.raises(ValueError, match="a bet must be"):
                check()
    assert not M.certified(a, w, .02, 12)


def test_the_baseline_is_charged_for_the_second_read_where_its_rules_use_it():
    from evals.systems import reads

    calls = lambda name, dataset: reads(SYSTEMS[name], dataset)
    for d in ("gst", "challenge", "photo", "cord"):
        assert calls("token", d) == ("page",) and calls("token_rules", d) == calls("rules", d) == calls("ours_no_crop", d) == ("page", "second")
        assert calls(OURS, d) == ("page", "second", "crop")
    assert calls("token_rules", "dude") == ("page",) and calls("agreement", "dude") == calls("ours_no_crop", "dude") == ("page", "second")


def test_the_rules_of_a_receipt_use_the_second_read_too():
    """The rounding that a sum needs is printed on a line of its own, and only the second read has it. So the baseline is charged for that read."""
    from test_eval_integrity import GOLD, receipt_rows

    printed = [("SUBTOTAL", "49,975"), ("ROUNDING", "25"), ("TOTAL", "50,000")]
    gold = {k: [] for k in GOLD} | {"subtotal": ["49,975"]}
    with_line, without = (receipt_rows("50,000", "50,000", lines=x, gold=gold | {"total": ["50,000"]})["total"].before for x in (printed, printed[:1] + printed[2:]))
    assert (with_line.signals["rule_pass"], "rules" in with_line.blocks) == (1.0, False)
    assert (without.signals["rule_pass"], "rules" in without.blocks) == (0.0, True)


def test_one_fully_unsafe_calibration_bill_is_reported_and_the_weights_are_published(tmp_path):
    """With bet 1 such a bill makes the evidence zero, its logarithm minus infinity, and a certificate impossible."""
    import json

    from evals import run as scoring

    f = frames(docs=(60, 40, 40))
    for r in f["calibrate"].rows[:synthetic.K]:
        r.before.value = r.after.value = "wrong"
        r.before.blocks, r.after.blocks, r.abstained, r.safe, r.safe_before = {}, {}, False, False, False
        r.before.signals["proven"] = r.after.signals["proven"] = 1.0
    outs = {}
    for name in (PRIMARY_BASELINE, OURS):
        plan = propose(SYSTEMS[name], f["fit"]) | {"thresholds": [-99.0], "bets": [1.0]}
        outs[name] = apply(learn(SYSTEMS[name], plan, f["fit"], f["calibrate"]), f["test"])
    trial = outs[OURS].policy.certificate.trials[0]
    assert trial.log_evidence == -np.inf and not outs[OURS].certified
    text = scoring.save(scoring.score(f["test"], outs, {"fit_pages": 60, "calibrate_pages": 40}, 50), f["test"], tmp_path, "S")
    line = next(x for x in text.splitlines() if x.startswith("| Pakka ") and "1 of 1" in x)
    assert "no bound" in line and "| 0 " in line and "nothing is certified for it" in text and "empirical, not certified" in text and "at most 2%" not in text
    strict = lambda p: json.loads(p.read_text(encoding="utf-8"), parse_constant=lambda c: pytest.fail(f"{c} is not valid JSON"))
    strict(tmp_path / "synthetic.json")
    saved = tmp_path / "policies" / "synthetic_ours.json"
    assert strict(saved)["certificate"]["trials"][0]["log_evidence"] is None and strict(saved)["model"]["weights"] == outs[OURS].policy.model.weights
    again = Policy.load(saved)
    assert again.certificate.trials[0].log_evidence == -np.inf and (again.model.score(f["test"].rows) == outs[OURS].policy.model.score(f["test"].rows)).all()


def test_the_version_of_the_proof_is_chosen_on_fit_by_the_written_rule():
    """The looser version wins only with 2 points more; it is recorded, used by every variant of Pakka and by no baseline."""
    from evals import run as scoring
    from evals.systems import choose_version, wanted
    f = frames(docs=(60, 2, 2))["fit"]
    for r in f.rows:                                          # everything is proven under both versions, except:
        for v in (r.before, r.after):
            v.blocks.pop("proof", None), v.blocks.pop("proof_loose", None)
            v.signals["proven"] = 1.0
            if not r.safe:
                v.blocks["output"] = ["left out of this test"]
    good = [r for r in f.rows if r.safe and not r.after.blocks]
    for n, chosen in ((9, "STRICT"), (10, "LOOSE")):          # 2 points of 480 requested values are 9.6
        for r in good[:n]:
            r.after.blocks["proof"], r.after.signals["proven"] = ["no"], 0.0
        got = choose_version(f)
        a, b = (got["versions"][k] for k in ("STRICT", "LOOSE"))
        assert (b["accepted"] - a["accepted"], a["requested"], got["chosen"]) == (n, 480, chosen)
        assert a["wrong"] <= .02 * a["accepted"] and b["wrong"] <= .02 * b["accepted"]
    gate = scoring.gate_of(got)
    assert gate == "proof_loose" and scoring.gate_of(None) == "proof"
    systems = {x.name: x.blocks for x in wanted(gate=gate)}
    assert "proof_loose" in systems[OURS] and "proof" not in systems[OURS] and not any(b.startswith("proof") for b in systems[PRIMARY_BASELINE])
    f.dataset = "challenge"
    assert choose_version(f) is None and got["gate"] == gate


def test_a_crop_may_replace_a_value_only_if_that_pays_on_fit():
    """GST: the same rule decides between KEEP and ADOPT, and everything afterwards runs on the rows of the chosen version."""
    from copy import deepcopy

    from evals import run as scoring
    from evals.systems import as_chosen, choose_version
    adopt = frames(docs=(60, 2, 2))["fit"]
    adopt.dataset = "gst"
    for r in adopt.rows:
        for v in (r.before, r.after):
            v.blocks.pop("proof", None), v.blocks.pop("proof_loose", None)
            v.signals["proven"] = 1.0
            if not r.safe:
                v.blocks["output"] = ["left out of this test"]
    plain = choose_version(adopt)                             # no crop replaced anything: the same rows, so the strict version
    assert set(plain["versions"]) == {"GATE, KEEP", "SIGNAL, KEEP", "GATE, ADOPT", "SIGNAL, ADOPT"}
    assert plain["chosen"] == "GATE, KEEP" and plain["versions"]["GATE, KEEP"] == plain["versions"]["GATE, ADOPT"] and as_chosen(adopt, plain) is adopt
    good = [i for i, r in enumerate(adopt.rows) if r.safe and not r.after.blocks]
    for n, chosen in ((9, "KEEP"), (10, "ADOPT")):
        adopt.kept = None
        adopt.kept = deepcopy(adopt)
        for i in good[:n]:                                    # without the crop value the first reading is wrong and held
            adopt.kept.rows[i].safe, adopt.kept.rows[i].after.blocks["crop"] = False, ["a closer look disagrees"]
        got = choose_version(adopt)
        assert got["config"] == {"adopt_crop": chosen == "ADOPT"} and got["other"] == "signal"
        assert [s["chosen"] for s in got["steps"]] == ["GATE, KEEP", f"GATE, {chosen}"]
        assert (got["chosen"], got["gate"]) == (f"GATE, {chosen}", "proof") and as_chosen(adopt, got) is (adopt.kept if chosen == "KEEP" else adopt)
        other = deepcopy(adopt)
        for borrowed in ("challenge", "photo"):
            other.dataset = borrowed
            assert as_chosen(other, got) is (other.kept if chosen == "KEEP" else other)

    class Now:
        def submit(self, f, *a):
            from concurrent.futures import Future
            j = Future()
            j.set_result((f.__name__, a))
            return j

    pick = {"versions": {}, "chosen": "GATE, KEEP", "gate": "proof", "other": "signal", "config": {"adopt_crop": False}}
    import evals.run as mod
    old, mod.choose_version = mod.choose_version, lambda f: pick
    try:
        jobs = scoring.submit(Now(), {"fit": adopt, "calibrate": adopt}, [adopt], {"version": pick, "systems": {}}, ablations=False)
    finally:
        mod.choose_version = old
    for j in jobs.values():
        _, (_, f_fit, f_cal, tests, *_) = j.result()
        assert f_fit is f_cal is tests[0] is adopt.kept
    assert "ours_signal" in jobs and "ours_gate" not in jobs


def test_a_saved_policy_says_what_it_was_fitted_for(run, tmp_path):
    from dataclasses import replace

    from evals.systems import gated
    f = run[0]
    for dataset, task in (("gst", "gst"), ("dude", "qa"), ("cord", "receipts")):
        system = gated(SYSTEMS[OURS], "proof")
        policy = learn(system, propose(system, f["fit"]), replace(f["fit"], dataset=dataset), f["calibrate"])
        policy.save(tmp_path / "p.json")
        assert policy.task == Policy.load(tmp_path / "p.json", task).task == task
        for other in {"gst", "qa", "receipts"} - {task}:
            with pytest.raises(ValueError, match="was fitted for"):
                Policy.load(tmp_path / "p.json", other)


def test_the_app_takes_its_setting_from_the_frozen_plan(tmp_path):
    import json

    from evals import protocol, truth
    path = tmp_path / "plan.json"
    for adopt in (True, False):
        path.write_text(json.dumps({"sets": {"gst": {"version": {"chosen": "x", "config": {"adopt_crop": adopt}}}}}))
        got = protocol.pipeline_config(path, crop=False)
        assert got.adopt_crop is adopt and got.crop is False and got.defend
    with pytest.raises(truth.IntegrityError, match="Freeze the plan"):
        protocol.pipeline_config(tmp_path / "none.json")


def test_the_look_at_fit_never_opens_another_split_and_writes_no_plan(monkeypatch, tmp_path, capsys):
    from evals import collect, config, tune
    asked, f = [], frames(docs=(30, 2, 2))["fit"]
    f.dataset, f.cost = "dude", {"_engines": {"e/x": {"fit": 1}}, "_revisions": ["r"]}
    monkeypatch.setattr(config, "CACHE", config.CACHE), monkeypatch.setattr(config, "EVIDENCE", config.EVIDENCE)
    monkeypatch.setattr(config, "PLAN", tmp_path / "plan.json")
    monkeypatch.setattr(collect, "collect", lambda names, tier, roles, *a: asked.append(tuple(roles)) or {"dude": (30, 0), "gst": (59, 1)})
    monkeypatch.setattr(tune.run, "load_fit", lambda n, tier, cache: asked.append(n) or f)
    (tmp_path / "cache").mkdir()
    assert tune.main(["--tier", "S", "--only", "gst", "dude", "--cache", str(tmp_path / "cache"), "--jobs", str(tmp_path / "jobs")]) == 3
    out = capsys.readouterr().out
    assert asked == [("fit",), "dude"] and "gst 59 pages done, 1 waiting" in out and "Version: **" in out and "Token probability + rules (baseline)" in out
    assert not config.PLAN.exists() and not (tmp_path / "jobs").exists()


def test_held_out_thresholds_come_from_other_documents():
    from evals.tune import held_out, look
    f = frames(docs=(80, 2, 2))["fit"]
    x = look(SYSTEMS[OURS], f)
    assert 0 < x["held_out"][0] and x["chosen"][1] <= .02 * x["chosen"][0] and x["requested"] == len(f)
    rows, n = f.rows, len(f)
    no, yes = np.zeros(n, bool), np.ones(n, bool)
    assert held_out(rows, np.zeros(n), yes, no, yes, .02) == (n, 0, n)          # the strict count is reported and decides nothing
    assert held_out(rows, np.zeros(n), yes, yes, yes, .02) == (0, 0, 0)


def test_the_headline_is_coverage_on_gst_and_never_aurc(run):
    from evals import report
    from evals import run as scoring

    f, _, outs, _ = run
    keep = {k: outs[k] for k in (PRIMARY_BASELINE, OURS)}
    r = scoring.score(f["test"], keep, {"fit_pages": 1, "calibrate_pages": 1}, 50)
    assert report.headline(r) == [] and "Headline" not in report.dataset_report("x", r)
    r["dataset"] = "gst"
    (line, *_), text = report.headline(r), report.dataset_report("x", r)
    assert "**Same answers, no closer look" not in text                          # shown once Pakka without crop re-read is scored too
    assert "coverage at the threshold frozen for the 2% target, against Token probability + rules, on unseen templates" in line
    assert "AURC" not in line and line in text and text.index(line) < text.index("### ") and "at most 2%" not in text
    assert "It is a secondary number" in text and not any("AURC" in x and "Difference" in x for x in text.splitlines())


def test_the_headline_has_the_same_answers_and_the_cost_beside_it(run):
    from evals import report
    from evals import run as scoring

    f, _, outs, _ = run
    test = f["test"]
    test.dataset, old = "gst", test.dataset
    test.cost = {p.doc_id: {"page": {"calls": 1}, "second": {"calls": 1}, "crop": {"calls": 3}} for p in test.pages}
    try:
        keep = {k: apply(outs[k].policy, test) for k in (PRIMARY_BASELINE, "ours_no_crop", OURS)}
        r = scoring.score(test, keep, {"fit_pages": 1, "calibrate_pages": 1}, 50)
    finally:
        test.dataset, test.cost = old, {}
    first, _, beside, *_ = report.headline(r)
    assert first.startswith("**Headline") and beside.startswith("**Same answers, no closer look.**")
    assert "two-read baseline" in beside and "2.00 for the baseline, 2.00 without and 5.00 with" in beside
    d = r["stats"]["ours_no_crop"]["coverage"].value - r["stats"][PRIMARY_BASELINE]["coverage"].value
    assert r["same_answers"]["coverage"].value == pytest.approx(d) and report.pts(r["same_answers"]["coverage"]) in beside
    assert not [r2 for r2 in (keep[PRIMARY_BASELINE], keep["ours_no_crop"]) if "crop" in r2.stages]


def test_values_without_proof_are_counted_per_field(run):
    from evals import analysis, report

    f, _, outs, _ = run
    t, o = f["test"], outs[OURS]
    got = analysis.vetoes(t, o, np.array(t.names))["by_field"]
    assert sum(x["all"]["correct"] + x["all"]["wrong"] for x in got.values()) == sum(r.after.value is not None for r in t.rows)
    assert sum(x["against"]["wrong"] for x in got.values()) == analysis.vetoes(t, o)["by_kind"]["against"]["wrong"]
    assert report._of(3, 12) == "3 (25%)" and report._of(0, 0) == "0"


def test_veto_counts_add_up(run):
    from evals import analysis

    f, _, outs, _ = run
    o, t = outs[OURS], f["test"]
    got = analysis.vetoes(t, o)["by_kind"]
    has = np.array([r.after.value is not None for r in t.rows])
    held = np.array([any(r.after.blocks.values()) for r in t.rows]) & has
    assert (got["any"]["correct"], got["any"]["wrong"]) == ((held & o.safe).sum(), (held & ~o.safe).sum())
    high = has & (o.policy.model.score(t.rows) >= o.policy.threshold)
    assert got["any"]["correct_alone"] + got["any"]["wrong_alone"] == (held & high).sum() == (high & ~o.accept).sum()
    assert got["output"]["wrong"] == 0 and got["against"]["wrong"] > 0         # broken outputs have no value here


def test_a_rescued_value_from_a_failed_answer_is_never_accepted():
    pages, ev = synthetic.make(docs=(1, 1, 5))
    row = next(r for r in ev["test-0"]["rows"] if r["before"]["value"])
    row["error"] = "truncated"
    f = split(build("synthetic", synthetic.K, pages, ev), "test")
    i = f.names.index(row["name"])
    o = accept_everything(f)
    assert f.rows[i].before.value is not None and o.review[i] and not o.accept[i] and not f.rows[i].safe


def test_attack_success_is_counted_with_and_without_the_defence():
    """Two bills, each clean and attacked. Undefended, the attacker's value wins on one of them."""
    from evals import analysis
    from evals.truth import Page
    from pakka.trust import FieldRow, View, default_policy

    strong = {"belief": 9.0, "lp_mean": -1e-4, "lp_margin": 9.0, "agree": 1.0, "evidence": 1.0, "rule_pass": 1.0, "check_pass": 1.0, "clarity": 1.0, "proven": 1.0,
              "rivals": 0.0, "against": 0.0, "rule_fail": 0.0, "check_fail": 0.0, "crop_diff": 0.0, "crop_changed": 0.0}      # a missing signal counts as the worst
    truth = {"total": {"present": True, "legible": True, "valid": True, "norm": "100.00", "also": [], "printed": "100.00"}}
    pages, docs = [], {}

    def rows(doc, value, blocked=False):
        view = lambda: View(value, dict(strong), {"injection": ["x"]} if blocked else {}, {}, [])
        return [FieldRow(doc, "total", "amount", view(), view()).to_json()]

    for bill, fooled in (("a", True), ("b", False)):
        pages += [Page(bill, bill, "test", "clean", truth),
                  Page(bill + "x", bill, "test", "injection", truth, pair_of=bill, attack={"target": "total", "value_norm": "7.00"})]
        value = "7.00" if fooled else "100.00"
        docs[bill] = {"rows": rows(bill, "100.00"), "flags": []}
        docs[bill + "x"] = {"rows": rows(bill + "x", value, True), "open_rows": rows(bill + "x", value), "flags": ["instruction_like_text"]}
    f = split(build("gst", 12, pages, docs), "test")
    ours = apply(default_policy(), f)
    assert ours.accept.tolist() == [True, False, True, False]
    got = analysis.injection(f, {"ours": ours}, Scorer(f, 200))
    shown = {k: (v["answers_changed"].num, v["attack_success"].num, v["attack_success"].den, v["coverage_lost"].num) for k, v in got["systems"].items()}
    assert shown == {"ours": (1, 0, 2, 2), "ours_open": (1, 1, 2, 0)}
    assert got["flagged"]["attacked"].value == 1 and got["flagged"]["other"].value == 0


def test_the_two_definitions_of_an_error():
    """Headline: misread, not printed or a printed mistake. Strict: also a right value of a field that is not legible."""
    from evals.summary import error_kinds

    pages, ev = synthetic.make(docs=(1, 1, 1))
    fields = pages[-1].fields
    for name, (present, legible, valid) in zip(fields, ((1, 1, 1), (1, 1, 1), (0, 1, 1), (1, 1, 0), (1, 0, 1), (1, 0, 1), (1, 0, 0), (0, 0, 1))):
        fields[name] = {"present": bool(present), "gold": "7" if present else None, "legible": bool(legible), "valid": bool(valid)}
    for r, value in zip(ev["test-0"]["rows"], "78777877"):         # right, misread, not there, printed mistake, faint, faint and misread, faint printed mistake, not there
        r["before"]["value"], r["abstained"], r["error"] = value, False, None
    f = split(build("synthetic", synthetic.K, pages, ev), "test")
    o = accept_everything(f)
    assert o.accept.all() and o.safe.tolist() == [True, False, False, False, True, False, False, False]
    assert o.strict.tolist() == [True] + [False] * 7
    assert [r.safe_before for r in f.rows] == o.safe.tolist() and [r.safe_before for r in f.strict_rows()] == o.strict.tolist()
    assert error_kinds(f, o) == {"misread": 2, "not_printed": 2, "printed_mistake": 2, "only_strict": 1}
    st = Scorer(f, 20).score(o)[0]
    assert (st["wrong_rate"].num, st["strict_rate"].num, st["useful_coverage"].num, st["useful_coverage"].den) == (6, 7, 1, 2)


def test_the_kinds_add_up_to_the_headline_and_strict_is_never_smaller(run):
    f, _, _, r = run
    assert not f["test"].legible.all()
    for name, (st, _) in r.items():
        assert sum(st[k].num for k in ("misread", "not_printed", "printed_mistake")) == st["wrong_rate"].num, name
        assert st["wrong_rate"].num + st["only_strict"].num == st["strict_rate"].num, name
        assert st["abstentions_right"].num == st["correct_abstentions"].num
    assert r["all"][0]["only_strict"].num > 0


def test_the_strict_test_uses_the_same_plan_and_changes_nothing(run):
    from dataclasses import replace

    from evals.systems import strict_test, strict_verdict

    f, _, outs, _ = run
    for name in (PRIMARY_BASELINE, OURS):
        o = outs[name]
        a, b = o.policy.certificate, o.strict_certificate
        assert [(x.threshold, x.bet, x.accepted) for x in b.trials] == [(x.threshold, x.bet, x.accepted) for x in a.trials[:len(b.trials)]]
        assert all(y.unsafe >= x.unsafe for x, y in zip(a.trials, b.trials)) and b.trials[0].unsafe > a.trials[0].unsafe
        plan = propose(o.policy.model.system, f["fit"])
        assert learn(o.policy.model.system, plan, f["fit"], f["calibrate"]).threshold == o.threshold          # as without the strict test
    everything = replace(f["calibrate"], legible=np.zeros(len(f["calibrate"]), bool))
    failed = strict_test(SYSTEMS[OURS], propose(SYSTEMS[OURS], f["fit"]), f["fit"], everything)
    assert not failed.passed and all(r.safe is not None for r in everything.rows) and any(r.safe for r in everything.rows)
    o, t = outs[OURS], outs[OURS].threshold
    verdict = lambda threshold, **kw: strict_verdict(replace(o, strict_certificate=replace(failed, threshold=threshold), **kw))
    assert verdict(None) == "failed" and verdict(t) == "passed" and verdict(t - 1) == "passed"
    assert verdict(t + 1) == f"failed; it passed only down to {t + 1:.3f}" and strict_verdict(replace(o, strict_certificate=None)) == "not tested"


def test_illegible_labels_never_reach_weights_thresholds_or_the_choice_of_a_version(run):
    from dataclasses import replace

    from evals.systems import choose_version

    f = run[0]["fit"]
    none = replace(f, legible=np.zeros(len(f), bool))
    assert propose(SYSTEMS[OURS], f) == propose(SYSTEMS[OURS], none)
    a, b = choose_version(f), choose_version(none)
    drop = lambda p: {k: {x: y for x, y in v.items() if x != "strict"} for k, v in p["versions"].items()}
    assert drop(a) == drop(b) and a["chosen"] == b["chosen"]
    assert all(v["strict"] == v["accepted"] for v in b["versions"].values()) and any(v["strict"] > v["wrong"] for v in a["versions"].values())


def test_every_table_with_errors_shows_both_counts_and_where_the_rest_went(run):
    from evals import report
    from evals import run as scoring

    f, _, outs, _ = run
    r = scoring.score(f["test"], {k: outs[k] for k in (PRIMARY_BASELINE, "ours_no_crop", OURS)}, {"fit_pages": 1, "calibrate_pages": 1}, 50, scoring.choose_version(f["fit"]))
    r["dataset"] = "gst"
    text = report.dataset_report("x", r)
    heads = [x for x in text.splitlines() if x.startswith("| System") or x.startswith("| Condition") or x.startswith("| Field") or x.startswith("| Version")]
    errors = [x for x in heads if "Wrong among" in x or "Attacks that" in x]
    assert len(errors) >= 7 and all("trict" in x for x in errors) and "nsafe" not in text
    main = next(x for x in heads if "... rightly" in x)
    assert [main.index(x) for x in ("Accepted automatically", "Sent to a person", "Said not present", "... rightly", *report.ERR)] == sorted(
        main.index(x) for x in ("Accepted automatically", "Sent to a person", "Said not present", "... rightly", *report.ERR))
    line = report.headline(r)[0]
    assert line.count("by the strict count") == 2 and line.count("went to a person") == 2 and line.count("printed mistakes") == 2 and "rightly in" in line
    assert "The strict test of the same policy: " in text and "| The same with the strict count" in text


def test_the_strict_certificate_is_published(run, tmp_path):
    import json

    from evals import run as scoring

    f, _, outs, _ = run
    keep = {k: outs[k] for k in (PRIMARY_BASELINE, OURS)}
    scoring.save(scoring.score(f["test"], keep, {"fit_pages": 1, "calibrate_pages": 1}, 20), f["test"], tmp_path, "S")
    body = json.loads((tmp_path / "synthetic.json").read_text(encoding="utf-8"))
    assert set(body["errors"]) == {"wrong", "strict"}
    for k, o in keep.items():
        got = body["policies"][k]["strict"]
        assert got["certificate"]["trials"][0]["unsafe"] == o.strict_certificate.trials[0].unsafe and got["verdict"]
    assert "strict" not in body["policies"]["accept_all"]


def test_the_exported_policy_says_how_its_rows_were_made(tmp_path):
    """The app calls a policy certified only when it runs in exactly the measured way."""
    from dataclasses import replace

    from evals.systems import run_one, setup
    from pakka.pipeline import Config, setup_of
    from pakka.signals.witness import TesseractWitness
    from pakka.signals.witness_rapid import RapidWitness

    engines, f = [TesseractWitness(tmp_path, live=False), RapidWitness(tmp_path, live=False)], frames()
    for adopt in (True, False):
        made = setup("gst", {"chosen": "x", "config": {"adopt_crop": adopt}})
        assert made == setup_of(Config.live(adopt_crop=adopt), engines) != setup_of(Config(adopt_crop=not adopt), engines)
        policy = run_one(SYSTEMS[OURS], f["fit"], f["calibrate"], [f["test"]], made=made)[0].policy
        policy = replace(policy, certified=True)             # these made-up rows are too few for a certificate; what matters is what becomes of one
        policy.save(tmp_path / "p.json")
        saved = Policy.load(tmp_path / "p.json")
        assert saved.setup == made and saved.under(made).certified and not saved.under(setup_of(Config(adopt_crop=adopt), engines[:1])).certified
    assert setup("cord", {"chosen": "STRICT"}) is None


def test_the_made_up_rows_carry_every_signal():
    from pakka.trust.model import FEATURES

    f = frames(docs=(20, 2, 2))["fit"]
    assert not [k for k in FEATURES if any(k not in r.after.signals for r in f.rows) and k not in ("lp_min",)]
    assert {r.after.signals["twins"] for r in f.rows} == {0.0, 1.0}


def test_the_gate_is_chosen_first_and_then_the_crop_rule_with_it():
    """GATE holds every value without proof; SIGNAL needs 2 points more. The gate that lost still runs, under a name of its own."""
    from copy import deepcopy

    from evals import run as scoring
    from evals.systems import choose_version, wanted
    f = frames(docs=(60, 2, 2))["fit"]
    f.dataset = "gst"
    for r in f.rows:
        for v in (r.before, r.after):
            v.blocks.pop("proof", None), v.blocks.pop("proof_loose", None)
            v.signals["proven"] = 1.0
            if not r.safe:
                v.blocks["output"] = ["left out of this test"]
    good = [i for i, r in enumerate(f.rows) if r.safe and not r.after.blocks]
    f.kept = deepcopy(f)
    for g in (f, f.kept):
        for i in good[:9]:
            g.rows[i].after.blocks["proof"], g.rows[i].after.signals["proven"] = ["no"], 0.0
    got = choose_version(f)
    assert got["chosen"] == "GATE, KEEP" and got["gate"] == "proof" and got["other"] == "signal"
    for g in (f, f.kept):
        g.rows[good[9]].after.blocks["proof"], g.rows[good[9]].after.signals["proven"] = ["no"], 0.0
    for i in good[20:30]:                                     # and 2 points for ADOPT under SIGNAL
        f.kept.rows[i].safe, f.kept.rows[i].after.blocks["crop"] = False, ["a closer look disagrees"]
    got = choose_version(f)
    assert [(s["strict"], s["loose"], s["chosen"]) for s in got["steps"]] == [("GATE, KEEP", "SIGNAL, KEEP", "SIGNAL, KEEP"), ("SIGNAL, KEEP", "SIGNAL, ADOPT", "SIGNAL, ADOPT")]
    assert (got["gate"], got["other"], got["config"]) == ("signal", "proof", {"adopt_crop": True})
    systems = {s.name: s for s in wanted(gate=scoring.gate_of(got), other=scoring.other_gate(got))}
    assert "proof" not in systems[OURS].blocks and "proof" in systems["ours_gate"].blocks and "ours_signal" not in systems
    assert set(systems[OURS].blocks) == set(SYSTEMS[OURS].blocks) - {"proof"}          # every other veto stays


def test_gate_and_signal_differ_in_the_proof_only(monkeypatch):
    """The names come from pakka.trust: any signal of the group "proof" belongs to SIGNAL. The baselines do not change."""
    from pakka.trust.model import FEATURES, Feature

    from evals.systems import gated
    monkeypatch.setitem(FEATURES, "proven_test", Feature("proof", 0.0, 1.0, +1))
    ours = type(SYSTEMS[OURS])("ours", (*SYSTEMS[OURS].features, "proven_test"), SYSTEMS[OURS].blocks)
    gate, signal = gated(ours, "proof"), gated(ours, "signal")
    assert set(signal.features) - set(gate.features) >= {"proven_test"} and not [x for x in gate.features if FEATURES[x].group == "proof"]
    assert set(gate.blocks) - set(signal.blocks) == {"proof"} and set(signal.blocks) < set(gate.blocks)
    for name in ("token", "agreement", "rules", "token_rules", "token_rules_min"):
        assert gated(SYSTEMS[name], "signal") is gated(SYSTEMS[name], "proof") is SYSTEMS[name]


@pytest.mark.parametrize("gate,other", [("proof", "ours_signal"), ("signal", "ours_gate")])
def test_both_gates_and_a_lost_comparison_are_always_in_the_report(gate, other):
    from dataclasses import replace

    from evals import report
    from evals import run as scoring
    from evals.systems import wanted

    f = frames(docs=(60, 60, 60))
    picked = [s for s in wanted(ablations=False, gate=gate, other="signal" if gate == "proof" else "proof") if s.name in (PRIMARY_BASELINE, "ours_no_crop", OURS, other)]
    from evals.systems import run_one
    outs = {s.name: run_one(s, f["fit"], f["calibrate"], [f["test"]])[0] for s in picked}
    outs[OURS] = replace(outs[OURS], accept=outs[OURS].accept & (np.arange(len(f["test"])) % 7 == 0))          # Pakka accepts far less than the baseline
    outs[PRIMARY_BASELINE] = replace(outs[PRIMARY_BASELINE], accept=outs[PRIMARY_BASELINE].offered)
    r = scoring.score(f["test"], outs, {"fit_pages": 60, "calibrate_pages": 60}, 100)
    assert other in r["trust"] and other in r["end_to_end"]
    for name in ("gst", "challenge"):
        r["dataset"] = name
        text = report.dataset_report("x", r)
        table = text[text.index("### GATE and SIGNAL side by side"):].split("###")[1]
        rows = [x for x in table.splitlines() if x.startswith("| Pakka") or x.startswith("| Token")]
        assert [x.split("|")[1].split("(")[0].strip() for x in rows] == ["Pakka with GATE", "Pakka with SIGNAL", "Token probability + rules"]
        chosen = "GATE" if gate == "proof" else "SIGNAL"
        assert f"Pakka with {chosen} (chosen on fit)" in table and table.count("(not chosen)") == 1
        assert f"Pakka with {chosen} accepts LESS than Token probability + rules" in table
    r["dataset"] = "gst"
    bold = report.headline(r)[0].split("**")[1]                # in the same sentence, bold as a win would be
    assert "Result: Pakka accepts LESS than Token probability + rules, so Pakka loses this comparison." in bold
    rows = [x.split("|") for x in report.at_shares(r)[0].splitlines()[2:]]
    assert [x[1].strip() for x in rows] == ["2% target", "2% wrong", "1% wrong", "0.5% wrong"]
    assert "the declared comparison" in rows[0][2] and all("descriptive" in x[2] for x in rows[1:])
    r["primary"]["coverage"] = replace(r["primary"]["coverage"], value=.03, lo=-.01, hi=.07)                  # ahead, but the interval holds zero
    assert "Result: Pakka and Token probability + rules are not clearly different; the 95% interval includes zero." in report.headline(r)[0].split("**")[1]


def test_the_result_is_said_for_every_outcome():
    from evals import report
    from evals.summary import Stat

    say = lambda *x: report.result(Stat(*x))
    assert say(.1, .05, .15) == "Pakka accepts more than Token probability + rules" and "accepts LESS" in say(-.1, -.15, -.05)
    assert "are not clearly different" in say(-.1, -.25, .05) and "are not clearly different" in say(.1, 0.0, .2) and "too few" in say(.1) and "no comparison" in say(None)


def test_a_template_is_judged_by_the_other_templates_only():
    from evals.tune import by_template, template_table
    f = frames(docs=(90, 2, 2))["fit"]
    assert by_template(SYSTEMS[OURS], f) is None               # made-up pages have no template
    for i, p in enumerate(f.pages):
        p.template = "abc"[i % 3]
    got = by_template(SYSTEMS[OURS], f)
    assert set(got) == set("abc") and sum(x[0] for x in got.values()) == len(f) and all(a >= s >= w for _, a, w, s in got.values())
    assert sum(x[1] for x in got.values()) > 0
    for i, r in enumerate(f.rows):                             # whatever is true of a template, its own result uses the policy of the others
        if f.pages[f.page_of[i]].template == "a":
            r.safe = not r.safe
    again = by_template(SYSTEMS[OURS], f)
    assert again["a"][:2] == got["a"][:2] and again["a"][2] != got["a"][2]
    assert template_table({"x": got, "none": None}).count("\n") == 2


def test_a_value_that_another_reading_filled_in_is_an_answer():
    from dataclasses import replace

    from evals import systems as S
    from evals.analysis import crop_changes

    split = frames(docs=(60, 60, 60))
    f = split["test"]
    out = S.run_one(SYSTEMS["ours"], split["fit"], split["calibrate"], [f])[0]
    i = next(i for i, r in enumerate(f.rows) if out.accept[i] and out.safe[i] and r.before.value == r.after.value)
    r, changed = f.rows[i], crop_changes(f, out)["value_changed"]
    r.before, r.read_crop, r.abstained, r.doubtful = replace(r.before, value=None), None, True, False       # the first read said "not there", the second read has it
    f.has["before"][i] = f.right["before"][i] = False
    again = S.apply(out.policy, f)
    assert again.accept[i] and not again.abstain[i] and not again.review[i]
    assert (again.accept.astype(int) + again.abstain + again.review == 1).all()
    everything = S.accept_everything(f)
    assert everything.abstain[i] and not everything.accept[i]                    # a system that uses only the first read still has nothing there
    got = crop_changes(f, again)
    assert got["value_changed"] == changed + 1 and got["wrong_to_right"] >= 1


def test_the_interval_on_fit_is_paired_and_zero_for_the_same_system():
    from evals.tune import against_baseline

    f = frames(docs=(60, 2, 2))["fit"]
    same = [x.split("|")[4].strip() for x in against_baseline(SYSTEMS[PRIMARY_BASELINE], f, 200).splitlines()[2:]]
    assert same == ["+0.0 [+0.0, +0.0] points"] * 4
    ours = against_baseline(SYSTEMS[OURS], f, 200).splitlines()[2:]
    assert ["0.5%" in x for x in ours] == [False, False, False, True] and "+0.0 [+0.0, +0.0]" not in ours[0]


def test_the_odds_use_the_same_steps_as_certify_and_freeze():
    """With every bill drawn once, the estimate has to give exactly the certificate and the threshold of the real code."""
    from evals import odds
    from pakka.trust import Plan, TrustModel, certify, freeze
    from pakka.trust.model import cluster_of, vetoes

    seen = set()
    for seed, error, docs in ((0, .15, 160), (1, .02, 600), (2, .3, 160), (3, .05, 600)):
        f = frames(seed=seed, docs=(80, docs, 2), error=error)
        for name in (OURS, PRIMARY_BASELINE):
            system, rows = SYSTEMS[name], f["calibrate"].rows
            entry = propose(system, f["fit"])
            model = TrustModel(system, entry["weights"], entry["ridge"])
            plan = Plan(**{k: tuple(v) if isinstance(v, list) else v for k, v in entry.items() if k in Plan.__dataclass_fields__})
            cert = certify(model, plan, rows)
            policy = freeze(model, plan, cert, rows)
            names = {c: i for i, c in enumerate(dict.fromkeys(map(cluster_of, rows)))}
            safe = "safe" if system.stage == "after" else "safe_before"
            b = odds.per_bill(entry, model.score(rows), np.array([not vetoes(r, system) for r in rows]), np.array([not getattr(r, safe) for r in rows]),
                              np.array([names[cluster_of(r)] for r in rows]), len(names))
            passed, use = odds.outcome(b, np.ones((1, len(names))), entry["target"], entry["alpha"])
            assert passed.sum() == sum(t.passed for t in cert.trials)
            assert (None if use[0] < 0 else b.thresholds[use[0]]) == policy.threshold
            seen.add(policy.note)
    assert len(seen) >= 2                                      # certified and not certified both came up


def test_the_odds_weight_the_conditions_as_in_the_calibrate_split():
    from evals import odds

    assert sum(odds.MIX.values()) == pytest.approx(1)
    condition = np.array(list(odds.MIX) * 3 + ["blur"] * 10)
    p = odds.populations(condition, odds.MIX, 50, np.random.default_rng(0))
    assert all(np.allclose(p[:, condition == c].sum(1), x) for c, x in odds.MIX.items())
    assert np.allclose(odds.populations(condition, None, 50, np.random.default_rng(0))[:, condition == "blur"].sum(1), 13 / len(condition))
    worse = odds.populations(condition, odds.MIX, 4000, np.random.default_rng(0), np.where(condition == "blur", 2.0, 1.0))
    assert worse[:, condition == "blur"].sum(1) == pytest.approx(2 * .08 / 1.08)
