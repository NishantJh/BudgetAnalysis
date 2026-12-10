"""Blue-theme matplotlib charts -> PNG bytes."""
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .metrics import fy, label, trend

NAVY, MID, LIGHT, PALE = "#1F3864", "#2E75B6", "#9DC3E6", "#DDEBF7"
plt.rcParams.update({"font.family": ["Calibri", "Carlito", "DejaVu Sans"], "font.size": 11,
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
