"""Derive comparison rows and ratios from parsed Budget at a Glance data.

One BAG file for year Y holds: actual (FY Y-2), be + re (FY Y-1), be_next (FY Y = current BE).
"""
SECTIONS = {
    "fiscal": ["fiscal_deficit", "revenue_deficit", "effective_revenue_deficit", "primary_deficit"],
    "borrowing": ["borrowings_other_liabilities", "fiscal_deficit"],
    "receipts": ["tax_revenue_net", "non_tax_revenue", "revenue_receipts", "capital_receipts", "disinvestment", "total_receipts"],
    "spending": ["revenue_expenditure", "capital_expenditure", "interest_payments", "total_expenditure"],
}


def label(key: str) -> str:
    return key.replace("_", " ").title()


def pct(cur, base):
    if cur is None or base in (None, 0):
        return None
    return cur / base - 1


def rows(parsed: dict, keys=None) -> list[dict]:
    """Comparison rows: actual(Y-2) info, prev BE, prev RE, current BE, growth vs BE and RE."""
    out = []
    for k, v in parsed["items"].items():
        if keys and k not in keys:
            continue
        out.append({
            "key": k, "label": label(k),
            "actual": v.get("actual"), "prev_be": v.get("be"), "prev_re": v.get("re"),
            "cur_be": v.get("be_next"),
            "vs_be": pct(v.get("be_next"), v.get("be")),
            "vs_re": pct(v.get("be_next"), v.get("re")),
        })
    return out


def _g(parsed, key, col):
    return parsed["items"].get(key, {}).get(col)


def ratios(parsed: dict) -> dict:
    """Shares in current BE (and prev RE for contrast). None when inputs missing."""
    def share(num, den, col):
        n, d = _g(parsed, num, col), _g(parsed, den, col)
        return None if n is None or not d else n / d
    r = {}
    for col, tag in (("be_next", "cur_be"), ("re", "prev_re")):
        r[f"capex_share_of_expenditure_{tag}"] = share("capital_expenditure", "total_expenditure", col)
        r[f"interest_share_of_revenue_receipts_{tag}"] = share("interest_payments", "revenue_receipts", col)
        r[f"tax_share_of_receipts_{tag}"] = share("tax_revenue_net", "total_receipts", col)
        r[f"fiscal_deficit_share_of_expenditure_{tag}"] = share("fiscal_deficit", "total_expenditure", col)
    return r


def trend(parsed_by_year: dict, key: str, col: str = "be_next") -> dict:
    return {y: p["items"].get(key, {}).get(col) for y, p in sorted(parsed_by_year.items())}


def fy(year: int) -> str:
    return f"FY{year}-{str(year + 1)[2:]}"


def as_prompt_table(parsed: dict, year: int) -> str:
    lines = [f"Rs crore. Columns: Actual {fy(year-2)} | BE {fy(year-1)} | RE {fy(year-1)} | BE {fy(year)} (current) | growth vs prev BE | vs prev RE"]
    f = lambda x: "n/a" if x is None else f"{x:,.0f}"
    p = lambda x: "n/a" if x is None else f"{x*100:.1f}%"
    for r in rows(parsed):
        lines.append(f"{r['label']}: {f(r['actual'])} | {f(r['prev_be'])} | {f(r['prev_re'])} | {f(r['cur_be'])} | {p(r['vs_be'])} | {p(r['vs_re'])}")
    return "\n".join(lines)


def auto_summary(parsed: dict, year: int) -> str:
    """Key-number bullets from data only (no AI)."""
    def r(key):
        return next((x for x in rows(parsed, [key])), None)
    def money(v):
        return "n/a" if v is None else f"Rs {v/1e5:,.2f} lakh crore"
    def chg(v):
        return "" if v is None else f" ({'up' if v >= 0 else 'down'} {abs(v)*100:.1f}%)"
    out = []
    for key, name in (("fiscal_deficit", "Fiscal deficit"), ("revenue_deficit", "Revenue deficit"),
                      ("primary_deficit", "Primary deficit"), ("tax_revenue_net", "Net tax revenue"),
                      ("capital_expenditure", "Capital expenditure"), ("interest_payments", "Interest payments"),
                      ("total_expenditure", "Total expenditure"), ("disinvestment", "Disinvestment / misc. capital receipts")):
        x = r(key)
        if x and x["cur_be"] is not None:
            g = lambda v: "n/a" if v is None else f"{'up' if v >= 0 else 'down'} {abs(v)*100:.1f}%"
            out.append(f"- {name}, {fy(year)} BE: {money(x['cur_be'])}. Vs {fy(year-1)} RE ({money(x['prev_re'])}): {g(x['vs_re'])}. Vs previous BE: {g(x['vs_be'])}.")
    rt = ratios(parsed)
    c, p = rt.get("capex_share_of_expenditure_cur_be"), rt.get("capex_share_of_expenditure_prev_re")
    if c is not None and p is not None:
        out.append(f"- Capex is {c*100:.1f}% of total expenditure (RE {fy(year-1)}: {p*100:.1f}%).")
    c, p = rt.get("interest_share_of_revenue_receipts_cur_be"), rt.get("interest_share_of_revenue_receipts_prev_re")
    if c is not None and p is not None:
        out.append(f"- Interest takes {c*100:.1f}% of revenue receipts (RE {fy(year-1)}: {p*100:.1f}%).")
    return "\n".join(out)
