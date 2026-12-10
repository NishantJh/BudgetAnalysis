"""Stitch one long time series per item from many yearly BAG files.

BAG of year Y: actual=FY(Y-2), be/re=FY(Y-1), be_next=FY Y. For FY F the best value is
Actual (file F+2) > RE (file F+1) > BE (file F, be_next). Kind: 'A', 'RE', 'BE'.
"""


def build(parsed_by_year: dict, key: str, tol: float = 0.25) -> dict:
    """{fy_start: (value, kind)} sorted by year. A candidate more than tol away from the
    median of the other candidates for the same FY is treated as a parse slip and dropped."""
    rank = {"A": 3, "RE": 2, "BE": 1}
    cand = {}
    for y, p in parsed_by_year.items():
        v = p["items"].get(key, {})
        for fyr, col, kind in ((y - 2, "actual", "A"), (y - 1, "re", "RE"), (y - 1, "be", "BE"), (y, "be_next", "BE")):
            val = v.get(col)
            if val is not None:
                cand.setdefault(fyr, []).append((val, kind))
    out = {}
    for fyr, cs in cand.items():
        keep = cs
        if len(cs) >= 3:
            vals = sorted(v for v, _ in cs)
            med = vals[len(vals) // 2]
            keep = [(v, k) for v, k in cs if not med or abs(v - med) <= tol * abs(med)] or cs
        out[fyr] = max(keep, key=lambda t: rank[t[1]])
    return dict(sorted(out.items()))


def ratio(parsed_by_year: dict, num: str, den: str) -> dict:
    a, b = build(parsed_by_year, num), build(parsed_by_year, den)
    return {y: (a[y][0] / b[y][0], a[y][1]) for y in a if y in b and b[y][0]}


def cagr(series: dict, years: int):
    ys = sorted(series)
    if len(ys) < 2:
        return None
    end = ys[-1]
    start = max(end - years, ys[0])
    if start == end or not series[start][0] or series[start][0] <= 0 or series[end][0] <= 0:
        return None
    return (series[end][0] / series[start][0]) ** (1 / (end - start)) - 1
