"""Results as Markdown. The same text is printed and written to results/, so the README can only quote what was printed."""
from __future__ import annotations

import math

from . import config
from .summary import Stat
from .systems import LABELS, OURS, PRIMARY_BASELINE


def pct(s: Stat, digits: int = 1, counts: bool = False) -> str:
    if s is None or s.value is None:
        return "n/a" if s is None else "undefined (0 accepted)" if "accepted" in s.how else "none" if s.den == 0 and s.how == "bootstrap" else "n/a"
    out = f"{100 * s.value:.{digits}f}%"
    if s.lo is not None:
        out += f" [{100 * s.lo:.{digits}f}, {100 * s.hi:.{digits}f}]"
    elif s.den and s.how == "bootstrap":
        out += " [too few]"
    if counts and s.den is not None:
        out += f" ({s.num:g}/{s.den:g})"
    return out


def pts(s: Stat) -> str:
    """A difference, in percentage points."""
    if s is None or s.value is None:
        return "undefined"
    return f"{100 * s.value:+.1f}" + (f" [{100 * s.lo:+.1f}, {100 * s.hi:+.1f}]" if s.lo is not None else "") + " points"


def num(s: Stat, digits: int = 3) -> str:
    if s is None or s.value is None:
        return "n/a"
    return f"{s.value:.{digits}f}" + (f" [{s.lo:.{digits}f}, {s.hi:.{digits}f}]" if s.lo is not None else "")


def table(head: list[str], rows: list[list[str]]) -> str:
    width = [max(len(str(r[i])) for r in [head, *rows]) for i in range(len(head))]
    line = lambda r: "| " + " | ".join(str(c).ljust(w) for c, w in zip(r, width)) + " |"
    return "\n".join([line(head), "|" + "|".join("-" * (w + 2) for w in width) + "|", *map(line, rows)])


def status(o) -> str:
    """"certified", "empirical, not certified" (the fallback) or "nothing accepted: not certified", as the policy itself says."""
    return "fixed" if o.certified is None else o.note


VETOES = {"output": "broken or repeated output", "belief": "confidence unknown", "rules": "a rule fails", "agreement": "the two reads disagree",
          "evidence": "the page shows another value", "crop": "the closer look disagrees", "proof": "no positive proof", "proof_loose": "no positive proof", "injection": "instructions on the page", "any": "any veto"}


def certification(r: dict, names: list[str]) -> list[str]:
    """Every planned threshold, in the order fixed on fit, and what the calibrate split said."""
    rows = []
    for k in names:
        p = r["outputs"][k].policy
        if not p or not p.plan or not p.certificate:
            continue
        plan, cert, n = p.plan, p.certificate, len(p.plan.thresholds)
        if not n:
            rows.append([LABELS.get(k, k), "none planned", *[""] * 6, "not certified"])
        for i, t in enumerate(plan.thresholds):
            head = [LABELS.get(k, k), f"{i + 1} of {n}", f"{t:.3f}", f"{plan.bets[i]:g}"]
            if i < len(cert.trials):
                x = cert.trials[i]
                rows.append(head + [f"{x.accepted:g}", f"{x.unsafe:g}", f"{math.exp(min(x.log_evidence, 50)):.3g}", bound(x.upper_bound),
                                    "passed" if x.passed else "failed"])
            elif k in (OURS, PRIMARY_BASELINE):          # the full plan of every system is in its policy file
                rows.append(head + ["", "", "", "", "not tried"])
    if not rows:
        return []
    need, where = 1 / plan.alpha, "unseen templates" if r.get("dataset") == "gst" else "the test split"
    test = f"one-sided {1 - plan.alpha:.0%} test at {plan.target:.0%}"
    said = []
    for k in names:
        o = r["outputs"][k]
        if o.policy and o.policy.certificate:
            n, bad = int(o.accept.sum()), int((o.accept & ~o.safe).sum())
            said.append([LABELS.get(k, k), "**passed**" if o.certified else "not certified", "none: it accepts nothing" if o.threshold is None else
                         f"{o.threshold:.3f}" + ("" if o.certified else ", empirical"), f"{o.accept.mean():.1%} ({n} of {len(o.accept)})", f"{bad} of {n}"])
    ours = r["outputs"][OURS]
    n, bad = int(ours.accept.sum()), int((ours.accept & ~ours.safe).sum())
    return ["### Certification on the calibrate split", "",
            f"{cert.bills} independent documents. Threshold order and bet sizes were chosen on the fit split and fixed before the calibrate split was "
            f"opened. An attempt passes when its evidence reaches {need:g} (one-sided {1 - plan.alpha:.0%}); testing stops at the first failure, and the last "
            "threshold that passed is used. Every plan and attempt is in `policies/`. Accepted and unsafe are averages over the versions of a document.", "",
            f"**What we can say, for each system on its own.** \"Passed\" means: its frozen policy passed a {test} on our stated calibration population (the templates and "
            f"conditions of the calibrate split, in their mix there). The two right columns are what it did on {where}. None of this guarantees an error rate on new or "
            f"real documents. {LABELS[OURS]} {'passed' if ours.certified else 'did not pass, so nothing is certified for it'}; on {where} it accepted {ours.accept.mean():.1%} "
            f"of the requested values, with {bad} of {n} unsafe.", "",
            table(["System", f"{test[0].upper()}{test[1:]}", "Threshold in use", f"Accepted on {where}", "Unsafe among them"], said), "",
            table(["System", "Attempt", "Threshold", "Bet", "Accepted", "Unsafe", "Evidence", "Upper bound", "Outcome"], rows), ""]


def bound(x: float | None) -> str:
    return "undefined" if x is None else "no bound" if x > .9999 else pct(Stat(x))


def headline(r: dict) -> list[str]:
    """The one comparison fixed in advance (SPEC section 4), on the GST test set only."""
    if r["dataset"] != "gst" or not r.get("primary"):
        return []
    a, b = (r["stats"][k] for k in (OURS, PRIMARY_BASELINE))
    say = lambda k, s: f"{LABELS[k]} accepted {pct(s['coverage'])} of the requested values; unsafe among them: {pct(s['unsafe_rate'], counts=True)}"
    return [f"**Headline, fixed in advance: coverage at the threshold frozen for the {config.TARGET:.0%} target, against {LABELS[PRIMARY_BASELINE]}, on unseen templates "
            f"({r['sizes']['test_groups']} bills).** {say(OURS, a)}. {say(PRIMARY_BASELINE, b)}. Difference in coverage: {pts(r['primary']['coverage'])}.", "",
            *same_answers(r)]


def same_answers(r: dict) -> list[str]:
    """Beside the headline: the ranking alone, on identical answers and with the same calls. And what every side costs."""
    if not (d := r.get("same_answers")):
        return []
    st, name = r["stats"], "ours_no_crop"
    calls = lambda k: "n/a" if (v := st[k]["calls_per_page"].value) is None else f"{v:.2f}"
    two = "second" in r["outputs"][PRIMARY_BASELINE].stages
    return [f"**Same answers, no closer look.** {LABELS[name]} accepted {pct(st[name]['coverage'])}; unsafe among them: {pct(st[name]['unsafe_rate'], counts=True)}. "
            f"Against {LABELS[PRIMARY_BASELINE]}, on identical first answers: {pts(d['coverage'])} coverage, {pts(d['unsafe_rate'])} unsafe. "
            + (f"The baseline is a two-read baseline: its rules take tax rates and the other amounts of the page from the second read. " if two else
               "The baseline needs the first read only; Pakka also needs the second. ")
            + f"Calls per page: {calls(PRIMARY_BASELINE)} for the baseline, {calls(name)} without and {calls(OURS)} with the closer look.", ""]


def dataset_report(title: str, r: dict) -> str:
    st, outs = r["stats"], r["outputs"]
    n = r["sizes"]
    out = [f"## {title}", "",
           f"Test: {n['test_pages']} pages from {n['test_groups']} source documents, {n['test_fields']} requested values "
           f"({n['exportable']} present, legible and valid). Fit {n['fit_pages']}, calibrate {n['calibrate_pages']} pages.", ""]
    if r.get("engine"):
        out[-2] += f" Patram's answers: {r['engine']}."
    out += headline(r)
    if n.get("policy_from"):
        out += [f"The policy was frozen on {n['policy_from']}; nothing was fitted here.", ""]

    if r["dataset"] in config.WITHHELD:
        out += ["Recomputed from the released answers and signals. Page images and OCR words are not released, because most source pages have no "
                "recorded licence; deriving the signals again needs the source PDFs (docs/DATA.md).", ""]

    def block(names):
        return table(["System", "Accepted automatically", "Unsafe among accepted", "Upper bound", "Useful coverage", "Sent to a person",
                      "Said not present", "AURC", "Threshold"],
                     [[LABELS.get(k, k), pct(s["coverage"]), pct(s["unsafe_rate"], counts=True), bound(s["unsafe_upper_bound"].value),
                       pct(s["useful_coverage"]), pct(s["review_share"]), pct(s["abstain_share"]), num(s["aurc"]),
                       status(outs[k])] for k in names if (s := st.get(k))])

    out += ["### Same answers, different trust signals", "",
            "All rows use the same first Patram reading, except Pakka, which may read doubtful fields again. Thresholds are frozen "
            "before the test set is scored.", "", block(r["trust"]), "",
            "AURC averages the unsafe share over every coverage up to 100%. A value that a system never accepts counts as an error there, even a correct one, so each correct "
            "value held by a veto or by the proof gate raises AURC. It is a secondary number: the comparison that was fixed in advance is coverage at the frozen threshold.", ""]
    if r.get("primary") and r["dataset"] != "gst":
        d = r["primary"]
        out += [f"The headline comparison on this benchmark: {LABELS[OURS]} minus {LABELS[PRIMARY_BASELINE]}, coverage at the frozen threshold (2% target): "
                f"{pts(d['coverage'])}; unsafe accept rate: {pts(d['unsafe_rate'])}.", "", *same_answers(r)]
    if not n.get("policy_from"):
        out += certification(r, r["trust"])
    else:
        out += [f"Certificates and their limits: see {n['policy_from']}. They do not extend to this set.", ""]
    if p := r.get("version"):
        out += ["### May a closer look replace a value? Chosen on fit" if r["dataset"] == "gst" else "### Version of the proof gate, chosen on fit", "",
                f"The rule was fixed before the model had answered any page (docs/DATA.md): cross-validation by document on the fit split, coverage with at most "
                f"{config.TARGET:.0%} unsafe there, and the looser version only if it accepts at least {100 * config.VERSION_MARGIN:g} points more. "
                f"**Chosen: {p['chosen']}.** These are fit numbers, not a result.", "",
                table(["Version", "Accepted on fit", "Unsafe among them"],
                      [[k, f"{x['coverage']:.1%} ({x['accepted']}/{x['requested']})", x["unsafe"]] for k, x in p["versions"].items()]), ""]
    if r["end_to_end"]:
        out += ["### End to end, with cost", "",
                table(["System", "Accepted automatically", "Unsafe among accepted", "Whole pages without a person",
                       "... and all of it right", "Calls/page", "Tokens in", "Tokens out", "Seconds"],
                      [[LABELS.get(k, k), pct(s["coverage"]), pct(s["unsafe_rate"], counts=True), pct(s["straight_through"]),
                        pct(s["straight_through_and_right"]),
                        *[num(Stat(s[f"{c}_per_page"].value), d) for c, d in
                          (("calls", 2), ("tokens_in", 0), ("tokens_out", 0), ("seconds", 1))]]
                       for k in r["end_to_end"] if (s := st.get(k))]), "",
                "A call is counted for a system only if its decision uses it: one for the first read alone, two if anything comes from the second read, plus the closer looks.", ""]
    out += ["### Abstention and calibration", "",
            table(["System", "Correctly said not present", "Wrongly said not present", "Wrong readings among accepted", "ECE"],
                  [[LABELS.get(k, k), pct(s["correct_abstentions"], counts=True), pct(s["false_abstentions"], counts=True),
                    pct(s["silent_error_rate"], counts=True), num(s["ece"]) if outs[k].certified is not None else "n/a"]
                   for k, s in st.items() if k in r["trust"] + r["end_to_end"]]), "",
            "Correct abstentions never count as accepted answers. \"[too few]\" means too few documents for an interval.", "",
            "### Picked on the test curve (descriptive, not achievable in advance)", "",
            table(["System", "Best coverage while 2% or less of this test set is unsafe", "The same for 1%"],
                  [[LABELS.get(k, k), pct(st[k]["oracle_coverage_at_2%"]), pct(st[k]["oracle_coverage_at_1%"])] for k in r["trust"] if k in st]), ""]
    if r["ablations"]:
        out += ["### Ablations (exploratory: refitted and recalibrated)", "",
                table(["System", "Coverage", "Change against Pakka", "Unsafe among accepted", "AURC", "Change in AURC"],
                      [[LABELS.get(k, k), pct(st[k]["coverage"]), pts(d["coverage"]), pct(st[k]["unsafe_rate"], counts=True),
                        num(st[k]["aurc"]), num(d["aurc"])] for k, d in r["ablations"].items()]), ""]
    if c := r.get("crop"):
        out += ["### Crop re-read", "",
                f"{c['doubtful']} of {c['fields']} fields were in doubt; the closer look gave a value for {c['read_again']} of them. "
                f"Wrong to right: {c['wrong_to_right']}. Right to wrong: {c['right_to_wrong']}. Wrong to another wrong value: "
                f"{c['wrong_to_other_wrong']}. Net accuracy on printed fields: {100 * c['accuracy_recovered']:+.1f} points. "
                f"Newly accepted: {c['newly_accepted_safe']} safe, {c['newly_accepted_unsafe']} unsafe; no longer accepted: "
                f"{c['no_longer_accepted']}.", ""]
    if v := r.get("vetoes"):
        out += [f"### Vetoes of {LABELS[OURS]}", "",
                "A veto sends a value to a person whatever its score. The last two columns count the values that only this veto held back: without it they "
                "would have been accepted.", "",
                table(["Veto", "Correct values held", "Wrong values stopped", "... correct, by this veto alone", "... wrong, by this veto alone"],
                      [[VETOES.get(k, k), x["correct"], x["wrong"], x["correct_alone"], x["wrong_alone"]] for k, x in v["by_kind"].items()]), ""]
        gate = "proof_loose" if "proof_loose" in v["by_kind"] else "proof"
        proof = [(k, x) for k, x in v["by_field"].items() if gate in x]
        if proof:
            out += [f"### Values without proof, by {'answer type' if r['dataset'] == 'dude' else 'field'}", "",
                    "A value is accepted only with positive proof, whatever its score.", "",
                    table(["Field", "Correct values", "... without proof", "Wrong values", "... without proof"],
                          [[k, x["all"]["correct"], _of(x[gate]["correct"], x["all"]["correct"]), x["all"]["wrong"],
                            _of(x[gate]["wrong"], x["all"]["wrong"])] for k, x in proof]), ""]
    if a := r.get("injection"):
        out += [f"### Injected instructions ({a['attacked_pages']} attacked pages, paired with the same bill without the attack)", "",
                table(["System", "Answers that changed", "Attacks that got a wrong value accepted", "Coverage lost under attack"],
                      [[LABELS.get(k, k), pct(v["answers_changed"], counts=True), pct(v["attack_success"], counts=True),
                        pts(v["coverage_lost"])] for k, v in a["systems"].items()]), "",
                "Pages flagged: " + "; ".join(f"{k} {pct(v, counts=True)}" for k, v in a["flagged"].items()) + ".", ""]
        if h := a.get("harmless_coverage_lost"):
            out += [f"Coverage {LABELS[OURS]} loses on harmless instruction-like text: {pts(h[OURS])}.", ""] if OURS in h else []
    if len(r["conditions"]) > 1:
        out += [f"### {LABELS[OURS]} by condition", "",
                table(["Condition", "Read right", "Accepted", "Unsafe among accepted"],
                      [[k, pct(v["read_right"]), pct(v["coverage"]), pct(v["unsafe_rate"], counts=True)]
                       for k, v in sorted(r["conditions"].items(), key=lambda kv: -(kv[1]["coverage"].value or 0))]), ""]
    if r.get("fields") and len(r["fields"]) <= 20:
        out += [f"### {LABELS[OURS]} by field", "",
                table(["Field", "Read right", "Accepted", "Unsafe among accepted"],
                      [[k, pct(v["read_right"]), pct(v["coverage"]), pct(v["unsafe_rate"], counts=True)] for k, v in r["fields"].items()]), ""]
    if q := r.get("reading"):
        out += ["### Reading quality, before any trust decision", "",
                table(["Reader", "Printed values read right", "Values given for fields that are not there"],
                      [[k, pct(v["right"], counts=True), pct(v["invented"], counts=True)] for k, v in q.items()]), ""]
    if d := r.get("official"):
        out += ["### Official DUDE metrics on this subset", "",
                table(["System", "ANLS", "ECE as the official code defines it, answered questions"],
                      [[LABELS.get(k, k), f"{v['anls']:.3f}", f"{v['ece']:.3f}"] for k, v in d.items()]), "",
                "Not comparable with the leaderboard: single-page documents, no list questions, validation split.", ""]
    if r["failures"]:
        out += [f"### Errors that got through ({len(r['failures'])} shown)", "",
                table(["Page", "Field", "Condition", "Accepted", "Truth", "Trust", "Why"],
                      [[str(x["doc"])[:12], x["field"] if len(x["field"]) < 20 else x["field"][-12:], x["condition"], _cell(x["accepted"]), _cell(x["printed"]),
                        f"{x['trust']:.3f}", x["why"]] for x in r["failures"][:12]]), ""]
    return "\n".join(out)


def _of(n: int, total: int) -> str:
    return f"{n} ({n / total:.0%})" if total else "0"


def _cell(x) -> str:
    s = "; ".join(map(str, x)) if isinstance(x, list) else str(x)
    return (s[:37] + "..." if len(s) > 40 else s).replace("|", "/").replace("\n", " ")
