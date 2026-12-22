"""Three figures per benchmark, readable at README width and in a video frame."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import config, metrics as M
from .frame import Frame, Output
from .systems import LABELS, OURS, PRIMARY_BASELINE

INK, MUTED, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
BLUE, ORANGE, GREY = "#257de0", "#f47230", "#a6a6a6"     # ours, the strongest cheap baseline, the rest
COLOUR = {OURS: BLUE, PRIMARY_BASELINE: ORANGE}


def _axes(w: float, h: float):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 13, "text.color": INK, "axes.labelcolor": MUTED,
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID, "svg.hashsalt": "pakka"})
    fig, ax = plt.subplots(figsize=(w, h), dpi=160, facecolor=SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
    return fig, ax


def _save(fig, path: Path, dataset: str) -> None:
    import matplotlib.pyplot as plt

    if dataset == "synthetic":
        fig.text(.5, .5, "SYNTHETIC", fontsize=60, color="#ec4647", alpha=.18, ha="center", va="center", rotation=20)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=SURFACE, metadata={"Software": None})
    plt.close(fig)


def _head(fig, title: str, sub: str) -> None:
    fig.text(.02, .955, title, fontsize=18, fontweight="bold", va="center")
    fig.text(.02, .9, sub, fontsize=12.5, color=MUTED, va="center")


def risk_coverage(f: Frame, outs: dict[str, Output], names: list[str], path: Path) -> None:
    """Right is less work for people, down is fewer wrong values. Dots are the thresholds frozen in advance."""
    from matplotlib.ticker import MaxNLocator, PercentFormatter

    fig, ax = _axes(10, 6.6)
    fig.subplots_adjust(left=.085, right=.97, top=.70, bottom=.115)
    main, curves, dots = [OURS, PRIMARY_BASELINE], {}, {}
    for n in names:
        o = outs[n]
        cov, risk, _ = M.curve(np.nan_to_num(o.p), ~o.safe, o.offered)
        keep = cov * len(f) >= 20                # fewer than 20 accepted values make a meaningless rate
        curves[n] = (cov[keep], risk[keep])
        if n in main and o.accept.any():
            dots[n] = (o.accept.mean(), (o.accept & ~o.safe).sum() / o.accept.sum())
    highest = max([r.max() for _, r in curves.values() if len(r)], default=0)
    top = min(1.0, max(.06, 1.08 * min(highest, .25), *[1.3 * y for _, y in dots.values()]))   # the target must stay visible
    ax.axhspan(0, config.TARGET, color="#e9f1fc", lw=0)
    ax.axhline(config.TARGET, color=INK, lw=1.2, ls=(0, (5, 4)))
    ax.text(.996, config.TARGET + top * .012, "target: 2% wrong", fontsize=12, va="bottom", ha="right")
    for n, (cov, risk) in curves.items():
        rank = 4 if n == OURS else 3 if n in main else 2
        ax.plot(cov, risk, color=COLOUR.get(n, GREY), lw=3 if n == OURS else 2.4 if n in main else 1.3, zorder=rank,
                solid_capstyle="round")
    for n, (x, y) in dots.items():
        ax.plot(x, y, "o", ms=13, color=COLOUR[n], mec=SURFACE, mew=2, zorder=8 if n == OURS else 7, clip_on=False)
    ax.set(xlim=(0, 1), ylim=(0, top), xlabel="Share of values accepted without a person (further right is better)", ylabel="Wrong among the accepted")
    ax.xaxis.set_major_formatter(PercentFormatter(1)), ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_locator(MaxNLocator(6, steps=[1, 2, 5, 10]))
    ax.tick_params(axis="y", pad=8)
    ax.grid(axis="y", color=GRID, lw=.8)
    _head(fig, "How much can be accepted, and how much of it is wrong", f"{config.TITLES[f.dataset]}. Wrong means misread" + (", not printed or misprinted." if f.dataset in ("gst", *config.BORROWED) else " or not there."))
    # The key sits above the plot and carries the numbers, so nothing covers a curve.
    key = fig.add_axes((0, 0, 1, 1), frameon=False, xlim=(0, 1), ylim=(0, 1), xticks=[], yticks=[])
    for n, y in zip(main, (.835, .79)):
        if n not in outs:
            continue
        o = outs[n]
        key.plot([.03, .07], [y, y], color=COLOUR[n], lw=3, solid_capstyle="round")
        key.plot(.05, y, "o", ms=11, color=COLOUR[n], mec=SURFACE, mew=1.5)
        key.text(.085, y, LABELS[n], fontsize=13.5, fontweight="bold", va="center")
        key.text(.36, y, f"{o.accept.mean():.0%} accepted, {(o.accept & ~o.safe).sum()} of {o.accept.sum()} wrong"
                 + (f" ({(o.accept & ~o.strict).sum()} by the strict count)" if not f.legible.all() else "")
                 if o.accept.any() else "accepts nothing at the target", fontsize=13.5, va="center")
    if set(curves) - set(main):
        key.plot([.03, .07], [.745, .745], color=GREY, lw=1.3)
        key.text(.085, .745, "Other trust signals", fontsize=12, color=MUTED, va="center")
    key.text(.36, .745, "Dots: thresholds fixed before the test", fontsize=12, color=MUTED, va="center")
    _save(fig, path, f.dataset)


def conditions(f: Frame, a: dict, b: dict | None, path: Path) -> None:
    from matplotlib.ticker import PercentFormatter

    names = sorted(a, key=lambda k: a[k]["coverage"].value or 0)
    fig, ax = _axes(10, 2.25 + .52 * len(names))
    h = fig.get_figheight()
    fig.subplots_adjust(left=.2, right=.8, top=1 - 1.5 / h, bottom=.75 / h)
    for i, n in enumerate(names):
        for src, colour, dy in ((b, ORANGE, -.14), (a, BLUE, .14)):
            if src and n in src and src[n]["coverage"].value is not None:
                s = src[n]["coverage"]
                if s.lo is not None:
                    ax.plot([s.lo, s.hi], [i + dy] * 2, color=colour, lw=2, alpha=.45, solid_capstyle="round")
                ax.plot(s.value, i + dy, "o", ms=9, color=colour, mec=SURFACE, mew=1.5, clip_on=False, zorder=5)
        u, strict = a[n]["wrong_rate"], a[n]["strict_rate"]
        ax.text(1.03, i, f"{u.num:g} of {u.den:g}" + (f" ({strict.num:g})" if not f.legible.all() else ""), va="center", fontsize=12, transform=ax.get_yaxis_transform())
    ax.text(1.03, len(names) - .3, "Pakka: wrong\namong accepted" + ("\n(strict count)" if not f.legible.all() else ""), fontsize=11, color=MUTED, transform=ax.get_yaxis_transform(), va="bottom")
    ax.set(yticks=range(len(names)), xlim=(0, 1), ylim=(-.6, len(names) - .4))
    ax.set_yticklabels([n.replace("_", " ") for n in names], color=INK)
    ax.set_xlabel("Share of values accepted without a person (95% interval)")
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="x", color=GRID, lw=.8)
    ax.plot([], [], "o", color=BLUE, label=LABELS[OURS]), ax.plot([], [], "o", color=ORANGE, label=LABELS[PRIMARY_BASELINE])
    ax.legend(loc="lower left", bbox_to_anchor=(-.02, 1.0), ncols=2, frameon=False, fontsize=12)
    fig.text(.02, 1 - .3 / h, "What happens on worse pages", fontsize=18, fontweight="bold", va="center")
    fig.text(.02, 1 - .68 / h, f"{config.TITLES[f.dataset]}. Same frozen thresholds on every condition.", fontsize=12.5, color=MUTED, va="center")
    _save(fig, path, f.dataset)


def reliability(f: Frame, o: Output, path: Path) -> None:
    from matplotlib.ticker import PercentFormatter

    fig, ax = _axes(7, 6.6)
    fig.subplots_adjust(left=.12, right=.96, top=.83, bottom=.11)
    ok = o.offered & np.isfinite(o.p)
    if ok.any():
        g, n = M.groups(np.array([f.pages[i].group for i in f.page_of])[ok])
        c, a, mass = (x[0] for x in M.reliability(o.p[ok], o.safe[ok]))
        w = M.doc_weights(n, 1000)[:, g]
        boot = M.reliability(o.p[ok], o.safe[ok], w)
        rate = np.where(boot[2] > 0, boot[1], np.nan)
        lo, hi = np.nanquantile(rate, [.025, .975], axis=0)
        ax.plot([0, 1], [0, 1], color=INK, lw=1.2, ls=(0, (5, 4)))
        ax.text(.30, .335, "trust = truth", rotation=45, fontsize=12, color=MUTED, ha="center", va="center", rotation_mode="anchor")
        ax.vlines(c, lo, hi, color=BLUE, lw=2, alpha=.45)
        ax.plot(c, a, "o-", color=BLUE, lw=2, ms=9, mec=SURFACE, mew=1.5)
    ax.set(xlim=(0, 1.01), ylim=(0, 1.02), xlabel="Trust score given by Pakka", ylabel="Share that was really right")
    ax.xaxis.set_major_formatter(PercentFormatter(1)), ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(color=GRID, lw=.8)
    _head(fig, "Does the trust score mean what it says?", f"{config.TITLES[f.dataset]}. Each dot: a tenth of the values.")
    _save(fig, path, f.dataset)
