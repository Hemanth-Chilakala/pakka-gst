"""Copies the numbers of results/gst.json, written by evaluate.py, into video/results.json.

    python video/fill_results.py [--repo-url https://...] [--source results/gst.json] [--out video/results.json]
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", type=Path, default=ROOT / "results" / "gst.json")
    ap.add_argument("--out", type=Path, default=HERE / "results.json")
    ap.add_argument("--repo-url")
    a = ap.parse_args()
    now = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    r = json.loads(a.source.read_text(encoding="utf-8"))
    for ours, theirs in (("pakka", "ours"), ("baseline", "token_rules")):
        s = r["stats"][theirs]
        assert s["wrong_rate"]["den"] == s["strict_rate"]["den"], "the two error counts have different totals"
        now[ours] = {"accepted_percent": round(100 * s["coverage"]["value"], 1), "accepted": int(s["wrong_rate"]["den"]),
                     "wrong": int(s["wrong_rate"]["num"]), "strict": int(s["strict_rate"]["num"])}
    d = r["primary"]["coverage"]
    # Not rounded to one digit: the sign of the interval decides the outcome that is said.
    now["difference"] = {k: None if d.get(x) is None else round(100 * d[x], 4) for k, x in (("points", "value"), ("low", "lo"), ("high", "hi"))}
    p = r["policies"]["ours"]
    now["certificate"] = {"passed": bool(p["certified"]), "strict_passed": (p.get("strict") or {}).get("verdict") == "passed"}
    figure = a.source.with_name(a.source.stem + "_risk_coverage.png").resolve()
    now["figure"] = (figure.relative_to(ROOT) if figure.is_relative_to(ROOT) else figure).as_posix() if figure.exists() else None
    if a.repo_url:
        now["repository_url"] = a.repo_url
    a.out.write_text(json.dumps(now, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(a.out.name, json.dumps(now, indent=1))


if __name__ == "__main__":
    main()
