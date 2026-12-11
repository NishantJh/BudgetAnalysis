"""Blue-theme matplotlib charts -> PNG bytes."""
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .metrics import fy, label, trend

NAVY, MID, LIGHT, PALE = "#1F3864", "#2E75B6", "#9DC3E6", "#DDEBF7"
ORANGE = "#C55A11"
import logging
from matplotlib import font_manager as _fm
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
_have = {f.name for f in _fm.fontManager.ttflist}
plt.rcParams.update({"font.family": [f for f in ("Calibri", "Carlito", "DejaVu Sans") if f in _have] or ["sans-serif"], "font.size": 11,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.left": False, "axes.spines.bottom": True, "axes.edgecolor": "#9DC3E6",
                     "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#E3ECF7", "grid.linewidth": 0.8,
                     "axes.axisbelow": True, "axes.titleweight": "bold", "axes.titlecolor": NAVY,
                     "axes.titlelocation": "left", "axes.titlesize": 12, "xtick.color": "#404040", "ytick.color": "#404040",
                     "ytick.major.size": 0, "legend.frameon": False})


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=160)
    plt.close(fig)
    return buf.getvalue()


def compare_bars(parsed: dict, year: int, keys: list, title: str) -> bytes | None:
    keys = [k for k in keys if k in parsed["items"]]
    if not keys:
        return None
    cols = [("actual", f"Actual {fy(year-2)}", PALE), ("be", f"BE {fy(year-1)}", LIGHT),
            ("re", f"RE {fy(year-1)}", MID), ("be_next", f"BE {fy(year)}", ORANGE)]
    fig, ax = plt.subplots(figsize=(8, 4))
    w = 0.2
    for i, (c, name, colr) in enumerate(cols):
        vals = [(parsed["items"][k].get(c) or 0) / 1e5 for k in keys]
        ax.bar([x + i * w for x in range(len(keys))], vals, w, label=name, color=colr)
    ax.set_xticks([x + 1.5 * w for x in range(len(keys))])
    ax.set_xticklabels([label(k).replace(" ", "\n", 1) for k in keys], fontsize=9)
    ax.set_ylabel("Rs lakh crore")
    ax.set_title(title, color=NAVY, fontweight="bold")
    ax.legend(frameon=False, fontsize=9)
    return _png(fig)


def trend_line(parsed_by_year: dict, key: str, title: str) -> bytes | None:
    t = {y: v for y, v in trend(parsed_by_year, key).items() if v is not None}
    if len(t) < 2:
        return None
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot([fy(y) for y in t], [v / 1e5 for v in t.values()], marker="o", color=NAVY, lw=2)
    for y, v in t.items():
        ax.annotate(f"{v/1e5:.1f}", (fy(y), v / 1e5), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=9, color=MID)
    ax.set_ylabel("Rs lakh crore (BE)")
    ax.set_title(title, color=NAVY, fontweight="bold")
    return _png(fig)


def mix_bar(parsed: dict, year: int, keys: list, title: str) -> bytes | None:
    """Current-BE composition, horizontal bars."""
    items = [(label(k), parsed["items"][k].get("be_next")) for k in keys if k in parsed["items"]]
    items = [(n, v / 1e5) for n, v in items if v]
    if not items:
        return None
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.barh([n for n, _ in items][::-1], [v for _, v in items][::-1], color=MID)
    ax.set_xlabel(f"Rs lakh crore, BE {fy(year)}")
    ax.set_title(title, color=NAVY, fontweight="bold")
    return _png(fig)


def _plot_series(ax, s: dict, scale=1e5, color=MID, pct=False):
    ys = sorted(s)
    f = (lambda v: v * 100) if pct else (lambda v: v / scale)
    act = [y for y in ys if s[y][1] in ("A", "RE")]
    be = [y for y in ys if s[y][1] == "BE"]
    if act:
        ax.plot([fy(y) for y in act], [f(s[y][0]) for y in act], marker="o", color=color, lw=2, ms=4)
    if be:
        join = ([act[-1]] if act else []) + be
        ax.plot([fy(y) for y in join], [f(s[y][0]) for y in join], marker="o", color=ORANGE, lw=2, ms=4, ls="--")
    ax.tick_params(axis="x", rotation=60, labelsize=8)
    if len(ys) > 12:
        for i, lab in enumerate(ax.get_xticklabels()):
            lab.set_visible(i % 2 == 0)


def long_series(by_year: dict, keys: list, title: str, ratio_pairs=None) -> bytes | None:
    """Small multiples over all years available. Solid = actual/RE, dashed = BE."""
    from . import series as S
    panels = [(label(k), S.build(by_year, k), False) for k in keys]
    for name, num, den in (ratio_pairs or []):
        panels.append((name, S.ratio(by_year, num, den), True))
    panels = [(n, s, p) for n, s, p in panels if len(s) >= 3]
    if not panels:
        return None
    cols = 2
    rows_ = (len(panels) + 1) // 2
    fig, axs = plt.subplots(rows_, cols, figsize=(9, 2.9 * rows_), squeeze=False)
    for ax in axs.flat[len(panels):]:
        ax.axis("off")
    for ax, (n, s, p) in zip(axs.flat, panels):
        _plot_series(ax, s, pct=p)
        ax.set_title(n + (" (%)" if p else " (Rs lakh cr)"), color=NAVY, fontsize=10, fontweight="bold")
        ax.grid(axis="y", color=PALE)
    fig.suptitle(title + "  (solid blue: actual/RE, dashed orange: BE)", color=NAVY, fontweight="bold", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160)
    plt.close(fig)
    return buf.getvalue()


def _fmt_lc(v):
    return f"{v/1e5:.1f}"


def stacked(cols: list, series: dict, title: str, ylabel="Rs lakh crore") -> bytes | None:
    """cols: column labels; series: {name: [values per col]}."""
    series = {k: v for k, v in series.items() if v and any(x for x in v)}
    if not series:
        return None
    shades = [NAVY, MID, LIGHT, ORANGE, "#F4B183", "#7F9FBF", "#5B9BD5"]
    fig, ax = plt.subplots(figsize=(8, 4))
    bottom = [0.0] * len(cols)
    for i, (name, vals) in enumerate(series.items()):
        v = [x / 1e5 for x in vals]
        ax.bar(cols, v, bottom=bottom, label=name, color=shades[i % len(shades)], width=0.6)
        bottom = [b + x for b, x in zip(bottom, v)]
    ax.set_ylabel(ylabel)
    ax.set_title(title, color=NAVY, fontweight="bold")
    ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1, 0.5))
    ax.tick_params(axis="x", labelsize=9)
    return _png(fig)


def hbar(items: list, title: str, xlabel="Rs lakh crore", n=12) -> bytes | None:
    """items: [(label, value)] sorted desc taken top n."""
    items = [(l, v) for l, v in items if v][:n]
    if not items:
        return None
    fig, ax = plt.subplots(figsize=(8, 0.38 * len(items) + 1.2))
    ax.barh([l[:48] for l, _ in items][::-1], [v / 1e5 for _, v in items][::-1], color=[ORANGE if i == 0 else MID for i in range(len(items))][::-1])
    for i, (_, v) in enumerate(items[::-1]):
        ax.text(v / 1e5, i, f" {v/1e5:.2f}", va="center", fontsize=8, color=NAVY)
    ax.set_xlabel(xlabel)
    ax.set_title(title, color=NAVY, fontweight="bold")
    ax.tick_params(axis="y", labelsize=8)
    return _png(fig)


def lines(years: list, series: dict, title: str, kinds: list | None = None, ylabel="Rs lakh crore") -> bytes | None:
    series = {k: v for k, v in series.items() if v and any(x for x in v)}
    if not series:
        return None
    shades = [NAVY, MID, LIGHT, "#5B9BD5", "#7F9FBF"]
    fig, ax = plt.subplots(figsize=(8, 4))
    xs = [fy(y) for y in years]
    for i, (name, vals) in enumerate(series.items()):
        ax.plot(xs, [x / 1e5 for x in vals], marker="o", ms=4, lw=2, label=name, color=shades[i % len(shades)])
    if kinds and kinds[-1] == "BE":
        ax.axvspan(len(xs) - 1.5, len(xs) - 0.5, color=PALE, alpha=0.6)
    ax.set_ylabel(ylabel)
    ax.set_title(title, color=NAVY, fontweight="bold")
    ax.legend(frameon=False, fontsize=8)
    ax.tick_params(axis="x", rotation=45, labelsize=8)
    return _png(fig)
