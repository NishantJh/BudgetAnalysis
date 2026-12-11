"""Receipt Budget: Abstract of Receipts (4 cols) and Annex-1 Trends in Receipts (10 yrs)."""
import re

from . import tabular as T

TREND_KEYS = [
    ("revenue_receipts", r"^REVENUE RECEIPTS$"),
    ("tax_revenue_net", r"^A\. Tax Revenue .*Net"),
    ("non_tax_revenue", r"^B\. Non-Tax Revenue"),
    ("capital_receipts", r"^CAPITAL RECEIPTS$"),
    ("net_market_borrowings", r"Internal Debt-Market Borrowings \(Net\)"),
    ("gross_market_borrowings", r"Gross Market Borrowings"),
    ("fresh_borrowings", r"\(a\) Normal/Fresh"),
    ("switching", r"^\(b\) Switching"),
    ("gst_comp_borrowing", r"Compensation cess shortfall"),
    ("repayments", r"1\.02\.\s*Less"),
    ("short_term_borrowings", r"^3\. Short Term Borrowings"),
    ("small_savings_net", r"^5\. Small Savings"),
    ("total_receipts", r"^TOTAL.? RECEIPTS"),
    ("revenue_deficit", r"^Deficit on Revenue Account"),
    ("primary_deficit", r"^Primary deficit"),
    ("fiscal_deficit", r"^Fiscal deficit"),
]
ABSTRACT_KEYS = [
    ("gross_tax_revenue", r"^Gross Tax Revenue"), ("corporation_tax", r"^Corporation Tax"),
    ("income_tax", r"^Taxes on Income"), ("customs", r"^Customs"), ("union_excise", r"^Union Excise"),
    ("gst", r"^Goods and Services Tax"), ("states_share", r"^Less - State"),
    ("net_tax_revenue", r"^Centre.s Net Tax"), ("interest_receipts", r"^Interest receipts"),
    ("dividends_profits", r"^Dividends and Profits"), ("non_tax_revenue", r"^Total Non Tax"),
    ("revenue_receipts", r"^I\.Total Revenue Receipts"), ("disinvestment_misc_capital", r"^2\.Miscellaneous Capital"),
    ("market_loans_net", r"^1\.Market Loans \(Net\)"), ("market_loans_gross", r"^6\.Market Loans \(Gross\)"),
    ("t_bills", r"^7\.Short Term"), ("small_savings", r"^9\.Securities issued against Small"),
    ("capital_receipts", r"^II\.Total Capital"),
]


def _match(rows_, keys):
    out = {}
    for label, nums in rows_:
        for k, pat in keys:
            if k not in out and re.search(pat, label, re.I):
                out[k] = nums
    return out


def parse_trends(lines) -> dict:
    lines = [l.replace("\u2026", "...") for l in lines]
    years = kinds = None
    for i, raw in enumerate(lines):
        t = T.clean(raw).split()
        if len(t) >= 8 and all(re.fullmatch(r"\d{4}-\d{2}", x) for x in t):
            years = [int(x[:4]) for x in t]
            prev = T.clean(lines[i - 1]).split() if i else []
            kinds = prev if len(prev) == len(t) else None
            start = i + 1
            break
    if not years:
        return {}
    rs = T.rows(lines[start:], len(years), "before")
    return {"years": years, "kinds": kinds, "rows": _match(rs, TREND_KEYS)}


def parse_abstract(lines) -> dict:
    rs = T.rows(lines, 4, "after")
    return _match([(re.sub(r"\s+", " ", l), n) for l, n in rs], ABSTRACT_KEYS)


def trends(pdf_path) -> dict:
    pages = T.pdf_pages_with(pdf_path, r"TRENDS IN RECEIPTS", limit=1)
    return parse_trends(pages[0].splitlines()) if pages else {}


def abstract(pdf_path) -> dict:
    pages = T.pdf_pages_with(pdf_path, r"ABSTRACT OF RECEIPTS", limit=1)
    return parse_abstract(pages[0].splitlines()) if pages else {}
