"""A calculated estimate of the time a person spends on one bill: typing its 12 fields by hand, or checking what Pakka version 2 held back.

This is a model, not a measurement. Nobody was timed. The time of each step comes from the keystroke-level model (Card, Moran and Newell)
or is our own assumption; every assumption is varied from low to high. The decisions of Pakka are the real ones of the one scored run of
version 2, recomputed from the stored answers and the stored policies, on the 252 test pages of 84 bills.

    python docs/time_estimate.py               writes docs/time_estimate.md next to this file and prints it
    python docs/time_estimate.py --out FILE

Needs the stored answers (cache2/) and results_v2/, no model and no GPU. About a minute on a laptop.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in (HERE, *HERE.parents) if (p / "evaluate_v2.py").exists())
sys.path.insert(0, str(ROOT))

# ------------------------------------------------------------------------------------------------ the constants
# Published: Card, Moran and Newell (1980), "The keystroke-level model for user performance time with interactive systems",
# Communications of the ACM 23(7), 396-410; the same values in their book (1983), p. 264. B: Kieras (2001), "Using the keystroke-level model
# to estimate execution times", University of Michigan, p. 2. M = 1.2 s is the value Kieras uses; 1.35 s is the one of Card, Moran and Newell.
#
# Each constant: (low, middle, high) = a fast person, a typical one, a slow one.


@dataclass(frozen=True)
class Constants:
    k_text: float      # one keystroke in words: 0.12 good typist (90 wpm), 0.20 average skilled (55 wpm), 0.28 average non-secretary (40 wpm). CMN 1980
    k_number: float    # one keystroke in amounts and dates. OUR ASSUMPTION: between text and random letters (0.20, 0.28, 0.50 are CMN values)
    k_code: float      # one keystroke in GSTINs and invoice numbers: 0.28 (like text), 0.50 random letters, 0.75 complex codes. CMN 1980
    m: float           # mental preparation before a step: 1.2 (Kieras), 1.35 (CMN 1980)
    h: float           # hand between keyboard and mouse: 0.40. CMN 1980
    p: float           # point with the mouse: 1.10. CMN 1980
    b: float           # press or release a mouse button: 0.10. Kieras 2001
    r: float           # the system shows the next bill or saves one. OUR ASSUMPTION
    find: float        # find one field on a paper bill and read it. OUR ASSUMPTION
    absent: float      # make sure a field is not printed: search the whole bill. OUR ASSUMPTION
    compare: float     # compare one value with the enlarged piece of the bill, or with the paper. OUR ASSUMPTION
    glance: float      # a quick look at a value that Pakka accepted, in the careful case. OUR ASSUMPTION


LOW = Constants(0.12, 0.20, 0.28, 1.20, 0.40, 1.10, 0.10, 0.5, 1.0, 1.5, 1.0, 0.5)
MID = Constants(0.20, 0.28, 0.50, 1.35, 0.40, 1.10, 0.10, 1.0, 2.0, 3.0, 2.0, 1.0)
HIGH = Constants(0.28, 0.50, 0.75, 1.35, 0.40, 1.10, 0.10, 2.0, 3.0, 5.0, 4.0, 2.0)
ASSUMED = ("k_number", "r", "find", "absent", "compare", "glance")

CODES = {"supplier_gstin", "buyer_gstin", "invoice_no"}
NUMBERS = {"invoice_date", "taxable_value", "cgst", "sgst", "igst", "total"}
POLICIES = {"adapted_ours": "gst_ours.json", "adapted_other": "gst_ours_gate.json", "adapted_token_rules": "gst_token_rules.json"}
LABELS = {"hand": "By hand: type every printed field", "hand_check": "By hand, with a second look at every value",
          "adapted_ours": "Pakka version 2", "adapted_other": "Pakka version 2, careful setting (the other gate)",
          "adapted_token_rules": "Patram + adapter, token probability + rules"}


def keystrokes(text: str) -> int:
    """Characters, plus one shift for each run of capital letters (the model counts a shift as a keystroke)."""
    return len(text) + len(re.findall(r"[A-Z]+", text))


def k_of(name: str, c: Constants) -> float:
    return c.k_code if name in CODES else c.k_number if name in NUMBERS else c.k_text


# ------------------------------------------------------------------------------------------------ what each person does
@dataclass
class Field:
    name: str
    printed: str | None     # None: not on the bill
    status: dict            # system -> "accept", "abstain", "right", "wrong", "suggested" (held: value right, wrong, or the suggestion is right)
    has_box: bool           # the app can show an enlarged piece of the bill
    bad_accept: dict        # system -> accepted and wrong (misread, not printed, or a printed mistake)
    valid: bool             # the page does not contradict itself in this field


def by_hand(fields: list[Field], c: Constants, check: bool) -> float:
    """Open a new entry with the mouse, then field by field: prepare, find on the paper, type, Tab. Absent fields: a search, then Tab. Save."""
    t = c.h + c.p + 2 * c.b + c.h + c.r                                     # click "new bill", back to the keyboard
    for f in fields:
        if f.printed:
            t += c.m + c.find + keystrokes(f.printed) * k_of(f.name, c) + c.k_text
            if check:
                t += c.find + c.compare                                    # find it on the paper again and compare with the screen
        else:
            t += c.m + c.absent + c.k_text
    return t + c.m + c.k_text + c.r                                         # save


def with_pakka(fields: list[Field], system: str, c: Constants, careful: bool) -> float:
    """Open the bill (one key; the first held field is selected), then only the held fields. C confirms, X marks "not on bill", S takes Pakka's
    suggestion, E opens the value selected, so typing replaces it, and Enter saves. Each of these jumps to the next held field; the bill is
    finished when none is left. Without an enlarged piece the person looks at the whole page."""
    t = c.k_text + c.r + c.m
    for f in fields:
        s = f.status[system]
        if s in ("accept", "abstain"):
            t += c.glance if careful else 0.0
            continue
        t += c.m + c.compare + (0.0 if f.has_box else c.find)
        if s == "wrong" and f.printed:
            t += c.k_text + keystrokes(f.printed) * k_of(f.name, c) + c.k_text
        else:
            t += c.k_text                                                    # C, X or S
    return t


def ways(fields: list[Field], c: Constants) -> dict[str, float]:
    out = {"hand": by_hand(fields, c, False), "hand_check": by_hand(fields, c, True)}
    for s in POLICIES:
        out[s] = with_pakka(fields, s, c, False)
        out[s + "+glance"] = with_pakka(fields, s, c, True)
    return out


# ------------------------------------------------------------------------------------------------ the decisions of version 2
def load():
    """(pages: id -> (is the base page of its bill, its fields), model seconds per page, accept counts). Recomputed from the stored answers."""
    from evals import run, systems, truth
    from evals2 import world
    from pakka.trust import Policy

    world.enter("adapted")
    frames = run.load("gst", world.TIER, world.cache())
    plan = json.loads(world.plan_path("adapted").read_text(encoding="utf-8"))
    test = systems.as_chosen(frames["test"], plan["sets"]["gst"]["version"])
    printed = {d["id"]: d for d in map(json.loads, (world.BILLS / "test.jsonl").read_text(encoding="utf-8").splitlines())}
    outs = {k: systems.apply(Policy.load(world.RESULTS2 / "adapted" / "policies" / p, "gst"), test) for k, p in POLICIES.items()}
    stored = json.loads((world.RESULTS2 / "comparison.json").read_text(encoding="utf-8"))["systems"]
    for k, o in outs.items():
        want = stored[k]["coverage"]["num"], stored[k]["wrong_rate"]["num"]
        if (int(o.accept.sum()), int((o.accept & ~o.safe).sum())) != want:
            raise SystemExit(f"{k}: these decisions are not the ones of the scored run ({int(o.accept.sum())} accepted, stored {want[0]})")
    pages = {}
    for i, (row, name) in enumerate(zip(test.rows, test.names)):
        page = test.pages[test.page_of[i]]
        t = printed[page.doc_id]["fields"][name]
        status, bad = {}, {}
        for k, o in outs.items():
            if o.accept[i]:
                status[k] = "accept"
            elif o.abstain[i]:
                status[k] = "abstain"
            elif o.right[i] or not t["present"]:
                status[k] = "right"                  # confirm a right value, or mark a field that is not there
            elif row.suggestion is not None and truth.right("gst", name, page.fields[name], row.suggestion):
                status[k] = "suggested"
            else:
                status[k] = "wrong"
            bad[k] = bool(o.accept[i] and not o.safe[i])
        f = Field(name, t["printed"] if t["present"] else None, status, row.box is not None, bad, bool(t["printed_valid"]))
        pages.setdefault(page.doc_id, {"base": page.pair_of is None, "condition": page.condition, "fields": [], "missed": {}})["fields"].append(f)
        for k, o in outs.items():                    # a printed value that Pakka reported as absent: it is exported empty, with no person in between
            pages[page.doc_id]["missed"][k] = pages[page.doc_id]["missed"].get(k, 0) + int(o.abstain[i] and t["present"])
    seconds = {d: sum(test.cost[d].get(s, {}).get("seconds", 0.0) for s in ("page", "second", "crop")) for d in pages}
    return pages, seconds, {k: int(o.accept.sum()) for k, o in outs.items()}


# ------------------------------------------------------------------------------------------------ the tables
def mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs)


def per_bill(pages: dict, c: Constants) -> dict[str, float]:
    got = [ways(p["fields"], c) for p in pages.values()]
    return {k: mean(g[k] for g in got) for k in got[0]}


def errors(pages: dict) -> dict[str, float]:
    """Wrong values that reach the export with Pakka, per bill."""
    out = {}
    for s in POLICIES:
        out[s] = mean(sum(f.bad_accept[s] for f in p["fields"]) for p in pages.values())
        out[s + " missed"] = mean(p["missed"][s] for p in pages.values())
    out["printed mistakes"] = mean(sum(1 for f in p["fields"] if f.printed and not f.valid) for p in pages.values())
    return out


def common_missed(e: dict) -> float:
    counts = {e[s + " missed"] for s in POLICIES}
    if len(counts) != 1:
        raise ValueError("Report missed values separately for each policy")
    return counts.pop()


def break_even(pages: dict, name: str, a: str, b: str) -> float | None:
    """The value of one constant, all others in the middle, at which way `a` stops being faster than way `b`. None: not between 0 and 30 s."""
    gap = lambda v: (lambda r: r[a] - r[b])(per_bill(pages, replace(MID, **{name: v})))
    lo, hi = 0.0, 30.0
    if (gap(lo) < 0) == (gap(hi) < 0):
        return None
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if (gap(mid) < 0) == (gap(lo) < 0) else (lo, mid)
    return (lo + hi) / 2


def report(pages: dict, seconds: dict, accepted: dict) -> str:
    sets = {"base": {d: p for d, p in pages.items() if p["base"]}, "clean": {d: p for d, p in pages.items() if p["base"] and p["condition"] == "clean"}, "all": pages}
    n_base = len(sets["base"])
    clean = sum(p["condition"] == "clean" for p in sets["base"].values())
    res = {(s, lvl): per_bill(ps, c) for s, ps in sets.items() for lvl, c in (("low", LOW), ("mid", MID), ("high", HIGH))}
    rows = []
    order = ["hand", "hand_check", *(x for s in POLICIES for x in (s, s + "+glance"))]
    label = lambda k: LABELS[k.split("+")[0]] + (", with a glance at every closed field" if k.endswith("+glance") else "")
    for k in order:
        rows.append(f"| {label(k)} | " + " | ".join(f"{res[s, 'mid'][k]:.0f} ({res[s, 'low'][k]:.0f} to {res[s, 'high'][k]:.0f})" for s in sets) + " |")
    held = lambda ps, s: mean(sum(f.status[s] not in ("accept", "abstain") for f in p["fields"]) for p in ps.values())
    err = {s: errors(ps) for s, ps in sets.items()}

    cross = {s: (per_bill(ps, LOW)["hand"], per_bill(ps, HIGH)["adapted_ours"]) for s, ps in sets.items()}
    even = {name: break_even(sets["all"], name, "adapted_ours", "hand") for name in ("compare", "find", "k_code", "k_number", "k_text", "m")}
    even_g = {name: break_even(sets["all"], name, "adapted_ours+glance", "hand") for name in ("glance", "compare", "find")}

    model = {s: mean(seconds[d] for d in ps) for s, ps in sets.items()}
    chars = mean(sum(keystrokes(f.printed) for f in p["fields"] if f.printed) for p in sets["base"].values())
    printed_n = mean(sum(1 for f in p["fields"] if f.printed) for p in sets["base"].values())
    fmt = lambda v: "never, between 0 and 30 s" if v is None else f"{v:.1f} s"

    return "\n".join([
        "# How long a bill takes: a calculated estimate",
        "",
        "**This is a calculated estimate, not a measurement.** Nobody was timed and there was no user test. The times come from a published model "
        "of skilled keyboard work and from assumptions that we state and vary. Only the decisions of Pakka are real: they are those of the one "
        "scored run of version 2, recomputed from the stored answers and policies.",
        "",
        "## Method",
        "",
        "We use the keystroke-level model of Card, Moran and Newell (1980). A task is a list of small steps. Each step has a time: a keystroke (K), "
        "pointing with the mouse (P), moving the hand to the mouse (H), a mouse button (B), mental preparation (M) and waiting for the system (R). "
        "Steps that the model has no value for, such as finding a field on a paper bill, are our assumptions.",
        "",
        f"**By hand.** For each field printed on the bill: prepare (M), find it on the paper, type the characters really printed, and press Tab. "
        f"For a field that is not printed: prepare, search the bill, press Tab. Open each bill with the mouse and save it with one key. The lengths are the real ones "
        f"of the test bills: the base page of a bill has {printed_n:.1f} printed fields with {chars:.0f} keystrokes on average. "
        "A second case adds a second look at every typed value, as careful bookkeepers do: find it on the paper again and compare.",
        "",
        "**With Pakka.** One key opens the next bill, and the first held field is already selected. Accepted fields and fields that Pakka "
        "reported as not printed are closed, as the app treats them, and cost nothing. Each held field costs preparation and a comparison of the "
        "value with the enlarged piece of the bill, then one key: C to confirm, X for \"not on bill\", or S to take Pakka's suggestion when it is right. "
        "For a held value that needs retyping, E selects it for replacement and Enter saves. An abstention is left blank. Without an enlarged piece, the "
        "person searches the page as on paper. We assume perfect decisions on held fields, including knowing when a suggestion is right. A second case adds only a fixed glance at each closed "
        "field. It leaves out opening collapsed lists and correcting any errors found.",
        "",
        "Three ways of deciding, all on the same stored answers: Pakka version 2, its careful setting (the gate that was not chosen), and the "
        "adapter's own token probability with rules. Model time is not counted (see below).",
        "",
        "## Result: seconds of a person's time per bill",
        "",
        f"Middle value, then the range from all constants low (a fast person) to all high (a slow one). Base pages: the first page of each of the "
        f"{n_base} test bills ({clean} clean, {n_base - clean} with two-language print). All pages: the {len(pages)} test pages, each counted as one bill, "
        f"with simulated blur, photocopies and phone effects, missing fields, printed mistakes and planted instructions. The 32 real photos are not included.",
        "",
        f"| Way | Base pages ({n_base}) | Clean base pages ({clean}) | All pages ({len(pages)}) |",
        "|---|---|---|---|",
        *rows,
        "",
        "Fields held for a person, per bill:",
        "",
        f"| | Base pages ({n_base}) | Clean base pages ({clean}) | All pages ({len(pages)}) |",
        "|---|---|---|---|",
        *(f"| {LABELS[s]} | " + " | ".join(f"{held(ps, s):.2f}" for ps in sets.values()) + " |" for s in POLICIES),
        "",
        "## Wrong values that reach the export with Pakka, per bill",
        "",
        f"| | Base pages ({n_base}) | Clean base pages ({clean}) | All pages ({len(pages)}) |",
        "|---|---|---|---|",
        *(f"| {LABELS[s]}: accepted and wrong | " + " | ".join(f"{e[s]:.3f}" for e in err.values()) + " |" for s in POLICIES),
        "| All three: a printed value reported as not printed, exported empty with no person in between | " + " | ".join(f"{common_missed(e):.3f}" for e in err.values()) + " |",
        "| Printed mistakes on the bill (a typist copies them; Pakka holds some and accepts others) | " + " | ".join(f"{e['printed mistakes']:.3f}" for e in err.values()) + " |",
        "",
        f"Pakka's counts are those of the scored run ({accepted['adapted_ours']} values accepted by version 2 on all pages). Its wrong values include "
        "printed mistakes that it accepted; a person typing by hand would copy those too. People also make typing slips, by hand and when they correct a "
        "value in Pakka. We do not estimate them: we know of no published rate for bookkeepers copying codes from a bill.",
        "",
        "## Which assumption could change the conclusion",
        "",
        "Pakka version 2 against typing by hand, all pages, every other constant in the middle. The value at which both take the same time:",
        "",
        *(f"- {name}: {fmt(v)} (middle {getattr(MID, name)} s)" for name, v in even.items()),
        *(f"- with a glance at every closed field, {name}: {fmt(v)} (middle {getattr(MID, name)} s)" for name, v in even_g.items()),
        "",
        f"The least favourable mix for Pakka: the fastest typist (all constants low) against a slow checker (all high). Base pages: "
        f"{cross['base'][0]:.0f} s by hand against {cross['base'][1]:.0f} s with Pakka; all pages: {cross['all'][0]:.0f} s against {cross['all'][1]:.0f} s. "
        f"Across all pages the model leaves about {res['all', 'mid']['hand'] - res['all', 'mid']['adapted_ours']:.0f} s per bill at middle values, or "
        f"{cross['all'][0] - cross['all'][1]:.0f} s in this fast-typist, slow-checker mix, for all additional work together. Scanning, waiting, checking blanks "
        f"and fixing errors must fit in that margin. We did not measure those costs. "
        f"With a glance at every closed field and the careful setting, the margin in that mix is "
        f"{per_bill(pages, LOW)['hand'] - per_bill(pages, HIGH)['adapted_other+glance']:.0f} s.",
        "",
        "## Model time, not counted above",
        "",
        f"Patram and the closer looks took {model['base']:.0f} s per base page and {model['all']:.0f} s per page on all pages, as recorded with the stored "
        "answers (first read, second read and closer looks, on the GPU that collected them). The person does not wait for it when bills are read before review, in a batch.",
        "",
        "## Constants",
        "",
        "| Constant | Low | Middle | High | Source |",
        "|---|---|---|---|---|",
        *(f"| {k} | {getattr(LOW, k)} | {getattr(MID, k)} | {getattr(HIGH, k)} | {SOURCES[k]} |" for k in Constants.__dataclass_fields__),
        "",
        "## Left out",
        "",
        "Scanning or photographing the paper bill for Pakka, and handling the paper in both ways. Interruptions, fatigue and learning. Real paper "
        "and a real screen: the test bills are made-up pages. Values that are printed but not legible (they cost the same here as legible ones). "
        "Editing a few characters instead of retyping a wrong value. Errors that a glance or a second look would catch. Time to fix wrong values "
        "later, which is where most of the cost of an error lies.",
        "",
        "## Sources",
        "",
        "- Card, S. K., Moran, T. P. and Newell, A. (1980). The keystroke-level model for user performance time with interactive systems. "
        "Communications of the ACM 23(7), 396-410. doi:10.1145/358886.358895",
        "- Card, S. K., Moran, T. P. and Newell, A. (1983). The Psychology of Human-Computer Interaction. Erlbaum, p. 264.",
        "- Kieras, D. (2001). Using the keystroke-level model to estimate execution times. University of Michigan, p. 2.",
        "",
        f"Made by `docs/time_estimate.py` from the stored answers and `results_v2/`.",
        ""])


SOURCES = {"k_text": "CMN 1980: good typist, average skilled, average non-secretary", "k_number": "our assumption, within CMN values",
           "k_code": "CMN 1980: average non-secretary, random letters, complex codes", "m": "Kieras 2001; CMN 1980", "h": "CMN 1980", "p": "CMN 1980",
           "b": "Kieras 2001", "r": "our assumption", "find": "our assumption", "absent": "our assumption", "compare": "our assumption", "glance": "our assumption"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=HERE / "time_estimate.md")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    text = report(*load())
    a.out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
