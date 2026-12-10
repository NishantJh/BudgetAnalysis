"""Blue-theme matplotlib charts -> PNG bytes."""
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .metrics import fy, label, trend

NAVY, MID, LIGHT, PALE = "#1F3864", "#2E75B6", "#9DC3E6", "#DDEBF7"
import logging
from matplotlib import font_manager as _fm
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
_have = {f.name for f in _fm.fontManager.ttflist}
plt.rcParams.update({"font.family": [f for f in ("Calibri", "Carlito", "DejaVu Sans") if f in _have] or ["sans-serif"], "font.size": 11,
                     "axes.spines.top": False, "axes.spines.right": False})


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
            ("re", f"RE {fy(year-1)}", MID), ("be_next", f"BE {fy(year)}", NAVY)]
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
        ax.plot([fy(y) for y in join], [f(s[y][0]) for y in join], marker="o", color=color, lw=2, ms=4, ls="--")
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
    fig.suptitle(title + "  (solid: actual/RE, dashed: BE)", color=NAVY, fontweight="bold", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160)
    plt.close(fig)
    return buf.getvalue()
