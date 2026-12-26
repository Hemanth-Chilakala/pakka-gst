"""Copies the numbers of version 2's scored run, results_v2/ written by evaluate_v2.py, into video/results.json.

    python video/fill_results.py [--repo-url https://...] [--source results_v2] [--out video/results.json]
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PAKKA, BASELINE, ADAPTER, CAREFUL = "adapted_ours", "stock_token_rules", "adapted_token_rules", "adapted_other"


def numbers(source: Path) -> dict:
    c = json.loads((source / "comparison.json").read_text(encoding="utf-8"))
    adapted, stock = (json.loads((source / x / "gst.json").read_text(encoding="utf-8")) for x in ("adapted", "stock"))
    p, q = adapted["policies"]["ours"], stock["policies"]["token_rules"]
    ph = json.loads((source / "photos" / "comparison.json").read_text(encoding="utf-8"))["systems"][PAKKA]["wrong_rate"]
    out = {}
    for ours, theirs in (("pakka", PAKKA), ("baseline", BASELINE), ("adapter", ADAPTER), ("careful", CAREFUL)):
        s = c["systems"][theirs]
        assert s["wrong_rate"]["den"] == s["strict_rate"]["den"], "the two error counts have different totals"
        out[ours] = {"accepted_percent": None if s["coverage"]["value"] is None else round(100 * s["coverage"]["value"], 1), "accepted": int(s["wrong_rate"]["den"]),
                     "wrong": int(s["wrong_rate"]["num"]), "strict": int(s["strict_rate"]["num"])}
        for name, rate in (("wrong_percent", "wrong_rate"), ("strict_percent", "strict_rate")):
            out[ours][name] = None if s[rate]["value"] is None else round(100 * s[rate]["value"], 1)
    d = c["differences"][f"{PAKKA} - {BASELINE}"]
    for ours, theirs in (("difference", "coverage"), ("wrong_difference", "wrong_rate")):
        # Not rounded to one digit: the sign of the interval decides the sentence that is said.
        out[ours] = {k: None if d[theirs].get(x) is None else round(100 * d[theirs][x], 4) for k, x in (("points", "value"), ("low", "lo"), ("high", "hi"))}
    w = c["systems"][PAKKA]["wrong_rate"]
    out["target_met"] = bool(w["den"]) and w["value"] <= .02
    out["certificate"] = {"passed": bool(p["certified"]), "strict_passed": (p.get("strict") or {}).get("verdict") == "passed",
                          "baseline_passed": bool(q["certified"]), "baseline_strict_passed": (q.get("strict") or {}).get("verdict") == "passed"}
    blank = {k: int(g["stats"][s]["false_abstentions"]["num"]) for k, g, s in (("pakka", adapted, "ours"), ("adapter", adapted, "token_rules"), ("baseline", stock, "token_rules"))}
    assert blank["pakka"] == blank["adapter"], "the video says one number of blank values for both"
    out["blank"] = blank                                            # printed values that were left empty, without a person
    out["photos"] = {"wrong": int(ph["num"]), "accepted": int(ph["den"]), "wrong_percent": round(100 * ph["value"], 1)}
    out["strict_missed"] = all(c["systems"][x]["strict_rate"]["value"] > .02 for x in (PAKKA, BASELINE))
    out["figure"] = "docs/tradeoff.svg"                             # python docs/make_tradeoff.py makes it from the same comparison.json
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", type=Path, default=ROOT / "results_v2")
    ap.add_argument("--out", type=Path, default=HERE / "results.json")
    ap.add_argument("--repo-url")
    a = ap.parse_args()
    now = json.loads((HERE / "results.json").read_text(encoding="utf-8")) | numbers(a.source)
    if a.repo_url:
        now["repository_url"] = a.repo_url
    a.out.write_text(json.dumps(now, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(a.out.name, json.dumps(now, indent=1))


if __name__ == "__main__":
    main()
