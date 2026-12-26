"""Draws docs/tradeoff.svg from results_v2/comparison.json: what each system accepts, and how much of it is wrong.

    python docs/make_tradeoff.py             the figure
    python docs/make_tradeoff.py --curves    first the curves, docs/tradeoff_curves.json, from the stored answers (about two minutes)

Every dot is a threshold that was fixed before the test. No dot is picked on the test pages. The curves show the same systems with every
other threshold; they only describe."""
import json
import sys
import tempfile
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H, L, R, T, B = 1200, 640, 96, 40, 96, 92                 # size and margins
X, Y = (40, 95), (0, 3)                                      # the part that is shown, in percent
CURVES = ROOT / "docs" / "tradeoff_curves.json"
INK, MUTED, GRID, ACCENT, OTHER, PAPER = "#1A1F24", "#5F6873", "#E4E1D8", "#0F6B5E", "#6B7280", "#FFFFFF"
# name in the results, label, ours, side of the label, shift of the label down
POINTS = [("adapted_ours", "Pakka version 2", True, "end", -20), ("adapted_other", "Pakka version 2, careful setting", True, "end", -52),
          ("stock_token_rules", "Baseline: original Patram + rules", False, "end", -34), ("v1", "Pakka version 1", False, "start", 28),
          ("adapted_token_rules", "Our adapter + rules", False, "start", 0)]
LINES = ("stock_token_rules", "adapted_token_rules", "adapted_ours")


def make_curves() -> None:
    """The evaluation of version 2 once more, into a folder that is thrown away; on the way the trust scores of three systems are kept."""
    sys.path.insert(0, str(ROOT))
    import numpy as np

    from evals import metrics
    from evals2 import score

    found, one_world = {}, score.one_world

    def keep(*args, **kw):
        out = one_world(*args, **kw)
        for name, (f, o) in out[0].items():
            if name in LINES:
                share, wrong, _ = metrics.curve(np.nan_to_num(o.p), ~o.safe, o.offered)
                use = [i for i in range(len(share)) if share[i] >= .3]
                dot = [float(o.accept.mean()), float((o.accept & ~o.safe).sum() / o.accept.sum())]
                found[name] = {"dot": dot, "curve": [[round(100 * float(share[i]), 3), round(100 * float(wrong[i]), 4)] for i in use]}
        return out

    score.one_world = keep
    with tempfile.TemporaryDirectory(dir=ROOT / "local") as tmp:
        score.main_run(Path(tmp) / "again", 50, 6)               # 50 samples: the intervals are not used here
    systems = json.loads((ROOT / "results_v2" / "comparison.json").read_text(encoding="utf-8"))["systems"]
    for name in LINES:
        assert found[name]["dot"] == [systems[name]["coverage"]["value"], systems[name]["wrong_rate"]["value"]], f"{name}: not the published result"
    CURVES.write_text(json.dumps({n: found[n]["curve"] for n in LINES}, separators=(",", ":")).replace('"],', '"],\n') + "\n", encoding="utf-8", newline="\n")


def x(v): return L + (v - X[0]) / (X[1] - X[0]) * (W - L - R)
def y(v): return H - B - (v - Y[0]) / (Y[1] - Y[0]) * (H - T - B)
def text(px, py, s, size=22, color=INK, weight=400, anchor="start"):
    return f'<text x="{px:.1f}" y="{py:.1f}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(s)}</text>'


DASH = {"adapted_token_rules": "", "stock_token_rules": ' stroke-dasharray="7 5"'}


def main() -> None:
    systems = json.loads((ROOT / "results_v2" / "comparison.json").read_text(encoding="utf-8"))["systems"]
    num = {n: (100 * s["coverage"]["value"], 100 * s["wrong_rate"]["value"], int(s["wrong_rate"]["num"]), int(s["wrong_rate"]["den"])) for n, s in systems.items() if s["wrong_rate"]["den"]}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Segoe UI, Noto Sans, Arial, sans-serif" role="img">',
           "<title>Share of values accepted against the share of wrong ones among them</title>", f'<rect width="{W}" height="{H}" fill="{PAPER}"/>',
           text(L, 40, "Best is the lower right: more accepted, fewer wrong", 28, INK, 700),
           text(L, 70, "84 synthetic bills · 3,024 requests · Dots fixed before the test · Curves: baseline dashed, adapter grey, Pakka green", 20, MUTED),
           f'<rect x="{L}" y="{y(2):.1f}" width="{W - L - R}" height="{y(0) - y(2):.1f}" fill="#E9F4F2"/>', text(L + 12, y(2) + 28, "target: at most 2% wrong", 20, ACCENT, 600)]
    for v in (0, 1, 2, 3):
        out += [f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{ACCENT if v == 2 else GRID}" stroke-width="{2 if v == 2 else 1}"/>', text(L - 12, y(v) + 7, f"{v}%", 20, MUTED, anchor="end")]
    out += [text(x(v), H - B + 30, f"{v}%", 20, MUTED, anchor="middle") for v in range(X[0], X[1] + 1, 10)]
    out += [text((L + W - R) / 2, H - 22, "Values accepted without a person", 21, INK, 600, "middle"),
            f'<text transform="translate(30 {(T + H - B) / 2:.0f}) rotate(-90)" font-size="21" font-weight="600" fill="{INK}" text-anchor="middle">Wrong among them</text>']
    curves = json.loads(CURVES.read_text(encoding="utf-8"))
    for name in LINES:                                          # each up to the edge of the chart
        inside = [(a, w) for a, w in curves[name] if X[0] <= a <= X[1]]
        cut = next((i for i, (_, w) in enumerate(inside) if w > Y[1]), len(inside))
        out.append(f'<polyline points="{" ".join(f"{x(a):.1f},{y(w):.1f}" for a, w in inside[:cut])}" fill="none" stroke="{ACCENT if name == "adapted_ours" else OTHER}" '
                   f'stroke-width="{3 if name == "adapted_ours" else 2}" stroke-linejoin="round" opacity=".55"{"" if name == "adapted_ours" else DASH[name]}/>')
    for name, label, ours, side, down in POINTS:
        a, w, k, n = num[name]
        if not (X[0] <= a <= X[1] and Y[0] <= w <= Y[1]):
            raise SystemExit(f"{name} is outside the chart: {a:.1f}% accepted, {w:.1f}% wrong")
        at = x(a) + (20 if side == "start" else -20)
        out += [f'<circle cx="{x(a):.1f}" cy="{y(w):.1f}" r="{12 if ours else 9}" fill="{ACCENT if ours else OTHER}" stroke="{PAPER}" stroke-width="3"/>',
                text(at, y(w) + down - 2, label, 23, INK, 700 if ours else 500, side), text(at, y(w) + down + 22, f"{a:.1f}% accepted, {k:,} of {n:,} wrong", 19, MUTED, 400, side)]
    a, w, k, n = num["stock_accept_all"]
    out += [text(W - R, y(3) + 58, "Original Patram, no check", 23, INK, 500, "end"), text(W - R, y(3) + 82, f"{a:.1f}% accepted, {w:.1f}% wrong", 19, MUTED, 400, "end"),
            f'<path d="M {x(a):.1f} {y(3) + 30:.1f} V {y(3) + 6:.1f} m -7 9 l 7 -9 l 7 9" fill="none" stroke="{OTHER}" stroke-width="3"/>', "</svg>"]
    (ROOT / "docs" / "tradeoff.svg").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if "--curves" in sys.argv:
        make_curves()
    main()
